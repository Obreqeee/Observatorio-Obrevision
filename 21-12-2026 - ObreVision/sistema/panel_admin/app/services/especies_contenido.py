"""Contenido por especie, sin colas de transferencia educativa."""
from app import repository as repo
from app.services import auditoria_service, sesion_service
from app.media_v3 import read_local
from app.publicacion_local import _lock
GAMES=('where','zoom','song','identify','image','quiz')

def _actor(actor):
    if actor.get('rol') not in ('admin','obregestor_admin'):raise PermissionError('Operación no autorizada')
    sesion_service.iniciar(actor)

def save_games(actor,p):
    _actor(actor); bird=int(p['id_especie']); games=p.get('juegos')
    if not isinstance(games,list) or any(x not in GAMES for x in games):raise ValueError('Selección de juegos inválida')
    codes=','.join(x for x in GAMES if x in games); photo=int(p.get('foto_minijuego_id') or 0) or None
    con=repo.mysql_conn()
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute('SELECT * FROM especies WHERE id_especie=%s FOR UPDATE',(bird,)); row=cur.fetchone()
            if not row:raise ValueError('Especie inexistente')
            if row.get('estado_registro')=='pendiente_eliminacion':raise ValueError('Especie pendiente de eliminación')
            if not {'participa_minijuegos','foto_minijuego_id','juegos_especie'}<=row.keys():raise ValueError('Ejecuta database/actualizar_especies.sql en MySQL Workbench para habilitar los minijuegos por especie.')
            if photo:
                cur.execute("SELECT id_imagen FROM imagenes_especies WHERE id_imagen=%s AND id_especie=%s AND tipo_imagen='ficha' AND activo=1",(photo,bird))
                if not cur.fetchone():raise ValueError('Selecciona una foto activa de esta especie')
            cur.execute('UPDATE especies SET participa_minijuegos=%s,foto_minijuego_id=%s,juegos_especie=%s WHERE id_especie=%s',(int(bool(codes)),photo,codes,bird))
            auditoria_service.registrar('contenido','juegos_especie_guardados','Configuración de juegos por especie',entidad='especie',id_entidad=bird,cursor=cur);con.commit()
            return {'mensaje':'Minijuegos guardados'}
        finally:cur.close()
    except Exception:con.rollback();raise
    finally:con.close()

def captures(bird):
    return repo.query("SELECT id_reciente,fecha_hora,confianza_maxima,expira_en FROM avistamientos_recientes WHERE id_especie=%s AND expira_en>NOW() ORDER BY fecha_hora DESC LIMIT 100",(int(bird),))

def capture_image(ident):
    rows=repo.query('SELECT ruta_relativa,sha256,tamano_bytes,tipo_mime FROM avistamientos_recientes WHERE id_reciente=%s AND expira_en>NOW()',(int(ident),))
    if not rows:return None
    r=rows[0]; mime=r['tipo_mime']
    if mime not in ('image/jpeg','image/png','image/webp'):return None
    data=read_local(r['ruta_relativa'],r['sha256'],r['tamano_bytes'])
    return (data,mime) if data else None

def remove(actor,p):
    _actor(actor); kind=p.get('tipo'); ident=int(p['id']); bird=int(p['id_especie'])
    con=repo.mysql_conn()
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute('SELECT * FROM especies WHERE id_especie=%s FOR UPDATE',(bird,)); sp=cur.fetchone()
            if not sp or sp.get('estado_registro')=='pendiente_eliminacion':raise ValueError('Especie no editable')
            if kind=='captura':
                cur.execute('SELECT id_reciente FROM avistamientos_recientes WHERE id_reciente=%s AND id_especie=%s FOR UPDATE',(ident,bird))
                if not cur.fetchone():raise ValueError('Captura inexistente')
                cur.execute('UPDATE avistamientos_recientes SET expira_en=NOW() WHERE id_reciente=%s AND id_especie=%s',(ident,bird))
                cur.execute("UPDATE transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia) SET d.estado='cancelado',d.token_proceso=NULL,d.reserva_hasta=NULL WHERE t.tipo_recurso='captura_ia' AND t.id_recurso=%s AND t.estado IN ('pendiente','en_proceso','error') AND d.estado IN ('pendiente','en_proceso','recibido','error')",(ident,))
                cur.execute("UPDATE transferencias_recursos SET estado='cancelado' WHERE tipo_recurso='captura_ia' AND id_recurso=%s AND estado IN ('pendiente','en_proceso','error')",(ident,))
            elif kind in ('imagen','audio'):
                table,pk,code=('imagenes_especies','id_imagen','imagen_especie') if kind=='imagen' else ('recursos_interactivos','id_recurso','recurso_interactivo')
                row=_lock(cur,code,ident)
                if row['id_especie']!=bird or (kind=='audio' and row['tipo']!='audio_especie'):raise ValueError('Recurso no pertenece a esta especie')
                if kind=='imagen' and sp.get('foto_minijuego_id')==ident:cur.execute('UPDATE especies SET foto_minijuego_id=NULL WHERE id_especie=%s',(bird,))
                # Mantener el archivo físico como copia recuperable; eliminar el registro del catálogo.
                cur.execute(f'DELETE FROM {table} WHERE {pk}=%s',(ident,))
            else:raise ValueError('Tipo de contenido inválido')
            auditoria_service.registrar('contenido','contenido_especie_retirado',f'{kind} #{ident} retirado del catálogo',entidad='especie',id_entidad=bird,cursor=cur);con.commit()
            return {'mensaje':'Captura retirada; el avistamiento histórico se conserva.' if kind=='captura' else 'Contenido retirado. Se conserva el archivo físico como respaldo.'}
        finally:cur.close()
    except Exception:con.rollback();raise
    finally:con.close()
