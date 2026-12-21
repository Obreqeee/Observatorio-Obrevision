"""Vista HTML/CSS integrada en una ventana de Python, sin navegador externo.

El servidor de transporte atiende UNICAMENTE el loopback 127.0.0.1: no necesita
internet. El renderizador integrado pywebview se ejecuta en un subproceso para
no bloquear el event loop principal Tk/CustomTkinter.
"""
from __future__ import annotations

import json
import os
import queue
import importlib.util
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class VisorHTMLLocal:
    def __init__(self, carpeta_web):
        self.web = Path(carpeta_web).resolve()
        self.lock = threading.Lock()
        self.frame = b''
        self.frame_seq = 0
        self.estado = {'modo':'cursor','ancho':1280,'alto':720,'pendientes':[],
                       'confirmados':[],'notificaciones':[],'frame_seq':0}
        self.controles = queue.Queue(maxsize=600)
        self.servidor = None
        self.hilo = None
        self.url = ''
        self.proceso_ventana = None
        self.ventana_iniciada_en = 0.0
        self.ruta_log = self.web.parent / 'registros' / 'ventana_escritorio.log'

    def iniciar(self):
        visor = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                return

            def responder(self,datos,tipo='application/json; charset=utf-8',status=200,headers=None):
                self.send_response(status)
                self.send_header('Content-Type',tipo)
                self.send_header('Content-Length',str(len(datos)))
                self.send_header('Cache-Control','no-store, max-age=0')
                self.send_header('X-Content-Type-Options','nosniff')
                for clave, valor in (headers or {}).items():
                    self.send_header(clave, str(valor))
                self.send_header('Content-Security-Policy',
                    "default-src 'self' blob: data:; connect-src 'self'; "
                    "img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                    "script-src 'self'; object-src 'none'; frame-src 'none'; "
                    "base-uri 'none'; form-action 'none'")
                self.end_headers()
                try:self.wfile.write(datos)
                except (ConnectionResetError,BrokenPipeError,OSError):pass

            def do_GET(self):
                solicitud=urlsplit(self.path)
                ruta=solicitud.path
                if ruta in ('/','/index.html'):
                    nombre='visor.html';tipo='text/html; charset=utf-8'
                elif ruta=='/visor.css':
                    nombre='visor.css';tipo='text/css; charset=utf-8'
                elif ruta=='/visor.js':
                    nombre='visor.js';tipo='application/javascript; charset=utf-8'
                elif ruta=='/api/state':
                    with visor.lock:
                        estado=dict(visor.estado)
                    self.responder(json.dumps(estado,ensure_ascii=False).encode('utf-8'))
                    return
                elif ruta=='/api/frame':
                    with visor.lock:
                        frame, secuencia = visor.frame, visor.frame_seq
                    try:
                        anterior = int(parse_qs(solicitud.query).get('since',['-1'])[0])
                    except (TypeError, ValueError):
                        anterior = -1
                    encabezados={'X-Frame-Seq': str(secuencia)}
                    if not frame or anterior == secuencia:
                        self.responder(b'', 'image/jpeg', 204, encabezados)
                    else:
                        self.responder(frame, 'image/jpeg', 200, encabezados)
                    return
                else:
                    self.responder(b'Not found','text/plain',404)
                    return
                f=visor.web/nombre
                if not f.is_file():
                    self.responder(b'Missing local asset','text/plain',500)
                    return
                self.responder(f.read_bytes(),tipo)

            def do_POST(self):
                if self.path != '/api/control':
                    self.responder(b'Not found','text/plain',404)
                    return
                try:
                    tam=int(self.headers.get('Content-Length','0'))
                    if not 0<tam<=4096:raise ValueError('bad length')
                    data=json.loads(self.rfile.read(tam).decode('utf-8'))
                    if not isinstance(data,dict) or data.get('tipo') not in (
                        'salir','puntero','mantener','soltar','zoom','pan'):
                        raise ValueError('invalid command')
                    try:visor.controles.put_nowait(data)
                    except queue.Full:pass
                    self.responder(b'{"ok":true}')
                except (ValueError,UnicodeError,json.JSONDecodeError):
                    self.responder(b'{"ok":false}',status=400)

        self.servidor=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.servidor.daemon_threads=True
        self.url='http://127.0.0.1:'+str(self.servidor.server_address[1])+'/'
        self.hilo=threading.Thread(target=self.servidor.serve_forever,
                                   name='ObreVisionVisorHTML',daemon=True)
        self.hilo.start()
        return self.url

    def abrir_ventana_escritorio(self):
        """Inicia ventana nativa incrustada; nunca llama a un navegador."""
        if not self.servidor:
            raise RuntimeError('Inicia antes el transporte local del visor.')
        if importlib.util.find_spec('webview') is None:
            raise RuntimeError('No está instalado pywebview (instala dependencias primero).')
        opciones = {}
        if sys.platform == 'win32':
            opciones['creationflags'] = getattr(subprocess,'CREATE_NO_WINDOW',0)
        comando = [sys.executable, '-m', 'services.ventana_escritorio', self.url]
        self.ruta_log.parent.mkdir(parents=True, exist_ok=True)
        # Conservar el error del motor gráfico sin mostrar una consola adicional.
        with self.ruta_log.open('w', encoding='utf-8') as log:
            self.proceso_ventana = subprocess.Popen(
                comando, cwd=str(self.web.parent),
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                **opciones)
        self.ventana_iniciada_en = time.monotonic()
        # Ventana secundaria: debe seguir viva tras cargar pywebview.
        time.sleep(0.15)
        if self.proceso_ventana.poll() is not None:
            raise RuntimeError('Ventana integrada no disponible. Registro: '+str(self.ruta_log))
        return True

    def ventana_activa(self):
        return self.proceso_ventana is not None and self.proceso_ventana.poll() is None

    def actualizar(self,jpeg,estado):
        with self.lock:
            self.frame=bytes(jpeg)
            self.frame_seq+=1
            self.estado={**estado,'frame_seq':self.frame_seq}

    def actualizar_fotograma(self, jpeg):
        """El codificador publica solo el JPEG; nunca sobrescribe un estado más reciente."""
        with self.lock:
            self.frame = jpeg
            self.frame_seq += 1
            self.estado['frame_seq'] = self.frame_seq

    def actualizar_estado(self,estado):
        with self.lock:
            self.estado={**estado,'frame_seq':self.frame_seq}

    def recoger_controles(self):
        eventos=[]
        while True:
            try:eventos.append(self.controles.get_nowait())
            except queue.Empty:return eventos

    def cerrar(self):
        if self.proceso_ventana is not None:
            proceso, self.proceso_ventana = self.proceso_ventana, None
            if proceso.poll() is None:
                proceso.terminate()
                try:
                    proceso.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proceso.kill()
                    proceso.wait(timeout=1.0)
        if self.servidor is not None:
            self.servidor.shutdown()
            self.servidor.server_close()
            self.servidor=None
        if self.hilo is not None and threading.current_thread()!=self.hilo:
            self.hilo.join(timeout=1.0)
            self.hilo=None
