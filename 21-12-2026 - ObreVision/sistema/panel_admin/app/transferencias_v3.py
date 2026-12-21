"""Productor y coordinador de la cola V3. Un ObreGestor fuente por BD."""
import threading, time, uuid
from pathlib import Path
from app.media_v3 import ROOT, EXT, digest, publish, read_local, register, safe_path
from app.database.db_connection import get_connection

TABLES={'imagen_especie':('imagenes_especies','id_imagen','version_recurso','tamano_bytes','imagen_blob'), 'recurso_interactivo':('recursos_interactivos','id_recurso','revision','peso_bytes','contenido_blob')}
OPEN="('pendiente','en_proceso','error')"

def lock_resource(cur,kind,ident,supersede_sync=False):
    table,key,*_=TABLES[kind]
    cur.execute(f'SELECT * FROM {table} WHERE {key}=%s FOR UPDATE',(ident,))
    row=cur.fetchone()
    if not row:raise ValueError('Recurso inexistente')
    cur.execute(f'SELECT id_transferencia,operacion FROM transferencias_recursos WHERE tipo_recurso=%s AND id_recurso=%s AND estado IN {OPEN} FOR UPDATE',(kind,ident))
    pending=cur.fetchall()
    if pending and (not supersede_sync or any(t['operacion']!='sincronizar' for t in pending)):
        raise ValueError('Hay una transferencia pendiente para este recurso. Revisa sus destinos.')
    # Un reenvío de la versión publicada (p.ej. IA desconectada) no bloquea una edición nueva.
    # Cancelar sólo el reenvío; no altera la versión publicada ni sus confirmaciones aplicadas.
    for t in pending:
        tid=t['id_transferencia']
        cur.execute("UPDATE transferencias_destinos SET estado='cancelado',token_proceso=NULL,reserva_hasta=NULL WHERE id_transferencia=%s AND estado IN ('pendiente','en_proceso','recibido','error')",(tid,))
        cur.execute("UPDATE transferencias_recursos SET estado='cancelado' WHERE id_transferencia=%s",(tid,))
        cur.execute('DELETE FROM transferencias_contenido WHERE id_transferencia=%s',(tid,))
    return row

def destinations(cur,kind=None,row=None):
    roles="('sistema_2_interactivo','sistema_1_ia')" if kind=='imagen_especie' and row and row.get('tipo_imagen')=='icono' else "('sistema_2_interactivo')"
    cur.execute(f"SELECT id_dispositivo FROM dispositivos WHERE activo=1 AND tipo_sistema IN {roles} AND uuid_instalacion IS NOT NULL ORDER BY id_dispositivo")
    return [r['id_dispositivo'] for r in cur.fetchall()]

