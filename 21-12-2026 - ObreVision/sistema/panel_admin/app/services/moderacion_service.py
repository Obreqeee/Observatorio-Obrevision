"""Moderación transaccional. Las bajas conservan el historial y no publican archivos sin ACK."""
import json
from app.database.db_connection import get_connection
from app.services.permisos_service import requiere_operativo, requiere_obregestor
from app.services import auditoria_service

# tabla, PK, nombre, columna de visibilidad
ENT = {
 'especie': ('especies','id_especie','nombre_comun','visible'),
 'categoria': ('categorias_aves','id_categoria','nombre_categoria','visible'),
 'imagen': ('imagenes_especies','id_imagen','nombre_archivo','activo'),
 'recurso': ('recursos_interactivos','id_recurso','titulo','activo'),
 'pregunta': ('preguntas_quiz','id_pregunta','pregunta','activo'),
 'contenido_juego': ('contenidos_minijuego','id_contenido','tipo_contenido','activo'),
}
MEDIA={'imagen':'imagen_especie','recurso':'recurso_interactivo'}

def spec(kind):
    if kind not in ENT: raise ValueError('Tipo de contenido no autorizado.')
    return ENT[kind]

def snapshot(raw):
    try:
        obj=json.loads(raw or '{}')
        return obj if isinstance(obj,dict) and obj.get('version_moderacion')==1 else None
    except (ValueError,TypeError):return None

def pending_keys(cur,exclude=None):
    cur.execute("SELECT id_solicitud,entidad,id_registro,copia_registro FROM solicitudes_eliminacion WHERE estado='pendiente'")
    out=set()
    for row in cur.fetchall():
        if row['id_solicitud']==exclude:continue
        out.add((row['entidad'],int(row['id_registro'])))
        s=snapshot(row['copia_registro'])
        if s:out.update((x['kind'],int(x['id'])) for x in s['items'])
    return out

def assert_editable(cur,kind,ident=None,*,species=None,category=None,resource=None):
    keys=pending_keys(cur)
    checks=[(kind,ident),('especie',species),('categoria',category),('recurso',resource)]
    # Una creación tampoco puede ingresar a una especie/categoría en revisión.
    if species:
        cur.execute('SELECT id_categoria,estado_registro FROM especies WHERE id_especie=%s',(int(species),));r=cur.fetchone()
        if r:checks.append(('categoria',r['id_categoria']))
    if any(v is not None and (k,int(v)) in keys for k,v in checks):
        raise ValueError('Contenido en revisión de eliminación. Espera la decisión del Desarrollador.')

def guard(kind,ident=None,**kwargs):
    con=get_connection();cur=con.cursor(dictionary=True)
    try:assert_editable(cur,kind,ident,**kwargs)
    finally:cur.close();con.close()

def row(cur,kind,ident):
    table,pk,_,_=spec(kind)
    cur.execute(f'SELECT * FROM {table} WHERE {pk}=%s FOR UPDATE',(int(ident),));return cur.fetchone()

def collect(cur,kind,ident):
    """Snapshot de visibilidad solamente; no duplica BLOBs."""
    result={}
    def add(k,r):
        if not r:return
        _,pk,_,flag=spec(k); key=(k,int(r[pk]));result[key]={'kind':k,'id':key[1],'visible':int(bool(r[flag]))}
        if 'estado_registro' in r:result[key]['state']=r['estado_registro']
    def related(k,col,value):
        table,_,_,_=spec(k)
        _,pk,_,flag=spec(k)
        cols=f'{pk},{flag}'+(',estado_registro' if k in ('especie','categoria') else '')
        cur.execute(f'SELECT {cols} FROM {table} WHERE {col}=%s FOR UPDATE',(value,))
        rr=cur.fetchall()
        for r in rr:add(k,r)
        return rr
    root=row(cur,kind,ident)
    if not root:raise ValueError('El registro ya no existe.')
    add(kind,root)
    birds=[]
    if kind=='categoria':
        birds=[r['id_especie'] for r in related('especie','id_categoria',ident)]
        related('pregunta','id_categoria',ident);related('recurso','id_categoria',ident)
    elif kind=='especie':birds=[ident]
    for bird in birds:
        for k in ('imagen','recurso','pregunta','contenido_juego'):related(k,'id_especie',bird)
    for k,i in list(result):
        if k=='recurso':related('contenido_juego','id_recurso',i)
    return root,list(result.values())

def assert_no_transfers(cur,items):
    for x in items:
        if x['kind'] not in MEDIA:continue
        cur.execute("SELECT id_transferencia FROM transferencias_recursos WHERE tipo_recurso=%s AND id_recurso=%s AND estado IN ('pendiente','en_proceso','error') FOR UPDATE",(MEDIA[x['kind']],x['id']))
        if cur.fetchall():raise ValueError('Hay una transferencia pendiente de un recurso relacionado. Resuélvela o cancélala antes de eliminar.')

