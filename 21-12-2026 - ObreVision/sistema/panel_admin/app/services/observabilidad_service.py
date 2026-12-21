"""Panel de analítica: mediciones registradas en MySQL, sin inventar estadísticas."""
from pathlib import Path
import platform
from app.database.db_connection import get_connection

ROOT=Path(__file__).resolve().parents[2]

def _query(sql,args=()):
    con=get_connection()
    if con is None:raise RuntimeError('No hay conexión a MySQL.')
    try:
        cur=con.cursor(dictionary=True)
        try:
            cur.execute(sql,args)
            return cur.fetchall()
        finally:cur.close()
    finally:con.close()

def _tabla(nombre):
    return bool(_query("SELECT 1 AS ok FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s LIMIT 1",(nombre,)))

def _f(x):
    if x is None:return None
    return float(x)

def obtener_panel(seccion):
    if seccion=='modelo':
        # Un modelo solo aparece si el detector registró efectivamente una sesión en MySQL.
        sesiones = _query('''SELECT s.id_sesion, s.id_dispositivo, d.nombre_dispositivo, s.nombre_modelo,
            s.hash_modelo_sha256, s.fecha_inicio, s.fecha_fin, s.estado,
            s.origen, s.fuente_video
            FROM sesiones_ia s LEFT JOIN dispositivos d ON d.id_dispositivo=s.id_dispositivo ORDER BY s.fecha_inicio DESC LIMIT 12''') if _tabla('sesiones_ia') else []
        modelo = sesiones[0]['nombre_modelo'] if sesiones else None
        # Mantener identidad del modelo, no sumar evaluaciones de pesos distintos.
        if _tabla('evaluaciones_ia'):
            evaluaciones=_query('''SELECT modelo, COALESCE(NULLIF(CASE WHEN resultado='FP'
                  THEN especie_detectada ELSE especie_esperada END,''),'Sin especificar') AS especie,
                  SUM(CASE WHEN resultado='TP' THEN 1 ELSE 0 END) AS tp,
                  SUM(CASE WHEN resultado='FP' THEN 1 ELSE 0 END) AS fp,
                  SUM(CASE WHEN resultado='FN' THEN 1 ELSE 0 END) AS fn,
                  COUNT(*) AS total
                  FROM evaluaciones_ia
                  GROUP BY modelo,especie ORDER BY modelo,especie LIMIT 250''')
        else: evaluaciones=[]
        catalogo = _query('''SELECT nombre_comun, codigo_modelo FROM especies
            WHERE reconocible_ia=1 AND TRIM(COALESCE(codigo_modelo,''))<>''
            ORDER BY id_especie''')
        return {'catalogo':catalogo,'modelo': {'nombre_modelo': modelo, 'sesiones':(_query('SELECT COUNT(*) AS total FROM sesiones_ia')[0]['total'] if _tabla('sesiones_ia') else 0),
                 'evaluaciones':(_query('SELECT COUNT(*) AS total FROM evaluaciones_ia')[0]['total'] if _tabla('evaluaciones_ia') else 0),
                 'ultima_sesion': sesiones[0]['fecha_inicio'] if sesiones else None},
                'sesiones':sesiones,'evaluaciones':evaluaciones,
                'procedencia':'MySQL / sesiones_ia y evaluaciones_ia'}
    if seccion=='contextos':
        if not _tabla('evaluaciones_ia'):
            return {'contextos':[],'instalacion_pendiente':True}
        return {'contextos':_query("""SELECT modelo,contexto,COALESCE(NULLIF(especie_esperada,''),NULLIF(especie_detectada,''),'Sin especie indicada') AS especie,
           SUM(CASE WHEN resultado='TP' THEN 1 ELSE 0 END) AS tp,
           SUM(CASE WHEN resultado='FP' THEN 1 ELSE 0 END) AS fp,
           SUM(CASE WHEN resultado='FN' THEN 1 ELSE 0 END) AS fn
           FROM evaluaciones_ia GROUP BY modelo, contexto,especie ORDER BY fp DESC, fn DESC, contexto LIMIT 120""")}
    if seccion=='datos':
        d=_query("""SELECT
            (SELECT COUNT(*) FROM especies) AS especies,
            (SELECT COUNT(*) FROM especies WHERE reconocible_ia=1 AND estado_registro='activo') AS reconocibles,
            (SELECT COUNT(*) FROM categorias_aves) AS categorias,
            (SELECT COUNT(*) FROM avistamientos) AS avistamientos,
            (SELECT COUNT(*) FROM preguntas_quiz) AS preguntas,
            (SELECT COUNT(*) FROM minijuegos_config) AS juegos""")[0]
        categorias=_query("""SELECT c.nombre_categoria AS categoria,COUNT(e.id_especie) AS total,
            COALESCE(SUM(CASE WHEN e.reconocible_ia=1 THEN 1 ELSE 0 END),0) AS reconocibles
            FROM categorias_aves c LEFT JOIN especies e ON e.id_categoria=c.id_categoria
            GROUP BY c.id_categoria,c.nombre_categoria ORDER BY total DESC""")
        return {'resumen':d,'categorias':categorias}
    if seccion=='interacciones':
        if not _tabla('eventos_interaccion'):
            return {'eventos':None,'juegos':[],'especies':[],'tipos':[],'dispositivos':[],'instalacion_pendiente':True}
        total=_query('SELECT COUNT(*) AS n FROM eventos_interaccion')[0]['n']
        juegos=_query('''SELECT codigo_juego,COUNT(*) AS eventos,
            SUM(tipo_evento='juego_inicio') AS inicios, SUM(tipo_evento='juego_fin') AS finalizaciones,
            SUM(tipo_evento='juego_respuesta' AND resultado='correcto') AS respuestas_correctas,
            SUM(tipo_evento='juego_respuesta' AND resultado='incorrecto') AS respuestas_incorrectas
            FROM eventos_interaccion WHERE codigo_juego IS NOT NULL
            GROUP BY codigo_juego ORDER BY eventos DESC LIMIT 20''')
        especies=_query('''SELECT e.id_especie,s.nombre_comun,COUNT(*) AS aperturas
            FROM eventos_interaccion e JOIN especies s ON s.id_especie=e.id_especie
            WHERE e.tipo_evento='ficha_abierta' GROUP BY e.id_especie,s.nombre_comun
            ORDER BY aperturas DESC LIMIT 20''')
        tipos=_query('''SELECT tipo_evento,COUNT(*) AS cantidad FROM eventos_interaccion
            GROUP BY tipo_evento ORDER BY cantidad DESC LIMIT 20''')
        dispositivos=_query('''SELECT COALESCE(d.nombre_dispositivo,CONCAT('ID ',e.id_dispositivo),'Sin identificar') AS dispositivo,
            COUNT(*) AS eventos,MAX(e.fecha_hora) AS ultima_actividad
            FROM eventos_interaccion e LEFT JOIN dispositivos d ON d.id_dispositivo=e.id_dispositivo
            GROUP BY e.id_dispositivo,d.nombre_dispositivo ORDER BY ultima_actividad DESC LIMIT 20''')
        return {'eventos':total,'juegos':juegos,'especies':especies,'tipos':tipos,'dispositivos':dispositivos}
    if seccion=='hardware':
        # Datos de sesiones previas; no suponer que se tomaron en la Jetson.
        d=_query("""SELECT COUNT(*) AS intervalos,
            SUM(inferencia_media_ms*fotogramas_analizados)/NULLIF(SUM(CASE WHEN inferencia_media_ms IS NOT NULL THEN fotogramas_analizados ELSE 0 END),0) AS inferencia,
            SUM(gpu_utilizacion_media_pct*cantidad_muestras_hardware)/NULLIF(SUM(CASE WHEN gpu_utilizacion_media_pct IS NOT NULL THEN cantidad_muestras_hardware ELSE 0 END),0) AS gpu,
            SUM(ram_proceso_media_mb*cantidad_muestras_hardware)/NULLIF(SUM(CASE WHEN ram_proceso_media_mb IS NOT NULL THEN cantidad_muestras_hardware ELSE 0 END),0) AS ram
            FROM metricas_rendimiento_ia""")[0]
        if not _tabla('telemetria_sistemas'):
            return {'ia':d,'sistemas':[],'instalacion_pendiente':True,'equipo_local':_equipo_local()}
        sistemas=_query("""SELECT sistema, COALESCE(equipo,'No informado') AS equipo, COUNT(*) AS muestras,
            ROUND(AVG(cpu_pct),1) AS cpu,ROUND(AVG(ram_mb),1) AS ram,
            ROUND(AVG(gpu_pct),1) AS gpu,ROUND(AVG(latencia_ms),1) AS latencia,
            ROUND(AVG(fps),1) AS fps, MAX(fecha) AS ultima_muestra
            FROM telemetria_sistemas WHERE fecha>=NOW()-INTERVAL 7 DAY
            GROUP BY sistema,equipo ORDER BY ultima_muestra DESC""")
        return {'ia':d,'sistemas':sistemas,'equipo_local':_equipo_local()}
    raise ValueError('Sección analítica desconocida.')


def _equipo_local():
    try:
        import psutil
        memoria=psutil.virtual_memory()
        return {'sistema':platform.system(),'arquitectura':platform.machine(),
                'ram_total_mb':round(memoria.total/(1024*1024)),
                'ram_usada_pct':round(memoria.percent,1),
                'cpu_nucleos':psutil.cpu_count()}
    except Exception:
        return {'sistema':platform.system(),'arquitectura':platform.machine()}
