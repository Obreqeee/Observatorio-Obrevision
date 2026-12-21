"""Consultas MySQL de analítica operativa ObreVision (Sistema 3).

Lee únicamente tablas existentes. No crea/modifica/elimina datos.
Las métricas de `avistamientos` NO se atribuyen a una sesión concreta:
la tabla no contiene id_sesion. La telemetría sí se asocia por id_sesion.
"""

from datetime import datetime, timedelta

from app.database.db_connection import get_connection

PERIODOS = {
    "Hoy": 0,
    "Últimos 7 días": 7,
    "Últimos 30 días": 30,
    "Últimos 90 días": 90,
    "Todo el historial": None,
}


def _desde(periodo):
    if periodo not in PERIODOS:
        raise ValueError(f"Período desconocido: {periodo}")
    dias = PERIODOS[periodo]
    if dias is None:
        return None
    ahora = datetime.now()
    if dias == 0:
        return ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    return ahora - timedelta(days=dias)


def _consultas(bloques):
    """Ejecuta varias consultas en una sola conexión y siempre la cierra.

    bloques: lista de (clave, sql, parametros, modo) donde modo es one/all.
    Lanza RuntimeError ante errores, para evitar mostrar ceros falsos.
    """
    conexion = get_connection()
    if conexion is None:
        raise RuntimeError("No hay conexión con MySQL. Revisa que el servidor esté iniciado y el perfil seguro admin.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        salida = {}
        for clave, sql, parametros, modo in bloques:
            cursor.execute(sql, tuple(parametros))
            salida[clave] = (cursor.fetchone() or {}) if modo == "one" else (cursor.fetchall() or [])
        return salida
    except Exception as exc:
        raise RuntimeError(f"Error consultando Analítica: {exc}") from exc
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()


def listar_especies_filtro():
    return _consultas([("especies", """
        SELECT e.id_especie, e.nombre_comun
        FROM especies e
        WHERE EXISTS (SELECT 1 FROM avistamientos a WHERE a.id_especie = e.id_especie)
           OR e.reconocible_ia = 1
        ORDER BY e.nombre_comun ASC
    """, (), "all")])["especies"]


def obtener_actividad(periodo="Últimos 7 días", id_especie=None):
    """Estadísticas de eventos persistentes (no de aves individuales)."""
    fecha = _desde(periodo)
    condiciones, parametros = [], []
    if fecha is not None:
        condiciones.append("a.fecha_hora >= %s")
        parametros.append(fecha)
    if id_especie is not None:
        condiciones.append("a.id_especie = %s")
        parametros.append(int(id_especie))
    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""
    join = "FROM avistamientos a LEFT JOIN especies e ON e.id_especie = a.id_especie "
    base = join + where
    return _consultas([
        ("resumen", f"""SELECT COUNT(*) AS eventos,
            COUNT(DISTINCT a.id_especie) AS especies,
            COALESCE(SUM(a.cantidad_detectada),0) AS detecciones_reportadas,
            AVG(a.confianza) AS confianza_media,
            MIN(a.cantidad_detectada) AS cantidad_minima_evento,
            MAX(a.cantidad_detectada) AS cantidad_maxima_evento,
            MIN(a.confianza) AS confianza_minima,
            MAX(a.confianza) AS confianza_maxima,
            MAX(a.fecha_hora) AS ultimo_evento,
            COUNT(DISTINCT CASE WHEN TRIM(COALESCE(a.fuente_video,'')) <> '' THEN a.fuente_video END) AS videos
            {base}""", parametros, "one"),
        ("fechas", f"""SELECT DATE(a.fecha_hora) AS etiqueta, COUNT(*) AS valor
            {base} GROUP BY DATE(a.fecha_hora)
            ORDER BY etiqueta DESC LIMIT 90""", parametros, "all"),
        ("especies", f"""SELECT COALESCE(e.nombre_comun, CONCAT('ID ', a.id_especie)) AS etiqueta,
            COUNT(*) AS valor, AVG(a.confianza) AS confianza_media
            {base} GROUP BY a.id_especie, e.nombre_comun
            ORDER BY valor DESC, etiqueta ASC LIMIT 12""", parametros, "all"),
        ("videos", f"""SELECT COALESCE(NULLIF(TRIM(a.fuente_video),''),'Sin identificar') AS etiqueta,
            COUNT(*) AS valor {base}
            GROUP BY etiqueta ORDER BY valor DESC, etiqueta ASC LIMIT 8""", parametros, "all"),
        ("confianzas", f"""SELECT
            SUM(CASE WHEN a.confianza < 0.60 THEN 1 ELSE 0 END) AS baja,
            SUM(CASE WHEN a.confianza >= 0.60 AND a.confianza < 0.80 THEN 1 ELSE 0 END) AS media,
            SUM(CASE WHEN a.confianza >= 0.80 THEN 1 ELSE 0 END) AS alta
            {base}""", parametros, "one"),
    ])


def listar_sesiones(periodo="Últimos 7 días", limite=150):
    fecha = _desde(periodo)
    where = "WHERE s.fecha_inicio >= %s" if fecha is not None else ""
    args = [fecha] if fecha is not None else []
    limite = max(1, min(500, int(limite)))
    # Los agregados sí corresponden a esta sesión por FK.
    sql = f"""
       SELECT s.id_sesion, s.id_dispositivo, s.fecha_inicio, s.fecha_fin,
              s.estado, s.origen, s.fuente_video, s.nombre_modelo,
              s.hash_modelo_sha256, s.duracion_segundos, s.motivo_finalizacion,
              COALESCE(SUM(m.fotogramas_analizados),0) AS fotogramas,
              COALESCE(SUM(m.eventos_ia_registrados),0) AS eventos,
              COALESCE(SUM(m.detecciones_reportadas),0) AS detecciones_reportadas,
              COUNT(m.id_metrica) AS intervalos,
              SUM(m.inferencia_media_ms * m.fotogramas_analizados)
                / NULLIF(SUM(CASE WHEN m.inferencia_media_ms IS NOT NULL
                            THEN m.fotogramas_analizados ELSE 0 END),0) AS inferencia_media_ms
       FROM (SELECT * FROM sesiones_ia s {where}
             ORDER BY s.fecha_inicio DESC, s.id_sesion DESC LIMIT %s) s
       LEFT JOIN metricas_rendimiento_ia m ON m.id_sesion=s.id_sesion
       GROUP BY s.id_sesion, s.id_dispositivo, s.fecha_inicio, s.fecha_fin,
                s.estado, s.origen, s.fuente_video, s.nombre_modelo,
                s.hash_modelo_sha256, s.duracion_segundos, s.motivo_finalizacion
       ORDER BY s.fecha_inicio DESC, s.id_sesion DESC
    """
    return _consultas([("sesiones", sql, args + [limite], "all")])["sesiones"]


def obtener_rendimiento(periodo="Últimos 7 días", id_sesion=None):
    """Promedios ponderados: hardware por muestras y latencia por frames."""
    fecha = _desde(periodo)
    condiciones, parametros = [], []
    if fecha is not None:
        condiciones.append("m.intervalo_inicio >= %s")
        parametros.append(fecha)
    if id_sesion is not None:
        condiciones.append("m.id_sesion = %s")
        parametros.append(int(id_sesion))
    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""

    def promedio_pesado(campo, peso):
        return (f"SUM(m.{campo} * m.{peso}) / NULLIF(SUM(CASE WHEN m.{campo} IS NOT NULL "
                f"THEN m.{peso} ELSE 0 END),0)")

    resumen = f"""SELECT COUNT(*) AS intervalos, COUNT(DISTINCT m.id_sesion) AS sesiones,
        COALESCE(SUM(m.fotogramas_analizados),0) AS fotogramas,
        COALESCE(SUM(m.eventos_ia_registrados),0) AS eventos,
        COALESCE(SUM(m.detecciones_reportadas),0) AS detecciones_reportadas,
        {promedio_pesado('cpu_proceso_media_pct','cantidad_muestras_hardware')} AS cpu,
        {promedio_pesado('gpu_utilizacion_media_pct','cantidad_muestras_hardware')} AS gpu,
        {promedio_pesado('ram_proceso_media_mb','cantidad_muestras_hardware')} AS ram,
        {promedio_pesado('vram_utilizada_media_mb','cantidad_muestras_hardware')} AS vram,
        {promedio_pesado('temperatura_gpu_media_c','cantidad_muestras_hardware')} AS temp_gpu,
        {promedio_pesado('temperatura_cpu_media_c','cantidad_muestras_hardware')} AS temp_cpu,
        {promedio_pesado('inferencia_media_ms','fotogramas_analizados')} AS inferencia,
        MAX(m.inferencia_max_ms) AS inferencia_maxima,
        MAX(m.temperatura_gpu_max_c) AS temperatura_gpu_maxima,
        SUM(m.confianza_media_eventos * m.eventos_ia_registrados)
          / NULLIF(SUM(CASE WHEN m.confianza_media_eventos IS NOT NULL
                      THEN m.eventos_ia_registrados ELSE 0 END),0) AS confianza_media_eventos,
        MIN(m.confianza_minima_eventos) AS confianza_minima_eventos,
        MAX(m.confianza_maxima_eventos) AS confianza_maxima_eventos,
        MIN(m.cantidad_minima_por_evento) AS cantidad_minima_evento,
        MAX(m.cantidad_maxima_por_evento) AS cantidad_maxima_evento
        FROM metricas_rendimiento_ia m {where}"""
    # LIMIT: series acotada para interfaz fluida, sin limitar agregados del resumen.
    serie = f"""SELECT m.id_metrica, m.id_sesion, m.intervalo_inicio,
        m.cpu_proceso_media_pct AS cpu, m.gpu_utilizacion_media_pct AS gpu,
        m.ram_proceso_media_mb AS ram, m.vram_utilizada_media_mb AS vram,
        m.temperatura_gpu_media_c AS temp_gpu, m.temperatura_cpu_media_c AS temp_cpu,
        m.inferencia_media_ms AS inferencia, m.inferencia_max_ms AS inferencia_maxima
        FROM metricas_rendimiento_ia m {where}
        ORDER BY m.intervalo_inicio DESC, m.id_metrica DESC LIMIT 180"""
    result = _consultas([
        ("resumen", resumen, parametros, "one"),
        ("serie", serie, parametros, "all"),
    ])
    result["serie"].reverse()
    return result


def obtener_detalle_sesion(id_sesion):
    filas = _consultas([("sesion", """
        SELECT s.*, d.nombre_dispositivo
        FROM sesiones_ia s LEFT JOIN dispositivos d ON d.id_dispositivo=s.id_dispositivo
        WHERE s.id_sesion=%s LIMIT 1
    """, (int(id_sesion),), "one")])
    return filas["sesion"]
