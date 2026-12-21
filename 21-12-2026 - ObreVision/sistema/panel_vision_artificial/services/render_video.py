"""Preparación de fotogramas fuera de Tk: un buzón reemplazable, sin colas antiguas."""
from __future__ import annotations
import os
import threading
import time
import cv2
from services.escaneo_aves import EstadoEscaneo

MAX_CAJA_ESPECIE = 4
# Ancho máximo del video dibujado en pantalla (0 = ocupa todo el visor). Convertir y mostrar cada
# cuadro en Tk cuesta según los píxeles; en la Jetson limitarlo aligera el visor.
try: MAX_ANCHO_VISOR = max(0, int(os.getenv('IA_UI_MAX_ANCHO', '0') or 0))
except ValueError: MAX_ANCHO_VISOR = 0

def mejores_visibles(lista, area=None, limite=MAX_CAJA_ESPECIE):
    grupos = {}
    for r in lista:
        x1,y1,x2,y2 = r['caja']
        if area is not None:
            a,b,c,d = area
            if x2 <= a or y2 <= b or x1 >= c or y1 >= d:
                continue
        grupos.setdefault(r['codigo'], []).append(r)
    return [r for grupo in grupos.values() for r in sorted(grupo,
            key=lambda r:(-float(r.get('confianza',0)),r['id']))[:limite]]


# Un color por especie (BGR), estable entre cuadros: ayuda a distinguir varias especies a la vez.
_COLORES = [(65,204,235),(120,220,90),(235,150,70),(200,120,235),(80,170,255),(230,215,95),(160,240,200),(110,140,250)]

def _color(codigo):
    return _COLORES[sum(map(ord,str(codigo))) % len(_COLORES)]


def _sin_tildes(texto):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD',str(texto)) if not unicodedata.combining(c))


