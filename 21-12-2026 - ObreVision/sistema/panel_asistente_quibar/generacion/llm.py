"""Modelo de lenguaje local (Qwen2.5-1.5B-Instruct Q4_K_M con llama.cpp).

Se carga en segundo plano. Si no está instalado o falla, el asistente responde por plantilla
y con extractos de las fuentes: nunca se queda sin responder por falta del modelo.
"""
from __future__ import annotations

import logging
import os
import threading
import time

from config import CFG, MODELOS, nucleos_fisicos, ruta_nativa

log = logging.getLogger('obv.llm')

from . import prompts as PR

# Compatibilidad: el prompt vive en generacion/prompts.py
SISTEMA = PR.sistema()
SISTEMA_GUIA = SISTEMA

_lock = threading.Lock()
_modelo = None
_estado = {'estado': 'sin_cargar', 'detalle': '', 'segundos': None}
_reinicios = 0
MAX_REINICIOS = 2            # si llama-server se cae, se levanta de nuevo como mucho dos veces por sesión
INSTRUCCION_ILEGAL = ('0xc000001d', '-1073741795', 'illegal instruction')


def tiempo_max() -> float:
    """Segundos máximos para redactar una respuesta; pasado eso se usa el respaldo de las fichas."""
    return float(CFG.get('llm_tiempo_max') or 30)


def explicar_error(exc: BaseException) -> str:
    """Detalle para el registro (runtime/voice.log), con la causa probable de los errores conocidos."""
    texto = f'{type(exc).__name__}: {exc}'
    if any(c in texto.lower() for c in INSTRUCCION_ILEGAL):
        return ('Instrucción ilegal (0xc000001d): este llama-cpp-python se compiló con instrucciones (AVX-512/AVX2) '
                'que el procesador no tiene. En Windows usa el motor oficial: python descargar_motor.py. '
                'En la Jetson, INSTALAR_JETSON.sh compila llama.cpp en el mismo equipo.')
    return texto[:240]


def ruta_modelo():
    p = MODELOS / CFG['llm_modelo']
    return p if p.is_file() else None


def estado() -> dict:
    return dict(_estado, modelo=CFG['llm_modelo'])


def _cargar_servidor(exe, ruta, hilos) -> bool:
    """llama-server oficial (Windows): funciona en cualquier procesador."""
    global _modelo
    from .servidor_llama import ServidorLlama
    _estado.update(estado='cargando', detalle='', motor='llama-server')
    t0 = time.monotonic()
    servidor = ServidorLlama(exe)
    try:
        servidor.iniciar(ruta_nativa(ruta), hilos, int(CFG['llm_capas_gpu']))
        for _ in servidor.create_chat_completion(_mensajes_calentamiento(), max_tokens=1, timeout=300):
            pass                                          # calentamiento con el prompt real (ver _mensajes_calentamiento)
    except Exception as exc:  # noqa: BLE001
        servidor.detener()
        _estado.update(estado='error', detalle=f'llama-server: {explicar_error(exc)}'[:240])
        log.warning('No se pudo iniciar llama-server: %s', exc)
        return False
    _modelo = servidor
    _estado.update(estado='listo', detalle=servidor.aceleracion, segundos=round(time.monotonic() - t0, 1))
    log.info('Modelo de lenguaje listo en %s (%d hilos) en %.1f s', servidor.aceleracion, hilos, time.monotonic() - t0)
    if not servidor.usa_gpu:
        from . import motor_gpu
        motor_gpu.preparar_en_fondo(cambiar_a_gpu)
    return True


def cambiar_a_gpu() -> None:
    """El motor de GPU quedó listo mientras Quibar usaba el de procesador: se cambia sin reiniciar nada.
    Espera a que no haya una respuesta generándose; durante la recarga se responde con las fichas."""
    def trabajo():
        global _modelo, _reinicios
        from . import motor_gpu
        with _lock:                                   # chat() toma este mismo candado mientras genera
            viejo, _modelo = _modelo, None
            if viejo is not None and hasattr(viejo, 'detener'):
                viejo.detener()
            cambiado = motor_gpu.aplicar_listo()
        _reinicios = 0
        log.info('Recargando el modelo de lenguaje %s.', 'con la tarjeta de video' if cambiado else 'sin cambios')
        _cargar_seguro()
    threading.Thread(target=trabajo, name='cambio-gpu', daemon=True).start()


def _mensajes_calentamiento() -> list[dict]:
    """Precarga: el mensaje de sistema (personalidad, comunicación y reglas, unos 700 tokens) es igual en todas
    las preguntas. Se procesa una vez al iniciar y el motor lo guarda en su memoria (cache_prompt / prefijo de
    llama.cpp); así la primera pregunta del visitante no paga esos segundos y solo se procesan sus fuentes."""
    try:
        return [{'role': 'system', 'content': PR.sistema()}, {'role': 'user', 'content': 'Hola'}]
    except Exception:  # noqa: BLE001
        return [{'role': 'user', 'content': 'Hola'}]


def recalentar_en_fondo() -> None:
    """Tras un cambio de personalidad/comunicación desde ObreGestor se vuelve a precargar el nuevo prompt.
    Si en ese momento hay una pregunta en curso, se omite (esa pregunta ya deja el prompt nuevo en memoria)."""
    def trabajo():
        if _modelo is None or not _lock.acquire(timeout=0.1):
            return
        try:
            extra = {'timeout': 120} if hasattr(_modelo, 'vivo') else {}
            resp = _modelo.create_chat_completion(messages=_mensajes_calentamiento(), max_tokens=1, **extra)
            if not isinstance(resp, dict):
                for _ in resp:
                    pass
        except Exception as exc:  # noqa: BLE001
            log.info('No se pudo recalentar el prompt: %s', exc)
        finally:
            _lock.release()
    threading.Thread(target=trabajo, name='recalentar-llm', daemon=True).start()


