"""Codificación JPEG independiente de Tkinter y YOLO.

Un único fotograma pendiente (si llega uno nuevo se descarta el antiguo).
No lanza procesos ni conexiones externas: entrega al servidor loopback ya existente.
"""
from __future__ import annotations

import os
import threading
import time

import cv2


def _ajuste(nombre: str, defecto: int, minimo: int, maximo: int) -> int:
    try:
        return max(minimo, min(maximo, int(os.getenv(nombre, str(defecto)))))
    except (TypeError, ValueError):
        return defecto


class CodificadorVideo:
    def __init__(self, visor):
        self.visor = visor
        # Se prioriza la tasa visual; el codificador toma siempre el último frame.
        self.fps = _ajuste('IA_HTML_FPS', 30, 5, 45)
        self.ancho_max = _ajuste('IA_HTML_MAX_WIDTH', 1280, 480, 1920)
        self.calidad = _ajuste('IA_HTML_JPEG_QUALITY', 82, 48, 94)
        self._lock = threading.Lock()
        self._evento = threading.Event()
        self._stop = threading.Event()
        self._pendiente = None
        self._ultimo_envio = 0.0
        self.fps_real = 0.0
        self._hilo = threading.Thread(target=self._trabajar, name='ObreVisionJPEG', daemon=True)
        self._hilo.start()

    def enviar(self, frame, ahora=None):
        """Retorna en microsegundos: NO codifica ni cambia la imagen de entrada."""
        if self._stop.is_set():
            return
        ahora = time.monotonic() if ahora is None else ahora
        with self._lock:
            if ahora - self._ultimo_envio < 1.0 / self.fps:
                return
            self._ultimo_envio = ahora
            # Frame creado por OpenCV/resize, inmutable mientras el hilo lo usa.
            self._pendiente = frame
        self._evento.set()

    def _trabajar(self):
        inicio_ventana = time.monotonic()
        enviados = 0
        while not self._stop.is_set():
            self._evento.wait(timeout=0.25)
            self._evento.clear()
            with self._lock:
                frame, self._pendiente = self._pendiente, None
            if frame is None or self._stop.is_set():
                continue
            try:
                alto, ancho = frame.shape[:2]
                if ancho > self.ancho_max:
                    nuevo_alto = max(1, round(alto * self.ancho_max / ancho))
                    frame = cv2.resize(frame, (self.ancho_max, nuevo_alto),
                                       interpolation=cv2.INTER_AREA)
                ok, jpg = cv2.imencode('.jpg', frame,
                                      [cv2.IMWRITE_JPEG_QUALITY, self.calidad])
                if ok and not self._stop.is_set():
                    self.visor.actualizar_fotograma(jpg.tobytes())
                    enviados += 1
                    ahora = time.monotonic()
                    if ahora - inicio_ventana >= 1.0:
                        self.fps_real = enviados / (ahora - inicio_ventana)
                        inicio_ventana, enviados = ahora, 0
            except (cv2.error, OSError, ValueError) as exc:
                print('[VIDEO] Error de codificación:', type(exc).__name__)

    def cerrar(self):
        self._stop.set()
        self._evento.set()
        if threading.current_thread() is not self._hilo:
            self._hilo.join(timeout=2.0)
        with self._lock:
            self._pendiente = None
