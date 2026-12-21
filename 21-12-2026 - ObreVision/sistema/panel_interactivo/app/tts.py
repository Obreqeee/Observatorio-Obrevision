"""Síntesis de voz local. Primero la voz de Quibar (el asistente que corre junto al panel), para que el
panel, el modo por voz y el refugio hablen con la MISMA voz. Si el asistente no está, Piper si hay modelo,
espeak si está instalado, o la voz del sistema mediante WebView2 cuando no hay motor local.
OBREVISION_TTS = auto | piper | espeak | off; OBREVISION_VOZ selecciona el modelo.

Sin el asistente (Jetson), Piper local suena como Quibar: con la voz es_MX-claude-high se aplican el mismo
tono (1,14) y la misma velocidad (1,04) que usa panel_asistente_quibar/config.py. Se pueden cambiar con
OBREVISION_VOZ_TONO y OBREVISION_VOZ_VELOCIDAD (1.0 = voz original de Piper).
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import threading
import wave
from collections import OrderedDict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
VOICE_ROOT = BASE / 'modelos' / 'piper'
MAX_TEXT = 400
MAX_CACHE_BYTES = 48 * 1024 * 1024

_load_lock = threading.Lock()
_synth_lock = threading.Lock()
_cache: OrderedDict = OrderedDict()
_cache_bytes = 0
_engine = None  # ('piper', PiperVoice) | ('espeak', ejecutable)
_voice_name = ''
_last_reason = 'not_loaded'


class TtsUnavailable(RuntimeError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def find_piper_voice() -> Path | None:
    if not VOICE_ROOT.is_dir():
        return None
    voices = [p for p in sorted(VOICE_ROOT.rglob('*.onnx')) if Path(str(p) + '.json').is_file()]
    wanted = os.environ.get('OBREVISION_VOZ', '').strip().lower()
    if wanted:
        voices = [p for p in voices if wanted in p.name.lower()] or voices
    return voices[0] if voices else None


def _clase_piper(nombre: str):
    """piper-tts >= 1.9 publica el módulo como piper_tts; las versiones anteriores, como piper."""
    import importlib  # noqa: PLC0415
    for modulo in ('piper_tts', 'piper'):
        try:
            return getattr(importlib.import_module(modulo), nombre)
        except (ImportError, AttributeError):
            continue
    raise ImportError(nombre)


def _ajuste_voz(nombre: str, defecto_quibar: float) -> float:
    """Tono o velocidad de la voz local. Con la voz de Quibar (claude) se usan sus mismos valores."""
    clave = 'OBREVISION_VOZ_' + nombre
    try:
        if os.environ.get(clave, '').strip():
            return min(1.5, max(0.7, float(os.environ[clave])))
    except ValueError:
        pass
    return defecto_quibar if 'claude' in _voice_name.lower() else 1.0


def subir_tono(datos: bytes, factor: float) -> bytes:
    """Sube el tono de un WAV PCM 16 bits mono (mismo filtro que la voz de Quibar). Sin numpy, sin cambios."""
    if abs(factor - 1.0) < 0.01:
        return datos
    try:
        import numpy as np  # noqa: PLC0415
    except ImportError:
        return datos
    with wave.open(io.BytesIO(datos), 'rb') as w:
        canales, ancho, tasa = w.getnchannels(), w.getsampwidth(), w.getframerate()
        crudo = w.readframes(w.getnframes())
    if canales != 1 or ancho != 2 or not crudo:
        return datos
    x = np.frombuffer(crudo, dtype=np.int16).astype(np.float32)
    corte = 0.46 / factor
    n = np.arange(63) - 31
    h = 2 * corte * np.sinc(2 * corte * n) * np.hamming(63)
    x = np.convolve(x, h / h.sum(), mode='same')
    y = np.interp(np.arange(0, len(x) - 1, factor), np.arange(len(x)), x)
    salida = io.BytesIO()
    with wave.open(salida, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(tasa)
        w.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes())
    return salida.getvalue()


def load():
    """Elige el motor una sola vez. Los fallos no se guardan para poder reintentar."""
    global _engine, _voice_name, _last_reason
    with _load_lock:
        if _engine is not None:
            return _engine
        choice = os.environ.get('OBREVISION_TTS', 'auto').strip().lower()
        if choice == 'off':
            _last_reason = 'disabled'
            return None
        reason = 'no_engine'
        if choice in ('auto', 'piper'):
            try:
                PiperVoice = _clase_piper('PiperVoice')
                model = find_piper_voice()
                if model is None:
                    reason = 'piper_voice_missing'
                else:
                    _engine = ('piper', PiperVoice.load(str(model)))
                    _voice_name = model.stem
            except ImportError:
                reason = 'piper_not_installed'
            except Exception as exc:  # voz dañada o incompatible
                print('TTS: Piper no pudo cargar la voz', type(exc).__name__, str(exc)[:160])
                reason = 'piper_error'
        if _engine is None and choice in ('auto', 'espeak'):
            exe = shutil.which('espeak-ng') or shutil.which('espeak')
            if exe:
                _engine = ('espeak', exe)
                _voice_name = os.environ.get('OBREVISION_ESPEAK_VOZ', 'es-419')
            elif reason == 'no_engine' or choice == 'espeak':
                reason = 'espeak_not_installed'
        _last_reason = 'ok' if _engine else reason
        return _engine


def _quibar_activo() -> bool:
    if os.environ.get('OBREVISION_TTS', 'auto').strip().lower() not in ('auto', 'quibar'):
        return False
    try:
        from . import asistente  # noqa: PLC0415
        return asistente.modo() != 'no' and asistente.instalado()
    except Exception:  # noqa: BLE001
        return False


def _quibar_wav(text: str, rate: float) -> bytes:
    """Pide el audio al asistente (127.0.0.1). Falla rápido si no está encendido."""
    import json  # noqa: PLC0415
    import urllib.request  # noqa: PLC0415
    from . import asistente  # noqa: PLC0415
    req = urllib.request.Request(f'http://127.0.0.1:{asistente.puerto()}/api/asistente/voz',
                                 data=json.dumps({'texto': text, 'velocidad': rate}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = resp.read()
    if data[:4] != b'RIFF':
        raise RuntimeError('quibar_sin_audio')
    return data


def status() -> dict:
    if _quibar_activo():
        return {'available': True, 'engine': 'quibar', 'voice': 'Quibar', 'reason': 'ok'}
    engine = load()
    return {'available': engine is not None, 'engine': engine[0] if engine else '', 'voice': _voice_name if engine else '', 'reason': _last_reason}


def clean_text(text) -> str:
    if not isinstance(text, str):
        return ''
    return ' '.join(text.split())[:MAX_TEXT]


def _piper_wav(voice, text: str, rate: float, wav_file) -> None:
    length_scale = 1.0 / rate
    if hasattr(voice, 'synthesize_wav'):  # piper-tts 1.3 o superior
        try:
            SynthesisConfig = _clase_piper('SynthesisConfig')
            voice.synthesize_wav(text, wav_file, syn_config=SynthesisConfig(length_scale=length_scale))
        except ImportError:
            voice.synthesize_wav(text, wav_file)
    else:  # piper-tts 1.2
        voice.synthesize(text, wav_file, length_scale=length_scale)


def _espeak_wav(exe: str, text: str, rate: float) -> bytes:
    speed = str(int(165 * rate))
    for voice in dict.fromkeys([_voice_name, 'es']):
        proc = subprocess.run([exe, '-v', voice, '-s', speed, '--stdout', text], capture_output=True, timeout=20)
        if proc.returncode == 0 and proc.stdout[:4] == b'RIFF':
            return proc.stdout
    raise RuntimeError('espeak-ng no generó audio')


def synthesize(text, rate=1.0) -> bytes:
    """Devuelve un WAV mono de 16 bits. Las frases repetidas salen de la caché."""
    global _cache_bytes
    text = clean_text(text)
    if not text:
        raise ValueError('empty_text')
    try:
        rate = min(1.6, max(0.6, float(rate)))
    except (TypeError, ValueError):
        rate = 1.0
    if _quibar_activo():
        key = ('quibar', '', round(rate, 2), text)
        with _synth_lock:
            cached = _cache.get(key)
            if cached is not None:
                _cache.move_to_end(key)
                return cached
        try:
            data = _quibar_wav(text, rate)
        except Exception:  # noqa: BLE001  asistente apagado o iniciando: se usa el motor local o la voz del sistema
            data = None
        if data:
            with _synth_lock:
                _guardar(key, data)
            return data
    engine = load()
    if engine is None:
        raise TtsUnavailable(_last_reason)
    key = (engine[0], _voice_name, round(rate, 2), text)
    with _synth_lock:
        cached = _cache.get(key)
        if cached is not None:
            _cache.move_to_end(key)
            return cached
        if engine[0] == 'piper':
            tono = _ajuste_voz('TONO', 1.14)
            buf = io.BytesIO()
            with wave.open(buf, 'wb') as wav_file:
                # Se sintetiza 'tono' veces más lento; al subir el tono la duración vuelve a la normal.
                _piper_wav(engine[1], text, rate * _ajuste_voz('VELOCIDAD', 1.04) / tono, wav_file)
            data = subir_tono(buf.getvalue(), tono)
        else:
            data = _espeak_wav(engine[1], text, rate)
        _guardar(key, data)
        return data


def _guardar(key, data: bytes) -> None:
    """Guarda en la caché (llamar con _synth_lock tomado)."""
    global _cache_bytes
    if key in _cache:
        return
    _cache[key] = data
    _cache_bytes += len(data)
    while _cache_bytes > MAX_CACHE_BYTES and len(_cache) > 1:
        _, old = _cache.popitem(last=False)
        _cache_bytes -= len(old)


def preload_in_background() -> None:
    """Carga la voz al iniciar y deja lista la bienvenida del modo por voz."""
    def warm():
        if load() is not None:
            for phrase in ('Bienvenido al panel interactivo de ObreVisión.', 'Mantén presionado para activar el modo por voz.'):
                try:
                    synthesize(phrase)
                except Exception:
                    break
    threading.Thread(target=warm, name='ObreVisionTTS', daemon=True).start()
