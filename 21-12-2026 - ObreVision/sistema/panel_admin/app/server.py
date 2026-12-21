"""Servidor HTTP EXCLUSIVAMENTE local para la ventana administrativa ObreGestor.
No hay servidor público, CORS, rutas de evaluación dinámica ni SQL tomado del cliente.
"""
import hashlib, base64, csv, io, json, os, re, secrets, threading, time, traceback, datetime, hmac, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
from http import cookies
from pathlib import Path
from app import repository as repo
from app import institutional as inst
from app.services import asistente_service as asis

ROOT=Path(__file__).resolve().parents[1]
STATIC=ROOT/'static'
SESSIONS={}
AUTH_LOCK=threading.RLock()
FAILURES={}
AUTH_ATTEMPTS=[]
PENDING={}
LOGIN_LOCK=threading.RLock()
APP_EXIT=threading.Event()

# Preferencias de apariencia de ObreGestor en este equipo (nunca credenciales).
UI_PREFS=ROOT/'runtime'/'ui_preferences.json'
UI_DEFAULTS={'theme':'light','accent':'#2677ba','density':'normal','collapsed':False}
UI_LOCK=threading.Lock()

def clean_ui_prefs(data):
    out=dict(UI_DEFAULTS)
    if not isinstance(data,dict):return out
    if data.get('theme') in ('light','dark'):out['theme']=data['theme']
    if data.get('density') in ('normal','compact'):out['density']=data['density']
    if isinstance(data.get('collapsed'),bool):out['collapsed']=data['collapsed']
    return out

def read_ui_prefs():
    try:return clean_ui_prefs(json.loads(UI_PREFS.read_text(encoding='utf-8')))
    except (OSError,ValueError):return dict(UI_DEFAULTS)

def save_ui_prefs(data):
    prefs=clean_ui_prefs(data)
    with UI_LOCK:
        UI_PREFS.parent.mkdir(parents=True,exist_ok=True)
        tmp=UI_PREFS.with_suffix('.tmp')
        tmp.write_text(json.dumps(prefs,ensure_ascii=False),encoding='utf-8')
        os.replace(tmp,UI_PREFS)
    return prefs

def mysql_health():
    from app.media_v3 import ROOT as CONTENIDO
    estado={'mysql':False,'contenido':CONTENIDO.is_dir()}
    try:
        from app.database.db_connection import get_connection
        con=get_connection()
        if con is not None:
            try:
                cur=con.cursor()
                try:cur.execute('SELECT 1');cur.fetchall();estado['mysql']=True
                finally:cur.close()
            finally:con.close()
    except Exception:
        pass
    return estado

def setup_needed():
    # La creación de Desarrollador está prohibida desde HTTP.
    return False

def audit(actor,act,detail=''):
    # Los servicios institucionales registran sus propias operaciones en auditoria_eventos.
    return None

def throttle():
    now=time.monotonic()
    AUTH_ATTEMPTS[:]=[t for t in AUTH_ATTEMPTS if now-t<60]
    for key,val in list(FAILURES.items()):
        recent=[t for t in val if now-t<300]
        if recent:FAILURES[key]=recent
        else:FAILURES.pop(key,None)
    for key,val in list(PENDING.items()):
        if val['expires']<=now:PENDING.pop(key,None)
    if len(AUTH_ATTEMPTS)>=20:raise ValueError('Demasiados intentos. Espera un minuto.')
    AUTH_ATTEMPTS.append(now)

def login(username,password):
    with LOGIN_LOCK:
        throttle()
        return _login(username,password)

