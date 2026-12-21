"""Receptor MySQL: recibido = archivo duradero; aplicado = versión publicada.
El emisor publica y limpia el BLOB tras las confirmaciones, no este receptor.
"""
import hashlib,json,logging,os,socket,threading,time,uuid
from pathlib import Path
from . import rutas_recursos as rr
log=logging.getLogger('obrevision.sync')
DEVICE_ID=None
TABLES={'imagen_especie':('imagenes_especies','id_imagen','version_recurso'), 'recurso_interactivo':('recursos_interactivos','id_recurso','revision'), 'captura_ia':('avistamientos_recientes','id_reciente','version_recurso')}

def register(repo):
    global DEVICE_ID
    uid=rr.installation_uuid()
    rows=repo.query('SELECT id_dispositivo,activo,tipo_sistema FROM dispositivos WHERE uuid_instalacion=?',(uid,))
    if not rows:
        try:repo.execute("INSERT INTO dispositivos (uuid_instalacion,nombre_dispositivo,tipo_sistema,activo) VALUES (?,?,'sistema_2_interactivo',1)",(uid,('Interactivo - '+socket.gethostname())[:100]))
        except Exception:
            # Otra instancia pudo registrar el UUID; se comprueba abajo.
            rows=repo.query('SELECT id_dispositivo,activo,tipo_sistema FROM dispositivos WHERE uuid_instalacion=?',(uid,))
            if not rows:raise
        rows=repo.query('SELECT id_dispositivo,activo,tipo_sistema FROM dispositivos WHERE uuid_instalacion=?',(uid,))
    if not rows or not rows[0]['activo'] or rows[0]['tipo_sistema']!='sistema_2_interactivo':raise RuntimeError('dispositivo deshabilitado o incorrecto')
    DEVICE_ID=int(rows[0]['id_dispositivo']);os.environ['OBREVISION_DISPOSITIVO_ID']=str(DEVICE_ID);log.info('Dispositivo interactivo registrado: %s',DEVICE_ID)
    return DEVICE_ID

