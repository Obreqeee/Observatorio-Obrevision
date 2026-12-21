"""Local-only ObreVision HTTP API. Zero external Python dependencies required.
Flask adapter is also available in flask_app.py for sites that deploy Flask.
"""
from __future__ import annotations
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse,unquote
import base64,binascii,json,mimetypes,re,socket,time
import http.client
from . import microfono,stt,tts
from .exit_control import verify_pin,new_exit_event
from .repository import Repository,BASE,QUIZ_EN
from . import catalogo_local
from . import config_local, rutas_recursos as rr
from . import asistente
from .image_cache import image_response

STATIC=BASE/'static'
mimetypes.add_type('image/webp','.webp');mimetypes.add_type('audio/ogg','.ogg')
# Cabeceras que no se reenvían desde el asistente (las de seguridad las pone este servidor).
_NO_REENVIAR={'connection','keep-alive','proxy-authenticate','proxy-authorization','te','trailers',
              'transfer-encoding','upgrade','content-security-policy','x-frame-options','server','date'}

ASSET_CACHE='max-age=600'

class Handler(SimpleHTTPRequestHandler):
    server_version='ObreVision/5.0'
    def __init__(self,*args,**kw):
        super().__init__(*args,directory=str(STATIC),**kw)
    def send_head(self):
        path=unquote(urlparse(self.path).path)
        if path.startswith('/assets/'):
            try:
                target=rr.asset_path(path[len('/assets/'):])
                f=target.open('rb')
            except (OSError,ValueError):
                self.send_error(404);return None
            try:
                st=target.stat()
                etag=f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
                # Recursos de la interfaz (iconos, fondos, miniaturas): 10 minutos en memoria y luego se
                # revalidan con ETag. Con 'no-cache' cada icono se volvía a pedir en cada dibujo de pantalla.
                if self.headers.get('If-None-Match')==etag:
                    f.close();self.send_response(304);self.send_header('ETag',etag);self.send_header('Cache-Control',ASSET_CACHE);self.end_headers();return None
                self.send_response(200)
                self.send_header('ETag',etag)
                self.send_header('Content-Type',self.guess_type(str(target)))
                self.send_header('Content-Length',str(target.stat().st_size))
                self.send_header('Cache-Control',ASSET_CACHE)
                self.end_headers();return f
            except BaseException:
                f.close();raise
        return super().send_head()
    def end_headers(self):
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self'; font-src 'self' data:; object-src 'none'; base-uri 'self'")
        # La interfaz (index.html, .js, .css) se revalida siempre: sin esto WebView2 puede seguir
        # usando una versión antigua guardada en caché tras actualizar los archivos del panel.
        if not urlparse(self.path).path.startswith(('/api/','/assets/','/asistente/')):
            self.send_header('Cache-Control','no-cache')
        super().end_headers()
    def log_message(self,format,*args):
        # Do not spam each animation asset request to stdout
        if '/api/' in str(args[0]) or ' 500 ' in str(args):
            super().log_message(format,*args)
    def json(self,obj,status=200):
        content=json.dumps(obj,ensure_ascii=False).encode('utf8')
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.end_headers()
        if self.command != 'HEAD':self.wfile.write(content)
    def _same_origin(self):
        # Only same-origin JS can issue these custom-header POSTs; no remote bind.
        origin=self.headers.get('Origin','')
        host=self.headers.get('Host','')
        return not origin or origin in (f'http://{host}', f'https://{host}')
    def _read_json_body(self,header,max_len):
        """Returns (data, None) or (None, (error, status)) after the same checks for every POST."""
        if not self._same_origin():return None,('forbidden_origin',403)
        if self.headers.get(header)!='1':return None,('forbidden_request',403)
        if not self.headers.get('Content-Type','').lower().startswith('application/json'):
            return None,('invalid_type',415)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 1<=length<=max_len:return None,('invalid_length',400)
            return json.loads(self.rfile.read(length)),None
        except (ValueError,TypeError,UnicodeDecodeError):
            return None,('invalid_request',400)
    def do_POST(self):
        path=urlparse(self.path).path
        if path.startswith('/asistente/'):return self.proxy_asistente()
        if path=='/api/refugio/iniciar':return self.post_refugio_iniciar()
        if path=='/api/event':return self.post_event()
        if path=='/api/exit':return self.post_exit()
        if path=='/api/stt':return self.post_stt()
        if path=='/api/tts':return self.post_tts()
        if path=='/api/listen':return self.post_listen()
        if path=='/api/listen/stop':return self.post_listen_stop()
        if path=='/api/rendimiento':return self.post_rendimiento()
        if path=='/api/sistema/actualizar':return self.post_sistema_actualizar()
        return self.json({'error':'not_found'},404)
    def post_sistema_actualizar(self):
        """Botón «Actualizar el sistema» (Accesibilidad): vuelve a probar MySQL, deja al día la copia
        local del catálogo y pide a Quibar que traiga ya su información. El navegador recarga después
        catálogo, preguntas, juegos y avistamientos. No escribe nada en MySQL."""
        body,err=self._read_json_body('X-ObreVision-Sistema',256)
        if err:return self.json({'error':err[0]},err[1])
        t0=time.monotonic();res={'ok':True,'mysql':False,'copiaLocal':False,'quibar':None}
        try:res['mysql']=bool(catalogo_local.conectado(forzar=True,fabrica=Repository))
        except Exception as exc:print('[Actualizar] MySQL:',type(exc).__name__,flush=True)
        if res['mysql']:
            try:res['copiaLocal']=bool(catalogo_local.exportar(Repository()))
            except Exception as exc:print('[Actualizar] Copia local:',type(exc).__name__,flush=True)
        res['quibar']=asistente.actualizar_ahora()
        res['ms']=int((time.monotonic()-t0)*1000)
        print(f"[Actualizar] MySQL={'sí' if res['mysql'] else 'no'} · Quibar={res['quibar'].get('estado')} · {res['ms']} ms",flush=True)
        return self.json(res)
    def post_rendimiento(self):
        """Resultado de la calibración de la Jetson (?medir=N) o del ajuste adaptativo: una línea JSON
        en runtime/logs/rendimiento.jsonl. Solo números y textos cortos; nada del visitante."""
        body,err=self._read_json_body('X-ObreVision-Rendimiento',2048)
        if err:return self.json({'error':err[0]},err[1])
        if not isinstance(body,dict):return self.json({'error':'invalid_request'},400)
        fila={'t':time.strftime('%Y-%m-%d %H:%M:%S')}
        for k in ('fps','fps_min','fps_p10','frame_ms','nivel','segundos','ancho','alto','dpr'):
            v=body.get(k)
            if isinstance(v,(int,float)) and not isinstance(v,bool) and -1<=v<=100000:fila[k]=round(float(v),2)
        for k in ('tipo','render'):
            v=body.get(k)
            if isinstance(v,str):fila[k]=''.join(c for c in v.lower() if c.isalnum() or c in '-_')[:24]
        try:
            carpeta=rr.DATA/'logs';carpeta.mkdir(parents=True,exist_ok=True)
            with (carpeta/'rendimiento.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(fila)+'\n')
        except OSError:
            return self.json({'error':'no_guardado'},500)
        return self.json({'ok':True})
    def post_refugio_iniciar(self):
        body,err=self._read_json_body('X-ObreVision-Refugio',256)
        if err:return self.json({'error':err[0]},err[1])
        asistente.iniciar_en_fondo()
        return self.json(asistente.estado())
    def proxy_asistente(self):
        """Reenvía /asistente/* al servidor local del asistente Quibar (127.0.0.1), incluido el flujo SSE."""
        destino=self.path[len('/asistente'):] or '/'
        cuerpo=None
        if self.command=='POST':
            if not self._same_origin():return self.json({'error':'forbidden_origin'},403)
            try:largo=int(self.headers.get('Content-Length','0'))
            except ValueError:return self.json({'error':'invalid_length'},400)
            # El modo por voz manda el audio de una pregunta libre (≤12 s de PCM en base64, ~520 KB); lo demás es JSON corto.
            tope=786432 if destino.split('?')[0]=='/api/asistente/escuchar' else 65536
            if not 0<=largo<=tope:return self.json({'error':'invalid_length'},413)
            cuerpo=self.rfile.read(largo) if largo else b''
        cabeceras={'Accept':self.headers.get('Accept','*/*')}
        if cuerpo is not None:cabeceras['Content-Type']=self.headers.get('Content-Type','application/json')
        conexion=http.client.HTTPConnection(asistente.HOST,asistente.puerto(),timeout=90)
        try:
            conexion.request(self.command,destino,body=cuerpo,headers=cabeceras)
            respuesta=conexion.getresponse()
        except OSError:
            conexion.close()
            return self.json({'error':'asistente_no_disponible'},502)
        try:
            self.send_response(respuesta.status)
            for clave,valor in respuesta.getheaders():
                if clave.lower() not in _NO_REENVIAR:self.send_header(clave,valor)
            flujo=respuesta.getheader('Content-Type','').startswith('text/event-stream')
            if flujo:self.send_header('X-Accel-Buffering','no')
            self.end_headers()
            if self.command=='HEAD':return
            while True:
                trozo=respuesta.read1(65536) if flujo else respuesta.read(65536)
                if not trozo:break
                self.wfile.write(trozo)
                if flujo:self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError,socket.timeout,http.client.HTTPException):
            pass
        finally:
            conexion.close()
    def post_event(self):
        body,err=self._read_json_body('X-ObreVision-Event',1024)
        if err:return self.json({'error':err[0]},err[1])
        if not isinstance(body,dict):return self.json({'error':'invalid_request'},400)
        try:catalogo_local.repositorio(Repository).store_event(body)
        except ValueError:return self.json({'error':'invalid_event'},400)
        except Exception as exc:
            print('Event storage error',type(exc).__name__,str(exc)[:120])
            return self.json({'error':'db_unavailable'},503)
        return self.json({'ok':True})
    def post_exit(self):
        body,err=self._read_json_body('X-ObreVision-Exit',256)
        if err:return self.json({'error':err[0]},err[1])
        pin=body.get('pin') if isinstance(body,dict) else None
        if not verify_pin(pin):return self.json({'error':'incorrect_pin'},403)
        self.json({'ok':True,'exiting':True})
        self.server.exit_event.set()
    def post_stt(self):
        # Speech fragment from voice mode: base64 PCM 16-bit mono 16 kHz, processed in memory only.
        max_audio=stt.MAX_SECONDS*stt.SAMPLE_RATE*2
        body,err=self._read_json_body('X-ObreVision-Voice',max_audio*4//3+64*1024)
        if err:return self.json({'error':err[0]},err[1])
        if not isinstance(body,dict) or body.get('rate')!=stt.SAMPLE_RATE or not isinstance(body.get('audio'),str):
            return self.json({'error':'invalid_request'},400)
        try:
            pcm=base64.b64decode(body['audio'],validate=True)
        except (binascii.Error,ValueError):
            return self.json({'error':'invalid_audio'},400)
        if not pcm or len(pcm)>max_audio or len(pcm)%2:
            return self.json({'error':'invalid_audio'},400)
        try:
            text,unk=stt.recognize_detail(pcm,stt.clean_grammar(body.get('grammar')))
        except stt.SttUnavailable as exc:
            return self.json({'error':'stt_unavailable','reason':exc.reason},503)
        except Exception as exc:
            print('STT error',type(exc).__name__,str(exc)[:200])
            return self.json({'error':'stt_failed'},500)
        return self.json({'text':text,'unk':unk})
    def post_tts(self):
        # Panel voice synthesized locally (Piper or espeak-ng); returns a WAV file.
        body,err=self._read_json_body('X-ObreVision-Voice',4096)
        if err:return self.json({'error':err[0]},err[1])
        text=tts.clean_text(body.get('text') if isinstance(body,dict) else None)
        if not text:return self.json({'error':'invalid_text'},400)
        try:
            data=tts.synthesize(text,body.get('rate',1.0))
        except tts.TtsUnavailable as exc:
            return self.json({'error':'tts_unavailable','reason':exc.reason},503)
        except Exception as exc:
            print('TTS error',type(exc).__name__,str(exc)[:200])
            return self.json({'error':'tts_failed'},500)
        self.send_response(200);self.send_header('Content-Type','audio/wav')
        self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers()
        self.wfile.write(data)
    def post_listen(self):
        # Legacy endpoint; Windows uses WebView2 capture and /api/stt.
        body,err=self._read_json_body('X-ObreVision-Voice',64*1024)
        if err:return self.json({'error':err[0]},err[1])
        try:
            result=microfono.listen(body.get('grammar') if isinstance(body,dict) else None,
                                    keep_audio=bool(isinstance(body,dict) and body.get('keep')))
        except microfono.MicBusy:
            return self.json({'error':'busy'},409)
        except (microfono.MicUnavailable,stt.SttUnavailable) as exc:
            return self.json({'error':'listen_unavailable','reason':exc.reason},503)
        except Exception as exc:
            print('Listen error',type(exc).__name__,str(exc)[:200])
            return self.json({'error':'listen_failed'},500)
        return self.json(result)
    def post_listen_stop(self):
        body,err=self._read_json_body('X-ObreVision-Voice',256)
        if err:return self.json({'error':err[0]},err[1])
        return self.json({'ok':microfono.stop(bool(body.get('cancel')) if isinstance(body,dict) else False)})
    def do_HEAD(self):
        if urlparse(self.path).path.startswith('/asistente/'):return self.proxy_asistente()
        if re.fullmatch(r'/api/(?:images|resources)/\d+',urlparse(self.path).path):
            return self.do_GET()
        return super().do_HEAD()
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':self.path='/index.html';return super().do_GET()
        if path.startswith('/asistente/'):return self.proxy_asistente()
        if path=='/asistente':
            self.send_response(301);self.send_header('Location','/asistente/');self.send_header('Content-Length','0');self.end_headers();return
        if path=='/api/refugio/estado':return self.json(asistente.estado())
        if path.startswith('/api/'):
            # Con MySQL responde la base; sin conexión, el catálogo local de contenido/.
            try:
                repo=catalogo_local.repositorio(Repository)
            except catalogo_local.SinDatosLocales:
                if path=='/api/health':return self.json({'ok':True,'driver':'ninguno','offline':True,'datosLocales':False})
                return self.json({'error':'No hay conexión con MySQL ni catálogo local guardado.','offline':True},503)
            try:
                return self._api(path,repo)
            except Exception as exc:
                if isinstance(repo,catalogo_local.RepositorioLocal):
                    print('API local error',type(exc).__name__,str(exc)[:120])
                    return self.json({'error':'No fue posible cargar los datos locales.'},503)
                # Un error de consulta no prueba que MySQL esté desconectado.
                # No modificar el estado global por un error de un endpoint.
                if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                    return
                codigo = catalogo_local.codigo_error(exc)
                print(f'[MySQL] {path}: {codigo}', flush=True)
                if path == '/api/catalog':
                    catalogo_local.marcar_error_catalogo(codigo)
                catalogo_local.conectado(forzar=True, fabrica=Repository)
                try:
                    datos = catalogo_local.leer()
                    if datos is None: raise catalogo_local.SinDatosLocales()
                    return self._api(path,catalogo_local.RepositorioLocal(datos))
                except Exception as exc2:
                    print('API error',codigo,type(exc2).__name__)
                    return self.json({'error':'No fue posible cargar los datos locales.'},503)
        # Deny dotfiles and paths outside the static root
        rel=unquote(path).replace('\\','/').split('/')
        if any(x.startswith('.') or x=='..' for x in rel if x):
            return self.send_error(404)
        return super().do_GET()

    def _api(self,path,repo):
        offline=isinstance(repo,catalogo_local.RepositorioLocal)
        if path=='/api/health':
            if not offline:
                repo.query('SELECT 1 AS ok')
                catalogo_local.programar_exportacion(repo)
            degradado=not offline and bool(catalogo_local.estado_catalogo_error())
            return self.json({'ok':True,'driver':repo.driver,'offline':offline or degradado,'mysqlConnected':not offline,'offlineReason':'error_consulta' if degradado else catalogo_local.motivo() if offline else '', 'datosLocales':catalogo_local.leer() is not None,'snapshotDate':(catalogo_local.leer() or {}).get('generado','') if offline or degradado else ''})
        if path=='/api/games':return self.json({'items':repo.game_rows()})
        m=re.fullmatch(r'/api/game-content/(where|zoom|identify)/(escenas|fotos|rasgos)',path)
        if m:
            content=repo.game_content(*m.groups())
            return self.json(content,200 if content is not None else 404)
        if path=='/api/stt/status':return self.json(stt.status())
        if path=='/api/tts/status':return self.json(tts.status())
        if path=='/api/listen/status':return self.json(microfono.status())
        if path=='/api/catalog':
            data=repo.catalog();data.update(catalogo_local.info(repo))
            if not offline:
                catalogo_local.marcar_error_catalogo()
                catalogo_local.programar_exportacion(repo)
            return self.json(data)
        if path=='/api/quiz':return self.json({'items':repo.quiz(),'translationsEn':QUIZ_EN})
        if path=='/api/recent':return self.json(repo.recent_feed())
        m=re.fullmatch(r'/api/species/(\d+)',path)
        if m:
            data=repo.detail(int(m.group(1)))
            return self.json(data,200 if data else 404)
        m=re.fullmatch(r'/api/sightings/(\d+)/image',path)
        if m:
            row=repo.sighting_image(int(m.group(1)))
            if not row:return self.json({'error':'sighting_not_found_or_expired'},404)
            data=row['bytes'];self.send_response(200)
            self.send_header('Content-Type',row['mime'])
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers();self.wfile.write(data);return
        m=re.fullmatch(r'/api/(images|resources)/(\d+)',path)
        if m:
            ident=int(m.group(2))
            r=repo.image_blob(ident) if m.group(1)=='images' else repo.resource_blob(ident)
            if not r:return self.json({'error':'image_not_found'},404)
            params=parse_qs(urlparse(self.path).query)
            response=image_response(bytes(r['imagen_blob']),r['tipo_mime'] or 'image/jpeg',thumbnail=m.group(1)=='images' and params.get('thumb')==['1'],expected_hash=params.get('h',[None])[0])
            if response is None:return self.json({'error':'resource_version_changed'},409)
            data,mime,verified=response
            self.send_response(200);self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','private, max-age=3600' if verified else 'no-store');self.end_headers()
            if self.command != 'HEAD':self.wfile.write(data)
            return
        return self.json({'error':'not_found'},404)

class ServidorLocal(ThreadingHTTPServer):
    """Servidor de la API local con el puerto en uso EXCLUSIVO.

    ThreadingHTTPServer activa SO_REUSEADDR, y en Windows eso deja que un segundo panel abra el mismo
    puerto 8765 sin error: quedaban dos paneles compartiendo el puerto y cada petición caía en cualquiera.
    Por eso al escribir el PIN se cerraba el panel de atrás y el que se veía seguía abierto."""
    daemon_threads=True
    allow_reuse_address=(__import__('os').name!='nt')
    def server_bind(self):
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def create_server(port=0):
    server=ServidorLocal(('127.0.0.1',int(port)),Handler)
    server.exit_event=new_exit_event()
    server.sync_stop=__import__('threading').Event()
    from .sincronizacion import start_sync
    server.sync_thread=start_sync(server.sync_stop)
    stt.preload_in_background()
    tts.preload_in_background()
    from .telemetry_local import start_telemetry
    start_telemetry()
    return server

if __name__=='__main__':
    server=create_server(8765)
    print('ObreVision en http://127.0.0.1:8765')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.sync_stop.set();server.server_close()