def _login(username,password):
    username=str(username or '').strip()[:50];password=str(password or '')
    key=username.casefold();now=time.monotonic();fails=FAILURES.get(key,[]);fails=[x for x in fails if now-x<300]
    if len(fails)>=5:raise ValueError('Demasiados intentos. Espera cinco minutos.')
    from app.services.auth_service import autenticar
    result=autenticar(username,password)
    if not result.get('ok'):
        FAILURES[key]=fails+[now]
        raise ValueError(result.get('mensaje') or 'Credenciales incorrectas.')
    if result.get('requiere_cambio'):
        ticket=secrets.token_urlsafe(32)
        PENDING[ticket]={'id':result['user']['id_usuario'],'expires':time.monotonic()+300,'tries':0}
        return {'requiere_cambio':True,'id_usuario':result['user']['id_usuario'],'usuario':username,'ticket':ticket}
    actor=result['user']
    FAILURES.pop(key,None)
    audit(username,'login_ok')
    from app.services.sesion_service import iniciar
    iniciar(actor)
    return {'actor':actor}

def create_initial(*args,**kwargs):
    raise PermissionError('La cuenta Desarrollador solo se administra desde MySQL, nunca desde la interfaz.')

def list_users(actor):
    if actor['rol']!='obregestor_admin':raise PermissionError('Se requiere ObreGestor-Admin.')
    from app.services.usuarios_service import listar_usuarios
    return repo.plain(listar_usuarios(actor['id_usuario'],tamano=50,estado='todos'))['registros']

def add_user(actor,p):
    if actor['rol']!='obregestor_admin':raise PermissionError('Se requiere ObreGestor-Admin.')
    name=str(p.get('nombre') or '').strip();uname=str(p.get('usuario') or '').strip();pw=str(p.get('password') or '')
    if len(name)<2 or not re.fullmatch('[A-Za-z0-9_.-]{3,40}',uname) or len(pw)<12:raise ValueError('Nombre, usuario o contraseña inválidos (mínimo 12 caracteres).')
    from app.services.usuarios_service import crear_usuario_admin
    new_id=crear_usuario_admin(actor['id_usuario'],name,uname,pw)
    return {'id':new_id,'mensaje':'Cuenta Guía creada. Desarrolladores solo por MySQL.'}

def local_backup(actor):
    raise ValueError('Utiliza los respaldos MySQL del módulo de Desarrollador.')

