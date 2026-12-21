"""Cola durable de avistamientos. Los JPG están únicamente en el contenido compartido.
La publicación SQL usa el esquema existente, una marca UUID y un bloqueo de MySQL
para hacer reintentos idempotentes incluso tras una respuesta de commit perdida.
"""
from datetime import datetime, timedelta
import hashlib, json, logging, threading, uuid, unicodedata
import rutas_recursos as rr
from services.avistamientos_ia_service import normalizar_origen_y_fuente, obtener_o_crear_dispositivo
from services.motor_monitoreo_ia import NOMBRES_ESPECIES

log=logging.getLogger(__name__)
_lock=threading.RLock()
_catalogo_vivo=None

def refrescar_catalogo(cn):
    """Sólo metadatos. Nunca descarga imágenes desde MySQL."""
    global _catalogo_vivo
    cur=cn.cursor(dictionary=True)
    try:
        cur.execute("SELECT id_especie,nombre_comun,codigo_modelo,reconocible_ia,visible,estado_registro FROM especies WHERE codigo_modelo IS NOT NULL")
        especies=cur.fetchall()
        cur.execute("SELECT id_imagen,id_especie,tipo_imagen,tipo_mime,ruta_relativa,sha256,es_principal,orden,activo FROM imagenes_especies WHERE tipo_imagen='icono' AND activo=1")
        imagenes=cur.fetchall()
        _catalogo_vivo={'especies':especies,'imagenes':imagenes}
    finally:
        cur.close();cn.rollback()

def soltar_catalogo_vivo():
    global _catalogo_vivo
    _catalogo_vivo=None

def _dir(name):
    p=rr.DATA/name;p.mkdir(parents=True,exist_ok=True);return p

def _json(path,d):rr.atomic(path,json.dumps(d,ensure_ascii=False,allow_nan=False).encode('utf-8'))

def _norm(t):return ''.join(c for c in unicodedata.normalize('NFKD',str(t or '').casefold()) if c.isalnum() and not unicodedata.combining(c))

def especie_local(codigo):
    d=_catalogo_vivo
    if d is None:
        try:d=json.loads((rr.ROOT/'catalogo_local.json').read_text(encoding='utf-8'))
        except (OSError,ValueError):return None,None
    for e in d.get('especies',[]):
        # El catálogo original no contiene codigo_modelo ni reconocible_ia.
        # Sólo usar nombre como fallback si esos campos no existen.
        match=e.get('codigo_modelo')==codigo if 'codigo_modelo' in e else _norm(e.get('nombre_comun'))==_norm(NOMBRES_ESPECIES.get(codigo))
        if not match or not e.get('visible',1) or not e.get('reconocible_ia',1) or e.get('estado_registro','activo')!='activo':continue
        icons=[i for i in d.get('imagenes',[]) if i.get('id_especie')==e['id_especie'] and i.get('tipo_imagen')=='icono' and i.get('activo',1)]
        icons.sort(key=lambda i:(-int(i.get('es_principal',0)),int(i.get('orden',0)),int(i.get('id_imagen',0))))
        return e, next((i for i in icons if i.get('ruta_relativa')),None)
    return None,None

def pendientes():return sorted(_dir('pendientes').glob('*.json'),key=lambda p:p.stat().st_mtime)

def guardar_local(tr):
    if tr.codigo not in NOMBRES_ESPECIES:return {'ok':False,'registrado':False,'motivo':'Clase no vinculada al modelo de aves'}
    origen,fuente=normalizar_origen_y_fuente(tr.origen,tr.fuente)
    e,icon=especie_local(tr.codigo)
    # Una especie deshabilitada no debe volver a aparecer por fallback.
    # El motor puede seguir mostrando sus cajas, pero sólo se publica si MySQL la autoriza.
    data=bytes(tr.imagen_jpg);sha=hashlib.sha256(data).hexdigest();ident=uuid.uuid4().hex
    rel=f'capturas/ia/{ident}.jpg'
    dest=rr.validate(rel,'image/jpeg',data,sha,len(data))
    t=datetime.now().replace(microsecond=0)
    conf=round(max(0,min(1,float(tr.confianza))),2);media=round(max(0,min(1,float(tr.confianza_promedio))),2)
    if len(tr.bbox)!=4:raise ValueError('bbox inválido')
    row=dict(uuid=ident,codigo=tr.codigo,fecha=t.isoformat(),origen=origen,fuente=fuente,confianza=conf,media=media,cantidad=max(1,int(tr.cantidad)),bbox=','.join(str(int(x)) for x in tr.bbox),ancho=int(tr.ancho_px),alto=int(tr.alto_px),ruta=rel,sha=sha,size=len(data))
    with _lock:
        rr.atomic(dest,data)
        _json(_dir('pendientes')/(ident+'.json'),row)
    blob=rr.read(icon['ruta_relativa'],icon['tipo_mime'],icon.get('sha256')) if icon else None
    return dict(ok=True,registrado=True,local=True,nombre=e['nombre_comun'] if e else NOMBRES_ESPECIES[tr.codigo],codigo=tr.codigo,id_especie=e['id_especie'] if e else None,confianza=conf,cantidad=row['cantidad'],icono=blob,icono_mime=icon['tipo_mime'] if icon else None)

