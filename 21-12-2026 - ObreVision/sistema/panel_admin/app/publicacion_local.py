"""Publicación directa para paneles hermanos en el mismo equipo."""
from pathlib import Path
from app.media_v3 import EXT, digest, publish, read_local
from app.transferencias_v3 import TABLES, resource_folder


def _lock(cur,kind,ident):
    table,key,*_=TABLES[kind]
    cur.execute(f'SELECT * FROM {table} WHERE {key}=%s FOR UPDATE',(ident,))
    row=cur.fetchone()
    if not row:raise ValueError('Recurso inexistente')
    # Cancelar envíos heredados de este recurso, no borrar archivos ni capturas IA.
    cur.execute("SELECT id_transferencia FROM transferencias_recursos WHERE tipo_recurso=%s AND id_recurso=%s AND estado IN ('pendiente','en_proceso','error') FOR UPDATE",(kind,ident))
    for item in cur.fetchall():
        tid=item['id_transferencia']
        cur.execute("UPDATE transferencias_destinos SET estado='cancelado',token_proceso=NULL,reserva_hasta=NULL WHERE id_transferencia=%s AND estado IN ('pendiente','en_proceso','recibido','error')",(tid,))
        cur.execute('DELETE FROM transferencias_contenido WHERE id_transferencia=%s',(tid,))
        cur.execute("UPDATE transferencias_recursos SET estado='cancelado' WHERE id_transferencia=%s",(tid,))
    return row


def save_shared(cur,kind,ident,folder,data,mime):
    row=_lock(cur,kind,ident)
    table,key,ver,size,blob=TABLES[kind]
    sha=digest(data)
    if row.get('activo') and row.get('sha256')==sha and row.get('tipo_mime')==mime and read_local(row.get('ruta_relativa'),sha,len(data)):
        return int(row[ver])
    version=int(row[ver])+1 if row.get('ruta_relativa') or row.get(blob) or row.get('activo') else 1
    folder=resource_folder(kind,row)
    if kind=='recurso_interactivo' and row.get('tipo')=='audio_especie':
        folder += '/voz' if str(row.get('clave','')).startswith('audio_voz:') else '/canto'
    # Conservar binario legado si existe y no hay archivo verificado.
    if row.get(blob) and not read_local(row.get('ruta_relativa'),row.get('sha256'),row.get(size)):
        old=bytes(row[blob]); oldmime=row['tipo_mime']
        publish(f'{folder}/{ident}-legado-{digest(old)[:16]}.{EXT[oldmime]}',old,oldmime,digest(old),len(old))
    rel=f'{folder}/{ident}-v{version}-{sha[:16]}.{EXT[mime]}'
    path=publish(rel,data,mime,sha,len(data))
    cur.execute(f'UPDATE {table} SET activo=1,{ver}=%s,ruta_relativa=%s,tipo_mime=%s,sha256=%s,{size}=%s,{blob}=%s,nombre_archivo=%s WHERE {key}=%s',(version,rel,mime,sha,len(data),b'',Path(rel).name,ident))
    if kind=='imagen_especie':
        from PIL import Image
        with Image.open(path) as im:w,h=im.size
        cur.execute('UPDATE imagenes_especies SET ancho_px=%s,alto_px=%s,peso_kb=%s WHERE id_imagen=%s',(w,h,(len(data)+1023)//1024,ident))
    return version


def set_shared_active(cur,kind,ident,active):
    row=_lock(cur,kind,ident)
    table,key,ver,size,blob=TABLES[kind]
    if active and not read_local(row.get('ruta_relativa'),row.get('sha256'),row.get(size)):
        if not row.get(blob):raise ValueError('No existe archivo local. Vuelve a cargarlo.')
        save_shared(cur,kind,ident,'',bytes(row[blob]),row['tipo_mime'])
    else:
        cur.execute(f'UPDATE {table} SET activo=%s WHERE {key}=%s',(int(active),ident))
    return None
