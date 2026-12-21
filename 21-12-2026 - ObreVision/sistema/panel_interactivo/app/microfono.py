"""Micrófono del modo por voz grabado por el servidor local.

Windows: la ventana WebView2 captura el audio y lo envía a /api/stt, así que aquí no
hay grabador y status() responde 'no_recorder' (mismo comportamiento que antes).

Linux/Jetson [obrevision-linux]: WebKitGTK niega el micrófono a la página (pywebview no
atiende la solicitud de permiso), por eso el servidor graba con ``arecord`` (ALSA) o
``parecord`` (PulseAudio/PipeWire), corta cuando la persona deja de hablar y transcribe
con Vosk. Nada se guarda en disco.

Variable opcional OBREVISION_MIC: dispositivo de captura (ver ``arecord -L``), por ejemplo
``plughw:CARD=Device,DEV=0`` para un micrófono USB.
"""
from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import threading
import time

from . import stt

SAMPLE_RATE = 16000
CHUNK_SAMPLES = 1600  # 100 ms
SKIP_START_S = 0.2  # descarta el final del tono de "te escucho"
MAX_S = 7.0
SILENCE_S = 1.1
NO_SPEECH_S = 4.5

_busy = threading.Lock()
_current = None


class MicUnavailable(RuntimeError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class MicBusy(RuntimeError):
    pass


def recorder_command():
    device = os.environ.get('OBREVISION_MIC', '').strip()
    if shutil.which('arecord'):
        cmd = ['arecord', '-q', '-f', 'S16_LE', '-r', str(SAMPLE_RATE), '-c', '1', '-t', 'raw']
        if device:
            cmd[1:1] = ['-D', device]
        return cmd, 'arecord'
    if shutil.which('parecord'):
        cmd = ['parecord', '--raw', '--format=s16le', f'--rate={SAMPLE_RATE}', '--channels=1']
        if device:
            cmd.append(f'--device={device}')
        return cmd, 'parecord'
    return None, ''


def status() -> dict:
    cmd, name = recorder_command()
    if not cmd:  # Windows (captura en WebView2) o Linux sin alsa-utils
        return {'available': False, 'reason': 'no_recorder', 'recorder': '', 'device': os.environ.get('OBREVISION_MIC', '') or 'default'}
    speech = stt.status()
    if not speech['available']:
        reason = speech['reason']
    else:
        reason = 'ok'
    return {'available': reason == 'ok', 'reason': reason, 'recorder': name, 'device': os.environ.get('OBREVISION_MIC', '') or 'default'}


class _Control:
    def __init__(self):
        self.stop = threading.Event()
        self.cancel = False
        self.proc = None


def _rms(data: bytes) -> float:
    samples = array.array('h')
    samples.frombytes(data[: len(data) // 2 * 2])
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768.0


def record(ctl: _Control) -> tuple[bytes | None, bool]:
    """Graba hasta que la persona deja de hablar. Devuelve (pcm o None, hubo_voz).

    Los tiempos se miden en audio grabado, no en reloj, para que no dependan de
    cómo el sistema entrega los datos.
    """
    cmd, _ = recorder_command()
    if not cmd:
        raise MicUnavailable('no_recorder')
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    except OSError as exc:
        raise MicUnavailable('mic_error') from exc
    ctl.proc = proc
    # Si el dispositivo se cuelga sin entregar audio, no se espera para siempre.
    watchdog = threading.Timer(MAX_S + 3, proc.kill)
    watchdog.start()
    chunks: list[bytes] = []
    speech = False
    heard = 0.0
    last_voice = 0.0
    noise = 0.006
    pending = b''
    try:
        while True:
            if ctl.stop.is_set():
                break
            data = proc.stdout.read(CHUNK_SAMPLES * 2)
            if not data:
                if not chunks and not speech:
                    err = proc.stderr.read().decode('utf-8', 'ignore').strip() if proc.stderr else ''
                    print('Micrófono:', err[:200] or 'sin datos')
                    raise MicUnavailable('mic_error')
                break
            pending += data
            while len(pending) >= CHUNK_SAMPLES * 2:
                block, pending = pending[: CHUNK_SAMPLES * 2], pending[CHUNK_SAMPLES * 2 :]
                heard += CHUNK_SAMPLES / SAMPLE_RATE
                if heard <= SKIP_START_S:
                    continue
                chunks.append(block)
                level = _rms(block)
                if level > max(0.012, noise * 3):
                    speech = True
                    last_voice = heard
                elif not speech:
                    noise = noise * 0.9 + level * 0.1
            if speech and heard - last_voice > SILENCE_S:
                break
            if not speech and heard > NO_SPEECH_S:
                break
            if heard > MAX_S:
                break
    finally:
        watchdog.cancel()
        try:
            proc.terminate()
            proc.wait(timeout=1)
        except Exception:
            proc.kill()
    if ctl.cancel or not speech:
        return None, speech
    return b''.join(chunks), True


def listen(grammar=None, keep_audio: bool = False) -> dict:
    """Escucha una respuesta y la transcribe. Solo una a la vez.

    Con ``keep_audio`` devuelve también el audio (base64) para que, si no era un comando, el modo por voz
    lo mande al asistente Quibar. No se guarda en ninguna parte: viaja en la respuesta y se descarta."""
    global _current
    if not _busy.acquire(blocking=False):
        raise MicBusy()
    ctl = _Control()
    _current = ctl
    try:
        if not stt.status()['available']:
            raise MicUnavailable(stt.status()['reason'])
        pcm, speech = record(ctl)
        if ctl.cancel:
            return {'cancelled': True, 'speech': speech, 'text': ''}
        if pcm is None:
            return {'speech': False, 'text': ''}
        text, unk = stt.recognize_detail(pcm, stt.clean_grammar(grammar))
        out = {'speech': True, 'text': text, 'unk': unk}
        if keep_audio and len(pcm) <= stt.MAX_SECONDS * stt.SAMPLE_RATE * 2:
            import base64  # noqa: PLC0415
            out['audio'] = base64.b64encode(pcm).decode('ascii')
        return out
    finally:
        _current = None
        _busy.release()


def stop(cancel: bool = False) -> bool:
    """Termina la escucha en curso: con cancel=True se descarta lo grabado."""
    ctl = _current
    if ctl is None:
        return False
    ctl.cancel = bool(cancel)
    ctl.stop.set()
    return True