def publicar(cn,row):
    """Una transacción. No BLOBs; la misma ruta sirve a Admin e Interactivo."""
    uid=str(uuid.UUID(hex=row['uuid']));marker='ObreVision IA '+uid
    fecha=datetime.fromisoformat(row['fecha']);expira=fecha+timedelta(hours=24)
    # Impide carreras entre copias del detector y reintentos ambiguos de commit.
    cur=cn.cursor(dictionary=True);locked=False
    try:
        cur.execute('SELECT GET_LOCK(%s, 2) AS acquired',('ov_ia_'+uid,))
        locked=bool(cur.fetchone()['acquired'])
        if not locked:return False,'registro ocupado'
        cur.execute('SELECT id_avistamiento FROM avistamientos WHERE observacion=%s LIMIT 1',(marker,))
        if cur.fetchone():cn.commit();return True,''
        cur.execute("SELECT id_especie FROM especies WHERE codigo_modelo=%s AND visible=1 AND reconocible_ia=1 AND estado_registro='activo' LIMIT 1",(row['codigo'],))
        e=cur.fetchone()
        if not e:cn.rollback();return False,'especie sin vínculo IA o deshabilitada'
        sid=int(e['id_especie']);did=obtener_o_crear_dispositivo(cur)
        cur.execute('''SELECT id_avistamiento FROM avistamientos WHERE id_especie=%s AND origen=%s AND fuente_video=%s AND fecha_hora BETWEEN DATE_SUB(%s, INTERVAL 39 SECOND) AND DATE_ADD(%s, INTERVAL 39 SECOND) LIMIT 1''',(sid,row['origen'],row['fuente'],fecha,fecha))
        if cur.fetchone():cn.rollback();return True,'cooldown'
        live=expira>datetime.now()
        if live:
            data=rr.read(row['ruta'],'image/jpeg',row['sha'])
            if not data or len(data)!=row['size']:cn.rollback();return False,'captura local ausente o dañada'
        cur.execute('''INSERT INTO avistamientos (id_especie,id_dispositivo,fecha_hora,confianza,confianza_promedio,cantidad_detectada,origen,fuente_video,bbox,valido,observacion,validacion_avistamiento) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s,'automatico')''',(sid,did,fecha,row['confianza'],row['media'],row['cantidad'],row['origen'],row['fuente'],row['bbox'],marker))
        aid=cur.lastrowid
        if live:
            cur.execute('''INSERT INTO avistamientos_recientes (id_avistamiento,id_especie,id_dispositivo,codigo_modelo,fecha_hora,confianza_maxima,confianza_promedio,cantidad_detectada,origen,fuente_video,bbox,imagen_blob,tipo_mime,peso_kb,ancho_px,alto_px,expira_en,ruta_relativa,sha256,tamano_bytes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NULL,'image/jpeg',%s,%s,%s,%s,%s,%s,%s)''',(aid,sid,did,row['codigo'],fecha,row['confianza'],row['media'],row['cantidad'],row['origen'],row['fuente'],row['bbox'],round(row['size']/1024),row['ancho'],row['alto'],expira,row['ruta'],row['sha'],row['size']))
            rid=cur.lastrowid
            cur.execute("INSERT INTO eventos_interaccion (id_dispositivo,tipo_evento,id_especie,resultado,detalle_json,fecha_hora) VALUES (%s,'ia_descubrimiento',%s,'identificado',%s,%s)",(did,sid,json.dumps(dict(id_reciente=rid,id_avistamiento=aid,codigo_modelo=row['codigo'],origen=row['origen'])),fecha))
        cn.commit();return True,''
    except Exception:
        cn.rollback();raise
    finally:
        if locked:
            try:cur.execute('SELECT RELEASE_LOCK(%s)',('ov_ia_'+uid,));cur.fetchone()
            except Exception:pass
        cur.close()

def sincronizar(cn,stop=None):
    n=0;err=''
    for p in pendientes()[:40]:
        if stop and stop.is_set():break
        try:
            row=json.loads(p.read_text(encoding='utf-8'));ok,motivo=publicar(cn,row)
            if not ok:
                err=motivo
                # Rotación: una especie sin vínculo no bloquea la siguiente tanda.
                p.touch()
                continue
            with _lock:
                _json(_dir('publicados')/p.name,row)
                p.unlink(missing_ok=True)
            n+=1
        except Exception as exc:
            err='error SQL '+str(getattr(exc,'errno',type(exc).__name__))
            log.warning('Avistamiento pendiente: %s',err);break
    return n,err

def limpiar_publicados():
    for p in _dir('publicados').glob('*.json'):
        try:
            row=json.loads(p.read_text(encoding='utf-8'))
            if datetime.fromisoformat(row['fecha'])+timedelta(hours=24)>datetime.now():continue
            if row['ruta']==f"capturas/ia/{uuid.UUID(hex=row['uuid']).hex}.jpg":rr.resolve(row['ruta']).unlink(missing_ok=True)
            p.unlink(missing_ok=True)
        except (OSError,ValueError,KeyError):continue
