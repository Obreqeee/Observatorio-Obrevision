"""Reproduccion local acelerada, independiente del hilo de inferencia YOLO.

VLC decodifica y presenta video en su propia superficie Windows. El motor IA
consulta el tiempo de reproduccion para obtener muestras sincronizadas de la
misma grabacion, sin decodificar todos los frames en OpenCV.
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

# Evita que Python 3.8+ en Windows ignore la carpeta de DLLs de VLC.
_HANDLES_DLL = []


def _importar_vlc():
    if sys.platform == "win32":
        candidatos = [
            Path(os.getenv("OBREVISION_VLC_DIR", "")) if os.getenv("OBREVISION_VLC_DIR") else None,
            Path(os.getenv("PROGRAMFILES", r"C:\Program Files")) / "VideoLAN" / "VLC",
            Path(os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "VideoLAN" / "VLC",
        ]
        for carpeta in candidatos:
            if carpeta and (carpeta / "libvlc.dll").is_file():
                os.environ["PATH"] = str(carpeta) + os.pathsep + os.environ.get("PATH", "")
                if hasattr(os, "add_dll_directory"):
                    try:
                        _HANDLES_DLL.append(os.add_dll_directory(str(carpeta)))
                    except OSError:
                        pass
                break
    try:
        return importlib.import_module("vlc")
    except (ImportError, OSError) as exc:
        raise RuntimeError(
            "No está disponible VLC. Instala VLC Media Player de 64 bits y ejecuta "
            "'py -m pip install python-vlc' en el mismo Python del Sistema 1."
        ) from exc


class ReproductorLocalVLC:
    """Interfaz limitada a video LOCAL; no abre RTSP ni guarda credenciales."""

    def __init__(self, ruta: str, hwnd: int):
        if not Path(ruta).is_file():
            raise FileNotFoundError("No existe el video local.")
        vlc = _importar_vlc()
        self._vlc = vlc
        self._instancia = None
        self._player = None
        self._media = None
        try:
            self._instancia = vlc.Instance(
                "--quiet", "--no-video-title-show", "--no-osd", "--no-audio",
            )
            if not self._instancia:
                raise RuntimeError("VLC no pudo iniciar el motor de reproducción.")
            self._media = self._instancia.media_new_path(str(Path(ruta).resolve()))
            self._player = self._instancia.media_player_new()
            self._player.set_media(self._media)
            if sys.platform == "win32":
                self._player.set_hwnd(int(hwnd))
            elif sys.platform.startswith("linux"):
                self._player.set_xwindow(int(hwnd))
            elif sys.platform == "darwin":
                self._player.set_nsobject(int(hwnd))
            else:
                raise RuntimeError("Sistema operativo de video no compatible.")
            if self._player.play() == -1:
                raise RuntimeError("VLC no pudo reproducir el video seleccionado.")
            self._player.set_rate(1.0)
        except Exception:
            self.detener()
            raise

    def tiempo_ms(self) -> int:
        if self._player is None:
            return -1
        try:
            return int(self._player.get_time())
        except (TypeError, ValueError):
            return -1

    def revisar_repeticion(self):
        """Llamar exclusivamente desde el hilo Tk (no desde callbacks VLC)."""
        if self._player is not None and self._player.get_state() == self._vlc.State.Ended:
            self._player.stop()
            self._player.play()
            self._player.set_rate(1.0)

    def detener(self):
        for objeto in (self._player, self._media, self._instancia):
            if objeto is not None:
                try:
                    if objeto is self._player:
                        objeto.stop()
                    objeto.release()
                except Exception:
                    pass
        self._player = None
        self._media = None
        self._instancia = None
