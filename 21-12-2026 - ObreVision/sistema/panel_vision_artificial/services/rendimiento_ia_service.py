"""Sesiones y métricas operativas de YOLO: escritura asíncrona y offline en MySQL.

API de integración (todos los métodos son no bloqueantes salvo cerrar):
 iniciar_video(token, fuente_video, origen="video_pregrabado")
 registrar_fotograma(token, inferencia_ms, eventos_registrados)
 detener_video(token, motivo)
 cerrar()

- Una sesión por tramo de análisis ACTIVO de un video.
- Muestras de hardware cada 5 segundos y flush cada 30 segundos.
- Las escrituras DB se hacen sólo desde el hilo del monitor, no desde Tkinter.
- No persiste imágenes ni modifica avistamientos.
"""
from __future__ import annotations

import hashlib
import queue
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from database.db_connection import get_connection
from services.monitor_hardware_service import MonitorHardware
from services.avistamientos_ia_service import (
    normalizar_origen_y_fuente,
    obtener_o_crear_dispositivo,
)


SEGUNDOS_MUESTRA = 5
SEGUNDOS_GUARDADO = 30


def _media(valores):
    valores = [v for v in valores if v is not None]
    return (sum(valores) / len(valores)) if valores else None


def _maximo(valores):
    valores = [v for v in valores if v is not None]
    return max(valores) if valores else None


