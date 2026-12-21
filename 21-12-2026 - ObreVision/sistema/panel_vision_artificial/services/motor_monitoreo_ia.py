"""ObreVision Sistema 1 - motor de video e IA compartido (local / RTSP / Cámara Directa).

- Ninguna llamada a Tkinter desde los hilos.
- Captura, inferencia y escritura MySQL independientes (no bloquean Tk).
- Las credenciales RTSP solo residen en memoria.
"""
from __future__ import annotations

import io
import ipaddress
import itertools
import os
import queue
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlsplit

os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"

try:
    import cv2
except ImportError:
    cv2 = None

from services.seguimiento_optico import SeguimientoOptico, CADUCIDAD_MS
from services.movimiento_video import EstimadorMovimiento
from services.fuente_continua import (
    LectorCamara, VideoContingencia, Fundido, REINTENTO_SEGUNDOS,
    FUNDIDO_A_CAMARA, FUNDIDO_A_RESPALDO,
)

if cv2 is not None:
    try: cv2.setNumThreads(max(1,min(16,int(os.getenv("IA_CV_THREADS","4")))))
    except (ValueError,cv2.error): pass


# Umbral calibrado para YOLO26m a 960 px (ajustable entre 0.45 y 0.60 según entorno)

#actualizacion#
AI_CONFIDENCE = float(os.getenv("IA_CONFIDENCE", "0.58"))
AI_IMGSZ = max(320, min(1280, int(os.getenv("IA_IMGSZ", "960"))))
# Sin cupo artificial por especie. YOLO tiene un máximo técnico configurable.
AI_MAX_DETECTIONS = max(300, min(3000, int(os.getenv("IA_MAX_DETECTIONS", "1000"))))

# Al terminar cada inferencia analizar el fotograma MÁS NUEVO.
# 100 ms es intervalo mínimo entre comienzos, no una pausa obligatoria tras YOLO.
AI_INTERVAL_SECONDS = max(.025, min(1., float(os.getenv('IA_INFERENCE_INTERVAL','0.10'))))
RENDER_FPS_MAX = 30
FRAME_LATE_SKIP = 1.6  # se descartan frames antes que arrastrar el video
TRACK_PERSISTENCE_MS = CADUCIDAD_MS
LOCAL_SYNC_MAX_MS = TRACK_PERSISTENCE_MS  # compatibilidad diagnóstico

RETRY_SECONDS = 3.0

_SESSION_IDS = itertools.count(1)

# Mapa completo de las 8 especies del modelo entrenado (yolo26m_960)
NOMBRES_ESPECIES = {
    "cisne_cuello_negro": "Cisne de cuello negro",
    "gaviota_de_franklin": "Gaviota de Franklin",
    "huala": "Huala",
    "pato_jergon": "Pato jergón",
    "pato_cuchara": "Pato cuchara",
    "pato_rana": "Pato rana",
    "tagua_comun": "Tagua común",
    "yeco": "Yeco",
}


@dataclass(frozen=True, repr=False)
class FuenteVideo:
    modo: str                  # 'local' o 'camara'
    ubicacion: str | int       # Ruta local, URL RTSP o índice numérico de webcam (ej: 0, 1)
    alias: str                 # Alias descriptivo de la fuente
    origen: str                # 'video_pregrabado', 'camara' o 'camara_directa'

    def __post_init__(self):
        if self.modo not in ("local", "camara"):
            raise ValueError("Modalidad no reconocida.")

        origen_evaluar = "camara" if self.origen == "camara_directa" else self.origen
        esperado = "camara" if self.modo == "camara" else "video_pregrabado"
        if origen_evaluar != esperado:
            raise ValueError("El origen no corresponde a la modalidad seleccionada.")


        if self.modo == "local" and not Path(str(self.ubicacion)).is_file():
            raise ValueError("El archivo de video no existe.")

        if self.modo == "camara":
            es_numero = isinstance(self.ubicacion, int) or str(self.ubicacion).isdigit()
            es_rtsp = isinstance(self.ubicacion, str) and urlsplit(self.ubicacion).scheme in ("rtsp", "http", "https") and bool(urlsplit(self.ubicacion).hostname)
            if not (es_numero or es_rtsp):
                raise ValueError("La camara requiere una URL de video RTSP/HTTP o un indice numerico de webcam.")