def insert_transfer(cur,kind,ident,operation,version,relative,mime,data,targets,origin):
    if not targets:raise ValueError('Primero inicia al menos un panel interactivo registrado en esta BD.')
    sha=digest(data) if data else None
    cur.execute('''INSERT INTO transferencias_recursos (uuid_solicitud,tipo_recurso,id_recurso,id_dispositivo_origen,operacion,version_objetivo,ruta_relativa,tipo_mime,sha256,tamano_bytes)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',(str(uuid.uuid4()),kind,ident,origin,operation,version,relative,mime,sha,len(data) if data else 0))
    tid=cur.lastrowid
    if data:cur.execute('INSERT INTO transferencias_contenido (id_transferencia,contenido) VALUES (%s,%s)',(tid,data))
    cur.executemany('INSERT INTO transferencias_destinos (id_transferencia,id_dispositivo) VALUES (%s,%s)',[(tid,d) for d in targets])
    return tid

def resource_folder(kind,row):
    if kind=='imagen_especie':
        return f'especies/{int(row["id_especie"])}/iconos' if row['tipo_imagen']=='icono' else f'especies/{int(row["id_especie"])}/imagenes/{row["sexo"]}'
    typ=row['tipo']; bird=row.get('id_especie'); cat=row.get('id_categoria')
    return {'fondo_categoria':f'categorias/{cat}/fondos','fondo_general':'fondos/general',
            'icono_categoria':f'categorias/{cat}/iconos','icono_interfaz':'iconos_interfaz',
            'audio_especie':f'especies/{bird}/audios','audio_ambiente':'audios/ambiente',
            'audio_interfaz':'audios/efectos','audio_juego':'minijuegos/audios','imagen_juego':'minijuegos/imagenes',
            'marca':'marca','otro':'otros'}[typ]

def enqueue(cur,kind,ident,folder,data,mime):
    row=lock_resource(cur,kind,ident,supersede_sync=True)
    table,key,version_col,*_=TABLES[kind]
    folder=resource_folder(kind,row)
    version=1 if not row['activo'] and not row['ruta_relativa'] and not row[ TABLES[kind][4] ] else int(row[version_col])+1
    relative=f'{folder}/{ident}-v{version}-{digest(data)[:16]}.{EXT[mime]}'
    origin=register(cur,'sistema_3_admin');targets=destinations(cur)
    if not targets:raise ValueError('Primero inicia al menos un panel interactivo registrado en esta BD.')
    # Resguardar un BLOB legado antes de que la activación lo sustituya.
    blobcol=TABLES[kind][4]
    if row.get(blobcol) and not row['ruta_relativa']:
        old=bytes(row[blobcol]);oldmime=row['tipo_mime']
        if oldmime not in EXT:raise ValueError('Formato legado no admitido; respalda antes de reemplazar.')
        publish(f'{folder}/{ident}-legado-{digest(old)[:16]}.{EXT[oldmime]}',old,oldmime,digest(old),len(old))
    publish(relative,data,mime,digest(data),len(data))
    return insert_transfer(cur,kind,ident,'reemplazar' if row['activo'] or row['ruta_relativa'] else 'agregar',version,relative,mime,data,targets,origin)

def hide_or_restore(cur,kind,ident,active,*,remove_remote=False):
    row=lock_resource(cur,kind,ident,supersede_sync=True)
    table,key,ver,size,blob=TABLES[kind]
    if bool(row['activo'])==active:return None
    if active:
        data=read_local(row['ruta_relativa'],row['sha256'],row[size]) or row[blob]
        if not data:raise ValueError('No existe copia fuente recuperable. Sube el archivo de nuevo.')
        if not row['ruta_relativa'] and row[blob]:
            # El BLOB legado ya está disponible en todos los lectores de MySQL.
            cur.execute(f'UPDATE {table} SET activo=1 WHERE {key}=%s',(ident,));return None
        # Si la misma versión fue aplicada por todos los equipos, sólo cambiar visibilidad.
        targets=set(destinations(cur))
        cur.execute("""SELECT DISTINCT d.id_dispositivo FROM transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia)
            WHERE t.tipo_recurso=%s AND t.id_recurso=%s AND t.version_objetivo=%s AND t.ruta_relativa=%s AND t.operacion<>'eliminar' AND t.estado='completado' AND d.estado='aplicado'""",(kind,ident,row[ver],row['ruta_relativa']))
        known={r['id_dispositivo'] for r in cur.fetchall()}
        if targets<=known:
            cur.execute(f'UPDATE {table} SET activo=1 WHERE {key}=%s',(ident,));return None
        return enqueue(cur,kind,ident,resource_folder(kind,row),bytes(data),row['tipo_mime'])
    if not row['ruta_relativa'] or not remove_remote:
        # Recurso legado: ocultación lógica sin tocar sus binarios previos.
        cur.execute(f'UPDATE {table} SET activo=0 WHERE {key}=%s',(ident,));return None
    return insert_transfer(cur,kind,ident,'eliminar',int(row[ver])+1,row['ruta_relativa'],None,None,destinations(cur,kind,row),register(cur,'sistema_3_admin'))

def coordinator_once(con):
    cur=con.cursor(dictionary=True)
    try:
        origin=register(cur,'sistema_3_admin')
        # Bloquear cada transferencia hasta commit. Solo la fuente original coordina.
        cur.execute("SELECT * FROM transferencias_recursos WHERE id_dispositivo_origen=%s AND tipo_recurso IN ('imagen_especie','recurso_interactivo') AND estado IN ('pendiente','en_proceso') ORDER BY id_transferencia LIMIT 100 FOR UPDATE",(origin,))
        for t in cur.fetchall():
            tid=t['id_transferencia'];kind=t['tipo_recurso'];table,key,ver,size,blob=TABLES[kind]
            cur.execute('SELECT estado FROM transferencias_destinos WHERE id_transferencia=%s FOR UPDATE',(tid,));states=[r['estado'] for r in cur.fetchall()]
            if not states:continue
            if t['estado']=='pendiente' and all(s in ('recibido','aplicado') for s in states):
                if t['operacion']!='sincronizar':
                    if t['operacion']=='eliminar':
                        cur.execute(f'UPDATE {table} SET activo=0,{ver}=%s WHERE {key}=%s',(t['version_objetivo'],t['id_recurso']))
                    else:
                        # Source must still be recoverable before publishing metadata.
                        if not read_local(t['ruta_relativa'],t['sha256'],t['tamano_bytes']):continue
                        name=Path(t['ruta_relativa']).name
                        cur.execute(f'''UPDATE {table} SET activo=1,{ver}=%s,ruta_relativa=%s,tipo_mime=%s,sha256=%s,{size}=%s,{blob}=%s,nombre_archivo=%s WHERE {key}=%s''',(t['version_objetivo'],t['ruta_relativa'],t['tipo_mime'],t['sha256'],t['tamano_bytes'],b'',name,t['id_recurso']))
                        if kind=='imagen_especie':
                            from PIL import Image
                            with Image.open(safe_path(t['ruta_relativa'])) as im:w,h=im.size
                            cur.execute('UPDATE imagenes_especies SET ancho_px=%s,alto_px=%s,peso_kb=%s WHERE id_imagen=%s',(w,h,(int(t['tamano_bytes'])+1023)//1024,t['id_recurso']))
                cur.execute("UPDATE transferencias_recursos SET estado='en_proceso' WHERE id_transferencia=%s",(tid,))
            elif t['estado']=='en_proceso' and all(s=='aplicado' for s in states):
                cur.execute('DELETE FROM transferencias_contenido WHERE id_transferencia=%s',(tid,))
                cur.execute("UPDATE transferencias_recursos SET estado='completado',completado_en=NOW(6) WHERE id_transferencia=%s",(tid,))
        con.commit()
        con.commit()
    finally:cur.close()

def status():
    con=get_connection()
    try:
        cur=con.cursor(dictionary=True)
        cur.execute('''SELECT t.id_transferencia,t.tipo_recurso,t.id_recurso,t.operacion,t.version_objetivo,t.estado,d.id_dispositivo,p.nombre_dispositivo,d.estado AS destino_estado,d.intentos,d.ultimo_error FROM transferencias_recursos t LEFT JOIN transferencias_destinos d USING(id_transferencia) LEFT JOIN dispositivos p USING(id_dispositivo) ORDER BY t.id_transferencia DESC LIMIT 200''')
        return cur.fetchall()
    finally:con.close()

def retry(actor,tid,device):
    if actor.get('rol')!='obregestor_admin':raise PermissionError('Solo Desarrollador puede reintentar transferencias.')
    con=get_connection()
    try:
        cur=con.cursor(dictionary=True)
        origin=register(cur,'sistema_3_admin')
        cur.execute("""UPDATE transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia) SET d.estado='pendiente',d.intentos=0,d.reserva_hasta=NULL,d.token_proceso=NULL,d.ultimo_error=NULL WHERE d.id_transferencia=%s AND d.id_dispositivo=%s AND d.estado='error' AND t.estado IN ('pendiente','en_proceso') AND (t.id_dispositivo_origen=%s OR (t.tipo_recurso='captura_ia' AND t.expira_en>NOW(6)))""",(int(tid),int(device),origin))
        if not cur.rowcount:raise ValueError('No existe un destino con error recuperable de este administrador.')
        from app.services import sesion_service,auditoria_service
        sesion_service.iniciar(actor)
        auditoria_service.registrar('contenido','transferencia_reintento',f'Reintento {int(tid)}, destino {int(device)}',entidad='recurso',cursor=cur)
        con.commit();return {'mensaje':'Reintento solicitado.'}
    except Exception:con.rollback();raise
    finally:con.close()

def cancel(actor,tid):
    if actor.get('rol')!='obregestor_admin':raise PermissionError('Solo Desarrollador puede cancelar transferencias.')
    con=get_connection()
    try:
        cur=con.cursor(dictionary=True);origin=register(cur,'sistema_3_admin')
        cur.execute("SELECT estado FROM transferencias_recursos WHERE id_transferencia=%s AND id_dispositivo_origen=%s FOR UPDATE",(int(tid),origin))
        row=cur.fetchone()
        if not row or row['estado']!='pendiente':raise ValueError('Solo se cancela una transferencia propia todavía no publicada.')
        cur.execute("UPDATE transferencias_destinos SET estado='cancelado',token_proceso=NULL,reserva_hasta=NULL WHERE id_transferencia=%s",(int(tid),))
        cur.execute("DELETE FROM transferencias_contenido WHERE id_transferencia=%s",(int(tid),))
        cur.execute("UPDATE transferencias_recursos SET estado='cancelado' WHERE id_transferencia=%s",(int(tid),))
        from app.services import sesion_service,auditoria_service
        sesion_service.iniciar(actor)
        auditoria_service.registrar('contenido','transferencia_cancelacion',f'Cancelación {int(tid)}',entidad='recurso',cursor=cur)
        con.commit();return {'mensaje':'Transferencia cancelada. El recurso publicado se conserva.'}
    except Exception:con.rollback();raise
    finally:con.close()

_started=False

def start():
    global _started
    if _started:return
    _started=True
    def run():
        while True:
            con=None
            try:
                con=get_connection();coordinator_once(con)
                from app.services.inicio_service import receive_captures
                cur=con.cursor(dictionary=True)
                try:device=register(cur,'sistema_3_admin');con.commit()
                finally:cur.close()
                receive_captures(con,device)
            except Exception as e:
                if con:con.rollback()
                print('Coordinador multimedia:',type(e).__name__, 'errno=',getattr(e,'errno',None), flush=True)
            finally:
                if con:con.close()
            time.sleep(5)
    threading.Thread(target=run,daemon=True,name='ObreGestorTransferencias').start()
