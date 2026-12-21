"""Estimación ligera de movimiento para orientar la mira en videos de contingencia.

No produce especies ni eventos; únicamente dirige la mira. La confirmación
siempre requiere detecciones YOLO independientes.
"""
from __future__ import annotations

import cv2
import numpy as np


class EstimadorMovimiento:
    def __init__(self):
        self.anterior=None
        self.n=0
        self.ultimo=None

    def reiniciar(self):
        self.anterior=None;self.n=0;self.ultimo=None

    def actualizar(self,frame):
        self.n+=1
        if self.n%3!=0:return self.ultimo
        alto,ancho=frame.shape[:2]
        escala=min(1.,400/max(1,ancho))
        pequeno=cv2.resize(frame,(max(1,int(ancho*escala)),max(1,int(alto*escala))))
        gris=cv2.GaussianBlur(cv2.cvtColor(pequeno,cv2.COLOR_BGR2GRAY),(11,11),0)
        if self.anterior is None or self.anterior.shape!=gris.shape:
            self.anterior=gris;return None
        diferencia=cv2.absdiff(gris,self.anterior)
        self.anterior=gris
        mascara=cv2.threshold(diferencia,22,255,cv2.THRESH_BINARY)[1]
        mascara=cv2.morphologyEx(mascara,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        contornos,_=cv2.findContours(mascara,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        candid=[]
        for c in contornos:
            a=cv2.contourArea(c)
            if a<45 or a>gris.size*.24:continue
            x,y,w,h=cv2.boundingRect(c)
            if w<5 or h<5:continue
            cx=(x+w/2)/escala;cy=(y+h/2)/escala
            d=((cx-ancho/2)**2+(cy-alto/2)**2)**.5
            candid.append((a/(1+d/max(1,ancho)*.6),cx,cy))
        if candid:
            _,x,y=max(candid)
            self.ultimo=(x,y)
        else:
            self.ultimo=None
        return self.ultimo
