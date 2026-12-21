"""Los dos modos de detección del visor (cámara DVR/NVR/IP o teléfono/webcam).

1. ``EscanerMira`` — mira al centro con un recuadro de escaneo fijo. La cámara se mueve a mano
   (no con el mouse). Un ave que permanece dentro del recuadro se escanea durante 1,2 s (el
   anillo se rellena); al confirmarse, su especie queda «descubierta»: TODAS las aves de esa
   especie, dentro o fuera del recuadro, llevan su caja durante el tiempo de enfriamiento
   (40 s). Pasado ese tiempo se puede volver a escanear. Varias especies pueden escanearse y
   tener su caja a la vez, cada una con su propio reloj. Sin límite de aves por especie.

   Solo llevan caja las aves con confianza ≥ 75 % (``IA_CONF_CAJA``), en toda la pantalla; una
   vez mostrada, la caja se mantiene mientras no baje de 70 % (sin parpadeo). Un ave de una
   especie ya capturada que pasa por el recuadro no se vuelve a escanear.

2. ``EscanerLibre`` — detección libre y múltiple: sin recuadro limitador, todas las especies
   que el modelo reconoce con buena confianza llevan su caja. Cada especie se anuncia como
   «descubierta» como máximo una vez cada 40 s.

No importa Tkinter, OpenCV ni MySQL. Los tiempos son segundos monotónicos.
"""
from __future__ import annotations

import math
import os

from services.escaneo_aves import (
    EscanerAves, EstadoEscaneo, centro, _similar, _iou,
)


def _num(nombre, defecto, lo, hi):
    try:
        v = float(os.getenv(nombre, defecto))
        return min(hi, max(lo, v)) if math.isfinite(v) else defecto
    except (TypeError, ValueError):
        return defecto


ESCANEO_MIRA_SEGUNDOS = _num('IA_MIRA_SEGUNDOS', 1.2, 0.5, 5.0)
ENFRIAMIENTO_SEGUNDOS = _num('IA_ENFRIAMIENTO', 40.0, 10.0, 600.0)
ZONA_ANCHO = _num('IA_ZONA_ANCHO', 0.40, 0.15, 0.9)      # fracción del ancho del video
ZONA_ALTO = _num('IA_ZONA_ALTO', 0.46, 0.15, 0.9)        # fracción del alto del video
CONF_INICIO = _num('IA_CONF_INICIO', 0.62, 0.3, 0.95)    # confianza para empezar a escanear
CONF_CONFIRMAR = _num('IA_CONF_CONFIRMAR', 0.70, 0.3, 0.98)  # confianza media para confirmar
CONF_CAJA = _num('IA_CONF_CAJA', 0.75, 0.3, 0.98)        # caja de una especie ya capturada (modo mira)
CONF_LIBRE = _num('IA_CONF_LIBRE', 0.75, 0.3, 0.98)       # «buena especie» en el modo libre
HISTERESIS = 0.05                                         # una caja ya visible se sostiene hasta 5 puntos menos
SALIDA_TOLERADA = 0.30     # un ave que sale del recuadro por menos de esto no pierde su escaneo


def zona_mira(ancho, alto):
    w, h = ancho * ZONA_ANCHO, alto * ZONA_ALTO
    cx, cy = ancho / 2.0, alto / 2.0
    return (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))


class _Base(EscanerAves):
    def __init__(self, **kwargs):
        super().__init__(modo_local=False, box_seconds=ENFRIAMIENTO_SEGUNDOS,
                         cooldown_seconds=ENFRIAMIENTO_SEGUNDOS, **kwargs)
        self.evidencia_reciente: dict[int, float] = {}
        self.especies: dict[str, float] = {}       # especie -> instante de su descubrimiento

    def _preparar(self, ahora, detecciones, inferencia, epoch):
        if self._epoch is not None and self._epoch != epoch:
            # Cambio de fuente (cámara ↔ respaldo): las cajas viejas no valen; el enfriamiento sí.
            self.rastros.clear()
            self.inferencia_previa = None
            self.evidencia_reciente.clear()
        self._epoch = epoch
        self.especies = {k: t for k, t in self.especies.items() if ahora - t < self.cooldown_seconds}
        for ident, r in list(self.rastros.items()):
            if ahora - r.visto_en > max(2.0, self.scan_seconds + 1.0):
                self.rastros.pop(ident, None)
                self.evidencia_reciente.pop(ident, None)
        activos = self._asociar(detecciones, ahora)
        # Cada resultado de YOLO cuenta una sola vez (no 60 veces por dibujarse 60 veces).
        if inferencia is not None:
            seq, marca, crudas = inferencia
            if seq != self.inferencia_previa and 0 <= ahora - float(marca) <= .8:
                self.inferencia_previa = seq
                usados = set()
                for codigo, conf, caja in sorted(crudas, key=lambda d: d[1], reverse=True):
                    opciones = [r for r in activos if r.id not in usados and r.codigo == codigo
                                and _similar(r.caja, caja)]
                    if not opciones:
                        continue
                    r = max(opciones, key=lambda v: _iou(v.caja, caja))
                    r.inferencias += 1
                    r.suma_confianza += float(conf)
                    r.confianza_maxima = max(r.confianza_maxima, float(conf))
                    self.evidencia_reciente[r.id] = ahora
                    usados.add(r.id)
        return activos

    @staticmethod
    def _visible(r, umbral):
        """Caja si la confianza llega al umbral; si ya se mostraba, se sostiene hasta 5 puntos menos."""
        ver = r.confianza >= umbral or (getattr(r, 'mostrada', False) and r.confianza >= umbral - HISTERESIS)
        r.mostrada = ver
        return ver

    def _caja(self, r, ahora):
        inicio = self.especies.get(r.codigo)
        restante = max(0.0, self.cooldown_seconds - (ahora - inicio)) if inicio is not None else None
        return {'id': r.id, 'codigo': r.codigo, 'caja': r.caja, 'confianza': r.confianza,
                'restante': restante}

    @staticmethod
    def _evento(mejor, grupo):
        return {'id': mejor.id, 'codigo': mejor.codigo, 'bbox': mejor.caja,
                'bboxes_grupo': [r.caja for r in grupo],
                'confianza': mejor.confianza_maxima or mejor.confianza,
                'confianza_promedio': mejor.confianza_media() if mejor.inferencias else mejor.confianza,
                'cantidad_detectada': len(grupo), 'evidencias_yolo': mejor.inferencias}


