"""Seguimiento óptico ligero de recuadros YOLO, usando el MISMO flujo OpenCV.

Características LK agrupadas en una sola llamada por par de frames, sobre escala 640px.
El hilo lector es el único propietario. No modifica resultados YOLO ni datos SQL.
No intenta inventar cajas: descarta ante pérdida de puntos, desfase grande o
falta de confirmación durante un periodo breve.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import cv2
import numpy as np


def _env_int(nombre, defecto, minimo, maximo):
    try:
        return max(minimo, min(maximo, int(os.environ.get(nombre, defecto))))
    except (ValueError, TypeError):
        return defecto


ANCHO_FLUJO = _env_int('OBREVISION_OPTICAL_WIDTH', 640, 320, 960)
CADUCIDAD_MS = _env_int('OBREVISION_TRACK_TTL_MS', 600, 200, 1100)
MAX_LAG_RESULT_MS = _env_int('OBREVISION_RESULT_MAX_AGE_MS', 450, 150, 900)


@dataclass
class _Rastro:
    codigo: str
    confianza: float
    bbox: np.ndarray  # coordenadas originales en flotantes
    puntos: np.ndarray  # puntos LK Nx1x2 en imagen reducida
    confirmado: float  # reloj monotonic en segundos del FOTOGRAMA confirmado
    fallos: int = 0


class SeguimientoOptico:
    def __init__(self, ancho_origen, alto_origen):
        self.escala = min(1.0, ANCHO_FLUJO / max(1, int(ancho_origen)))
        self.ancho = int(ancho_origen)
        self.alto = int(alto_origen)
        self.ancho_gris = max(1, round(self.ancho * self.escala))
        self.alto_gris = max(1, round(self.alto * self.escala))
        self.prev = None
        self.rastros: list[_Rastro] = []
        self.lost = 0

    def gris(self, frame):
        if self.escala < 0.999:
            frame = cv2.resize(frame, (self.ancho_gris, self.alto_gris), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    def reiniciar(self):
        self.prev = None
        self.rastros = []

    def _puntos(self, gris, bbox):
        x1, y1, x2, y2 = np.asarray(bbox, dtype=float) * self.escala
        # Centrarse en el interior del animal para no seguir el fondo exterior.
        cx, cy = (x1+x2)/2, (y1+y2)/2
        w, h = max(4, x2-x1), max(4, y2-y1)
        ax = max(0, int(cx - w*.39)); bx = min(self.ancho_gris, int(cx + w*.39))
        ay = max(0, int(cy - h*.39)); by = min(self.alto_gris, int(cy + h*.39))
        if bx-ax < 5 or by-ay < 5:
            return np.empty((0,1,2), dtype=np.float32)
        roi = gris[ay:by,ax:bx]
        try:
            puntos = cv2.goodFeaturesToTrack(roi, maxCorners=12,
                                             qualityLevel=.012, minDistance=4, blockSize=5)
        except cv2.error:
            puntos = None
        return puntos + np.array([ax,ay],dtype=np.float32) if puntos is not None else np.empty((0,1,2), dtype=np.float32)

    @staticmethod
    def _desplazar_lote(gris_inicial, gris_final, grupos):
        salida=[None]*len(grupos)
        validos=[(i,p) for i,p in enumerate(grupos) if len(p)>=3]
        if not validos:return salida
        puntos=np.concatenate([p for _,p in validos],axis=0)
        try:
            nuevas,st,_=cv2.calcOpticalFlowPyrLK(gris_inicial,gris_final,puntos,None,
                winSize=(19,19),maxLevel=3,
                criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,15,.035))
        except cv2.error:return salida
        if nuevas is None or st is None:return salida
        offset=0
        for i,p in validos:
            fin=offset+len(p);ok=st[offset:fin].reshape(-1).astype(bool)
            n=nuevas[offset:fin][ok];offset=fin
            if len(n)<3:continue
            delta=(n-p[ok]).reshape(-1,2);med=np.median(delta,axis=0)
            errores=np.linalg.norm(delta-med,axis=1)
            robustos=errores<=max(2.,np.percentile(errores,65))
            if robustos.sum()<3:continue
            med=np.median(delta[robustos],axis=0)
            if np.isfinite(med).all():salida[i]=(float(med[0]),float(med[1]),n[robustos].reshape(-1,1,2))
        return salida

    @staticmethod
    def _desplazar(gris_inicial,gris_final,puntos):
        return SeguimientoOptico._desplazar_lote(gris_inicial,gris_final,[puntos])[0]

    def confirmar(self, detecciones, gris_muestra, gris_actual, tiempo_muestra, tiempo_ahora):
        """Añade cajas de una inferencia completada, alineándolas al frame actual.

        Descartar si el resultado ya es viejo o no puede seguirse hasta ahora.
        Las inferencias vacías no revalidan un rastro sin un nuevo YOLO positivo.
        """
        antiguedad = (tiempo_ahora - tiempo_muestra) * 1000
        if antiguedad < -30 or antiguedad > MAX_LAG_RESULT_MS:
            return False
        nuevos = []
        # El límite de cuatro es exclusivamente visual y se aplica después del
        # zoom. No descartar candidatos de otras regiones o especies aquí.
        candidatos=[(c,float(f),np.asarray(b,dtype=np.float32)) for c,f,b in detecciones]
        puntos=[self._puntos(gris_muestra,b) for _,_,b in candidatos]
        alinear=gris_muestra is not gris_actual and antiguedad>22
        avances=self._desplazar_lote(gris_muestra,gris_actual,puntos) if alinear else [None]*len(puntos)
        for (codigo,confianza,bbox),p,avance in zip(candidatos,puntos,avances):
            if alinear:
                if avance is None:continue
                dx,dy,p=avance;dx/=self.escala;dy/=self.escala
                if abs(dx)>self.ancho*.22 or abs(dy)>self.alto*.22:continue
                bbox+=np.array([dx,dy,dx,dy],dtype=np.float32)
            if len(p)<3:continue
            nuevos.append(_Rastro(str(codigo),confianza,bbox,p,tiempo_muestra))
        if nuevos:
            self.rastros = nuevos
        elif not detecciones:
            # YOLO no ve nada: no dejar cajas viejas durante segundos.
            for r in self.rastros:
                r.fallos += 1
        return True

    def avanzar(self, gris_actual, tiempo_ahora):
        if self.prev is None or self.prev.shape != gris_actual.shape:
            self.prev = gris_actual
            return ()
        activos = []
        vigentes=[r for r in self.rastros if (tiempo_ahora-r.confirmado)*1000<=CADUCIDAD_MS and r.fallos<3]
        avances=self._desplazar_lote(self.prev,gris_actual,[r.puntos for r in vigentes])
        for r,avance in zip(vigentes,avances):
            if avance is None:
                r.fallos += 1
                if r.fallos < 2:
                    activos.append(r)
                continue
            dx, dy, r.puntos = avance
            dx /= self.escala; dy /= self.escala
            # rechazo de falsos saltos bruscos
            if abs(dx) > self.ancho*.09 or abs(dy) > self.alto*.09:
                continue
            r.bbox += np.array([dx, dy, dx, dy], dtype=np.float32)
            x1,y1,x2,y2 = r.bbox
            w,h = x2-x1,y2-y1
            if w <= 2 or h <= 2 or x2 < 0 or y2 < 0 or x1 > self.ancho or y1 > self.alto:
                continue
            r.fallos = 0
            activos.append(r)
        self.prev = gris_actual
        self.rastros = activos
        return self.ver(tiempo_ahora)

    def ver(self, tiempo_ahora):
        salida = []
        for r in self.rastros:
            if (tiempo_ahora-r.confirmado)*1000 > CADUCIDAD_MS or r.fallos>=2:
                continue
            x1,y1,x2,y2 = map(float,r.bbox)
            coords = (max(0,int(x1)), max(0,int(y1)), min(self.ancho-1,int(x2)), min(self.alto-1,int(y2)))
            if coords[2]>coords[0] and coords[3]>coords[1]:
                salida.append((r.codigo,r.confianza,coords))
        return tuple(salida)
