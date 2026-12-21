"""Validación y prueba de fuentes de video, sin acceso a MySQL ni a YOLO."""
from __future__ import annotations
from urllib.parse import urlsplit
from services.motor_monitoreo_ia import FuenteVideo, MotorMonitoreoIA, construir_url_rtsp
from services.avistamientos_ia_service import normalizar_origen_y_fuente


def fuente_red(host, puerto, canal, calidad, usuario, clave, ruta, perfil, alias):
    if perfil == 'Hikvision' and not ruta.strip():
        ruta = f'/Streaming/Channels/{int(canal)}0{int(calidad)+1}'
    if perfil == 'Personalizado' and not ruta.strip():
        raise ValueError('Ingresa la ruta RTSP que indica el fabricante.')
    alias = alias.strip() or f'nvr_canal_{int(canal):02d}'
    normalizar_origen_y_fuente('camara', alias)
    url = construir_url_rtsp(host, puerto, canal, calidad, usuario, clave, ruta)
    return FuenteVideo('camara', url, alias, 'camara')


def fuente_telefono(tipo, indice, url):
    if tipo == 'Camo / webcam':
        idx = int(indice)
        if not 0 <= idx <= 31:
            raise ValueError('El índice de cámara debe estar entre 0 y 31.')
        return FuenteVideo('camara', idx, f'camara_directa_{idx}', 'camara')
    url = url.strip()
    p = urlsplit(url)
    if p.scheme not in ('rtsp', 'http', 'https') or not p.hostname or p.fragment or any(c.isspace() for c in url):
        raise ValueError('Ingresa una URL de video RTSP o HTTP válida, no la página de control de la app.')
    if p.port is not None and not 1 <= p.port <= 65535:
        raise ValueError('Puerto de video inválido.')
    return FuenteVideo('camara', url, 'telefono_red_local', 'camara')


def probar_fuente(fuente):
    """Lee un fotograma y libera siempre el dispositivo. No registra avistamientos."""
    cap = None
    try:
        motor = MotorMonitoreoIA(fuente, '')
        cap = motor._abrir_captura()
        if not cap.isOpened():
            return False, 'No se pudo abrir la fuente. Revisa los parámetros y los permisos.'
        for _ in range(3):
            ok, frame = cap.read()
            if ok and frame is not None and frame.size:
                h, w = frame.shape[:2]
                return True, f'Se recibió imagen correctamente · {w} × {h} px.'
        return False, 'La fuente abrió, pero no entregó imagen.'
    except Exception:
        return False, 'No se pudo leer la fuente. Comprueba la conexión o el archivo.'
    finally:
        if cap is not None:
            cap.release()
