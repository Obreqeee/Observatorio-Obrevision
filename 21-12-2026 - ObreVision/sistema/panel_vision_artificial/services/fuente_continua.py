"""Cámara con respaldo: si la cámara se cae, sigue un video de contingencia sin cortes.

- ``LectorCamara``: un hilo abre la cámara y guarda solo el fotograma MÁS NUEVO. Si la
  señal se pierde, reintenta cada ``REINTENTO_SEGUNDOS`` (5 s) sin bloquear el video.
- ``VideoContingencia``: reproduce en bucle los videos de la carpeta ``videos_contingencia``
  (o ``assets/videos``), uno tras otro.
- ``Fundido``: mezcla el último cuadro de una fuente con la nueva durante un instante, para
  que el cambio cámara ↔ respaldo no sea brusco.

No importa Tkinter ni MySQL. Las credenciales RTSP solo viven en la URL en memoria.
"""
from __future__ import annotations

import os
import random
import threading
import time
from pathlib import Path

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


def _num(nombre, defecto, lo, hi):
    try:
        return max(lo, min(hi, float(os.getenv(nombre, defecto))))
    except (TypeError, ValueError):
        return defecto


REINTENTO_SEGUNDOS = _num('IA_REINTENTO_CAMARA', 5.0, 2.0, 60.0)
SIN_SENAL_SEGUNDOS = _num('IA_SIN_SENAL', 1.5, 0.6, 10.0)     # sin cuadros nuevos = cámara perdida
ESTABLE_SEGUNDOS = 0.6                                         # la cámara debe entregar video este rato antes de volver
FUNDIDO_A_RESPALDO = 0.6
FUNDIDO_A_CAMARA = 1.2
EXTENSIONES = ('.mp4', '.avi', '.mkv', '.mov', '.m4v', '.webm')


def carpetas_contingencia(app_dir: Path) -> list[Path]:
    return [app_dir / 'videos_contingencia', app_dir / 'assets' / 'videos']


def videos_contingencia(app_dir: Path) -> list[Path]:
    for carpeta in carpetas_contingencia(app_dir):
        try:
            lista = sorted(p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONES)
        except OSError:
            continue
        if lista:
            return lista
    return []


class LectorCamara:
    """Lee la cámara en su propio hilo. ``abrir`` es una función que devuelve un VideoCapture."""

    def __init__(self, abrir, detener: threading.Event, informar=None):
        self._abrir = abrir
        self._detener = detener
        self._informar = informar or (lambda *_: None)
        self._cond = threading.Condition()
        self._frame = None
        self._t = 0.0
        self._seq = 0
        self._desde = None            # desde cuándo entrega video sin cortes
        self.conectada = False
        self.fps = 0.0
        self.intentos = 0
        self.proximo_intento = 0.0    # time.monotonic() del siguiente intento (si está desconectada)
        self._hilo = threading.Thread(target=self._trabajar, name='ObreVisionCamara', daemon=True)

    def iniciar(self):
        self._hilo.start()
        return self

    def unir(self, timeout=0.3):
        if self._hilo.is_alive():
            self._hilo.join(timeout=timeout)

    def ultimo(self):
        with self._cond:
            return self._frame, self._t, self._seq

    def esperar(self, seq_anterior, timeout):
        """Espera un cuadro distinto de ``seq_anterior``. Devuelve (frame, t, seq)."""
        with self._cond:
            self._cond.wait_for(lambda: self._seq != seq_anterior or self._detener.is_set(), timeout=timeout)
            return self._frame, self._t, self._seq

    def estable(self, ahora=None):
        """La cámara entrega video fresco y sin cortes desde hace un rato."""
        ahora = time.monotonic() if ahora is None else ahora
        with self._cond:
            return (self.conectada and self._desde is not None and ahora - self._desde >= ESTABLE_SEGUNDOS
                    and ahora - self._t <= SIN_SENAL_SEGUNDOS)

    def fresca(self, ahora=None):
        ahora = time.monotonic() if ahora is None else ahora
        with self._cond:
            return self.conectada and self._frame is not None and ahora - self._t <= SIN_SENAL_SEGUNDOS

    def _publicar(self, frame):
        ahora = time.monotonic()
        with self._cond:
            if self._desde is None:
                self._desde = ahora
            self._frame, self._t = frame, ahora
            self._seq += 1
            self._cond.notify_all()

    def _perder(self):
        with self._cond:
            self.conectada = False
            self._desde = None
            self._cond.notify_all()

    def _trabajar(self):
        while not self._detener.is_set():
            inicio = time.monotonic()
            self.intentos += 1
            cap = None
            try:
                cap = self._abrir()
                if cap is None or not cap.isOpened():
                    raise RuntimeError('no abre')
                try:
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass
                fallos = 0
                ventana, n = time.monotonic(), 0
                while not self._detener.is_set():
                    ok, frame = cap.read()
                    if not ok or frame is None or not frame.size:
                        fallos += 1
                        if fallos >= 3:
                            break
                        self._detener.wait(0.05)
                        continue
                    fallos = 0
                    if not self.conectada:
                        self.conectada = True
                        self._informar('camara', 'Cámara conectada')
                    self._publicar(frame)
                    n += 1
                    t = time.monotonic()
                    if t - ventana >= 1.0:
                        self.fps = n / (t - ventana)
                        ventana, n = t, 0
            except Exception:
                pass
            finally:
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
            if self._detener.is_set():
                break
            if self.conectada:
                self._informar('camara_perdida', 'Se perdió la señal de la cámara')
            self._perder()
            # Un intento cada 5 s (contados desde el comienzo del intento anterior).
            espera = max(0.2, REINTENTO_SEGUNDOS - (time.monotonic() - inicio))
            self.proximo_intento = time.monotonic() + espera
            self._detener.wait(espera)
        self._perder()


