"""Seguimiento ligero para dibujar cajas sin parpadeos entre análisis de YOLO.

No sustituye el detector: solo mantiene temporalmente objetos CONFIRMADOS por
YOLO y predice desplazamientos pequeños usando detecciones consecutivas.
Las cajas persistidas en MySQL son siempre las originales de YOLO.

Todas las operaciones deben realizarse bajo el lock del motor. No utiliza
OpenCV, no decodifica vídeo, no ejecuta inferencia y no crea hilos.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import hypot


@dataclass
class _Rastro:
    codigo: str
    confianza: float
    caja: tuple
    visto_ms: float
    vx: float = 0.0  # píxeles de imagen por milisegundo
    vy: float = 0.0


class SeguimientoVisual:
    def __init__(self, persistencia_ms=1450, prediccion_ms=140):
        self.persistencia_ms = max(250, int(persistencia_ms))
        self.prediccion_ms = max(0, int(prediccion_ms))
        self._rastros: list[_Rastro] = []
        self._ultimo_ms = None

    def reiniciar(self):
        self._rastros.clear()
        self._ultimo_ms = None

    @staticmethod
    def _centro(caja):
        return (caja[0]+caja[2])/2, (caja[1]+caja[3])/2

    @staticmethod
    def _dim(caja):
        return max(1, caja[2]-caja[0]), max(1, caja[3]-caja[1])

    def actualizar(self, objetos, tiempo_ms):
        """Actualiza rastros con las cajas REALES de una inferencia terminada.

        La llamada con objetos vacíos NO borra instantáneamente los rastros:
        tolera algunos fotogramas sin detección para evitar parpadeos.
        """
        if tiempo_ms is None:
            return
        tiempo_ms = float(tiempo_ms)
        if self._ultimo_ms is not None and tiempo_ms < self._ultimo_ms - 100:
            self.reiniciar()  # VLC rebobina: no conservar cajas del ciclo anterior
        if self._ultimo_ms is not None and tiempo_ms < self._ultimo_ms:
            return  # resultado viejo fuera de orden
        self._ultimo_ms = tiempo_ms
        self._rastros = [r for r in self._rastros if tiempo_ms - r.visto_ms <= self.persistencia_ms]
        nuevos = []
        usados = set()
        for codigo, confianza, caja in objetos:
            if not caja or len(caja) != 4:
                continue
            caja = tuple(float(v) for v in caja)
            cx, cy = self._centro(caja)
            w, h = self._dim(caja)
            candidatos = []
            for i, r in enumerate(self._rastros):
                if i in usados or r.codigo != codigo:
                    continue
                rw, rh = self._dim(r.caja)
                ratio_area = (w*h)/(rw*rh)
                if not 0.25 <= ratio_area <= 4.0:
                    continue
                delta = max(0.0, tiempo_ms - r.visto_ms)
                rcx, rcy = self._centro(r.caja)
                adelantado = min(delta, self.prediccion_ms)
                px = rcx + r.vx * adelantado
                py = rcy + r.vy * adelantado
                distancia = hypot(cx-px, cy-py)
                umbral = max(48.0, 1.35 * max(w, h, rw, rh))
                if distancia <= umbral:
                    candidatos.append((distancia / umbral, i))
            if candidatos:
                _, i = min(candidatos)
                usados.add(i)
                r = self._rastros[i]
                dt = max(1.0, tiempo_ms - r.visto_ms)
                pcx, pcy = self._centro(r.caja)
                # Suavización tenue: seguir la detección, no dejarse atrás.
                r.vx = 0.45*r.vx + 0.55*((cx-pcx)/dt)
                r.vy = 0.45*r.vy + 0.55*((cy-pcy)/dt)
                r.vx = max(-1.8, min(1.8, r.vx))
                r.vy = max(-1.8, min(1.8, r.vy))
                r.caja = caja
                r.confianza = float(confianza)
                r.visto_ms = tiempo_ms
            else:
                nuevos.append(_Rastro(str(codigo), float(confianza), caja, tiempo_ms))
        self._rastros.extend(nuevos)
        # Limita el trabajo y la superposición en escenas con muchas aves.
        self._rastros.sort(key=lambda r: r.visto_ms, reverse=True)
        del self._rastros[32:]

    def dibujar(self, tiempo_ms, ancho, alto):
        """Devuelve cajas interpoladas: no modifica las detecciones de origen."""
        if tiempo_ms is None or self._ultimo_ms is None:
            return ()
        tiempo_ms = float(tiempo_ms)
        if tiempo_ms < self._ultimo_ms - 80:  # salto al inicio / rebobinado
            self.reiniciar()
            return ()
        ancho, alto = int(ancho), int(alto)
        salida = []
        for r in self._rastros:
            edad = tiempo_ms - r.visto_ms
            if edad < -80 or edad > self.persistencia_ms:
                continue
            x1, y1, x2, y2 = r.caja
            w, h = self._dim(r.caja)
            # Predicción SOLO al comienzo del hueco entre inferencias.
            # Nunca mover la caja indefinidamente con una velocidad antigua.
            adelanto = max(0.0, min(edad, self.prediccion_ms))
            dx = max(-w*.35, min(w*.35, r.vx*adelanto))
            dy = max(-h*.35, min(h*.35, r.vy*adelanto))
            dx = max(-x1, min(ancho-x2, dx))
            dy = max(-y1, min(alto-y2, dy))
            if x2 <= x1 or y2 <= y1:
                continue
            salida.append((r.codigo, r.confianza,
                           (round(x1+dx), round(y1+dy), round(x2+dx), round(y2+dy))))
        return tuple(salida)
