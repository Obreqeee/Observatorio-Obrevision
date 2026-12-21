"""Repositorio de ObreGestor: exclusivamente MySQL local, sin SQLite."""
import os, datetime, decimal, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MODE='mysql'

TABLES={'especies','categorias_aves','preguntas_quiz','avistamientos_recientes','imagenes_especies','minijuegos_config'}
PK={'especies':'id_especie','categorias_aves':'id_categoria','preguntas_quiz':'id_pregunta','imagenes_especies':'id_imagen','minijuegos_config':'id_minijuego'}
FIELDS={
'especies':('id_categoria','nombre_comun','nombre_cientifico','codigo_modelo','descripcion','habitat','alimentacion','estado_conservacion','actividad','tipo_presencia','reconocible_ia','prioridad_ia','es_destacada','participa_minijuegos','foto_minijuego_id','dato_curioso','validacion_local','visible','estado_registro'),
'categorias_aves':('nombre_categoria','descripcion','visible','estado_registro'),
'preguntas_quiz':('id_especie','id_categoria','pregunta','alternativa_a','alternativa_b','alternativa_c','alternativa_d','respuesta_correcta','dificultad','activo'),
'minijuegos_config':('titulo','descripcion','dificultad','tiempo_limite_segundos','activo'),
}

def plain(obj):
    if isinstance(obj,dict): return {str(k):plain(v) for k,v in obj.items() if str(k).casefold() not in ('_credential_stamp','imagen_blob','password_hash','contrasena','password','db_password','password_temporal','password_nueva','password_confirmacion')}
    if isinstance(obj,(list,tuple)):return [plain(x) for x in obj]
    if isinstance(obj,(datetime.date,datetime.datetime)):return obj.isoformat(sep=' ') if isinstance(obj,datetime.datetime) else obj.isoformat()
    if isinstance(obj,(decimal.Decimal,)):return float(obj)
    if isinstance(obj,(bytes,bytearray)):return None
    return obj

def mysql_conn():
    from app.database.db_connection import get_connection
    con=get_connection()
    if con is None: raise RuntimeError('MySQL no disponible. Revisa el perfil seguro y el servicio MySQL local.')
    return con

def sqlconn():
    return mysql_conn()

def query(q,params=()):
    con=mysql_conn()
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute(q,tuple(params))
            return plain(cur.fetchall())
        finally:
            cur.close()
    finally:
        con.close()

def table(table,search='',limit=200):
    if table not in TABLES:raise ValueError('Sección no autorizada')
    limit=min(max(int(limit),1),400)
    if table=='imagenes_especies':
        return query('SELECT id_imagen,id_especie,tipo_imagen,sexo,orden,nombre_archivo,tipo_mime,ancho_px,alto_px,es_principal,activo FROM imagenes_especies ORDER BY id_imagen DESC LIMIT %s',(limit,))
    q=('SELECT e.*,c.nombre_categoria FROM especies e LEFT JOIN categorias_aves c ON e.id_categoria=c.id_categoria' if table=='especies' else
       'SELECT id_reciente,id_avistamiento,id_especie,id_dispositivo,codigo_modelo,fecha_hora,confianza_maxima,confianza_promedio,cantidad_detectada,origen,fuente_video,bbox,expira_en,creado_en FROM avistamientos_recientes' if table=='avistamientos_recientes' else
       'SELECT * FROM '+table)
    params=[]
    if search.strip():
        fields={'especies':['nombre_comun','nombre_cientifico','codigo_modelo'], 'categorias_aves':['nombre_categoria','descripcion'], 'preguntas_quiz':['pregunta'], 'avistamientos_recientes':['codigo_modelo'], 'minijuegos_config':['titulo','descripcion']}[table]
        q+=' WHERE ('+' OR '.join(f'COALESCE({f},\'\') LIKE %s' for f in fields)+')';params=['%'+search.strip()[:80]+'%']*len(fields)
    q+=' ORDER BY '+ ('id_reciente DESC' if table=='avistamientos_recientes' else PK.get(table,'id_avistamiento')+' DESC')+' LIMIT %s'
    params.append(limit)
    return query(q,params)

def summary():
    # Diferenciar conexión fallida de 0 registros.
    sp=query('SELECT COUNT(*) AS n FROM especies')[0]['n'];cats=query('SELECT COUNT(*) AS n FROM categorias_aves')[0]['n']
    ia=query("SELECT COUNT(*) AS n FROM especies WHERE reconocible_ia=1 AND visible=1 AND TRIM(COALESCE(codigo_modelo,''))<>''")[0]['n']
    count=query("SELECT COUNT(*) AS n FROM avistamientos WHERE fecha_hora>=CURDATE() AND fecha_hora<CURDATE()+INTERVAL 1 DAY AND valido=1")[0]['n']
    distribution=query('SELECT c.nombre_categoria AS nombre, COUNT(e.id_especie) AS cantidad FROM categorias_aves c LEFT JOIN especies e ON c.id_categoria=e.id_categoria GROUP BY c.id_categoria,c.nombre_categoria ORDER BY c.id_categoria')
    return {'total_especies':sp,'total_categorias':cats,'especies_ia':ia,'eventos_hoy':count,'categorias':distribution,'modo':MODE}