def preparar(frame, estado, geometria, canvas, modo, cursor=False, arrastrando=False):
    """Dibuja a resolución de pantalla. modo: 'mira' (recuadro central) o 'libre'.

    Las coordenadas de las cajas vienen en píxeles del video original.
    """
    from services.motor_monitoreo_ia import NOMBRES_ESPECIES
    x1,y1,x2,y2,_,_=geometria
    alto,ancho=frame.shape[:2]
    cw,ch=canvas
    # El área visible (x1..x2, y1..y2) ya viene recortada con la forma de la pantalla: llena todo.
    vw,vh=max(1,x2-x1),max(1,y2-y1)
    ratio=min(cw/vw,ch/vh)
    if MAX_ANCHO_VISOR and vw*ratio>MAX_ANCHO_VISOR: ratio=MAX_ANCHO_VISOR/vw
    w,h=max(1,round(vw*ratio)),max(1,round(vh*ratio))
    recorte=frame[y1:y2,x1:x2]
    visual=cv2.resize(recorte,(w,h),interpolation=cv2.INTER_LINEAR)
    sx,sy=w/(x2-x1),h/(y2-y1)
    grosor=max(2,round(min(w,h)/420))
    def caja(b):
        return tuple(round((v-(x1 if i%2==0 else y1))*(sx if i%2==0 else sy)) for i,v in enumerate(b))
    def label(texto,x,y,color,escala=None):
        texto=_sin_tildes(texto)
        scale=escala or max(.46,min(.8,h/1000)); font=cv2.FONT_HERSHEY_SIMPLEX
        (tw,th),base=cv2.getTextSize(texto,font,scale,1)
        x=max(0,min(w-tw-12,x)); y=max(th+8,min(h-6,y))
        cv2.rectangle(visual,(x,y-th-7),(min(w-1,x+tw+12),min(h-1,y+base+4)),color,-1,cv2.LINE_AA)
        cv2.putText(visual,texto,(x+6,y),font,scale,(250,255,252),1,cv2.LINE_AA)
    def oscuro(c):
        return tuple(int(v*.42) for v in c)
    pendientes=[r for r in estado.pendientes if not r.get('cooldown')]
    if modo=='mira':
        # Recuadro y mira discretos: solo esquinas finas y una cruz pequeña, semitransparentes.
        a,b,c,d=caja(estado.foco)
        capa=visual.copy()
        fino=max(1,grosor-1)
        tramo=max(16,min(c-a,d-b)//9)
        for p,q in (((a,b),(a+tramo,b)),((a,b),(a,b+tramo)),((c,b),(c-tramo,b)),((c,b),(c,b+tramo)),
                    ((a,d),(a+tramo,d)),((a,d),(a,d-tramo)),((c,d),(c-tramo,d)),((c,d),(c,d-tramo))):
            cv2.line(capa,p,q,(235,245,240),fino,cv2.LINE_AA)
        cx,cy=w//2,h//2
        r_mira=max(10,int(min(w,h)*.022))
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            cv2.line(capa,(cx+dx*r_mira//2,cy+dy*r_mira//2),(cx+dx*r_mira,cy+dy*r_mira),(235,245,240),fino,cv2.LINE_AA)
        cv2.addWeighted(capa,.38,visual,.62,0,visual)
        # El anillo central aparece solo mientras se escanea un ave.
        avance=max((r['progreso'] for r in pendientes),default=0.)
        if avance>0:
            cv2.ellipse(visual,(cx,cy),(r_mira,r_mira),-90,0,int(360*avance),(120,255,185),grosor,cv2.LINE_AA)
        # Cada ave en escaneo: anillo propio que se rellena en 1,2 s.
        for r in pendientes:
            a,b,c,d=caja(r['caja']); px,py=(a+c)//2,(b+d)//2
            radio=max(18,min(int(min(w,h)*.18),int(max(c-a,d-b)*.6)))
            capa=visual.copy()
            cv2.circle(capa,(px,py),radio,(45,85,70),grosor,cv2.LINE_AA)
            cv2.addWeighted(capa,.5,visual,.5,0,visual)
            cv2.ellipse(visual,(px,py),(radio,radio),-90,0,int(360*r['progreso']),(120,255,185),grosor+1,cv2.LINE_AA)
    for r in estado.confirmados:
        a,b,c,d=caja(r['caja']); a,b,c,d=max(0,a),max(0,b),min(w-1,c),min(h-1,d)
        if c<=a or d<=b: continue
        color=_color(r['codigo'])
        cv2.rectangle(visual,(a,b),(c,d),color,grosor+1,cv2.LINE_AA)
        nombre=NOMBRES_ESPECIES.get(r['codigo'],r['codigo'].replace('_',' ').capitalize())
        if modo=='mira' and r.get('restante') is not None:
            texto=f"{nombre}  {int(r['restante']+.99)} s"
        else:
            texto=f"{nombre}  {float(r.get('confianza',0))*100:.0f}%"
        label(texto,a,b-6,oscuro(color))
    rgb=cv2.cvtColor(visual,cv2.COLOR_BGR2RGB)
    ppm=f'P6\n{w} {h}\n255\n'.encode('ascii')+rgb.tobytes()
    return ppm, ((cw-w)//2,(ch-h)//2,w,h,ancho,alto)

class RenderVideo:
    def __init__(self):
        self._cond=threading.Condition();self._entrada=None;self._salida=None;self._stop=False
        self._hilo=threading.Thread(target=self._trabajar,name='ObreVisionRender',daemon=True);self._hilo.start()
    def enviar(self,seq,*args):
        with self._cond:
            if not self._stop:self._entrada=(seq,args);self._cond.notify()
    def recibir(self):
        with self._cond:
            resultado,self._salida=self._salida,None
            return resultado
    def _trabajar(self):
        while True:
            with self._cond:
                self._cond.wait_for(lambda:self._stop or self._entrada is not None)
                if self._stop:return
                seq,args=self._entrada;self._entrada=None
            try: resultado=(seq,preparar(*args),None)
            except Exception as exc:resultado=(seq,None,str(exc))
            with self._cond:
                if not self._stop:self._salida=resultado
    def cerrar(self):
        with self._cond:self._stop=True;self._entrada=None;self._salida=None;self._cond.notify_all()
        self._hilo.join(timeout=.3)