def hide(cur,items):
    for x in items:
        table,pk,_,flag=spec(x['kind']);extra=",estado_registro='pendiente_eliminacion'" if 'state' in x else ''
        cur.execute(f'UPDATE {table} SET {flag}=0{extra} WHERE {pk}=%s',(x['id'],))

def restore(cur,items):
    for x in items:
        table,pk,_,flag=spec(x['kind']);args=[x['visible']];extra=''
        if 'state' in x:extra=',estado_registro=%s';args.append(x['state'])
        cur.execute(f'UPDATE {table} SET {flag}=%s{extra} WHERE {pk}=%s',(*args,x['id']))

def delete_media(cur,kind,r):
    from app.transferencias_v3 import TABLES,destinations,insert_transfer,register
    from app.media_v3 import safe_path
    code=MEDIA[kind]; table,pk,ver,_,_=TABLES[code]
    rel=r.get('ruta_relativa')
    if rel:
        safe_path(rel)  # nunca se programa una eliminación fuera del almacenamiento gestionado
        targets=destinations(cur,code,r)
        # Incluir también equipos desactivados que recibieron el archivo: la orden queda pendiente hasta su retorno.
        cur.execute("SELECT DISTINCT d.id_dispositivo FROM transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia) WHERE t.tipo_recurso=%s AND t.id_recurso=%s AND t.ruta_relativa=%s AND d.estado IN ('recibido','aplicado')",(code,r[pk],rel))
        targets=sorted(set(targets)|{x['id_dispositivo'] for x in cur.fetchall()})
        if targets:
            tid=insert_transfer(cur,code,r[pk],'eliminar',int(r[ver])+1,rel,None,None,targets,register(cur,'sistema_3_admin'))
            cur.execute("UPDATE transferencias_recursos SET estado='en_proceso' WHERE id_transferencia=%s",(tid,))
    cur.execute(f'DELETE FROM {table} WHERE {pk}=%s',(r[pk],))

def finalize(cur,kind,ident,items):
    r=row(cur,kind,ident)
    if not r:return 'Registro ya retirado.'
    # No destruir relaciones de observaciones históricas ni taxonomía vigente.
    if kind=='especie':
        cur.execute('SELECT COUNT(*) AS n FROM avistamientos WHERE id_especie=%s',(ident,));historical=cur.fetchone()['n']
        cur.execute('SELECT COUNT(*) AS n FROM avistamientos_recientes WHERE id_especie=%s',(ident,));recent=cur.fetchone()['n']
        archive=bool(historical or recent)
    elif kind=='categoria':
        cur.execute('SELECT COUNT(*) AS n FROM especies WHERE id_categoria=%s',(ident,));archive=bool(cur.fetchone()['n'])
    else:archive=False
    assert_no_transfers(cur,items)
    if kind=='contenido_juego':
        # Una fila inactiva evita que S2 resucite los datos locales de respaldo.
        return 'Documento retirado del juego (inactivo). Se conserva para trazabilidad.'
    # Retirar también las dependencias educativas del catálogo; conservar las filas dependientes
    # de especies/categorías archivadas para restauración manual y trazabilidad.
    if archive:
        for x in items:
            if 'state' in x:
                t,pk,_,_=spec(x['kind']);cur.execute(f"UPDATE {t} SET estado_registro='deshabilitado' WHERE {pk}=%s",(x['id'],))
        return 'Archivado y oculto con sus contenidos relacionados para conservar el historial o la clasificación.'
    # Para una especie eliminable, borrar sus imágenes y recursos mediante protocolo V3 antes del FK CASCADE.
    # Preguntas y contenidos vinculados se conservan ocultos (FK SET NULL).
    for x in items:
        if x['kind'] in MEDIA and (x['kind'],x['id'])!=(kind,ident):
            child=row(cur,x['kind'],x['id'])
            if child and kind in ('especie','categoria'):delete_media(cur,x['kind'],child)
        if 'state' in x and (x['kind'],x['id'])!=(kind,ident):
            t,pk,_,_=spec(x['kind']);cur.execute(f"UPDATE {t} SET estado_registro='deshabilitado' WHERE {pk}=%s",(x['id'],))
    if kind in MEDIA:delete_media(cur,kind,r)
    else:
        t,pk,_,_=spec(kind);cur.execute(f'DELETE FROM {t} WHERE {pk}=%s',(ident,))
    return 'Registro eliminado del catálogo. Retiro de archivos remotos en cola cuando corresponda.'

