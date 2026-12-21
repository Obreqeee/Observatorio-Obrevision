"""Reconocimiento de voz offline con Vosk. WebView2 captura PCM de forma local.
El modelo de español se conserva en modelos/. No se guarda el audio en disco.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
MODEL_ROOT = BASE / 'modelos'
SAMPLE_RATE = 16000
MAX_SECONDS = 12
MAX_PHRASES = 400
_PHRASE_OK = re.compile(r"^[a-záéíóúüñ' ]{1,60}$")

_load_lock = threading.Lock()
_recognize_lock = threading.Lock()
_model = None
_model_name = ''
_last_reason = 'not_loaded'


class SttUnavailable(RuntimeError):
    """El reconocimiento no está disponible (falta el paquete o el modelo)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _is_model_dir(path: Path) -> bool:
    return (path / 'am').is_dir() and (path / 'conf').is_dir()


def find_model_dir() -> Path | None:
    """Busca un modelo Vosk en modelos/, hasta dos niveles de profundidad."""
    if not MODEL_ROOT.is_dir():
        return None
    if _is_model_dir(MODEL_ROOT):
        return MODEL_ROOT
    for child in sorted(p for p in MODEL_ROOT.iterdir() if p.is_dir()):
        if _is_model_dir(child):
            return child
        for grandchild in sorted(p for p in child.iterdir() if p.is_dir()):
            if _is_model_dir(grandchild):
                return grandchild
    return None


def load_model():
    """Carga el modelo una sola vez. Devuelve None si no está disponible.

    Los fallos no se guardan: si alguien instala el modelo con la aplicación
    abierta, el siguiente intento lo encuentra.
    """
    global _model, _model_name, _last_reason
    with _load_lock:
        if _model is not None:
            return _model
        try:
            import vosk  # noqa: PLC0415 - dependencia opcional
        except ImportError:
            _last_reason = 'vosk_not_installed'
            return None
        path = find_model_dir()
        if path is None:
            _last_reason = 'model_missing'
            return None
        try:
            vosk.SetLogLevel(-1)
            _model = vosk.Model(str(path))
        except Exception as exc:  # modelo dañado o incompatible
            print('STT: no se pudo cargar el modelo', type(exc).__name__, str(exc)[:160])
            _last_reason = 'model_error'
            return None
        _model_name = path.name
        _last_reason = 'ok'
        return _model


def status() -> dict:
    model = load_model()
    return {'available': model is not None, 'reason': _last_reason, 'model': _model_name if model else ''}


def clean_grammar(phrases) -> list[str]:
    """Normaliza la lista de frases esperadas que envía la interfaz."""
    if not isinstance(phrases, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in phrases[:MAX_PHRASES]:
        if not isinstance(item, str):
            continue
        phrase = ' '.join(item.lower().split())
        if phrase and _PHRASE_OK.match(phrase) and phrase not in seen:
            seen.add(phrase)
            out.append(phrase)
    return out


def recognize(pcm: bytes, grammar: list[str] | None = None) -> str:
    return recognize_detail(pcm, grammar)[0]


def recognize_detail(pcm: bytes, grammar: list[str] | None = None) -> tuple[str, int]:
    """Transcribe audio PCM de 16 bits, mono, 16 kHz. Devuelve (texto, palabras_fuera_de_la_gramática).

    Las palabras fuera de la gramática (``[unk]``) indican que la persona no dio un comando sino que
    hizo una pregunta libre: el modo por voz la manda entonces al asistente Quibar.

    Con ``grammar``, Vosk solo considera esas frases (y descarta el resto como
    ``[unk]``), lo que mejora mucho la precisión con ruido de sala.
    """
    model = load_model()
    if model is None:
        raise SttUnavailable(_last_reason)
    import vosk  # noqa: PLC0415
    with _recognize_lock:
        if grammar:
            recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE, json.dumps(grammar + ['[unk]'], ensure_ascii=False))
        else:
            recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)
        recognizer.AcceptWaveform(pcm)
        result = json.loads(recognizer.FinalResult() or '{}')
    crudo = result.get('text', '')
    return ' '.join(crudo.replace('[unk]', ' ').split()), crudo.count('[unk]')


def preload_in_background() -> None:
    """Carga el modelo al iniciar para que la primera respuesta no demore."""
    threading.Thread(target=load_model, name='ObreVisionSTT', daemon=True).start()