class AdminHandler(BaseHTTPRequestHandler):
    server_version='ObreGestorLocal'
    def log_message(self,fmt,*args): pass
    def headers_base(self,status=200,ctype='application/json; charset=utf-8',length=None,cache_seconds=0):
        self.send_response(status)
        self.send_header('Content-Type',ctype)
        self.send_header('Cache-Control',f'private, max-age={cache_seconds}' if cache_seconds else 'no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if length is not None:self.send_header('Content-Length',str(length))
    def sendobj(self,obj,status=200,cookie=None):
        payload=json.dumps(repo.plain(obj),ensure_ascii=False,default=str).encode('utf8')
        self.headers_base(status,length=len(payload))
        if cookie is not None:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(payload)
    def sendraw(self,b,typ,status=200,cache_seconds=0):
        self.headers_base(status,typ,len(b),cache_seconds=cache_seconds);self.end_headers();self.wfile.write(b)
    def validhost(self):
        host=self.headers.get('Host','')
        return host.split(':')[0] in ('127.0.0.1','localhost')
    def check_origin(self):
        origin=self.headers.get('Origin')
        return origin is None or origin==f'http://{self.headers.get("Host","")}'
    def payload(self):
        if not self.headers.get('Content-Type','').startswith('application/json'):raise ValueError('Se requiere application/json')
        length=int(self.headers.get('Content-Length','0'))
        if length<0 or length>9_000_000:raise ValueError('Solicitud demasiado grande')
        return json.loads(self.rfile.read(length) or b'{}')
    def session(self):
        raw=cookies.SimpleCookie()
        try:raw.load(self.headers.get('Cookie',''))
        except:pass
        token=raw.get('sid')
        with AUTH_LOCK:
            s=SESSIONS.get(token.value) if token else None
            if s and time.monotonic()-s['last']>3600:SESSIONS.pop(token.value,None);s=None
            if s:s['last']=time.monotonic()
        return s
    def require(self,write=False):
        s=self.session()
        if not s:raise PermissionError('Inicia sesión para continuar.')
        if write and not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),s['csrf']):raise PermissionError('Token de seguridad inválido.')
        actor=s['actor']
        from app.database.db_connection import get_connection
        from app.services.permisos_service import verificar_en_bd
        con=get_connection()
        if con is None: raise PermissionError('Conexión MySQL no disponible.')
        try:
            cur=con.cursor(dictionary=True)
            try:
                actual=verificar_en_bd(cur,actor['id_usuario'])
                if actual:
                    cur.execute('SELECT password_hash,debe_cambiar_password FROM usuarios WHERE id_usuario=%s',(actor['id_usuario'],))
                    cred=cur.fetchone()
                    if not cred or cred['debe_cambiar_password'] or not hmac.compare_digest(s.get('stamp',''),hashlib.sha256(str(cred['password_hash']).encode()).hexdigest()):
                        actual=None
            finally:cur.close()
        finally:con.close()
        if not actual:
            with AUTH_LOCK:
                for key,val in list(SESSIONS.items()):
                    if val is s:SESSIONS.pop(key,None)
            raise PermissionError('La cuenta ya no está autorizada. Inicia sesión nuevamente.')
        actor={k: actual[k] for k in ('id_usuario','usuario','nombre','rol')}
        s['actor']=actor
        from app.services.sesion_service import iniciar
        iniciar(actor)
        return actor
    def grant(self,actor):
        token=secrets.token_urlsafe(36);csrf=secrets.token_urlsafe(32)
        stamp=actor.pop('_credential_stamp','')
        with AUTH_LOCK:SESSIONS.clear();SESSIONS[token]={'actor':actor,'csrf':csrf,'last':time.monotonic(),'stamp':stamp}
        return csrf,f'sid={token}; Path=/; HttpOnly; SameSite=Strict'
    def do_GET(self):
        try:
            if not self.validhost():return self.sendobj({'error':'Acceso no autorizado'},403)
            u=urlparse(self.path);path=u.path;query=parse_qs(u.query)
            if path=='/api/health':return self.sendobj({'ok':True})
            if path=='/api/status':
                s=self.session()
                if s:
                    try:self.require()
                    except PermissionError:s=None
                return self.sendobj({'mode':repo.MODE,'setup':setup_needed(),'actor':s['actor'] if s else None,'csrf':s['csrf'] if s else None})
            if path.startswith('/api/'):
                actor=self.require()
                if path=='/api/ui-preferences':return self.sendobj(read_ui_prefs())
                if path=='/api/health/mysql':return self.sendobj(mysql_health())
                if path=='/api/transfers':
                    from app.transferencias_v3 import status
                    return self.sendobj(status())
                if path=='/api/interactive-resource-capabilities':
                    from app.services.recursos_interactivos_service import capacidades
                    return self.sendobj(capacidades())
                if path=='/api/interactive-resources':
                    from app.services.recursos_interactivos_service import listar
                    return self.sendobj(listar())
                if path.startswith('/api/interactive-resource/'):
                    from app.services.recursos_interactivos_service import leer
                    ident=int(path.rsplit('/',1)[-1]);r=leer(ident)
                    if not r:return self.sendobj({'error':'No existe'},404)
                    return self.sendraw(r[0],r[1],cache_seconds=0)
                if path=='/api/species-captures':
                    from app.services.especies_contenido import captures
                    return self.sendobj(captures(query.get('id',['0'])[0]))
                if path.startswith('/api/species-capture/'):
                    from app.services.especies_contenido import capture_image
                    found=capture_image(int(path.rsplit('/',1)[-1]))
                    if not found:return self.sendobj({'error':'Captura no disponible'},404)
                    return self.sendraw(found[0],found[1],cache_seconds=0)
                if path=='/api/summary':return self.sendobj(repo.summary())
                if path.startswith('/api/asistente/'):
                    q=lambda k,d='':query.get(k,[d])[0]
                    if path=='/api/asistente/resumen':return self.sendobj(asis.resumen())
                    if path=='/api/asistente/reportes':return self.sendobj(asis.reportes(q('estado','nuevo')))
                    if path=='/api/asistente/especies':return self.sendobj(asis.especies_resumen())
                    if path=='/api/asistente/wiki':return self.sendobj(asis.wiki_especie(q('id_especie','0')))
                    if path=='/api/asistente/documentos':return self.sendobj(asis.documentos(q('ambito'),q('id_especie') or None))
                    if path=='/api/asistente/documento':return self.sendobj(asis.documento(q('id','0')))
                    if path=='/api/asistente/comportamiento':return self.sendobj(asis.comportamiento())
                    return self.sendobj({'error':'Ruta inexistente'},404)
                if path=='/api/observability':
                    from app.services.observabilidad_service import obtener_panel
                    return self.sendobj(obtener_panel(query.get('seccion',['modelo'])[0]))
                if path=='/api/list':
                    t=query.get('table',[''])[0];search=query.get('q',[''])[0];lim=int(query.get('limit',[200])[0]);return self.sendobj(repo.table(t,search,limit=lim))
                if path=='/api/users':return self.sendobj(list_users(actor))
                if path=='/api/personnel':
                    if actor['rol']!='obregestor_admin':raise PermissionError('Solo Desarrollador puede gestionar usuarios.')
                    from app.services.usuarios_service import listar_usuarios
                    q=lambda k,d='':query.get(k,[d])[0]
                    return self.sendobj(listar_usuarios(actor['id_usuario'],busqueda=q('q'),pagina=int(q('pagina','1')),estado=q('estado','vigentes')))
                if path=='/api/password-generate':
                    from app.services.usuarios_service import generar_password_temporal
                    return self.sendobj({'clave':generar_password_temporal(18)})
                if path=='/api/activity':
                    if actor['rol']!='obregestor_admin':raise PermissionError('Solo Desarrollador puede consultar actividad.')
                    from app.services.auditoria_service import listar_eventos
                    q=lambda k,d='':query.get(k,[d])[0]
                    return self.sendobj(listar_eventos(periodo=q('periodo','Últimos 7 días'),id_usuario=q('id_usuario'),categoria=q('categoria'),resultado=q('resultado'),busqueda=q('q'),pagina=int(q('pagina','1')),tamano=20))
                if path=='/api/analytics':
                    return self.sendobj(inst.analytics(actor,query.get('part',['actividad'])[0],query.get('periodo',['Últimos 7 días'])[0],query.get('id_sesion',[None])[0]))
                if path=='/api/center':return self.sendobj(inst.center(actor))
                if path=='/api/records':return self.sendobj(inst.records(actor,query.get('q',[''])[0]))
                if path=='/api/deletions':return self.sendobj(inst.delete_requests(actor,query.get('estado',['pendiente'])[0]))
                if path=='/api/backups':return self.sendobj(inst.backups(actor))
                if path=='/api/audit':
                    if actor['rol']!='obregestor_admin':raise PermissionError('Solo Desarrollador puede ver la auditoría.')
                    from app.services.auditoria_service import listar_eventos
                    return self.sendobj(repo.plain(listar_eventos(tamano=100).get('registros',[])))
                if path.startswith('/api/image/'):
                    img=int(path.rsplit('/',1)[-1]);found=repo.image_blob(img)
                    if not found:return self.sendobj({'error':'No existe'},404)
                    data,mime=found
                    return self.sendraw(bytes(data),mime if mime in ('image/png','image/webp','image/jpeg') else 'application/octet-stream',cache_seconds=0)
                if path=='/api/excel':
                    actor=self.require()
                    name,data=inst.export_excel(actor,query.get('panel',['general'])[0])
                    self.headers_base(200,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',len(data))
                    self.send_header('Content-Disposition',f'attachment; filename="{name}"')
                    self.end_headers();self.wfile.write(data);return
                if path=='/api/export':
                    if actor.get('rol')!='obregestor_admin':raise PermissionError('Exportaciones reservadas para Desarrollador.')
                    t=query.get('table',[''])[0]
                    if t not in ('especies','categorias_aves','preguntas_quiz','minijuegos_config','avistamientos_recientes'):raise ValueError('Exportación no disponible')
                    rows=repo.table(t,limit=400);buf=io.StringIO();
                    if rows:
                        writer=csv.DictWriter(buf,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
                    self.headers_base(200,'text/csv; charset=utf-8',None)
                    self.send_header('Content-Disposition',f'attachment; filename="{t}.csv"');self.end_headers()
                    self.wfile.write(('\ufeff'+buf.getvalue()).encode('utf-8'));return
                raise ValueError('Ruta desconocida')
            if path in ('/logo_obrevision.png','/logo_colbun.png'):
                from app.media_v3 import safe_path
                logo=safe_path('marca/admin/'+path.lstrip('/'))
                if not logo.is_file():return self.sendobj({'error':'Logo inexistente'},404)
                return self.sendraw(logo.read_bytes(),'image/png',cache_seconds=0)
            rel='index.html' if path=='/' else path.lstrip('/')
            file=(STATIC/rel).resolve()
            if not file.is_relative_to(STATIC.resolve()) or not file.is_file():return self.sendobj({'error':'Archivo inexistente'},404)
            typ=mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
            return self.sendraw(file.read_bytes(),typ,cache_seconds=300 if file.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.woff','.woff2','.css','.js') else 0)
        except PermissionError as e:self.sendobj({'error':str(e)},403)
        except Exception as e:
            from app.secure_config import safe_error
            self.sendobj({'error':safe_error(e)},400)
    def do_POST(self):
        try:
            if not self.validhost() or not self.check_origin():raise PermissionError('Solicitud externa rechazada.')
            p=self.payload(); path=urlparse(self.path).path
            if path=='/api/login':
                out=login(p.get('usuario'),p.get('password'))
                if out.get('requiere_cambio'):
                    return self.sendobj({'requiere_cambio':True,'id_usuario':out['id_usuario'],'usuario':out['usuario'],'ticket':out['ticket']})
                csrf,cookie=self.grant(out['actor']);return self.sendobj({'actor':out['actor'],'csrf':csrf},cookie=cookie)
            if path=='/api/temporary-password':
                from app.services.auth_service import cambiar_password_temporal
                with LOGIN_LOCK:
                    throttle()
                    ticket=str(p.get('ticket','')); pending=PENDING.get(ticket)
                    if not pending or pending['id']!=int(p['id_usuario']):raise PermissionError('Inicia sesión nuevamente para cambiar la contraseña temporal.')
                    pending['tries']+=1
                    if pending['tries']>=5:PENDING.pop(ticket,None)
                    result=cambiar_password_temporal(pending['id'],str(p['password_temporal']),str(p['password_nueva']),str(p['password_confirmacion']))
                    PENDING.pop(ticket,None)
                actor=result['user'] if 'user' in result else result
                csrf,cookie=self.grant(actor);return self.sendobj({'actor':actor,'csrf':csrf},cookie=cookie)
            actor=self.require(write=True)
            if path=='/api/ui-preferences':return self.sendobj(save_ui_prefs(p))
            if path=='/api/profile-edit' or path=='/api/personnel-edit':
                from app.services.cuentas_service import editar
                return self.sendobj(editar(actor,p,propio=path=='/api/profile-edit'))
            if path=='/api/password-change':
                from app.services.cuentas_service import cambiar_propia
                out=cambiar_propia(actor,p)
                with AUTH_LOCK:SESSIONS.clear()
                return self.sendobj(out,cookie='sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')
            if path=='/api/logout':
                from app.services.auth_service import registrar_cierre_sesion
                registrar_cierre_sesion(actor)
                with AUTH_LOCK:SESSIONS.clear()
                with LOGIN_LOCK:PENDING.clear()
                from app.services.sesion_service import cerrar
                cerrar()
                return self.sendobj({'ok':True},cookie='sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')
            if path=='/api/save':
                if actor.get('rol') not in ('admin','obregestor_admin'):raise PermissionError('Operación no autorizada')
                t=str(p.get('table') or '');r=repo.write(t,p.get('data') or {},p.get('id'),actor)
                audit(actor['usuario'],'guardar_'+t,str(r.get('id') or 'nuevo'));return self.sendobj(r)
            if path=='/api/species-games':
                from app.services.especies_contenido import save_games
                return self.sendobj(save_games(actor,p))
            if path=='/api/species-content-remove':
                from app.services.especies_contenido import remove
                return self.sendobj(remove(actor,p))
            if path=='/api/transfer-cancel':
                from app.transferencias_v3 import cancel
                return self.sendobj(cancel(actor,p.get('id_transferencia')))
            if path=='/api/transfer-retry':
                from app.transferencias_v3 import retry
                return self.sendobj(retry(actor,p.get('id_transferencia'),p.get('id_dispositivo')))
            if path=='/api/interactive-resource':
                from app.services.recursos_interactivos_service import guardar
                return self.sendobj(guardar(actor,p))
            if path=='/api/interactive-resource-state':
                from app.services.recursos_interactivos_service import estado
                return self.sendobj(estado(actor,p.get('id_recurso'),p.get('activo')))
            if path=='/api/asistente/reporte':return self.sendobj(asis.reporte_actualizar(actor,p))
            if path=='/api/asistente/documento':return self.sendobj(asis.documento_guardar(actor,p))
            if path=='/api/asistente/documento-estado':return self.sendobj(asis.documento_estado(actor,p))
            if path=='/api/asistente/documento-eliminar':return self.sendobj(asis.documento_eliminar(actor,p))
            if path=='/api/asistente/comportamiento':return self.sendobj(asis.comportamiento_guardar(actor,p))
            if path=='/api/user':return self.sendobj(add_user(actor,p))
            if path=='/api/mysql-backup':return self.sendobj(inst.create_backup(actor,p.get('alcance','general')))
            if path=='/api/mysql-backup-verify':return self.sendobj(inst.verify_backup(actor,p.get('id_respaldo')))
            if path=='/api/mysql-backup-config':return self.sendobj(inst.backup_config(actor,p))
            if path=='/api/user-action':
                if p.get('action')=='rol':raise PermissionError('Los roles se configuran exclusivamente por MySQL.')
                return self.sendobj(inst.user_action(actor,p))
            if path=='/api/deletion-action':return self.sendobj(inst.delete_decide(actor,p.get('action'),p.get('id_solicitud'),p.get('observacion','')))
            if path=='/api/content-status':return self.sendobj(inst.status_change(actor,p.get('entity'),p.get('id'),p.get('estado'),p.get('motivo','')))
            if path=='/api/image-mysql':return self.sendobj(inst.image_upload(actor,p))
            if path=='/api/image-status':return self.sendobj(inst.image_status(actor,p.get('id_imagen')))
            if path=='/api/exit':
                from app.services.auth_service import registrar_cierre_sesion
                registrar_cierre_sesion(actor)
                with AUTH_LOCK:SESSIONS.clear()
                APP_EXIT.set();return self.sendobj({'ok':True})
            raise ValueError('Ruta desconocida')
        except PermissionError as e:self.sendobj({'error':str(e)},403)
        except Exception as e:
            from app.secure_config import safe_error
            self.sendobj({'error':safe_error(e)},400)


def create_server(port=0):
    from app.transferencias_v3 import start
    start()
    class LocalServer(ThreadingHTTPServer):daemon_threads=True;allow_reuse_address=True
    return LocalServer(('127.0.0.1',port),AdminHandler)

if __name__=='__main__':
    s=create_server(8765);print('ObreGestor local disponible en http://127.0.0.1:8765/ (solo diagnóstico)')
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close()