class VideoContingencia:
    """Reproduce en bucle los videos de respaldo, uno tras otro (orden al azar en cada vuelta)."""

    def __init__(self, archivos: list[Path]):
        self.archivos = list(archivos)
        self._orden: list[Path] = []
        self._cap = None
        self.actual: Path | None = None
        self.fps = 25.0
        self._fallidos = 0

    @property
    def disponible(self):
        return bool(self.archivos)

    def _siguiente(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        for _ in range(len(self.archivos) * 2 + 1):
            if not self._orden:
                self._orden = self.archivos[:]
                random.shuffle(self._orden)
            ruta = self._orden.pop(0)
            cap = cv2.VideoCapture(str(ruta))
            if cap.isOpened():
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
                self.fps = fps if 1 <= fps <= 120 else 25.0
                self._cap, self.actual = cap, ruta
                return True
            cap.release()
        self.archivos = []           # ninguno abre: sin respaldo
        return False

    def leer(self):
        """Siguiente cuadro (pasa al siguiente video al terminar). None si no hay videos válidos."""
        for _ in range(3):
            if self._cap is None and not self._siguiente():
                return None
            ok, frame = self._cap.read()
            if ok and frame is not None and frame.size:
                return frame
            self._siguiente()
        return None

    def cerrar(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class Fundido:
    """Mezcla el último cuadro de la fuente anterior con la nueva durante ``duracion`` segundos."""

    def __init__(self):
        self._desde = None
        self._t0 = 0.0
        self._dur = 0.0

    def iniciar(self, frame_anterior, duracion):
        self._desde = frame_anterior
        self._t0 = time.monotonic()
        self._dur = float(duracion)

    @property
    def activo(self):
        return self._desde is not None

    def aplicar(self, frame, ahora=None, frame_anterior=None):
        """``frame_anterior`` (opcional) reemplaza al cuadro congelado: la fuente vieja sigue moviéndose."""
        if self._desde is None or frame is None:
            return frame
        ahora = time.monotonic() if ahora is None else ahora
        p = (ahora - self._t0) / max(0.01, self._dur)
        if p >= 1.0:
            self._desde = None
            return frame
        viejo = frame_anterior if frame_anterior is not None else self._desde
        alto, ancho = frame.shape[:2]
        if viejo.shape[:2] != (alto, ancho):
            viejo = cv2.resize(viejo, (ancho, alto), interpolation=cv2.INTER_LINEAR)
        a = p * p * (3 - 2 * p)      # suave al comienzo y al final
        return cv2.addWeighted(frame, a, viejo, 1.0 - a, 0)
