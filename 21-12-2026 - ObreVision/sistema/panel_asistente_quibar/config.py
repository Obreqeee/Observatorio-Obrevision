"""ObreVision Voice — configuración central (compartida por todos los módulos).

Cada valor se puede cambiar con una variable de entorno OBV_<NOMBRE> o en datos/config.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATOS = BASE / 'datos'
MODELOS = Path(os.environ.get('OBV_MODELOS', BASE / 'modelos'))
RUNTIME = Path(os.environ.get('OBV_RUNTIME', BASE / 'runtime'))

_DEFECTO = {
    # Servidor local
    'host': '127.0.0.1',
    'puerto': 8770,
    # Catálogo: carpeta con catalogo_local.json e imágenes (la del panel interactivo, si está al lado)
    'contenido': '',
    # MySQL (solo lectura). Si no conecta, se usa la copia local de las fichas.
    'mysql_host': '127.0.0.1',
    'mysql_puerto': 3306,
    'mysql_base': 'obrevision_db',
    'mysql_usuario': '',
    'mysql_clave': '',
    # Modelos
    'whisper_modelo': 'ggml-base.bin',
    # Whisper procesa por defecto 30 s de audio aunque la pregunta dure 4: con contexto ajustado al largo real
    # de la grabación el reconocimiento es varias veces más rápido en CPU. 0 = desactivado (siempre 30 s).
    'whisper_contexto_ajustado': True,
    'llm_modelo': 'qwen2.5-1.5b-instruct-q4_k_m.gguf',
    'llm_capas_gpu': -1,          # -1 = todas las que quepan si llama.cpp tiene CUDA; 0 = solo CPU
    'llm_hilos': 0,               # 0 = automático (un hilo por núcleo físico)
    'llm_tiempo_max': 20,         # segundos máximos por respuesta del modelo; después se responde con las fichas
    'piper_voz': 'es_MX-claude-high.onnx',
    # Voz de Quibar sobre Piper: tono > 1 la hace más aguda y juvenil (1.0 = voz original).
    # 1.10-1.18 suena a personaje sin volverse caricatura. No agrega modelos ni peso.
    'voz_tono': 1.14,
    'voz_velocidad': 1.04,
    'precargar': True,            # carga los modelos en segundo plano al abrir
    # Diálogo
    'idioma': 'es',
    'turnos_contexto': 3,
    'inactividad_s': 90,          # sin uso: se borra la sesión
    # Captura (valores del contrato; calibrados en el modo por voz actual)
    'captura_max_s': 7.0,
    'captura_silencio_s': 1.1,
    'captura_sin_habla_s': 4.5,
    # Interfaz
    'url_volver': '',             # "Volver al observatorio": URL del panel interactivo (vacío = pantalla de inicio)
    'pantalla_completa': True,
    # Evaluación: guarda el texto de las preguntas marcadas "No era lo que pregunté" (solo en pruebas)
    'registro_evaluacion': False,
}


def _cargar() -> dict:
    cfg = dict(_DEFECTO)
    archivo = DATOS / 'config.json'
    if archivo.is_file():
        try:
            cfg.update(json.loads(archivo.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            pass
    for clave, valor in list(cfg.items()):
        env = os.environ.get('OBV_' + clave.upper())
        if env is None:
            continue
        if isinstance(valor, bool):
            cfg[clave] = env.strip().lower() in ('1', 'true', 'si', 'sí', 'yes')
        elif isinstance(valor, int):
            cfg[clave] = int(env)
        elif isinstance(valor, float):
            cfg[clave] = float(env)
        else:
            cfg[clave] = env
    return cfg


CFG = _cargar()


def nucleos_fisicos() -> int:
    """Núcleos reales del procesador (sin contar los hilos de Hyper-Threading/SMT).
    llama.cpp y whisper.cpp rinden mejor con un hilo por núcleo físico: con 7 hilos en un procesador de
    4 núcleos y 8 hilos lógicos se estorban entre sí y cada respuesta tardaba bastante más."""
    logicos = os.cpu_count() or 2
    try:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes

            class _Info(ctypes.Structure):            # SYSTEM_LOGICAL_PROCESSOR_INFORMATION (32 bytes en x64)
                _fields_ = [('mascara', ctypes.c_size_t), ('relacion', ctypes.c_int), ('_resto', ctypes.c_byte * 16)]

            k32 = ctypes.windll.kernel32
            largo = wintypes.DWORD(0)
            k32.GetLogicalProcessorInformation(None, ctypes.byref(largo))
            n = largo.value // ctypes.sizeof(_Info)
            if n:
                tabla = (_Info * n)()
                if k32.GetLogicalProcessorInformation(tabla, ctypes.byref(largo)):
                    nucleos = sum(1 for x in tabla if x.relacion == 0)     # RelationProcessorCore
                    if 0 < nucleos <= logicos:
                        return nucleos
        else:
            ids = set()
            fisico = nucleo = None
            for linea in Path('/proc/cpuinfo').read_text(encoding='utf-8', errors='replace').splitlines():
                if linea.startswith('physical id'):
                    fisico = linea.split(':', 1)[1].strip()
                elif linea.startswith('core id'):
                    nucleo = linea.split(':', 1)[1].strip()
                    ids.add((fisico, nucleo))
            if ids:
                return min(len(ids), logicos)
            return logicos                            # ARM (Jetson): sin SMT, cada CPU es un núcleo
    except Exception:  # noqa: BLE001
        pass
    return max(1, logicos // 2) if logicos >= 4 else logicos


def contenido_dir() -> Path:
    """Carpeta del catálogo: la indicada, la del panel interactivo vecino o la copia propia."""
    if CFG['contenido']:
        return Path(CFG['contenido'])
    for cand in (BASE.parent / 'panel_interactivo' / 'contenido', DATOS / 'catalogo'):
        if (cand / 'catalogo_local.json').is_file():
            return cand
    return DATOS / 'catalogo'


def ruta_nativa(p) -> str:
    """Ruta que entienden las librerías en C (whisper.cpp, Vosk, llama.cpp, espeak de Piper).

    En Windows esas librerías suelen fallar con tildes en la ruta (C:\\Users\\Sebastián\\...).
    Se usa el nombre corto 8.3 de Windows, que es solo ASCII; si no existe, el archivo se enlaza
    o copia una vez a C:\\Users\\Public\\ObreVision (ruta sin tildes). En Linux no cambia nada."""
    s = str(p)
    if os.name != 'nt' or s.isascii():
        return s
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetShortPathNameW(s, buf, len(buf)) and buf.value.isascii():
            return buf.value
    except Exception:  # noqa: BLE001
        pass
    import shutil
    origen = Path(s)
    destino = Path(os.environ.get('PUBLIC', r'C:\Users\Public')) / 'ObreVision' / origen.name
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        if origen.is_dir():
            shutil.copytree(origen, destino, dirs_exist_ok=True)
        elif not destino.is_file() or destino.stat().st_size != origen.stat().st_size:
            try:
                os.link(origen, destino)          # mismo disco: sin copiar
            except OSError:
                shutil.copy2(origen, destino)
        return str(destino)
    except OSError:
        return s
