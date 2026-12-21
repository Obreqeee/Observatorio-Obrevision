"""Persistencia transaccional de descubrimientos para los tres sistemas.

La interfaz IA jamás consulta directamente MySQL: un hilo de escritura recibe
capturas JPG optimizadas y resultados con evidencia YOLO. Inserta avistamientos,
avistamientos_recientes y el evento ia_descubrimiento en UNA transacción.
ObreVision 3.5.2 consulta dicho evento desde su backend y abre la ficha.
"""
from __future__ import annotations

import json
import queue
import threading
import rutas_recursos as rr
from dataclasses import dataclass



@dataclass(frozen=True)
class TrabajoDescubrimiento:
    codigo: str
    confianza: float
    confianza_promedio: float
    cantidad: int
    bbox: tuple
    imagen_jpg: bytes
    ancho_px: int
    alto_px: int
    origen: str
    fuente: str


@dataclass(frozen=True)
class TrabajoCapturaPendiente:
    codigo: str
    confianza: float
    confianza_promedio: float
    cantidad: int
    bbox: tuple
    frame: object  # frame publicado por captura, no se modifica
    cajas: tuple
    origen: str
    fuente: str

    def preparar(self):
        import cv2
        alto,ancho=self.frame.shape[:2]
        factor=min(1.,900/max(1,ancho),720/max(1,alto))
        w,h=max(1,round(ancho*factor)),max(1,round(alto*factor))
        imagen=cv2.resize(self.frame,(w,h),interpolation=cv2.INTER_AREA) if factor<1 else self.frame.copy()
        for caja in (self.bbox,*self.cajas):
            x1,y1,x2,y2=(round(v*factor) for v in caja)
            cv2.rectangle(imagen,(x1,y1),(x2,y2),(42,230,122),max(2,w//360),cv2.LINE_AA)
        ok,jpg=cv2.imencode('.jpg',imagen,[cv2.IMWRITE_JPEG_QUALITY,77])
        if not ok:raise RuntimeError('No se pudo preparar la captura JPEG')
        return TrabajoDescubrimiento(self.codigo,self.confianza,self.confianza_promedio,
            self.cantidad,self.bbox,jpg.tobytes(),w,h,self.origen,self.fuente)


def guardar_descubrimiento(trabajo: TrabajoDescubrimiento):
    """Primero guarda en disco; MySQL nunca bloquea el reconocimiento."""
    from services.cola_local import guardar_local
    return guardar_local(trabajo)


class ColaDescubrimientos:
    """Escritura y respuestas fuera de la UI. No arrastra un video lento con MySQL."""
    def __init__(self, guardar=guardar_descubrimiento):
        self.guardar=guardar
        self.pendientes=queue.Queue(maxsize=10)
        self.respuestas=queue.Queue(maxsize=20)
        self.cerrando=threading.Event()
        self.hilo=threading.Thread(target=self._trabajador,daemon=True,name='ObreVisionDescubrimientos')
        self.hilo.start()

    def enviar(self, trabajo):
        if self.cerrando.is_set():return False
        try:self.pendientes.put_nowait(trabajo);return True
        except queue.Full:return False

    def leer(self):
        out=[]
        while True:
            try:out.append(self.respuestas.get_nowait())
            except queue.Empty:return out

    def _trabajador(self):
        while not self.cerrando.is_set() or not self.pendientes.empty():
            try:trabajo=self.pendientes.get(timeout=.2)
            except queue.Empty:continue
            try:
                listo=trabajo.preparar() if isinstance(trabajo,TrabajoCapturaPendiente) else trabajo
                resultado=self.guardar(listo)
            except Exception as exc:resultado={'ok':False,'motivo':'Error en la cola de registro.'}
            if resultado.get('icono'):
                try:
                    import cv2
                    import numpy as np
                    icono=cv2.imdecode(np.frombuffer(resultado['icono'],dtype=np.uint8),cv2.IMREAD_UNCHANGED)
                    if icono is not None:
                        h,w=icono.shape[:2];factor=min(1.,96/max(h,w))
                        if factor<1:icono=cv2.resize(icono,(max(1,round(w*factor)),max(1,round(h*factor))),interpolation=cv2.INTER_AREA)
                        resultado['icono_preparado']=icono
                except Exception:pass
            resultado['bbox']=trabajo.bbox
            try:self.respuestas.put_nowait(resultado)
            except queue.Full:pass
            self.pendientes.task_done()

    def cerrar(self, timeout=10):
        self.cerrando.set()
        if threading.current_thread() is not self.hilo:self.hilo.join(timeout=timeout)