class Receiver:
    def __init__(self,repo):
        self.repo=repo;rr.prepare();self.index=rr.DATA/'transferencias'/'local.json'
        try:self.local=json.loads(self.index.read_text('utf-8'))
        except FileNotFoundError:self.local={}
    def save(self):rr.atomic(self.index,json.dumps(self.local,ensure_ascii=False).encode())
    def key(self,t):return f"{t['tipo_recurso']}:{t['id_recurso']}"
    def meta(self,t):
        table,pk,version=TABLES[t['tipo_recurso']]
        extra=', UNIX_TIMESTAMP(expira_en) AS expiry' if table=='avistamientos_recientes' else ', activo'
        if table=='imagenes_especies':extra+=', id_especie,tipo_imagen,sexo'
        if table=='recursos_interactivos':extra+=', id_especie,id_categoria,tipo'
        rows=self.repo.query(f'SELECT ruta_relativa,sha256,{version} AS version{extra} FROM {table} WHERE {pk}=?',(t['id_recurso'],))
        return rows[0] if rows else None
    def check_scope(self,t,meta):
        rel=t['ruta_relativa'];rr.resolve(rel);parts=rel.split('/'); kind=t['tipo_recurso']
        if kind=='imagen_especie':
            if not meta:raise ValueError('imagen sin registro')
            expected=['especies',str(meta['id_especie']),'iconos' if meta['tipo_imagen']=='icono' else 'imagenes']
            compatible_icono = (meta['tipo_imagen']=='icono' and len(parts)==4 and parts[:3]==['iconos','especies',str(meta['id_especie'])])
            compatible_ficha=( len(parts)==5 and parts[:4]==['imagenes','especies',str(meta['id_especie']),str(meta.get('sexo'))])
            if parts[:3]!=expected and not compatible_icono and not compatible_ficha:raise ValueError('ruta ajena a la especie')
        elif kind=='captura_ia':
            if not meta or parts[:2]!=['capturas',str(t['id_recurso'])] or not meta['expiry'] or float(meta['expiry'])<=time.time():raise ValueError('captura inválida o vencida')
        else:
            if not meta:raise ValueError('recurso sin registro')
            typ=meta['tipo']; prefixes={'fondo_categoria':'categorias/','fondo_general':'fondos/','icono_categoria':'categorias/','icono_interfaz':'iconos_interfaz/','audio_especie':f"especies/{meta.get('id_especie')}/audios/",'audio_ambiente':'audios/ambiente/','audio_interfaz':'audios/efectos/','audio_juego':'minijuegos/','imagen_juego':'minijuegos/','marca':'marca/','otro':'otros/'}
            category=str(meta.get('id_categoria')); species=str(meta.get('id_especie'))
            variants={'fondo_categoria':(f'categorias/{category}/fondos/',f'fondos/categorias/{category}/'), 'icono_categoria':(f'categorias/{category}/iconos/',f'iconos/categorias/{category}/'), 'audio_especie':(f'especies/{species}/audios/',f'audios/especies/{species}/')}
            if not rel.startswith(variants.get(typ,(prefixes[typ],))):raise ValueError('ruta incompatible con recurso')
    def claim(self,t,d,token):
        cn=self.repo._connect()
        try:
            cur=cn.cursor();cur.execute("""UPDATE transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia)
            SET d.estado='en_proceso',d.token_proceso=%s,d.reserva_hasta=DATE_ADD(NOW(6),INTERVAL 90 SECOND),d.intentos=d.intentos+1,d.ultimo_intento_en=NOW(6)
            WHERE d.id_transferencia=%s AND d.id_dispositivo=%s AND t.estado IN ('pendiente','en_proceso') AND (t.expira_en IS NULL OR t.expira_en>NOW(6)) AND d.intentos<10 AND (d.estado IN ('pendiente','error') OR (d.estado='en_proceso' AND d.reserva_hasta<NOW(6)))""",(token,t['id_transferencia'],d));ok=cur.rowcount==1;cn.commit();cur.close();return ok
        finally:cn.close()
    def ack(self,t,d,token,state,error=None):
        self.repo.execute("""UPDATE transferencias_destinos SET estado=?,ultimo_error=?,recibido_en=IF(?='recibido',NOW(6),recibido_en),token_proceso=NULL,reserva_hasta=NULL WHERE id_transferencia=? AND id_dispositivo=? AND token_proceso=? AND estado='en_proceso'""",(state,error,state,t['id_transferencia'],d,token))
    def receive(self,t,d):
        token=str(uuid.uuid4())
        if not self.claim(t,d,token):return
        try:
            meta=self.meta(t);key=self.key(t);old=self.local.get(key,{})
            if t['operacion']!='eliminar':
                self.check_scope(t,meta)
                if int(meta['version'])>int(t['version_objetivo']):raise ValueError('versión obsoleta')
                rows=self.repo.query('SELECT contenido FROM transferencias_contenido WHERE id_transferencia=?',(t['id_transferencia'],))
                if not rows:raise ValueError('falta archivo temporal')
                blob=bytes(rows[0]['contenido']);path=rr.validate(t['ruta_relativa'],t['tipo_mime'],blob,t['sha256'],t['tamano_bytes'])
                # No sobrescribir una ruta existente con otros bytes, ni reutilizar rutas ajenas.
                if any(k!=key and (v.get('active')==t['ruta_relativa'] or any(s.get('path')==t['ruta_relativa'] for s in v.get('staged',{}).values())) for k,v in self.local.items()):raise ValueError('ruta pertenece a otro recurso')
                if path.exists() and rr.read(t['ruta_relativa'],t['tipo_mime'],t['sha256']) is None:raise ValueError('ruta ya ocupada; requiere nombre versionado')
                if not path.exists():rr.atomic(path,blob)
            elif meta and int(meta['version'])>int(t['version_objetivo']):raise ValueError('eliminación obsoleta')
            entry=self.local.setdefault(key,{'staged':{}});entry.setdefault('staged',{})[str(t['id_transferencia'])]={'path':t['ruta_relativa'],'op':t['operacion'],'expiry':float(meta['expiry']) if meta and meta.get('expiry') else None};self.save()
            self.ack(t,d,token,'recibido');log.info('Transferencia %s recibida',t['id_transferencia'])
        except Exception as exc:
            detalle = (type(exc).__name__ + ': ' + str(exc))[:500] if isinstance(exc, ValueError) else type(exc).__name__ + ': recurso no recibido'
            self.ack(t,d,token,'error',detalle);log.warning('Transferencia %s: %s',t['id_transferencia'],detalle)
    def remove(self,rel):
        if rel:rr.resolve(rel).unlink(missing_ok=True)
    def apply(self,t,d):
        meta=self.meta(t);key=self.key(t);entry=self.local.get(key,{})
        staged=entry.get('staged',{}).get(str(t['id_transferencia']))
        if not staged:
            self.repo.execute("UPDATE transferencias_destinos SET estado='error',ultimo_error='Falta registro local; reintentar',ultimo_intento_en=NOW(6) WHERE id_transferencia=? AND id_dispositivo=? AND estado='recibido'",(t['id_transferencia'],d))
            return
        version=int(t['version_objetivo']);op=t['operacion'];rel=t['ruta_relativa']
        if op=='eliminar':
            if meta and (int(meta['version'])!=version or (meta.get('activo',True) and (meta.get('expiry') is None or float(meta['expiry'])>time.time()))):return
            if entry.get('active')==rel:
                if t['tipo_recurso']=='captura_ia':self.remove(rel)
                entry.pop('active',None);entry.pop('expiry',None)
        else:
            if not meta or int(meta['version'])!=version or meta['ruta_relativa']!=rel or str(meta['sha256']).lower()!=str(t['sha256']).lower():return
            if rr.read(rel,t['tipo_mime'],t['sha256']) is None:
                self.repo.execute("UPDATE transferencias_destinos SET estado='error',ultimo_error='Archivo local ausente; reintentar',ultimo_intento_en=NOW(6) WHERE id_transferencia=? AND id_dispositivo=? AND estado='recibido'",(t['id_transferencia'],d));return
            old=entry.get('active');entry['active']=rel;entry['expiry']=staged.get('expiry')
            if old and old!=rel and t['tipo_recurso']=='captura_ia':self.remove(old)
        # Persistir antes de confirmar; conservar staging hasta ACK para reintentar ante fallo de red.
        self.save()
        self.repo.execute("UPDATE transferencias_destinos SET estado='aplicado',confirmado_en=NOW(6),ultimo_error=NULL WHERE id_transferencia=? AND id_dispositivo=? AND estado='recibido'",(t['id_transferencia'],d))
        entry['staged'].pop(str(t['id_transferencia']),None);self.save();log.info('Transferencia %s aplicada',t['id_transferencia'])
    def cleanup(self):
        now=time.time();changed=False
        for key,entry in self.local.items():
            if key.startswith('captura_ia:') and entry.get('expiry') and entry['expiry']<=now:
                self.remove(entry.pop('active',None));entry.pop('expiry',None);changed=True
            for tid,s in list(entry.get('staged',{}).items()):
                if s.get('expiry') and s['expiry']<=now:
                    if s['path']!=entry.get('active') and s['op']!='eliminar':self.remove(s['path'])
                    del entry['staged'][tid];changed=True
        if changed:self.save()
    def cleanup_cancelled(self,d):
        # Solicitudes terminales o borradas: liberar sólo staging que no esté publicado ni compartido.
        for key,entry in self.local.items():
            for tid,stage in list(entry.get('staged',{}).items()):
                rows=self.repo.query("SELECT t.estado AS estado_transferencia,d.estado FROM transferencias_recursos t LEFT JOIN transferencias_destinos d ON d.id_transferencia=t.id_transferencia AND d.id_dispositivo=? WHERE t.id_transferencia=?",(d,int(tid)))
                if rows and rows[0]['estado_transferencia'] not in ('cancelado','expirado','completado') and rows[0]['estado'] not in ('cancelado','expirado','aplicado',None):continue
                path=stage['path'];others=[s['path'] for i,s in entry['staged'].items() if i!=tid and s['op']!='eliminar']
                # El emisor y receptor comparten contenido: no borrar staging permanente
                # cancelado; puede ser la única copia fuente de otro equipo o reenvío.
                if key.startswith('captura_ia:') and stage['op']!='eliminar' and path!=entry.get('active') and path not in others:self.remove(path)
                del entry['staged'][tid];self.save()
    def tick(self,d):
        self.cleanup()
        self.cleanup_cancelled(d)
        rows=self.repo.query("""SELECT t.*,d.estado AS destino_estado FROM transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia) WHERE d.id_dispositivo=? AND t.estado IN ('pendiente','en_proceso') AND (t.expira_en IS NULL OR t.expira_en>NOW(6)) AND (d.estado='recibido' OR (d.intentos<10 AND (d.estado='pendiente' OR (d.estado='error' AND d.ultimo_intento_en<DATE_SUB(NOW(6),INTERVAL 15 SECOND)) OR (d.estado='en_proceso' AND d.reserva_hasta<NOW(6))))) ORDER BY t.id_transferencia LIMIT 20""",(d,))
        for t in rows:
            try:
                if t['destino_estado']=='recibido':self.apply(t,d)
                else:self.receive(t,d)
            except Exception as exc:log.warning('Sincronización %s: %s',t['id_transferencia'],type(exc).__name__)

