"""Captura de un turno de voz con cierre por silencio (contrato §4).

escuchar(token, max_s=7.0, silencio_s=1.1, sin_habla_s=4.5) -> Captura
  - Cierra por silencio final (no por tope absoluto, salvo max_s como seguridad).
  - Si nadie habla en sin_habla_s, devuelve hubo_habla=False.
Motores: sounddevice (Windows y Linux) o arecord (Linux) como respaldo.
El audio queda solo en memoria y se descarta después de transcribirlo.
"""
from __future__ import annotations

import array
import math
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass

from . import token as tok

TASA = 16000
BLOQUE = 480            # 30 ms
_cancelar = threading.Event()
_terminar = threading.Event()        # "ya terminé de hablar": cierra la escucha y conserva lo dicho
_ocupado = threading.Lock()
_estado = {'motor': None, 'detalle': '', 'escuchando': False}
_piso_sala: float | None = None   # ruido de la sala medido en la escucha anterior


class MicOcupado(Exception):
    pass


class MicNoDisponible(Exception):
    pass


@dataclass
class Captura:
    pcm: bytes
    hubo_habla: bool
    duracion_s: float


def _rms(bloque: bytes) -> float:
    a = array.array('h', bloque)
    if not a:
        return 0.0
    return math.sqrt(sum(x * x for x in a) / len(a))


def _fuente():
    """Generador de bloques PCM 16 bits mono 16 kHz, y una función para cerrarlo."""
    try:
        import sounddevice as sd
        stream = sd.RawInputStream(samplerate=TASA, channels=1, dtype='int16', blocksize=BLOQUE)
        stream.start()
        _estado.update(motor='sounddevice', detalle='')

        def leer():
            while True:
                datos, _ = stream.read(BLOQUE)
                yield bytes(datos)
        return leer(), lambda: (stream.stop(), stream.close())
    except Exception as exc:  # noqa: BLE001
        detalle = f'sounddevice: {type(exc).__name__}'
    exe = shutil.which('arecord')
    if exe:
        import os
        disp = os.environ.get('OBREVISION_MIC', '').strip()
        cmd = [exe, '-q', '-t', 'raw', '-f', 'S16_LE', '-r', str(TASA), '-c', '1'] + (['-D', disp] if disp else [])
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        _estado.update(motor='arecord', detalle='')

        def leer():
            while True:
                b = p.stdout.read(BLOQUE * 2)
                if not b:
                    return
                yield b
        return leer(), lambda: (p.terminate(), p.wait(2))
    _estado.update(motor=None, detalle=detalle + '; sin arecord')
    raise MicNoDisponible(_estado['detalle'])


def escuchar(token: str, max_s: float = 7.0, silencio_s: float = 1.1, sin_habla_s: float = 4.5) -> Captura:
    if not tok.valido(token):
        raise MicOcupado('token inválido o vencido')
    if not _ocupado.acquire(blocking=False):
        raise MicOcupado('ya hay una escucha en curso')
    _cancelar.clear()
    _terminar.clear()
    _estado['escuchando'] = True
    cerrar = None
    try:
        bloques, cerrar = _fuente()
        # Detección de voz pensada para salas con ruido:
        #  - El ruido de fondo se mide todo el tiempo (percentil 30 de lo último sin voz) y se recuerda entre
        #    turnos: si la persona habla apenas suena la señal, su voz no se toma por "ruido" de la sala.
        #  - La voz empieza con 3 bloques seguidos (90 ms) sobre el umbral: un golpe o un clic no abre la escucha.
        #  - Termina con un umbral más bajo (histéresis) para no cortar el final de una palabra suave.
        #  - El ruido parejo (ventilador, murmullo constante) no tiene el vaivén de las sílabas: si el nivel se
        #    mantiene estable ~1 s se toma como ruido, sube el piso y la escucha se cierra.
        #  - Lo previo a la voz se conserva (360 ms): no se pierde la primera sílaba ("há-blame").
        global _piso_sala
        ruido: list[float] = []
        voz, habla, silencio, inicio = [], False, 0.0, time.monotonic()
        previo: list[bytes] = []
        recientes: list[float] = []
        seguidos, estable, hablado = 0, 0.0, 0.0
        paso = BLOQUE / TASA
        for b in bloques:
            if _cancelar.is_set() or not tok.valido(token, renovar=False):
                return Captura(b'', False, 0.0)
            if _terminar.is_set():
                break
            ahora = time.monotonic() - inicio
            nivel = _rms(b)
            piso = sorted(ruido)[len(ruido) * 3 // 10] if len(ruido) >= 5 else (_piso_sala or 120.0)
            umbral_on = max(320.0, 3.0 * piso)
            umbral_off = max(220.0, 1.8 * piso)
            if not habla:
                previo = (previo + [b])[-12:]
                seguidos = seguidos + 1 if nivel > umbral_on else 0
                if seguidos >= 3:
                    habla, silencio, estable = True, 0.0, 0.0
                    voz.extend(previo)
                    previo, recientes = [], []
                else:
                    if nivel <= umbral_on:
                        ruido = (ruido + [nivel])[-60:]
                    if ahora >= sin_habla_s:
                        return Captura(b'', False, ahora)
            else:
                voz.append(b)
                recientes = (recientes + [nivel])[-24:]
                if len(recientes) >= 20:
                    media = sum(recientes) / len(recientes)
                    desv = math.sqrt(sum((x - media) ** 2 for x in recientes) / len(recientes))
                    parejo = media > 0 and desv / media < 0.2
                else:
                    parejo = False
                if parejo:
                    estable += paso
                    ruido = (ruido + [nivel])[-60:]       # es ruido: el piso sube con él
                else:
                    estable = 0.0
                if nivel > umbral_off and not parejo:
                    silencio = 0.0
                    hablado += paso
                else:
                    silencio += paso
                if silencio >= silencio_s or estable >= 0.9:
                    break
            if ahora >= max_s:
                break
        if len(ruido) >= 5:
            _piso_sala = sorted(ruido)[len(ruido) * 3 // 10]
        if habla and hablado < 0.25:          # un golpe o un ruido breve: no hubo voz
            return Captura(b'', False, time.monotonic() - inicio)
        pcm = b''.join(voz)
        return Captura(pcm, habla, len(pcm) / 2 / TASA)
    finally:
        _estado['escuchando'] = False
        if cerrar:
            try:
                cerrar()
            except Exception:  # noqa: BLE001
                pass
        _ocupado.release()


def terminar() -> None:
    """Cierra la escucha en curso conservando lo que ya se dijo (la persona tocó la pantalla al terminar)."""
    _terminar.set()


def cancelar(token: str | None = None) -> bool:
    """Cierra el micrófono de inmediato (lo usa 'detener')."""
    _cancelar.set()
    return True


def estado() -> dict:
    return dict(_estado)