def cargar() -> bool:
    global _modelo
    with _lock:
        if _modelo is not None:
            return True
        ruta = ruta_modelo()
        if not ruta:
            _estado.update(estado='no_disponible', detalle=f'falta modelos/{CFG["llm_modelo"]}')
            return False
        hilos = int(CFG['llm_hilos']) or max(2, nucleos_fisicos())
        from . import motor_gpu
        motor_gpu.aplicar_listo()                     # un motor de GPU que quedó preparado la vez anterior
        from .servidor_llama import binario
        exe = binario()
        if exe:
            return _cargar_servidor(exe, ruta, hilos)
        try:
            from llama_cpp import Llama
        except ImportError:
            _estado.update(estado='no_disponible', detalle='falta llama-cpp-python')
            return False
        except Exception as exc:  # noqa: BLE001  OSError 0xc000001d al iniciar el backend, DLL faltante...
            _estado.update(estado='error', detalle=explicar_error(exc))
            log.warning('No se pudo importar llama-cpp-python: %s', explicar_error(exc))
            return False
        _estado.update(estado='cargando', detalle='')
        t0 = time.monotonic()
        _estado['motor'] = 'llama-cpp-python'
        try:
            # chat_format='chatml' = plantilla de chat de Qwen2.5 (explícita, no depende de los metadatos).
            _modelo = Llama(model_path=ruta_nativa(ruta), n_ctx=2048, n_threads=hilos, chat_format='chatml',
                            n_gpu_layers=int(CFG['llm_capas_gpu']), verbose=False)
            # Calentamiento corto: la primera respuesta real no paga la inicialización.
            _modelo.create_chat_completion(messages=_mensajes_calentamiento(), max_tokens=1)
        except Exception as exc:  # noqa: BLE001
            _modelo = None
            _estado.update(estado='error', detalle=explicar_error(exc))
            log.warning('No se pudo cargar el modelo: %s', explicar_error(exc))
            return False
        _estado.update(estado='listo', detalle='', segundos=round(time.monotonic() - t0, 1))
        return True


def _cargar_seguro() -> bool:
    try:
        return cargar()
    except Exception as exc:  # noqa: BLE001   el hilo de carga nunca debe morir dejando 'cargando'
        _estado.update(estado='error', detalle=explicar_error(exc))
        log.exception('Carga del modelo')
        return False


def precargar_en_fondo():
    threading.Thread(target=_cargar_seguro, name='carga-llm', daemon=True).start()


def _servidor_caido() -> None:
    """llama-server se cerró solo: se libera y se intenta levantar en segundo plano (las respuestas siguen por fichas)."""
    global _modelo, _reinicios
    caido, _modelo = _modelo, None
    if caido is not None and hasattr(caido, 'detener'):
        caido.detener()
    if _reinicios >= MAX_REINICIOS:
        _estado.update(estado='error', detalle='llama-server se cerró varias veces; se responde con las fichas')
        return
    _reinicios += 1
    log.warning('llama-server se cerró; reintento %d de %d', _reinicios, MAX_REINICIOS)
    precargar_en_fondo()


def disponible() -> bool:
    return _modelo is not None


def chat(mensajes: list[dict], max_tokens: int = 140, temperatura: float = PR.TEMPERATURA,
         cancelado=lambda: False) -> str | None:
    """Llama al modelo con mensajes ya armados (generacion/prompts.py).
    None = no hay modelo o se canceló; '' = el modelo falló (se usa el respaldo)."""
    if _modelo is None:
        return None
    trozos = []
    limite = time.monotonic() + tiempo_max()
    if not _lock.acquire(timeout=5):                 # otro turno sigue generando: no se encola
        log.warning('El modelo está ocupado; se usa el respaldo')
        return ''
    try:
        extra = {'timeout': tiempo_max()} if hasattr(_modelo, 'vivo') else {}
        for parte in _modelo.create_chat_completion(messages=mensajes, max_tokens=max_tokens, temperature=temperatura,
                                                    top_p=PR.TOP_P, top_k=PR.TOP_K, repeat_penalty=PR.PENALIZACION_REPETICION,
                                                    stop=PR.DETENCION, stream=True, **extra):
            if cancelado():
                return None
            trozos.append(parte['choices'][0].get('delta', {}).get('content') or '')
            if time.monotonic() > limite:
                log.warning('El modelo superó %.0f s; se usa el respaldo', tiempo_max())
                return ''
    except Exception as exc:  # noqa: BLE001
        log.warning('El modelo falló al generar: %s', explicar_error(exc))
        if not getattr(_modelo, 'vivo', True):
            _servidor_caido()
        return ''
    finally:
        _lock.release()
    return ''.join(trozos).strip()


def generar(pregunta: str, fuentes: str, historial: list[tuple[str, str]] | None = None,
            max_tokens: int = 170, cancelado=lambda: False, sistema: str | None = None,
            tarea: str = 'Responde la pregunta del visitante.', contexto: str = '', largo: str = 'normal') -> str | None:
    """Compatibilidad: arma los mensajes con prompts.py y llama a chat()."""
    return chat(PR.mensajes(tarea, pregunta, fuentes, contexto, largo), max_tokens, cancelado=cancelado)


def detener():
    if _modelo is not None and hasattr(_modelo, 'detener'):
        _modelo.detener()