def validate(table,d):
    if table=='especies':
        for k in ('nombre_comun','nombre_cientifico'):
            if not str(d.get(k,'')).strip():raise ValueError('Completa nombre común y científico.')
        if not d.get('id_categoria'):raise ValueError('Selecciona un hábitat.')
    if table=='categorias_aves' and not str(d.get('nombre_categoria','')).strip():raise ValueError('Falta nombre de la categoría.')
    if table=='minijuegos_config':
        if len(str(d.get('titulo','')).strip())<3 or len(str(d.get('titulo','')))>150: raise ValueError('El título del juego debe tener entre 3 y 150 caracteres.')
        if d.get('dificultad') not in ('facil','media','dificil'): raise ValueError('Dificultad inválida.')
        if len(str(d.get('descripcion') or ''))>2000: raise ValueError('Descripción demasiado extensa.')
    if table=='preguntas_quiz':
        for k in ('pregunta','alternativa_a','alternativa_b','alternativa_c','alternativa_d'):
            if len(str(d.get(k,'')).strip())<2:raise ValueError('Completa la pregunta y las cuatro alternativas.')
        if str(d.get('respuesta_correcta','')).upper() not in 'ABCD':raise ValueError('Respuesta correcta inválida')

def write(table, data, id_value, actor):
    if table not in FIELDS: raise ValueError('Edición no autorizada.')
    validate(table,data)
    return write_mysql(table,data,id_value,actor)

def write_mysql(table,d,id_value,actor):
    from app.services import especies_service,categorias_service,preguntas_service,sesion_service
    sesion_service.iniciar(actor)
    if table in ('especies','categorias_aves'):
        # El ciclo de vida no puede saltarse la petición/auditoría desde /api/save.
        # Mantener el estado original cuando se editan campos educativos.
        if id_value:
            actual=query('SELECT * FROM '+table+' WHERE '+PK[table]+'=%s',(int(id_value),))
            if not actual:raise ValueError('Registro inexistente.')
            estado=actual[0]['estado_registro']
            if estado=='pendiente_eliminacion':
                raise ValueError('Registro pendiente de eliminación: espera decisión de Desarrollador.')
            d=dict(d,estado_registro=estado)
            if table=='especies':
                for k in ('participa_minijuegos','foto_minijuego_id'):
                    if k not in d:d[k]=actual[0].get(k,1 if k=='participa_minijuegos' else None)
        else:
            d=dict(d,estado_registro='activo')
    if table=='especies':
        fn=especies_service.actualizar_especie if id_value else especies_service.crear_especie
        ok,msg=fn(int(id_value),d) if id_value else fn(d)
        if not ok:raise ValueError(msg)
        return {'id':id_value,'mensaje':msg}
    if table=='categorias_aves':
        kwargs={'nombre_categoria':d.get('nombre_categoria',''),'descripcion':d.get('descripcion',''),'visible':bool(d.get('visible',True)),'estado_registro':d.get('estado_registro') or 'activo'}
        fn=categorias_service.actualizar_categoria if id_value else categorias_service.crear_categoria
        ok,msg=fn(int(id_value),**kwargs) if id_value else fn(**kwargs)
        if not ok:raise ValueError(msg)
        return {'id':id_value,'mensaje':msg}
    if table=='minijuegos_config':
        from app.services.permisos_service import requiere_operativo
        from app.services.auditoria_service import registrar
        requiere_operativo('gestionar minijuegos')
        if not id_value:
            raise ValueError('Los seis juegos se registran desde el SQL inicial, no se crean desde el panel.')
        titulo=str(d['titulo']).strip()
        descripcion=str(d.get('descripcion') or '').strip()
        dificultad=d['dificultad']
        raw=d.get('tiempo_limite_segundos')
        tiempo=None if raw in (None,'') else int(raw)
        if tiempo is not None and not 5 <= tiempo <= 3600:
            raise ValueError('El tiempo límite debe estar entre 5 y 3600 segundos.')
        if type(d.get('activo')) is not bool:
            raise ValueError('El estado activo debe ser verdadero o falso.')
        con=mysql_conn()
        try:
            cur=con.cursor(dictionary=True)
            try:
                cur.execute('SELECT codigo_panel FROM minijuegos_config WHERE id_minijuego=%s FOR UPDATE',(int(id_value),))
                original=cur.fetchone()
                if not original or original['codigo_panel'] not in ('where','zoom','song','identify','image','quiz'):
                    raise ValueError('El registro no corresponde a un juego del panel interactivo.')
                cur.execute('UPDATE minijuegos_config SET titulo=%s,descripcion=%s,dificultad=%s,tiempo_limite_segundos=%s,activo=%s WHERE id_minijuego=%s',
                    (titulo,descripcion,dificultad,tiempo,int(d['activo']),int(id_value)))
                registrar('contenido','juego_guardado','Configuración del juego '+original['codigo_panel'],entidad='minijuego',id_entidad=int(id_value),cursor=cur)
                con.commit()
                return {'id':int(id_value),'mensaje':'Configuración del minijuego guardada en MySQL.'}
            finally:cur.close()
        except:con.rollback();raise
        finally:con.close()
    if table=='preguntas_quiz':
        result=preguntas_service.guardar_pregunta(int(actor['id_usuario']),d,int(id_value) if id_value else None)
        return {'id':result,'mensaje':'Pregunta guardada y auditada en MySQL.'}
    raise ValueError('No disponible')

def image_blob(imgid):
    con=mysql_conn()
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute('SELECT tipo_mime,ruta_relativa,sha256,tamano_bytes FROM imagenes_especies WHERE id_imagen=%s',(int(imgid),))
            row=cur.fetchone()
            if not row: return None
            from app.media_v3 import read_local
            data=read_local(row['ruta_relativa'],row['sha256'],row['tamano_bytes'])
            if not data and not row['ruta_relativa']:
                cur.execute('SELECT imagen_blob FROM imagenes_especies WHERE id_imagen=%s AND ruta_relativa IS NULL',(int(imgid),))
                legacy=cur.fetchone();data=legacy.get('imagen_blob') if legacy else None
            return (data,row['tipo_mime'] or 'image/png') if data else None
        finally:cur.close()
    finally:con.close()
