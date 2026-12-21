"""Reconocimiento de voz (contrato §4): Whisper.cpp Base multilingüe; Vosk como respaldo.

transcribir(pcm, idioma=None, sesgo=None) -> {texto, idioma, confianza}
'sesgo' (nombres de especies) se entrega a Whisper como contexto inicial para que acierte
"huala", "huairavo" o "becacina" en vez de palabras parecidas.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time

from config import CFG, MODELOS, nucleos_fisicos, ruta_nativa

log = logging.getLogger('obv.stt')
_lock = threading.Lock()
_motor = None            # ('whisper', Model) | ('vosk', Model)
_estado = {'estado': 'sin_cargar', 'motor': '', 'detalle': ''}


class SttNoDisponible(Exception):
    pass


def _vosk_dir():
    for base in (MODELOS, MODELOS.parent.parent / 'panel_interactivo' / 'modelos'):
        if base.is_dir():
            for p in sorted(base.glob('vosk-model*')):
                if (p / 'am').is_dir() or (p / 'conf').is_dir():
                    return p
    return None


def cargar() -> None:
    global _motor
    with _lock:
        if _motor is not None:
            return
        _estado.update(estado='cargando')
        ruta = MODELOS / CFG['whisper_modelo']
        if ruta.is_file():
            try:
                from pywhispercpp.model import Model
                hilos = max(2, min(8, nucleos_fisicos()))
                _motor = ('whisper', Model(ruta_nativa(ruta), n_threads=hilos, print_progress=False, print_realtime=False,
                                           redirect_whispercpp_logs_to=None))
                _estado.update(estado='listo', motor='whisper', detalle=ruta.name)
                return
            except Exception as exc:  # noqa: BLE001
                _estado['detalle'] = f'whisper: {type(exc).__name__}: {exc}'[:160]
                log.warning('Whisper no disponible: %s', exc)
        else:
            _estado['detalle'] = f'falta modelos/{ruta.name}'
        vdir = _vosk_dir()
        if vdir:
            try:
                from vosk import Model, SetLogLevel
                SetLogLevel(-1)
                _motor = ('vosk', Model(ruta_nativa(vdir)))
                _estado.update(estado='listo', motor='vosk', detalle=vdir.name + ' (respaldo)')
                return
            except Exception as exc:  # noqa: BLE001
                _estado['detalle'] += f' | vosk: {type(exc).__name__}'
        _estado.update(estado='no_disponible')


def precargar_en_fondo() -> None:
    threading.Thread(target=cargar, name='carga-stt', daemon=True).start()


def estado() -> dict:
    return dict(_estado)


# Frases típicas de los visitantes: Whisper las usa como contexto y acierta más "háblame" o "cuéntame"
# (sin esto, el modelo base suele escribir "ávame" o "cuentame" mal cortado).
_CONTEXTO = 'Un visitante le pregunta a Quibar: háblame de la huala, cuéntame qué come el huairavo y dónde vive la tagua.'
# Con ruido o silencio, Whisper a veces "repite" el contexto: esas salidas se descartan.
_ECO = ('visitante le pregunta', 'le pregunta a quibar', 'opciones:', 'aves:', 'qué come el huairavo y dónde vive')

# Errores de oído frecuentes del modelo base en español de Chile. Solo palabras completas.
_CORREGIR = {
    'ávame': 'háblame', 'avame': 'háblame', 'ablame': 'háblame', 'hablame': 'háblame', 'ábrame': 'háblame',
    'cuentame': 'cuéntame', 'dime': 'dime', 'wala': 'huala', 'guala': 'huala', 'uala': 'huala', 'huala.': 'huala.',
    'guairavo': 'huairavo', 'wairavo': 'huairavo', 'tawa': 'tagua', 'tahua': 'tagua', 'blanquiyo': 'blanquillo',
    'cisnes de cuello negro': 'cisne de cuello negro',
}
_PALABRA = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)


def _corregir(texto: str) -> str:
    def cambio(m):
        w = m.group(0)
        nuevo = _CORREGIR.get(w.lower())
        if not nuevo or ' ' in nuevo:
            return w
        return nuevo.capitalize() if w[:1].isupper() else nuevo
    return _PALABRA.sub(cambio, texto)


def _preparar(pcm: bytes):
    """Audio para Whisper: sin componente continua, sin el silencio de los extremos y con volumen parejo.
    Una voz lejana o baja (sala con eco o ruido) se reconoce mejor si llega con un nivel normal."""
    import numpy as np
    a = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if a.size == 0:
        return a
    a = a - float(a.mean())
    # Recorta silencio inicial/final (bloques de 30 ms bajo el 15 % de la energía típica de la voz), con 250 ms de margen.
    n = 480
    bloques = a[: a.size // n * n].reshape(-1, n)
    if len(bloques) >= 4:
        e = np.sqrt((bloques ** 2).mean(axis=1))
        ref = float(np.percentile(e, 90))
        voz = np.nonzero(e > max(ref * 0.15, 0.004))[0]
        if voz.size:
            ini = max(0, (int(voz[0]) - 8) * n)
            fin = min(a.size, (int(voz[-1]) + 9) * n)
            a = a[ini:fin]
    pico = float(np.max(np.abs(a))) if a.size else 0.0
    if 0.0 < pico < 0.6:
        a = a * min(8.0, 0.6 / pico)            # sube voces bajas, sin pasar de 8 veces
    return np.clip(a, -1.0, 1.0)


_CTX = {'activo': bool(CFG.get('whisper_contexto_ajustado', True))}


def _contexto_audio(segundos: float) -> int:
    """Tamaño de contexto del codificador de Whisper para un audio de 'segundos'.
    Whisper usa 1500 posiciones para 30 s (50 por segundo). Con preguntas de 2 a 7 s basta una fracción, con
    margen, y el codificador (lo más lento en CPU) trabaja varias veces menos. Mínimo 512: menos que eso
    empeora el reconocimiento en español."""
    if not _CTX['activo'] or segundos <= 0:
        return 0
    return int(min(1500, max(512, segundos * 50 + 160)))


def transcribir(pcm: bytes, idioma: str | None = None, sesgo: list[str] | None = None,
                frases: list[str] | None = None) -> dict:
    """frases: lo que se puede responder en esta pantalla (opciones del modo por voz del panel)."""
    cargar()
    if _motor is None:
        raise SttNoDisponible(_estado['detalle'] or 'sin motor de reconocimiento')
    t0 = time.monotonic()
    tipo, modelo = _motor
    if tipo == 'whisper':
        audio = _preparar(pcm)
        partes = [_CONTEXTO]
        if frases:
            partes.append('Opciones: ' + '. '.join(f for f in frases if f)[:260] + '.')
        if sesgo:
            partes.append('Aves: ' + ', '.join(sesgo) + '.')
        prompt = ' '.join(partes)[:700]
        opciones = dict(language=idioma or CFG['idioma'], initial_prompt=prompt, no_context=True, single_segment=True)
        ctx = _contexto_audio(audio.size / 16000.0)
        with _lock:
            if ctx:
                try:
                    segmentos = modelo.transcribe(audio, audio_ctx=ctx, **opciones)
                except Exception as exc:  # noqa: BLE001   pywhispercpp sin ese parámetro o error del contexto corto
                    log.info('Contexto ajustado de Whisper no disponible (%s); se usan los 30 s normales', exc)
                    _CTX['activo'] = False
                    segmentos = None
                if segmentos is not None and not ''.join(x.text for x in segmentos).strip() and audio.size > 16000:
                    segmentos = None                 # sin texto con un audio de más de 1 s: se reintenta normal
                if segmentos is None:
                    segmentos = modelo.transcribe(audio, audio_ctx=0, **opciones)
            else:
                segmentos = modelo.transcribe(audio, **opciones)
        texto = _corregir(' '.join(s.text for s in segmentos).strip())
        res = {'texto': texto, 'idioma': idioma or CFG['idioma'], 'confianza': None}
    else:
        from vosk import KaldiRecognizer
        rec = KaldiRecognizer(modelo, 16000)
        with _lock:
            rec.AcceptWaveform(pcm)
            texto = json.loads(rec.FinalResult()).get('text', '')
        res = {'texto': texto, 'idioma': 'es', 'confianza': None}
    res['ms'] = int((time.monotonic() - t0) * 1000)
    res['motor'] = tipo
    # Whisper a veces "alucina" frases típicas con silencio o ruido: se descartan.
    if any(e in res['texto'].lower() for e in _ECO):
        res['texto'] = ''
    if res['texto'].lower().strip(' .!¿?') in ('gracias', 'gracias por ver el video', 'subtítulos realizados por la comunidad de amara.org',
                                               'suscríbete', 'música', '[música]', '...'):
        res['texto'] = ''
    return res