def construir_url_rtsp(host: str, puerto: str, canal: str, subtipo: str,
                       usuario: str = "", contrasena: str = "", ruta: str = "") -> str:
    """Crea la URL RTSP para Dahua/NVR, sin conectar ni almacenar claves."""
    host = str(host).strip()
    try:
        ipaddress.ip_address(host)
        host_valido = True
    except ValueError:
        host_valido = bool(re.fullmatch(r"[A-Za-z0-9.-]{1,253}", host)) and not host.startswith("-")
    if not host_valido:
        raise ValueError("Ingresa una IP o nombre de servidor valido.")
    puerto_n = int(puerto)
    canal_n = int(canal)
    if not (1 <= puerto_n <= 65535):
        raise ValueError("El puerto debe estar entre 1 y 65535.")
    if not (1 <= canal_n <= 256):
        raise ValueError("El canal debe estar entre 1 y 256.")
    if str(subtipo) not in ("0", "1"):
        raise ValueError("El subtipo debe ser 0 (principal) o 1 (secundario).")
    if contrasena and not usuario:
        raise ValueError("Ingresa el usuario si proporcionas una contrasena.")
    credenciales = (
        f"{quote(usuario, safe='')}:{quote(contrasena, safe='')}@" if usuario else ""
    )
    ruta = ruta.strip()
    if not ruta:
        ruta = f"/cam/realmonitor?channel={canal_n}&subtype={subtipo}"
    elif not ruta.startswith("/") or "://" in ruta or "#" in ruta:
        raise ValueError("La ruta RTSP debe comenzar por / y no contener otra URL.")
    if any(c in ruta for c in "\r\n\t@"):
        raise ValueError("La ruta RTSP tiene caracteres no permitidos.")
    host_url = f"[{host}]" if ":" in host else host
    return f"rtsp://{credenciales}{host_url}:{puerto_n}{ruta}"


