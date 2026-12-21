"""Tarjetas locales HTML/CSS dentro de Tk; alternativa nativa sin dependencia extra."""
from __future__ import annotations
from collections import deque
from html import escape
from pathlib import Path
import tkinter as tk
import time


def documento_alerta(nombre, css):
    return ('<!doctype html><html><head><meta charset="utf-8"><style>'+css+
            '</style></head><body><div class="card"><div class="eyebrow">AVE DESCUBIERTA</div>'
            '<div class="title">'+escape(str(nombre))+'</div>'
            '<div class="sub">¡Ave desbloqueada!</div></div></body></html>')

class AlertasDescubrimiento:
    def __init__(self, padre, web):
        self.padre=padre;self.cola=deque(maxlen=16);self.activa=None;self.inicio=0
        self.frame=tk.Frame(padre,bg='#123b34',highlightbackground='#78e6b4',highlightthickness=1)
        self.icono=tk.Label(self.frame,bg='#123b34',fg='#91f0bc',text='✦',font=('Segoe UI',28,'bold'),width=3)
        self.icono.pack(side='left',padx=(12,4))
        self._photo=None;self.html=None;self._ultima_pos=None
        self.css=(Path(web)/'descubrimiento.css').read_text(encoding='utf-8')
        try:
            from tkinterweb import HtmlFrame
            self.html=HtmlFrame(self.frame, horizontal_scrollbar=False, vertical_scrollbar=False,
                                messages_enabled=False, javascript_enabled=False)
            self.html.pack(side='left',fill='both',expand=True)
            self.html.load_html(documento_alerta('',self.css))
        except Exception as exc:
            if self.html is not None:self.html.destroy()
            self.html=None
            print('[IA] Alertas nativas disponibles; HTML opcional:',type(exc).__name__)
        if self.html is None:self._nativa()

    def _nativa(self):
            cuerpo=tk.Frame(self.frame,bg='#123b34');cuerpo.pack(side='left',fill='both',expand=True,padx=8,pady=8)
            tk.Label(cuerpo,text='AVE DESCUBIERTA',fg='#91f0bc',bg='#123b34',font=('Segoe UI',10,'bold'),anchor='w').pack(fill='x')
            self.nombre=tk.Label(cuerpo,fg='#ffffff',bg='#123b34',font=('Segoe UI',17,'bold'),anchor='w',wraplength=265,justify='left')
            self.nombre.pack(fill='x')
            tk.Label(cuerpo,text='¡Ave desbloqueada!',fg='#c5e9db',bg='#123b34',font=('Segoe UI',10),anchor='w').pack(fill='x')

    def agregar(self,nombre,icono=None):
        self.cola.append((nombre,icono))

    def actualizar(self,ahora=None):
        ahora=time.monotonic() if ahora is None else ahora
        if self.activa is not None and ahora-self.inicio>=4.2:
            self.activa=None;self.frame.place_forget();self._ultima_pos=None
        if self.activa is None and self.cola:
            self.activa=self.cola.popleft();self.inicio=ahora
            nombre,icono=self.activa
            if self.html is not None:
                try:self.html.load_html(documento_alerta(nombre,self.css))
                except Exception:
                    self.html.destroy();self.html=None;self._nativa()
            if self.html is None:self.nombre.configure(text=nombre)
            self._photo=None
            if icono is not None:
                try:
                    import cv2
                    from PIL import Image,ImageTk
                    if icono.ndim==2:icono=cv2.cvtColor(icono,cv2.COLOR_GRAY2RGBA)
                    else:icono=cv2.cvtColor(icono,cv2.COLOR_BGRA2RGBA if icono.shape[2]==4 else cv2.COLOR_BGR2RGBA)
                    img=Image.fromarray(icono);img.thumbnail((72,72),Image.Resampling.LANCZOS)
                    self._photo=ImageTk.PhotoImage(img)
                except Exception:pass
            if self._photo:self.icono.configure(image=self._photo,text='',width=76)
            else:self.icono.configure(image='',text='✦',width=3)
        if self.activa is not None:
            dt=ahora-self.inicio
            # Animación corta de entrada y salida sin modificar el fotograma.
            p=min(1.,dt/.24,(4.2-dt)/.24);p=max(0.,p)
            pos=(-16+round((1-p)**2*425),min(410,max(260,self.padre.winfo_width()-30)))
            if pos!=self._ultima_pos:
                self.frame.place(relx=1,x=pos[0],y=18,anchor='ne',width=pos[1],height=116)
                self.frame.lift();self._ultima_pos=pos

    def limpiar(self):
        self.cola.clear();self.activa=None;self.frame.place_forget();self._ultima_pos=None
