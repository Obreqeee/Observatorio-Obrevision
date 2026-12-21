"""Incidencias locales: Guía ve las propias; Desarrollador gestiona todas."""
from app.services import usuarios_service as u, auditoria_service as audit
from app.services.permisos_service import verificar_en_bd

ESTADOS=('pendiente','en_revision','resuelto')
PRIORIDADES=('baja','media','alta')

def operar(actor, accion, datos):
    cnx=u._conectar();cur=None
    try:
        cur=cnx.cursor(dictionary=True)
        uid=int(actor['id_usuario'])
        row=verificar_en_bd(cur,uid,bloquear=accion!='listar')
        if not row:raise PermissionError('Cuenta no autorizada.')
        dev=row['rol']==u.ROL_GESTOR
        if accion=='listar':
            filtro=[]; args=[]
            if not dev:filtro.append('id_autor=%s');args.append(uid)
            estado=datos.get('estado')
            if estado in ESTADOS:filtro.append('estado=%s');args.append(estado)
            where=' WHERE '+' AND '.join(filtro) if filtro else ''
            pagina=max(1,int(datos.get('pagina',1)))
            cur.execute('SELECT COUNT(*) AS total FROM obregestor_soporte'+where,tuple(args));total=cur.fetchone()['total']
            paginas=max(1,(total+19)//20);pagina=min(pagina,paginas)
            cur.execute('SELECT * FROM obregestor_soporte'+where+' ORDER BY id_incidencia DESC LIMIT 20 OFFSET %s',tuple(args)+((pagina-1)*20,))
            return {'registros':cur.fetchall(),'total':total,'pagina':pagina,'paginas':paginas}
        if accion=='crear':
            tipo=datos.get('tipo');prioridad=datos.get('prioridad');titulo=str(datos.get('titulo') or '').strip();descripcion=str(datos.get('descripcion') or '').strip()
            if tipo not in ('error','sugerencia') or prioridad not in PRIORIDADES or not 3<=len(titulo)<=150 or not 5<=len(descripcion)<=4000:raise ValueError('Completa los datos de la incidencia (descripción 5–4000 caracteres).')
            cur.execute('INSERT INTO obregestor_soporte(id_autor,autor,tipo,prioridad,titulo,descripcion) VALUES (%s,%s,%s,%s,%s,%s)',(uid,row['usuario'],tipo,prioridad,titulo,descripcion));ident=cur.lastrowid
            evento='incidencia_creada'
        elif accion=='actualizar':
            if not dev:raise PermissionError('Solo Desarrollador puede resolver incidencias.')
            ident=int(datos['id_incidencia']);estado=datos.get('estado');prioridad=datos.get('prioridad');respuesta=str(datos.get('respuesta') or '').strip()
            if estado not in ESTADOS or prioridad not in PRIORIDADES or len(respuesta)>4000:raise ValueError('Datos de resolución inválidos.')
            cur.execute('SELECT id_incidencia FROM obregestor_soporte WHERE id_incidencia=%s FOR UPDATE',(ident,))
            if not cur.fetchone():raise ValueError('Incidencia inexistente.')
            cur.execute('UPDATE obregestor_soporte SET estado=%s,prioridad=%s,respuesta=%s,actualizado_por=%s WHERE id_incidencia=%s',(estado,prioridad,respuesta,row['usuario'],ident));evento='incidencia_actualizada'
        else:raise ValueError('Acción inválida.')
        audit.registrar('soporte',evento,'Incidencia de soporte registrada o actualizada.',entidad='incidencia',id_entidad=ident,usuario=row,cursor=cur)
        cnx.commit();return {'mensaje':'Incidencia guardada.','id':ident}
    except Exception as e:
        cnx.rollback()
        if getattr(e,'errno',None)==1146:raise ValueError('Falta la migración de soporte 008_obregestor_soporte.sql. Solicita al DBA que la ejecute.') from None
        raise
    finally:u._cerrar(cnx,cur)