class EscanerMira(_Base):
    """Mira central + recuadro de escaneo. Ver la descripción del módulo."""

    def __init__(self, scan_seconds=ESCANEO_MIRA_SEGUNDOS, **kwargs):
        super().__init__(scan_seconds=scan_seconds, **kwargs)
        self.min_evidencias = 2

    def actualizar(self, ahora, ancho, alto, detecciones, inferencia=None, epoch=0, **_):
        ahora = float(ahora)
        ancho, alto = int(ancho), int(alto)
        activos = self._preparar(ahora, detecciones, inferencia, epoch)
        zona = zona_mira(ancho, alto)
        zx1, zy1, zx2, zy2 = zona
        pendientes, confirmados, descubrimientos = [], [], []
        por_especie: dict[str, list] = {}
        for r in activos:
            por_especie.setdefault(r.codigo, []).append(r)
        for codigo, grupo in por_especie.items():
            if codigo in self.especies:
                # Especie ya capturada: en el recuadro no pasa nada (no se vuelve a escanear); en toda
                # la pantalla, sus aves con ≥ 75 % llevan caja.
                confirmados.extend(self._caja(r, ahora) for r in grupo if self._visible(r, CONF_CAJA))
                for r in grupo:
                    r.iniciado_en = None
                continue
            listos = []
            for r in grupo:
                cx, cy = centro(r.caja)
                dentro = zx1 <= cx <= zx2 and zy1 <= cy <= zy2 and r.confianza >= CONF_INICIO
                if dentro:
                    r.fuera_desde = None
                    if r.iniciado_en is None:
                        r.iniciado_en = ahora
                        r.inferencias, r.suma_confianza, r.confianza_maxima = 0, 0.0, 0.0
                else:
                    if r.fuera_desde is None:
                        r.fuera_desde = ahora
                    if ahora - r.fuera_desde > SALIDA_TOLERADA:
                        r.iniciado_en = None
                if r.iniciado_en is None:
                    continue
                transcurrido = ahora - r.iniciado_en
                if (transcurrido >= self.scan_seconds and r.inferencias >= self.min_evidencias
                        and r.confianza_media() >= CONF_CONFIRMAR
                        and 0 <= ahora - self.evidencia_reciente.get(r.id, -1e9) <= 1.0):
                    listos.append(r)
                else:
                    pendientes.append({'id': r.id, 'codigo': codigo, 'caja': r.caja,
                                       'progreso': min(.99, transcurrido / self.scan_seconds),
                                       'evidencias_yolo': r.inferencias, 'prioritario': True,
                                       'confianza': r.confianza})
            if listos:
                mejor = max(listos, key=lambda v: (v.confianza_maxima, v.inferencias))
                self.especies[codigo] = ahora
                self.enfriamiento[codigo] = ahora + self.cooldown_seconds
                mejor.mostrada = True                      # el ave recién capturada siempre lleva su caja
                visibles = [r for r in grupo if r is mejor or self._visible(r, CONF_CAJA)]
                descubrimientos.append(self._evento(mejor, visibles))
                pendientes = [p for p in pendientes if p['codigo'] != codigo]
                for r in grupo:
                    r.iniciado_en = None
                    r.confirmado_en = ahora
                confirmados.extend(self._caja(r, ahora) for r in visibles)
        objetivo = max(pendientes, key=lambda p: p['progreso'])['id'] if pendientes else None
        return EstadoEscaneo(zona, pendientes, confirmados, descubrimientos, objetivo)


class EscanerLibre(_Base):
    """Detección libre y múltiple: cajas para todas las especies reconocidas, sin recuadro."""

    def __init__(self, **kwargs):
        super().__init__(scan_seconds=0.5, **kwargs)

    def actualizar(self, ahora, ancho, alto, detecciones, inferencia=None, epoch=0, **_):
        ahora = float(ahora)
        ancho, alto = int(ancho), int(alto)
        activos = self._preparar(ahora, detecciones, inferencia, epoch)
        confirmados, descubrimientos = [], []
        por_especie: dict[str, list] = {}
        for r in activos:
            # «Buena especie»: confianza suficiente y visto por al menos 2 inferencias distintas.
            if r.inferencias >= 2 and self._visible(r, CONF_LIBRE):
                por_especie.setdefault(r.codigo, []).append(r)
        for codigo, grupo in por_especie.items():
            if codigo not in self.especies:
                mejor = max(grupo, key=lambda v: (v.confianza_maxima, v.inferencias))
                self.especies[codigo] = ahora
                self.enfriamiento[codigo] = ahora + self.cooldown_seconds
                descubrimientos.append(self._evento(mejor, grupo))
            confirmados.extend(self._caja(r, ahora) for r in grupo)
        return EstadoEscaneo((0, 0, ancho, alto), [], confirmados, descubrimientos, None)