def request(kind,ident,reason):
    spec(kind);ident=int(ident);reason=str(reason or '').strip()[:500]
    if len(reason)<5:raise ValueError('Indica el motivo (mínimo 5 caracteres).')
    con=get_connection();cur=con.cursor(dictionary=True)
    try:
        actor=requiere_operativo('solicitar o eliminar contenido',cursor=cur)
        root,items=collect(cur,kind,ident)
        if pending_keys(cur)&{(x['kind'],x['id']) for x in items}:raise ValueError('Ya existe una solicitud relacionada pendiente.')
        assert_no_transfers(cur,items)
        _,_,name,flag=spec(kind)
        snap={'version_moderacion':1,'items':items,'registro':auditoria_service._limpiar(root)}
        cur.execute('''INSERT INTO solicitudes_eliminacion (entidad,id_registro,nombre_registro,motivo,estado_anterior,visible_anterior,solicitado_por,solicitado_por_usuario,copia_registro) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)''',(kind,ident,str(root.get(name) or f'{kind} #{ident}')[:150],reason,root.get('estado_registro') or 'activo',int(bool(root[flag])),actor['id_usuario'],actor['usuario'],json.dumps(snap,ensure_ascii=False,default=str)))
        sid=cur.lastrowid;hide(cur,items);msg='Solicitud enviada. Contenido relacionado oculto hasta resolverla.'
        direct=actor['rol']=='obregestor_admin'
        if direct:
            msg=finalize(cur,kind,ident,items)
            cur.execute("UPDATE solicitudes_eliminacion SET estado='aprobada',resuelto_por=%s,resuelto_por_usuario=%s,resuelto_en=NOW(),observacion_resolucion=%s WHERE id_solicitud=%s",(actor['id_usuario'],actor['usuario'],msg,sid))
        auditoria_service.registrar('eliminacion','eliminacion_directa' if direct else 'eliminacion_solicitada',msg,entidad=kind,id_entidad=ident,detalle={'solicitud':sid,'motivo':reason,'afectados':len(items)},cursor=cur)
        con.commit();return {'mensaje':msg,'id_solicitud':sid}
    except Exception:con.rollback();raise
    finally:cur.close();con.close()

def decide(sid,action,reason):
    if action not in ('aprobar','rechazar'):raise ValueError('Decisión inválida.')
    con=get_connection();cur=con.cursor(dictionary=True)
    try:
        actor=requiere_obregestor('resolver solicitudes',cursor=cur)
        cur.execute("SELECT * FROM solicitudes_eliminacion WHERE id_solicitud=%s FOR UPDATE",(int(sid),));s=cur.fetchone()
        if not s or s['estado']!='pendiente':raise ValueError('Solicitud ya resuelta.')
        snap=snapshot(s['copia_registro'])
        if not snap:
            con.rollback()
            from app.services import eliminacion_service as old
            ok,msg=(old.aprobar if action=='aprobar' else old.rechazar)(int(sid),reason)
            if not ok:raise ValueError(msg)
            return {'mensaje':msg}
        if action=='aprobar':msg=finalize(cur,s['entidad'],int(s['id_registro']),snap['items'])
        else:restore(cur,snap['items']);msg='Solicitud rechazada. Visibilidad anterior restaurada.'
        cur.execute('UPDATE solicitudes_eliminacion SET estado=%s,resuelto_por=%s,resuelto_por_usuario=%s,resuelto_en=NOW(),observacion_resolucion=%s WHERE id_solicitud=%s',('aprobada' if action=='aprobar' else 'rechazada',actor['id_usuario'],actor['usuario'],(str(reason or '')+' | '+msg)[:500],int(sid)))
        auditoria_service.registrar('eliminacion','solicitud_'+action,msg,entidad=s['entidad'],id_entidad=s['id_registro'],cursor=cur)
        con.commit();return {'mensaje':msg}
    except Exception:con.rollback();raise
    finally:cur.close();con.close()

def list_requests(actor,state='pendiente'):
    con=get_connection();cur=con.cursor(dictionary=True)
    try:
        actual=requiere_operativo('consultar solicitudes',cursor=cur)
        sql='SELECT * FROM solicitudes_eliminacion WHERE 1=1';args=[]
        if actual['rol']!='obregestor_admin':sql+=' AND solicitado_por=%s';args.append(actual['id_usuario'])
        if state in ('pendiente','aprobada','rechazada','cancelada'):sql+=' AND estado=%s';args.append(state)
        cur.execute(sql+' ORDER BY id_solicitud DESC LIMIT 200',tuple(args));rows=cur.fetchall()
        for r in rows:
            s=snapshot(r.pop('copia_registro',None));items=s['items'] if s else []
            r['dependencias']=max(0,len(items)-1);r['imagenes']=sum(x['kind']=='imagen' for x in items)
        return rows
    finally:cur.close();con.close()
