"""Estado de escaneo visual: seguimientos por individuo y cooldown por especie.

No importa Tkinter, OpenCV ni MySQL. Los tiempos son segundos monotónicos reales,
no tiempos del archivo MP4. Una detección de YOLO NO equivale a una identificación
verificada; se espera 1,5 s de presencia estable y >=2 inferencias YOLO distintas.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field


def _number_env(name: str, fallback: float, lo: float, hi: float) -> float:
    try:
        value = float(os.environ.get(name, fallback))
        return min(hi, max(lo, value)) if math.isfinite(value) else fallback
    except (TypeError, ValueError):
        return fallback


ESCANEO_SEGUNDOS = _number_env('IA_SCAN_SECONDS', 1.5, 0.8, 10.0)
SEGUIMIENTO_SEGUNDOS = _number_env('IA_BOX_SECONDS', 30.0, 5.0, 90.0)
COOLDOWN_ESPECIE_SEGUNDOS = _number_env('IA_COOLDOWN_SECONDS', 60.0, 15.0, 600.0)
PERDIDA_SEGUNDOS = 0.75


def centro(bbox):
    x1, y1, x2, y2 = bbox
    return ((x1+x2)/2, (y1+y2)/2)


def _area(b):
    return max(0, b[2]-b[0])*max(0,b[3]-b[1])


def _iou(a,b):
    x1,y1=max(a[0],b[0]),max(a[1],b[1])
    x2,y2=min(a[2],b[2]),min(a[3],b[3])
    inter=max(0,x2-x1)*max(0,y2-y1)
    return inter/max(1,_area(a)+_area(b)-inter)


def _similar(a, b):
    if _iou(a,b) >= .10: return True
    x1,y1=centro(a); x2,y2=centro(b)
    d=math.hypot(x1-x2,y1-y2)
    da=math.sqrt(max(1,_area(a))); db=math.sqrt(max(1,_area(b)))
    return d < max(24.0, .42*(da+db))


@dataclass
class RastroAve:
    id: int
    codigo: str
    caja: tuple
    confianza: float
    visto_en: float
    iniciado_en: float | None = None
    fuera_desde: float | None = None
    inferencias: int = 0
    suma_confianza: float = 0.0
    confianza_maxima: float = 0.0
    confirmado_en: float | None = None

    def confianza_media(self):
        return self.suma_confianza/max(1,self.inferencias)


@dataclass
class EstadoEscaneo:
    foco: tuple
    pendientes: list = field(default_factory=list)
    confirmados: list = field(default_factory=list)
    descubrimientos: list = field(default_factory=list)
    objetivo: int | None = None


class EscanerAves:
    def __init__(self, modo_local=False, scan_seconds=ESCANEO_SEGUNDOS,
                 box_seconds=SEGUIMIENTO_SEGUNDOS, cooldown_seconds=COOLDOWN_ESPECIE_SEGUNDOS):
        self.modo_local = bool(modo_local)
        self.scan_seconds = float(scan_seconds)
        self.box_seconds = float(box_seconds)
        self.cooldown_seconds = float(cooldown_seconds)
        self.rastros: dict[int,RastroAve] = {}
        self.enfriamiento: dict[str,float] = {}
        self.siguiente_id = 1
        self.foco_centro = None
        self.anterior_t = None
        self.inferencia_previa = None
        self._epoch = None

    def _nuevo(self, codigo, confianza, caja, ahora):
        r=RastroAve(self.siguiente_id, codigo, tuple(caja), float(confianza), ahora)
        self.rastros[r.id]=r
        self.siguiente_id+=1
        return r

    def _asociar(self, detecciones, ahora):
        usados=set(); activos=[]
        for codigo, confianza, caja in sorted(detecciones, key=lambda d: d[1], reverse=True):
            caja=tuple(map(int,caja))
            if _area(caja)<80:continue
            candidatos=[]
            for r in self.rastros.values():
                if r.id in usados or r.codigo!=codigo or ahora-r.visto_en>PERDIDA_SEGUNDOS:continue
                if _similar(r.caja,caja):
                    candidatos.append(((_iou(r.caja,caja)*4)-math.dist(centro(r.caja),centro(caja))/10000,r))
            r=max(candidatos,key=lambda it:it[0])[1] if candidatos else self._nuevo(codigo,confianza,caja,ahora)
            r.caja=caja;r.confianza=float(confianza);r.visto_en=ahora
            usados.add(r.id);activos.append(r)
        return activos

    def actualizar(self, ahora, ancho, alto, detecciones, inferencia=None,
                   centro_movimiento=None, epoch=0):
        """inferencia: (seq, segundos_monotonic, lista de (codigo,confianza,caja)).
        Rastro óptico sirve para seguir posiciones; >=2 YOLO nuevos sostienen identidad.
        """
        ahora=float(ahora);ancho=int(ancho);alto=int(alto)
        if self._epoch is not None and epoch!=self._epoch:
            self.rastros.clear();self.foco_centro=None;self.inferencia_previa=None
        self._epoch=epoch
        for ident,r in list(self.rastros.items()):
            if r.confirmado_en is not None and ahora-r.confirmado_en>self.box_seconds:
                self.rastros.pop(ident,None)
            elif r.confirmado_en is None and ahora-r.visto_en>max(2.,self.scan_seconds+1.):
                self.rastros.pop(ident,None)
        activos=self._asociar(detecciones,ahora)
        # Evidencia de inferencias INDEPENDIENTES, nunca contar 50 veces una sola predicción.
        if inferencia is not None:
            seq, marca, raw=inferencia
            if seq!=self.inferencia_previa and 0<=ahora-float(marca)<=.8:
                self.inferencia_previa=seq
                usados=set()
                for codigo, conf, caja in sorted(raw,key=lambda d:d[1],reverse=True):
                    candid=[r for r in activos if r.id not in usados and r.codigo==codigo and _similar(r.caja,caja)]
                    if candid:
                        r=max(candid,key=lambda v:_iou(v.caja,caja))
                        r.inferencias+=1;r.suma_confianza+=float(conf)
                        r.confianza_maxima=max(r.confianza_maxima,float(conf));usados.add(r.id)
        if self.foco_centro is None:
            self.foco_centro=(ancho/2,alto/2)
        fcx,fcy=self.foco_centro
        # Selección de la primera ave próxima al centro; en MP4 la mira la sigue.
        posibles=[r for r in activos if r.confirmado_en is None and self.enfriamiento.get(r.codigo,0)<=ahora]
        opcion=min(posibles,key=lambda r:(math.dist(centro(r.caja),(ancho/2,alto/2)),r.id)) if posibles else None
        if self.modo_local:
            deseado=centro(opcion.caja) if opcion else centro_movimiento
            if deseado is None:deseado=(ancho/2,alto/2)
            dt=max(.016,min(.10,ahora-(self.anterior_t if self.anterior_t is not None else ahora-.016)))
            paso=min(.23,max(.04,dt*2.7))
            fcx+=(deseado[0]-fcx)*paso;fcy+=(deseado[1]-fcy)*paso
        else:
            fcx,fcy=ancho/2,alto/2
        self.foco_centro=(fcx,fcy);self.anterior_t=ahora
        fw=max(145,int(ancho*.38));fh=max(120,int(alto*.39))
        x1=max(0,int(fcx-fw/2));x2=min(ancho,int(fcx+fw/2))
        y1=max(0,int(fcy-fh/2));y2=min(alto,int(fcy+fh/2))
        foco=(x1,y1,x2,y2)
        pendientes=[];seguimientos=[];descubrimientos=[]
        for r in sorted(activos,key=lambda t:(math.dist(centro(t.caja),(ancho/2,alto/2)),t.id)):
            if r.confirmado_en is not None:
                if ahora-r.confirmado_en<=self.box_seconds:
                    seguimientos.append({'id':r.id,'codigo':r.codigo,'caja':r.caja,
                        'confianza':r.confianza,'restante':max(0,self.box_seconds-(ahora-r.confirmado_en))})
                continue
            cx,cy=centro(r.caja)
            dentro=x1<=cx<=x2 and y1<=cy<=y2
            if self.enfriamiento.get(r.codigo,0)>ahora:
                r.iniciado_en=None;continue
            if dentro:
                if r.iniciado_en is None:r.iniciado_en=ahora
                r.fuera_desde=None
            else:
                if r.fuera_desde is None:r.fuera_desde=ahora
                if ahora-r.fuera_desde>.22:r.iniciado_en=None
            if r.iniciado_en is not None and dentro:
                transcurrido=max(0,ahora-r.iniciado_en)
                progreso=min(.99,transcurrido/self.scan_seconds)
                if transcurrido>=self.scan_seconds and r.inferencias>=2:
                    r.confirmado_en=ahora
                    self.enfriamiento[r.codigo]=ahora+self.cooldown_seconds
                    descubrimientos.append({'id':r.id,'codigo':r.codigo,'bbox':r.caja,
                        'confianza':r.confianza_maxima or r.confianza,
                        'confianza_promedio':r.confianza_media() if r.inferencias else r.confianza,
                        'cantidad_detectada':sum(1 for otro in activos if otro.codigo==r.codigo),
                        'evidencias_yolo':r.inferencias})
                    seguimientos.append({'id':r.id,'codigo':r.codigo,'caja':r.caja,
                        'confianza':r.confianza,'restante':self.box_seconds})
                    continue
                pendientes.append({'id':r.id,'codigo':r.codigo,'caja':r.caja,
                    'progreso':progreso,'evidencias_yolo':r.inferencias,
                    'prioritario':r is opcion})
        objetivo=opcion.id if opcion else None
        return EstadoEscaneo(foco,pendientes,seguimientos,descubrimientos,objetivo)