class MonitorRendimientoIA:
    def __init__(self, modelo_path, muestra_seg=SEGUNDOS_MUESTRA,
                 guardado_seg=SEGUNDOS_GUARDADO):
        self.modelo_path = Path(modelo_path)
        self.muestra_seg = float(muestra_seg)
        self.guardado_seg = float(guardado_seg)
        self._cola = queue.Queue(maxsize=1000)
        self._cerrando = False
        self._modelo_hash = None
        self._hilo = threading.Thread(target=self._trabajador, daemon=True,
                                     name="ObreVisionMonitorIA")
        self._hilo.start()

    def _enviar(self, tipo, *args):
        if self._cerrando and tipo != "salir":
            return
        try:
            self._cola.put_nowait((tipo, args))
        except queue.Full:
            print(f"[Monitor IA] Cola saturada, no se registró '{tipo}'.")

    def iniciar_video(self, token, fuente_video, origen="video_pregrabado"):
        """Inicia telemetría sin bloquear (pasar alias seguro para cámaras IP)."""
        try:
            origen, fuente_video = normalizar_origen_y_fuente(origen, fuente_video)
        except ValueError as error:
            print(f"[Monitor IA] Inicio de sesión rechazado: {error}")
            return
        self._enviar("iniciar", token, fuente_video, origen)

    def registrar_fotograma(self, token, inferencia_ms, eventos_registrados):
        """eventos_registrados: [{'confidence': 0.95, 'count': 2}, ...]."""
        self._enviar("fotograma", token, float(inferencia_ms), tuple(
            (float(e["confidence"]), int(e["count"])) for e in eventos_registrados
        ))

    def registrar_eventos(self, token, eventos_registrados):
        """Registra eventos confirmados por MySQL sin alterar los tiempos de inferencia.

        Util cuando el guardado de avistamientos se realiza en un hilo independiente.
        """
        self._enviar("eventos", token, tuple(
            (float(e["confidence"]), int(e["count"])) for e in eventos_registrados
        ))

    def detener_video(self, token, motivo="fin_analisis"):
        self._enviar("detener", token, str(motivo))

    def cerrar(self, timeout=4):
        if not self._cerrando:
            self._cerrando = True
            self._enviar("salir")
        self._hilo.join(timeout=timeout)
        if self._hilo.is_alive():
            print("[Monitor IA] Cierre pendiente: MySQL puede estar tardando en responder.")

    def _hash_modelo(self):
        if self._modelo_hash is not None:
            return self._modelo_hash
        try:
            sha = hashlib.sha256()
            with self.modelo_path.open("rb") as archivo:
                for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
                    sha.update(bloque)
            self._modelo_hash = sha.hexdigest()
        except Exception as error:
            print(f"[Monitor IA] No se pudo obtener hash modelo: {error}")
            return None
        return self._modelo_hash

    @staticmethod
    def _crear_sesion_en_bd(fuente_video, modelo_nombre, modelo_hash,
                            origen="video_pregrabado"):
        conexion = get_connection()
        if conexion is None:
            print("[Monitor IA] Sin MySQL: se omite sesión de rendimiento.")
            return None
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            id_dispositivo = obtener_o_crear_dispositivo(cursor)
            cursor.execute("""
                INSERT INTO sesiones_ia
                (id_dispositivo, fecha_inicio, estado, origen, fuente_video,
                 nombre_modelo, hash_modelo_sha256)
                VALUES (%s, NOW(), 'activa', %s, %s, %s, %s)
            """, (id_dispositivo, origen, fuente_video, modelo_nombre, modelo_hash))
            id_sesion = int(cursor.lastrowid)
            conexion.commit()
            print(f"[Monitor IA] Sesión {id_sesion} iniciada ({fuente_video}).")
            return id_sesion
        except Exception as error:
            conexion.rollback()
            print(f"[Monitor IA] No se pudo crear sesión: {error}")
            return None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    @staticmethod
    def _guardar_intervalo(id_sesion, inicio, fin, muestras, inferencias, eventos):
        if id_sesion is None:
            return
        if fin <= inicio:
            fin = inicio + timedelta(seconds=1)
        def col(nombre):
            return [m.get(nombre) for m in muestras]
        confianzas = [conf for conf, _ in eventos]
        cantidades = [cantidad for _, cantidad in eventos]
        datos = (
            id_sesion, inicio, fin, len(muestras),
            _media(col("cpu_proceso")), _maximo(col("cpu_proceso")),
            _media(col("cpu_sistema")), _media(col("ram_proceso")),
            _maximo(col("ram_proceso")),
            _media(col("gpu_utilizacion")), _maximo(col("gpu_utilizacion")),
            _media(col("vram_utilizada")), _maximo(col("vram_utilizada")),
            _media(col("temperatura_gpu")), _maximo(col("temperatura_gpu")),
            _media(col("temperatura_cpu")), _maximo(col("temperatura_cpu")),
            len(inferencias), _media(inferencias), _maximo(inferencias),
            len(eventos), sum(cantidades), _media(confianzas),
            min(confianzas) if confianzas else None,
            max(confianzas) if confianzas else None,
            min(cantidades) if cantidades else None,
            max(cantidades) if cantidades else None,
        )
        conexion = get_connection()
        if conexion is None:
            print("[Monitor IA] No se guardó intervalo: MySQL no disponible.")
            return
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute("""
                INSERT INTO metricas_rendimiento_ia (
                    id_sesion, intervalo_inicio, intervalo_fin,
                    cantidad_muestras_hardware,
                    cpu_proceso_media_pct, cpu_proceso_max_pct, cpu_sistema_media_pct,
                    ram_proceso_media_mb, ram_proceso_max_mb,
                    gpu_utilizacion_media_pct, gpu_utilizacion_max_pct,
                    vram_utilizada_media_mb, vram_utilizada_max_mb,
                    temperatura_gpu_media_c, temperatura_gpu_max_c,
                    temperatura_cpu_media_c, temperatura_cpu_max_c,
                    fotogramas_analizados, inferencia_media_ms, inferencia_max_ms,
                    eventos_ia_registrados, detecciones_reportadas,
                    confianza_media_eventos, confianza_minima_eventos,
                    confianza_maxima_eventos, cantidad_minima_por_evento,
                    cantidad_maxima_por_evento
                ) VALUES (""" + ",".join(["%s"] * len(datos)) + ")", datos)
            conexion.commit()
        except Exception as error:
            conexion.rollback()
            print(f"[Monitor IA] No se pudo guardar intervalo: {error}")
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    @staticmethod
    def _finalizar_sesion(id_sesion, inicio, motivo):
        if id_sesion is None:
            return
        conexion = get_connection()
        if conexion is None:
            print(f"[Monitor IA] No se pudo cerrar sesión {id_sesion}: sin MySQL.")
            return
        cursor = None
        try:
            cursor = conexion.cursor()
            estado = "interrumpida" if motivo.startswith("error") else "finalizada"
            duracion = max(0, int((datetime.now() - inicio).total_seconds()))
            cursor.execute("""UPDATE sesiones_ia
                SET fecha_fin=NOW(), estado=%s, duracion_segundos=%s,
                    motivo_finalizacion=%s
                WHERE id_sesion=%s AND estado='activa'""",
                (estado, duracion, motivo[:255], id_sesion))
            conexion.commit()
            print(f"[Monitor IA] Sesión {id_sesion} cerrada: {motivo}.")
        except Exception as error:
            conexion.rollback()
            print(f"[Monitor IA] Error cerrando sesión {id_sesion}: {error}")
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def _trabajador(self):
        hardware = MonitorHardware()
        token_actual = None
        sesion_id = None
        inicio_sesion = None
        inicio_intervalo = None
        muestras = []
        inferencias = []
        eventos = []
        prox_muestra = None
        prox_guardado = None

        def vaciar_intervalo():
            nonlocal inicio_intervalo, muestras, inferencias, eventos, prox_guardado
            if inicio_intervalo is None:
                return
            ahora = datetime.now().replace(microsecond=0)
            # Guardar también intervalos sin detecciones para analizar inactividad IA.
            self._guardar_intervalo(sesion_id, inicio_intervalo, ahora,
                                   muestras, inferencias, eventos)
            inicio_intervalo = ahora
            muestras, inferencias, eventos = [], [], []
            prox_guardado = time.monotonic() + self.guardado_seg

        def finalizar(motivo):
            nonlocal token_actual, sesion_id, inicio_sesion, inicio_intervalo
            nonlocal muestras, inferencias, eventos, prox_muestra, prox_guardado
            if token_actual is not None:
                vaciar_intervalo()
                self._finalizar_sesion(sesion_id, inicio_sesion, motivo)
            token_actual = None
            sesion_id = None
            inicio_sesion = None
            inicio_intervalo = None
            muestras, inferencias, eventos = [], [], []
            prox_muestra = None
            prox_guardado = None

        try:
            while True:
                ahora_mon = time.monotonic()
                if token_actual is not None:
                    if prox_muestra is not None and ahora_mon >= prox_muestra:
                        muestras.append(hardware.tomar_muestra())
                        prox_muestra = time.monotonic() + self.muestra_seg
                    if prox_guardado is not None and time.monotonic() >= prox_guardado:
                        vaciar_intervalo()
                esperas = [t for t in (prox_muestra, prox_guardado) if t is not None]
                timeout = max(0.02, min(1.0, min(esperas)-time.monotonic())) if esperas else 1.0
                try:
                    tipo, args = self._cola.get(timeout=timeout)
                except queue.Empty:
                    continue
                if tipo == "salir":
                    finalizar("cierre_aplicacion")
                    break
                if tipo == "iniciar":
                    nuevo_token, video, origen = args
                    if token_actual == nuevo_token:
                        continue
                    finalizar("cambio_video")
                    token_actual = nuevo_token
                    inicio_sesion = datetime.now()
                    inicio_intervalo = inicio_sesion.replace(microsecond=0)
                    muestras, inferencias, eventos = [], [], []
                    # Calcular hash solo una vez (el archivo puede ser grande).
                    sesion_id = self._crear_sesion_en_bd(
                        video, self.modelo_path.name, self._hash_modelo(), origen
                    )
                    prox_muestra = time.monotonic() + self.muestra_seg
                    prox_guardado = time.monotonic() + self.guardado_seg
                elif tipo == "fotograma":
                    t, ms, registrados = args
                    if token_actual != t:
                        continue
                    inferencias.append(ms)
                    eventos.extend(registrados)
                elif tipo == "eventos":
                    t, registrados = args
                    if token_actual == t:
                        eventos.extend(registrados)
                elif tipo == "detener":
                    t, motivo = args
                    if token_actual == t:
                        finalizar(motivo)
        except Exception as error:
            print(f"[Monitor IA] Falló hilo del monitor: {error}")
            try:
                finalizar("error_monitor")
            except Exception:
                pass
        finally:
            hardware.cerrar()
