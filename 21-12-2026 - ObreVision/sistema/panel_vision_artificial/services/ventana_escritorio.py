"""Ventana nativa Python para renderizar el visor HTML/CSS local.

Se ejecuta como proceso independiente de Tkinter: pywebview necesita el bucle
principal del sistema operativo para WebView2 (Windows) o WebKitGTK (Linux).
No se inicia navegador ni se consulta ninguna URL externa.
"""
from __future__ import annotations

import os
import sys
from urllib.parse import urlparse


def iniciar(url: str) -> None:
    import webview
    destino = urlparse(url)
    if destino.scheme != 'http' or destino.hostname != '127.0.0.1' or not destino.port:
        raise ValueError('El visor solo acepta comunicación interna 127.0.0.1.')
    # El motor HTML se incrusta en una ventana propia, sin barra de URL o pestañas.
    webview.create_window(
        'ObreVision IA · Detector de aves',
        url,
        width=1280,
        height=800,
        min_size=(800, 500),
        fullscreen=True,
        background_color='#061821',
        text_select=False,
    )
    # WebKitGTK para Ubuntu/Jetson; Edge WebView2 integrado para Windows.
    # Evitar abrir el inspector y un servidor HTTP adicional de pywebview.
    gui = 'gtk' if sys.platform.startswith('linux') else 'edgechromium' if sys.platform == 'win32' else None
    webview.start(gui=gui, debug=False, http_server=False)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Argumento de la ventana no recibido.')
    iniciar(sys.argv[1])
