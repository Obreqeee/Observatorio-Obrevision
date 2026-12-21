"""Fachada sobre los servicios MySQL compartidos de ObreGestor.
Las operaciones con privilegios reutilizan el chequeo del servicio original.
"""
import base64
import tempfile
from pathlib import Path
from app.services import sesion_service
from app import repository as repo

ADMIN='obregestor_admin'

def ready(actor):
    if repo.MODE!='mysql':
        raise ValueError('Esta función requiere MySQL institucional.')
    if not actor or actor.get('rol') not in ('admin',ADMIN):
        raise PermissionError('Sesión administrativa requerida.')
    sesion_service.iniciar(actor)

def gestor(actor):
    ready(actor)
    if actor.get('rol')!=ADMIN:raise PermissionError('Esta sección requiere ObreGestor-Admin.')

def analytics(actor,part,periodo='Últimos 7 días',id_sesion=None):
    ready(actor)
    from app.services import analitica_service as a
    if part=='actividad':return repo.plain(a.obtener_actividad(periodo))
    if part=='sesiones':return repo.plain(a.listar_sesiones(periodo))
    if part=='rendimiento':return repo.plain(a.obtener_rendimiento(periodo,id_sesion))
    if part=='detalle_sesion':return repo.plain(a.obtener_detalle_sesion(int(id_sesion)))
    raise ValueError('Operación analítica desconocida.')

def center(actor):
    gestor(actor)
    from app.services.centro_service import resumen_general
    return repo.plain(resumen_general())

def records(actor,busqueda=''):
    ready(actor)
    from app.services.registros_service import listar_avistamientos_recientes
    return repo.plain(listar_avistamientos_recientes(busqueda=busqueda,limite=120))

def delete_requests(actor,estado='pendiente'):
    gestor(actor)
    from app.services.eliminacion_service import listar_solicitudes
    return repo.plain(listar_solicitudes(estado=estado,limite=120))

def delete_decide(actor,op,id_solicitud,observacion):
    gestor(actor)
    from app.services import eliminacion_service as e
    if op=='aprobar':ok,msg=e.aprobar(int(id_solicitud),str(observacion or '')[:500])
    elif op=='rechazar':ok,msg=e.rechazar(int(id_solicitud),str(observacion or '')[:500])
    else:raise ValueError('Decisión no autorizada')
    if not ok:raise ValueError(msg)
    return {'mensaje':msg}

def status_change(actor,entity,id_record,status,reason):
    ready(actor)
    from app.services import eliminacion_service as e
    if entity not in ('especie','categoria'):
        raise ValueError('Entidad inválida')
    if status not in ('activo','deshabilitado','pendiente_eliminacion'):
        raise ValueError('Estado inválido')
    ok,msg=e.cambiar_estado(entity,int(id_record),status,str(reason or ''))
    if not ok:raise ValueError(msg)
    return {'mensaje':msg}

def backups(actor):
    gestor(actor)
    from app.services import respaldo_service as b
    return {'registros':repo.plain(b.listar_respaldos(limite=60)),
            'configuracion':repo.plain(b.obtener_configuracion()),
            'automatico':repo.plain(b.estado_automatico())}

def create_backup(actor,scope='general'):
    gestor(actor)
    from app.services import respaldo_service as b
    if scope not in b.ALCANCES:raise ValueError('Alcance no permitido')
    out=b.crear_respaldo(alcance=scope,tipo='manual')
    return {'mensaje':'Respaldo MySQL finalizado','resultado':repo.plain(out)}

def verify_backup(actor,backup_id):
    gestor(actor)
    from app.services import respaldo_service as b
    target=next((r for r in b.listar_respaldos(limite=300) if int(r['id_respaldo'])==int(backup_id)),None)
    if not target:raise ValueError('Respaldo desconocido')
    return repo.plain(b.verificar_respaldo(target['ruta']))

def backup_config(actor,p):
    gestor(actor)
    from app.services import respaldo_service as b
    result=b.guardar_configuracion(bool(p.get('activo')),int(p.get('frecuencia_horas',24)),p.get('alcance','general'),int(p.get('retencion',10)),str(p.get('directorio','')))
    return {'mensaje':'Configuración de respaldo actualizada','resultado':repo.plain(result)}

def user_action(actor,p):
    gestor(actor)
    from app.services import usuarios_service as u
    action=str(p.get('action',''))
    uid=int(p['id_usuario'])
    aid=int(actor['id_usuario'])
    if action=='estado':msg=u.cambiar_estado_usuario(aid,uid,bool(p.get('activo')))
    elif action=='rol':raise PermissionError('Asignación de roles reservada a MySQL por administración autorizada.')
    elif action=='restablecer':msg=u.restablecer_password(aid,uid,str(p.get('temporal') or ''))
    elif action=='eliminar':msg=u.eliminar_usuario(aid,uid,str(p.get('motivo') or ''))
    elif action=='restaurar':msg=u.restaurar_usuario(aid,uid,str(p.get('temporal') or ''))
    else:raise ValueError('Acción de usuario desconocida')
    return {'mensaje':msg}

def image_upload(actor,p):
    ready(actor)
    from app.services import imagenes_service as im
    raw=base64.b64decode(p.get('base64',''),validate=True)
    if not raw or len(raw)>6_000_000:raise ValueError('Tamaño de imagen fuera de rango (máximo 6 MB).')
    tipo=p.get('tipo_imagen')
    if tipo not in ('icono','ficha'):raise ValueError('Solo icono o ficha')
    orden=1 if tipo=='icono' else int(p.get('orden',1))
    if orden not in (1,2,3):raise ValueError('Orden de ficha entre 1 y 3')
    sexo=p.get('sexo') or None
    if sexo not in (None,'macho','hembra') or (tipo=='icono' and sexo):raise ValueError('Sexo inválido para este tipo de imagen.')
    # El servicio normaliza una sola vez y publica con el MIME y hash resultantes.
    with tempfile.TemporaryDirectory(prefix='obg_img_') as folder:
        original=Path(folder)/'origen';original.write_bytes(raw)
        ok,msg=im.guardar_imagen_especie(int(p['id_especie']),str(original),tipo,orden,es_principal=tipo=='icono',sexo=sexo)
        if not ok:raise ValueError(msg)
    return {'mensaje':msg}


def export_excel(actor,panel):
    gestor(actor)
    from app.services import exportacion_service as e
    if panel not in e.PANELES:raise ValueError('Panel de exportación desconocido')
    with tempfile.TemporaryDirectory(prefix='obg_export_') as folder:
        out=Path(folder)/e.nombre_sugerido(panel)
        e.exportar_panel(panel,str(out))
        return out.name,out.read_bytes()

def image_status(actor,imgid):
    ready(actor)
    from app.services.imagenes_service import alternar_estado_imagen
    ok,msg=alternar_estado_imagen(int(imgid))
    if not ok:raise ValueError(msg)
    return {'mensaje':msg}