class MotorMonitoreoIA:
    """Motor de una sesion. Iniciar/detener no bloquean la interfaz."""

    def __init__(self, fuente: FuenteVideo, modelo_path: Path, monitor_rendimiento=None,
                 obtener_tiempo_video=None, videos_contingencia=()):
        self.fuente = fuente
        # Cámara con respaldo: si la cámara se cae, se reproduce un video de contingencia
        # (sin guardar avistamientos) y se reintenta la cámara cada 5 s.
        self.videos_contingencia = list(videos_contingencia or ())
        self.arranque_listo = threading.Event()   # terminó el primer intento de cámara
        self.estado_fuente = 'cargando'             # cargando | camara | contingencia | sin_senal
        self.contingencia = False                   # True mientras se muestra el respaldo o su fundido
        self.respaldo_actual = ''
        self.lector = None
        self.modelo_path = Path(modelo_path)
        self.monitor = monitor_rendimiento  # None cuando opera sin BD
        self.obtener_tiempo_video = obtener_tiempo_video
        self.token = next(_SESSION_IDS)
        self.detener_evento = threading.Event()
        self.modelo_listo = threading.Event()
        self.video_listo = threading.Event()
        self.primera_inferencia = threading.Event()
        self.error_fatal = None
        self.mensajes = queue.Queue(maxsize=12)
        # Los descubrimientos se escriben desde ColaDescubrimientos, fuera de Tk.
        self._lock = threading.Lock()
        self._frame = None
        self._frame_num = 0
        self._frame_gris = None
        self._frame_time = 0.0
        self._frame_video_ms = None
        self._detecciones = ()
        self._latest_result = None
        self._movimiento = None
        self._result_seq = 0
        self._epoch = 0
        self._captura_ms = 0.0
        self._inferencia_ms = 0.0
        self._fps_fuente = 0.0
        self._fps_captura_real = 0.0
        self._fps_inferencia_real = 0.0
        self._sesion_iniciada = False
        self._hilos = []

    def iniciar(self):
        # Captura e inferencia continúan por separado del registro MySQL.
        captura = self._capturar_camara if self.fuente.modo == "camara" else self._capturar
        for funcion, nombre in (
            (captura, "ObreVisionCaptura"),
            (self._inferir, "ObreVisionYOLO"),
        ):
            hilo = threading.Thread(target=funcion, daemon=True, name=nombre)
            self._hilos.append(hilo)
            hilo.start()

    def detener(self, motivo="salida_usuario"):
        if self.detener_evento.is_set():
            return
        with self._lock:
            self.detener_evento.set()
            sesion_iniciada = self._sesion_iniciada
        espera = 0.65 if self.fuente.modo == "local" else 0.12
        actual = threading.current_thread()
        for hilo in self._hilos:
            if hilo is not actual and hilo.is_alive():
                hilo.join(timeout=espera)
        if sesion_iniciada and self.monitor is not None:
            self.monitor.detener_video(self.token, motivo)

    def obtener_estado(self):
        """Snapshot atómico: caja y fotograma pertenecen al MISMO instante."""
        with self._lock:
            return self._frame_num, self._frame, self._detecciones

    def obtener_estado_extendido(self):
        """Retorna posición óptica y la ÚLTIMA evidencia YOLO independiente."""
        with self._lock:
            raw=self._latest_result
            evidencia=(raw[0],raw[3],raw[5]) if raw is not None and raw[1]==self._epoch else None
            return (self._frame_num,self._frame,self._detecciones,evidencia,
                    self._movimiento,self._epoch)

    def obtener_diagnostico(self):
        lector = self.lector
        ahora = time.monotonic()
        with self._lock:
            return {
                "fuente": self.estado_fuente,
                "respaldo": self.respaldo_actual,
                "fps_camara": round(lector.fps, 1) if lector else 0.0,
                "camara_conectada": bool(lector and lector.conectada),
                "intentos_camara": lector.intentos if lector else 0,
                "proximo_intento": (max(0.0, lector.proximo_intento - ahora)
                                    if lector and not lector.conectada else 0.0),
                "captura_ms": round(self._captura_ms, 1),
                "inferencia_ms": round(self._inferencia_ms, 1),
                "fps_video": round(self._fps_fuente, 2),
                "fps_captura_real": round(self._fps_captura_real, 1),
                "fps_inferencia_real": round(self._fps_inferencia_real, 1),
                "persistencia_cajas_ms": TRACK_PERSISTENCE_MS,
                "motor": "OpenCV único + YOLO paralelo + LK óptico + MySQL asíncrono",
            }

    def leer_mensajes(self):
        resultados = []
        while True:
            try:
                resultados.append(self.mensajes.get_nowait())
            except queue.Empty:
                return resultados

    def _informar(self, tipo, texto):
        try:
            self.mensajes.put_nowait((tipo, texto))
        except queue.Full:
            pass

    def _fatal(self, mensaje):
        self.error_fatal = mensaje
        self._informar("fatal", mensaje)

    def _invalidar_video(self):
        self.video_listo.clear()
        with self._lock:
            self._frame = None
            self._frame_gris = None
            self._latest_result = None
            self._detecciones = ()
            self._movimiento = None
            self._epoch += 1

    def _abrir_captura(self):
        if self.fuente.modo == "local":
            return cv2.VideoCapture(self.fuente.ubicacion)

        # Soporte Cámara Directa / Camo Studio vía CAP_ANY
        ubicacion = self.fuente.ubicacion
        if isinstance(ubicacion, int) or str(ubicacion).isdigit():
            idx = int(ubicacion)
            cap = cv2.VideoCapture(idx, cv2.CAP_ANY)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            return cap

        # Flujo estándar para transmisiones RTSP
        try:
            return cv2.VideoCapture(
                self.fuente.ubicacion, cv2.CAP_FFMPEG,
                [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                 cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000],
            )
        except (TypeError, cv2.error, AttributeError) as exc:
            raise RuntimeError("El backend FFmpeg no admite los tiempos de espera de conexión.") from exc

    def _capturar(self):
        """Decodificador ÚNICO (MP4, RTSP o Cámara Directa)."""
        if cv2 is None:
            self._fatal("OpenCV no está instalado.")
            return
        while not self.detener_evento.is_set():
            cap = None
            try:
                self._informar("conexion", "Abriendo video..." if self.fuente.modo == "local" else "Conectando a cámara...")
                cap = self._abrir_captura()
                if self.detener_evento.is_set():
                    return
                if not cap.isOpened():
                    raise RuntimeError("No se pudo abrir video.")
                if self.fuente.modo == "camara":
                    try:
                        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    except (cv2.error, AttributeError):
                        pass
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
                if not 1 <= fps <= 120:
                    fps = 25.0
                with self._lock:
                    self._fps_fuente = fps
                intervalo = 1.0 / fps
                comienzo = time.monotonic()
                ventana_fps = comienzo
                contador_fps = 0
                posicion = 0
                fallos = 0
                vueltas_fallidas = 0
                tracker = None
                movimiento = None  # ambos modos actuales usan YOLO/cursor, no estimador de movimiento
                resultado_consumido = 0
                while not self.detener_evento.is_set():
                    inicio_decode = time.perf_counter()
                    ok, frame = cap.read()
                    decodificacion_ms = (time.perf_counter() - inicio_decode) * 1000
                    if not ok or frame is None or not frame.size:
                        if self.fuente.modo == "local":
                            vueltas_fallidas += 1
                            if vueltas_fallidas >= 2 or not cap.set(cv2.CAP_PROP_POS_FRAMES, 0):
                                self._fatal("No se pudo leer o repetir el video local.")
                                return
                            comienzo = time.monotonic()
                            ventana_fps = comienzo
                            contador_fps = 0
                            posicion = 0
                            tracker = None
                            if movimiento is not None: movimiento.reiniciar()
                            resultado_consumido = 0
                            with self._lock: self._movimiento = None
                            with self._lock:
                                self._epoch += 1
                                self._latest_result = None
                                self._detecciones = ()
                            continue
                        fallos += 1
                        if fallos >= 3:
                            raise RuntimeError("Se perdió la transmisión.")
                        self.detener_evento.wait(0.1)
                        continue
                    vueltas_fallidas = 0
                    fallos = 0
                    if self.fuente.modo == "local":
                        objetivo = comienzo + posicion * intervalo
                        ahora = time.monotonic()
                        if ahora > objetivo + intervalo * FRAME_LATE_SKIP:
                            a_saltar = min(12, int((ahora - objetivo) / intervalo))
                            saltados = 0
                            for _ in range(a_saltar):
                                if not cap.grab():
                                    break
                                saltados += 1
                            if saltados:
                                posicion += 1 + saltados
                                ok2, siguiente = cap.read()
                                if ok2:
                                    frame = siguiente
                                    posicion += 1
                                else:
                                    continue
                            else:
                                posicion += 1
                        else:
                            if objetivo > ahora and self.detener_evento.wait(objetivo - ahora):
                                break
                            posicion += 1
                    ahora = time.monotonic()
                    alto, ancho = frame.shape[:2]
                    if tracker is None or tracker.ancho != ancho or tracker.alto != alto:
                        tracker = SeguimientoOptico(ancho, alto)
                    gris = tracker.gris(frame)
                    tracker.avanzar(gris, ahora)
                    with self._lock:
                        nueva = self._latest_result
                    if nueva is not None and nueva[0] != resultado_consumido:
                        seq, epoch, _id_frame, instante, gris_infer, detecciones = nueva
                        with self._lock:
                            epoch_actual = self._epoch
                        if epoch == epoch_actual:
                            tracker.confirmar(detecciones, gris_infer, gris, instante, ahora)
                        resultado_consumido = seq
                    detecciones_visual = tracker.ver(ahora)
                    centro_movimiento = movimiento.actualizar(frame) if movimiento is not None else None
                    with self._lock:
                        self._frame = frame
                        self._frame_gris = gris
                        self._frame_time = ahora
                        self._frame_video_ms = int((posicion - 1) * 1000 / fps) if self.fuente.modo == "local" else int(ahora * 1000)
                        self._frame_num += 1
                        self._detecciones = detecciones_visual
                        self._captura_ms = decodificacion_ms
                        self._movimiento = centro_movimiento
                    if not self.video_listo.is_set():
                        self.video_listo.set()
                        self._informar("conectado", "Video recibido")
                    # No consumir el archivo durante la carga/primera inferencia.
                    if self.fuente.modo == "local" and not self.primera_inferencia.is_set():
                        while not self.detener_evento.is_set() and not self.error_fatal and not self.primera_inferencia.wait(.1):
                            pass
                        if self.error_fatal: return
                        comienzo = time.monotonic() - posicion * intervalo
                    contador_fps += 1
                    if ahora - ventana_fps >= 1.0:
                        with self._lock:
                            self._fps_captura_real = contador_fps / max(.01, ahora - ventana_fps)
                        ventana_fps, contador_fps = ahora, 0
                if self.fuente.modo == "local":
                    return
            except Exception:
                if not self.detener_evento.is_set():
                    self._invalidar_video()
                    if self.fuente.modo == "local":
                        self._fatal("No se pudo leer el archivo de video.")
                        return
                    self._informar("error", "Transmisión no disponible. Reintentando…")
            finally:
                if cap is not None:
                    cap.release()
            if self.detener_evento.wait(RETRY_SECONDS):
                break

    def _fijar_fuente(self, estado):
        """Cambio de fuente: las cajas y resultados de la fuente anterior dejan de valer."""
        with self._lock:
            self.estado_fuente = estado
            if estado != "camara":
                self.contingencia = True      # nada de lo que se vea desde ahora se guarda
            self._epoch += 1
            self._latest_result = None
            self._detecciones = ()
            self._movimiento = None

    def _capturar_camara(self):
        """Cámara (RTSP / webcam) con video de contingencia y fundidos suaves.

        Orden de carga: primero el modelo, luego la cámara. Si la cámara no entrega imagen
        (o se pierde), se reproduce el respaldo y el lector la reintenta cada 5 s. Cuando vuelve
        y entrega video estable, se funde de vuelta a la cámara.
        """
        if cv2 is None:
            self._fatal("OpenCV no está instalado.")
            return
        while not self.detener_evento.is_set() and not self.modelo_listo.wait(0.1):
            if self.error_fatal:
                return
        if self.detener_evento.is_set():
            return
        self._informar("conexion", "Conectando a la cámara…")
        lector = LectorCamara(self._abrir_captura, self.detener_evento, self._informar)
        self._hilos.append(lector._hilo)      # la sesión no termina hasta soltar la cámara
        lector.iniciar()
        self.lector = lector
        respaldo = VideoContingencia(self.videos_contingencia)
        fundido = Fundido()
        try:
            limite = time.monotonic() + REINTENTO_SEGUNDOS + 1.0
            while (not self.detener_evento.is_set() and time.monotonic() < limite
                   and not lector.fresca()):
                self.detener_evento.wait(0.05)
            if self.detener_evento.is_set():
                return
            fuente = "camara" if lector.fresca() else "contingencia"
            self._fijar_fuente(fuente if fuente == "camara" or respaldo.disponible else "sin_senal")
            if fuente != "camara":
                self._informar("error", "Cámara sin señal · video de respaldo · reintento cada 5 s"
                               if respaldo.disponible else "Cámara sin señal · reintento cada 5 s")
            self.arranque_listo.set()
            tracker = None
            seq_cam = -1
            ultimo = None
            proximo_respaldo = time.monotonic()
            ventana_fps, contador_fps = time.monotonic(), 0
            resultado_consumido = 0
            while not self.detener_evento.is_set():
                ahora = time.monotonic()
                viejo = None
                if fuente == "camara":
                    if not lector.fresca(ahora):
                        fuente = "contingencia"
                        self._fijar_fuente("contingencia" if respaldo.disponible else "sin_senal")
                        tracker = None
                        if ultimo is not None and respaldo.disponible:
                            fundido.iniciar(ultimo, FUNDIDO_A_RESPALDO)
                        proximo_respaldo = ahora
                        self._informar("error", "Cámara sin señal · video de respaldo · reintento cada 5 s"
                                       if respaldo.disponible else "Cámara sin señal · reintento cada 5 s")
                        continue
                    frame, _t, seq = lector.esperar(seq_cam, 0.05)
                    if seq == seq_cam or frame is None:
                        continue
                    seq_cam = seq
                    if fundido.activo and respaldo.disponible:
                        viejo = respaldo.leer()          # el respaldo sigue moviéndose durante el fundido
                    decodificacion_ms = 0.0
                else:
                    if lector.estable(ahora):
                        fuente = "camara"
                        self._fijar_fuente("camara")
                        tracker = None
                        frame_cam, _t, seq = lector.ultimo()
                        fundido.iniciar(ultimo if ultimo is not None else frame_cam, FUNDIDO_A_CAMARA)
                        seq_cam = seq - 1
                        self._informar("conectado", "Cámara recuperada")
                        continue
                    if not respaldo.disponible:
                        if ultimo is not None:
                            ultimo = None
                            self._invalidar_video()
                            self.video_listo.set()     # el visor muestra «sin señal», no la pantalla de carga
                        self.detener_evento.wait(0.1)
                        continue
                    espera = proximo_respaldo - ahora
                    if espera > 0:
                        self.detener_evento.wait(min(espera, 0.05))
                        continue
                    inicio_decode = time.perf_counter()
                    frame = respaldo.leer()
                    decodificacion_ms = (time.perf_counter() - inicio_decode) * 1000
                    self.respaldo_actual = respaldo.actual.name if respaldo.actual else ""
                    if frame is None:
                        continue
                    intervalo = 1.0 / max(1.0, respaldo.fps)
                    proximo_respaldo = max(proximo_respaldo + intervalo, ahora - intervalo)
                self.contingencia = fuente != "camara" or fundido.activo
                frame = fundido.aplicar(frame, ahora, viejo)
                self.contingencia = fuente != "camara" or fundido.activo
                ultimo = frame
                alto, ancho = frame.shape[:2]
                if tracker is None or tracker.ancho != ancho or tracker.alto != alto:
                    tracker = SeguimientoOptico(ancho, alto)
                gris = tracker.gris(frame)
                tracker.avanzar(gris, ahora)
                with self._lock:
                    nueva = self._latest_result
                    epoch_actual = self._epoch
                if nueva is not None and nueva[0] != resultado_consumido:
                    seq_r, epoch_r, _id, instante, gris_infer, detecciones = nueva
                    if epoch_r == epoch_actual and gris_infer.shape == gris.shape:
                        tracker.confirmar(detecciones, gris_infer, gris, instante, ahora)
                    resultado_consumido = seq_r
                detecciones_visual = tracker.ver(ahora)
                with self._lock:
                    self._frame = frame
                    self._frame_gris = gris
                    self._frame_time = ahora
                    self._frame_video_ms = int(ahora * 1000)
                    self._frame_num += 1
                    self._detecciones = detecciones_visual
                    self._captura_ms = decodificacion_ms
                    self._fps_fuente = lector.fps if fuente == "camara" else respaldo.fps
                if not self.video_listo.is_set():
                    self.video_listo.set()
                    self._informar("conectado", "Video recibido")
                contador_fps += 1
                if ahora - ventana_fps >= 1.0:
                    with self._lock:
                        self._fps_captura_real = contador_fps / max(.01, ahora - ventana_fps)
                    ventana_fps, contador_fps = ahora, 0
        except Exception as exc:
            if not self.detener_evento.is_set():
                print(f"[IA ERROR] Captura: {exc}")
                self._fatal("Error en la captura de video.")
        finally:
            self.arranque_listo.set()
            respaldo.cerrar()
            lector.unir(0.3)

    def _inferir(self):
        if cv2 is None:
            return
        if not self.modelo_path.is_file():
            self._fatal("Falta el modelo: assets/models/best.pt")
            return
        self._informar("modelo", "Cargando YOLO...")
        try:
            import torch
            from ultralytics import YOLO

            tamano_mb = self.modelo_path.stat().st_size / (1024 * 1024)
            dispositivo = 0 if torch.cuda.is_available() else "cpu"
            if dispositivo != "cpu":
                # Entradas siempre del mismo tamaño (imgsz): cuDNN elige el algoritmo más rápido.
                torch.backends.cudnn.benchmark = True
            torch.set_num_threads(max(1,min(16,int(os.getenv("IA_CV_THREADS","4")))))
            modelo = YOLO(str(self.modelo_path))
            print(
                f"[IA] Modelo: {self.modelo_path} ({tamano_mb:.2f} MB) | "
                f"Dispositivo: {dispositivo} | imgsz={AI_IMGSZ} | conf={AI_CONFIDENCE}"
            )
            print(f"[IA] Clases activas en el modelo ({len(modelo.names)}): {modelo.names}")
            clases_modelo = set(modelo.names.values()) if isinstance(modelo.names, dict) else set(modelo.names)
            faltantes=set(NOMBRES_ESPECIES)-clases_modelo
            extras=clases_modelo-set(NOMBRES_ESPECIES)-{"otra_ave"}
            if faltantes or extras:
                print(
                    f"[IA ADVERTENCIA] Clases faltantes: {sorted(faltantes)}; no vinculadas: {sorted(extras)}"
                )
            if 'otra_ave' in clases_modelo:
                print('[IA] otra_ave: clase auxiliar; no genera avistamientos de especie.')
            from ultralytics.cfg import DEFAULT_CFG_DICT
            # IA_FP16: 1 = FP16, 0 = FP32 en GTX 16xx/Turing o anteriores. El instalador deja 0 por las GTX 16xx
            # (pueden dar resultados vacíos en FP16); en RTX 30/40 o superiores (Ampere+, cómputo 8.x) se usa
            # FP16 igual, porque es casi el doble de rápido sin perder precisión. IA_FP16=forzar32 lo impide.
            _pref = os.getenv('IA_FP16', '1').strip().lower()
            fp16 = dispositivo != 'cpu' and _pref != 'forzar32' and (
                _pref != '0' or torch.cuda.get_device_capability(0)[0] >= 8)
            precision = {'quantize':16 if fp16 else 32} if 'quantize' in DEFAULT_CFG_DICT else {'half':fp16}
            print('[IA] Precisión:', 'FP16' if fp16 else 'FP32')
            try:  # Diagnóstico para saber, sin consola, si el visor usa la tarjeta de video.
                from pathlib import Path as _P
                _log = _P(__file__).resolve().parents[1] / 'runtime' / 'logs' / 'ia_dispositivo.log'
                _log.parent.mkdir(parents=True, exist_ok=True)
                _gpu = torch.cuda.get_device_name(0) if dispositivo != 'cpu' else 'CPU (sin CUDA)'
                with _log.open('a', encoding='utf-8') as _f:
                    _f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} dispositivo={_gpu} | torch={torch.__version__} "
                             f"cuda={torch.version.cuda} | precision={'FP16' if fp16 else 'FP32'} | imgsz={AI_IMGSZ}\n")
            except Exception:
                pass
        except Exception as e:
            print(f"[IA ERROR] Fallo al cargar modelo: {e}")
            self._fatal("No se pudo cargar YOLO. Revisa PyTorch, Ultralytics y best.pt.")
            return
        self.modelo_listo.set()
        self._informar("modelo_listo", "Pesos cargados; preparando primera inferencia")
        anterior = -1
        ultimo_inicio = 0.0
        error_ia = False
        fallos_inferencia = 0
        fps_inicio=time.monotonic();fps_n=0
        while not self.detener_evento.is_set():
            with self._lock:
                numero = self._frame_num
                frame = self._frame
                gris = self._frame_gris
                instante = self._frame_time
                epoch = self._epoch
            if frame is None or gris is None or numero == anterior:
                self.detener_evento.wait(0.007)
                continue
            ahora = time.monotonic()
            if ultimo_inicio and ahora - ultimo_inicio < AI_INTERVAL_SECONDS:
                self.detener_evento.wait(min(0.012, AI_INTERVAL_SECONDS - (ahora - ultimo_inicio)))
                continue
            anterior = numero
            ultimo_inicio = time.monotonic()
            with self._lock:
                if self.detener_evento.is_set():
                    break
                if not self._sesion_iniciada:
                    if self.monitor is not None:
                        self.monitor.iniciar_video(self.token, self.fuente.alias, origen=self.fuente.origen)
                    self._sesion_iniciada = True
            inicio = time.perf_counter()
            try:
                resultados = modelo.predict(
                    source=frame,
                    imgsz=AI_IMGSZ,
                    conf=AI_CONFIDENCE,
                    iou=0.45,
                    agnostic_nms=True,
                    max_det=AI_MAX_DETECTIONS,
                    device=dispositivo,
                    **precision,
                    verbose=False,
                )
                resultado = resultados[0]
                inferencia_ms = (time.perf_counter() - inicio) * 1000.0
                detecciones = []
                if resultado.boxes is not None and len(resultado.boxes):
                    # Una sola transferencia GPU -> CPU, no .item() por cada caja.
                    boxes=resultado.boxes
                    datos=torch.cat((boxes.xyxy,boxes.conf.reshape(-1,1),boxes.cls.reshape(-1,1)),dim=1).detach().cpu().numpy()
                    for x1,y1,x2,y2,confianza,indice in datos:
                        codigo=str(modelo.names[int(indice)]).strip()
                        if codigo in NOMBRES_ESPECIES:
                            detecciones.append((codigo,float(confianza),(int(x1),int(y1),int(x2),int(y2))))
                fps_n+=1
                fps_ahora=time.monotonic()
                if fps_ahora-fps_inicio>=1.:
                    with self._lock:self._fps_inferencia_real=fps_n/(fps_ahora-fps_inicio)
                    fps_inicio=fps_ahora;fps_n=0
                if self.detener_evento.is_set():
                    break
                with self._lock:
                    vigente = self._epoch == epoch
                    if vigente:
                        self._result_seq += 1
                        self._latest_result = (self._result_seq, epoch, numero, instante, gris, tuple(detecciones))
                    self._inferencia_ms = inferencia_ms

                if not vigente:
                    continue
                if not self.primera_inferencia.is_set():
                    self.primera_inferencia.set()
                    self._informar("inferencia_lista", "Reconocimiento preparado")
                fallos_inferencia = 0
                if self.monitor is not None:
                    self.monitor.registrar_fotograma(self.token, inferencia_ms, [])
                # elegibles = {}
                # for codigo, cajas in grupos.items():
                #     mejores = sorted(cajas, key=lambda x: x[0], reverse=True)
                #     if mejores[0][0] >= AI_REGISTER_CONFIDENCE:
                #         elegibles[codigo] = mejores
                # if elegibles and not self.registros_pendientes.full():
                #     self.registros_pendientes.put_nowait((frame, elegibles))

                if error_ia:
                    self._informar("inferencia_ok", "Inferencia recuperada")
                    error_ia = False
            except Exception as e:
                fallos_inferencia += 1
                if fallos_inferencia >= 3 or not self.primera_inferencia.is_set():
                    self._fatal("Falló la inferencia YOLO. Revisa el modelo, memoria y dispositivo de cálculo.")
                    print(f"[IA ERROR] Inferencia: {e}")
                    return
                if not error_ia:
                    print(f"[IA ERROR] Error en inferencia: {e}")
                    self._informar("error", "Ocurrió un error procesando un fotograma.")
                    error_ia = True

    # La persistencia se gestiona en services/descubrimientos_db.py
    # @staticmethod
    # def _recortar_jpeg(frame, xyxy):
    #     ...
    #
    # def _escribir_registros(self):
    #     ...