def start_sync(stop):
    if os.getenv('OBREVISION_SYNC','1')=='0':return None
    def work():
        from .repository import Repository
        receiver=None;d=None;lockfile=None
        while not stop.is_set():
            try:
                if receiver is None:
                    rr.prepare()
                    if lockfile is None:
                        f=(rr.DATA/'transferencias'/'worker.lock').open('a+b')
                        try:
                            if os.name=='nt':
                                import msvcrt
                                f.seek(0,2)
                                if f.tell()==0:f.write(b'0');f.flush()
                                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                            else:
                                import fcntl
                                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                            lockfile=f
                        except OSError:
                            f.close();stop.wait(5);continue
                    if not log.handlers:
                        from logging.handlers import RotatingFileHandler
                        handler=RotatingFileHandler(rr.DATA/'logs'/'sincronizacion.log',maxBytes=524288,backupCount=2,encoding='utf-8');handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'));log.addHandler(handler);log.setLevel(logging.INFO)
                    receiver=Receiver(Repository())
                receiver.cleanup()
                if d is None:d=register(receiver.repo)
                receiver.tick(d)
            except Exception as exc:log.warning('Sincronización pendiente: %s',type(exc).__name__);d=None
            stop.wait(5)
        if lockfile:lockfile.close()
    thread=threading.Thread(target=work,daemon=True,name='ObreVisionSync');thread.start();return thread
