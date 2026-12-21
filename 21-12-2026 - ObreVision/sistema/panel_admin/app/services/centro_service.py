"""Indicadores centralizados para el Centro ObreGestor (solo lectura)."""
from __future__ import annotations

from app.database.db_connection import get_connection
from app.services.permisos_service import requiere_obregestor

CONSULTAS = (
    ("fichas", "one", """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN visible = 1 THEN 1 ELSE 0 END) AS visibles,
               SUM(CASE WHEN estado_registro = 'deshabilitado' THEN 1 ELSE 0 END) AS deshabilitadas,
               SUM(CASE WHEN estado_registro = 'pendiente_eliminacion' THEN 1 ELSE 0 END) AS pendientes,
               SUM(CASE WHEN reconocible_ia = 1 THEN 1 ELSE 0 END) AS ia
        FROM especies"""),
    ("categorias", "one", """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN visible = 1 THEN 1 ELSE 0 END) AS visibles,
               SUM(CASE WHEN estado_registro <> 'activo' THEN 1 ELSE 0 END) AS inactivas
        FROM categorias_aves"""),
    ("imagenes", "one", """
        SELECT COUNT(*) AS total, COALESCE(SUM(peso_kb), 0) AS peso_kb,
               SUM(CASE WHEN activo = 1 THEN 1 ELSE 0 END) AS activas
        FROM imagenes_especies"""),
    ("avistamientos", "one", """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN fecha_hora >= CURDATE() THEN 1 ELSE 0 END) AS hoy,
               SUM(CASE WHEN fecha_hora >= DATE_SUB(NOW(), INTERVAL 30 DAY) THEN 1 ELSE 0 END) AS ultimos_30,
               AVG(confianza) AS confianza_media, MAX(fecha_hora) AS ultimo,
               COUNT(DISTINCT id_especie) AS especies
        FROM avistamientos"""),
    ("modelo", "one", """
        SELECT COUNT(*) AS sesiones,
               SUM(CASE WHEN estado = 'interrumpida' THEN 1 ELSE 0 END) AS interrumpidas,
               MAX(fecha_inicio) AS ultima_sesion,
               COALESCE(SUM(duracion_segundos), 0) AS segundos,
               (SELECT nombre_modelo FROM sesiones_ia WHERE nombre_modelo IS NOT NULL
                ORDER BY fecha_inicio DESC LIMIT 1) AS modelo_actual,
               (SELECT hash_modelo_sha256 FROM sesiones_ia WHERE hash_modelo_sha256 IS NOT NULL
                ORDER BY fecha_inicio DESC LIMIT 1) AS hash_actual
        FROM sesiones_ia"""),
    ("hardware", "one", """
        SELECT COUNT(*) AS intervalos,
               COALESCE(SUM(fotogramas_analizados), 0) AS fotogramas,
               SUM(inferencia_media_ms * fotogramas_analizados)
                 / NULLIF(SUM(CASE WHEN inferencia_media_ms IS NOT NULL THEN fotogramas_analizados ELSE 0 END), 0)
                 AS inferencia_media,
               MAX(inferencia_max_ms) AS inferencia_max,
               AVG(cpu_proceso_media_pct) AS cpu, AVG(gpu_utilizacion_media_pct) AS gpu,
               AVG(ram_proceso_media_mb) AS ram, MAX(temperatura_gpu_max_c) AS temp_gpu_max,
               MAX(temperatura_cpu_max_c) AS temp_cpu_max
        FROM metricas_rendimiento_ia
        WHERE intervalo_inicio >= DATE_SUB(NOW(), INTERVAL 30 DAY)"""),
    ("cuentas", "one", """
        SELECT SUM(CASE WHEN eliminado = 0 AND activo = 1 THEN 1 ELSE 0 END) AS activas,
               SUM(CASE WHEN eliminado = 0 AND activo = 0 THEN 1 ELSE 0 END) AS inactivas,
               SUM(CASE WHEN eliminado = 1 THEN 1 ELSE 0 END) AS eliminadas,
               SUM(CASE WHEN eliminado = 0 AND rol = 'obregestor_admin' THEN 1 ELSE 0 END) AS gestores,
               SUM(CASE WHEN eliminado = 0 AND debe_cambiar_password = 1 THEN 1 ELSE 0 END) AS temporales
        FROM usuarios"""),
    ("trazabilidad", "one", """
        SELECT SUM(CASE WHEN fecha_hora >= CURDATE() THEN 1 ELSE 0 END) AS eventos_hoy,
               SUM(CASE WHEN accion IN ('login_fallido','login_bloqueado')
                         AND fecha_hora >= DATE_SUB(NOW(), INTERVAL 1 DAY) THEN 1 ELSE 0 END) AS fallos_24h,
               SUM(CASE WHEN accion = 'login_exitoso'
                         AND fecha_hora >= DATE_SUB(NOW(), INTERVAL 1 DAY) THEN 1 ELSE 0 END) AS logins_24h
        FROM auditoria_eventos
        WHERE fecha_hora >= DATE_SUB(NOW(), INTERVAL 1 DAY)"""),
    ("respaldos", "one", """
        SELECT MAX(CASE WHEN tipo = 'manual' AND estado = 'completado' THEN fecha_inicio END) AS ultimo_manual,
               MAX(CASE WHEN tipo = 'automatico' AND estado = 'completado' THEN fecha_inicio END) AS ultimo_auto,
               SUM(CASE WHEN estado = 'error' AND fecha_inicio >= DATE_SUB(NOW(), INTERVAL 7 DAY)
                        THEN 1 ELSE 0 END) AS errores_7d,
               SUM(CASE WHEN estado = 'completado' THEN 1 ELSE 0 END) AS completados
        FROM respaldos"""),
    ("pendientes", "one", """
        SELECT COUNT(*) AS total FROM solicitudes_eliminacion WHERE estado = 'pendiente'"""),
    ("serie_eventos", "all", """
        SELECT DATE(fecha_hora) AS etiqueta, COUNT(*) AS valor
        FROM avistamientos WHERE fecha_hora >= DATE_SUB(CURDATE(), INTERVAL 29 DAY)
        GROUP BY DATE(fecha_hora) ORDER BY etiqueta"""),
    ("por_especie", "all", """
        SELECT COALESCE(e.nombre_comun, CONCAT('ID ', a.id_especie)) AS etiqueta, COUNT(*) AS valor
        FROM avistamientos a LEFT JOIN especies e ON e.id_especie = a.id_especie
        GROUP BY a.id_especie, e.nombre_comun ORDER BY valor DESC LIMIT 8"""),
    ("serie_hardware", "all", """
        SELECT DATE(intervalo_inicio) AS etiqueta,
               SUM(inferencia_media_ms * fotogramas_analizados)
                 / NULLIF(SUM(CASE WHEN inferencia_media_ms IS NOT NULL THEN fotogramas_analizados ELSE 0 END), 0)
                 AS inferencia,
               AVG(cpu_proceso_media_pct) AS cpu, AVG(gpu_utilizacion_media_pct) AS gpu
        FROM metricas_rendimiento_ia
        WHERE intervalo_inicio >= DATE_SUB(CURDATE(), INTERVAL 29 DAY)
        GROUP BY DATE(intervalo_inicio) ORDER BY etiqueta"""),
    ("actividad_cuentas", "all", """
        SELECT COALESCE(usuario, 'sin sesión') AS etiqueta, COUNT(*) AS valor
        FROM auditoria_eventos WHERE fecha_hora >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY usuario ORDER BY valor DESC LIMIT 8"""),
)


def resumen_general():
    requiere_obregestor("ver el Centro ObreGestor", registrar_denegacion=False)
    conexion = get_connection()
    if conexion is None:
        raise RuntimeError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        datos = {}
        for clave, modo, sql in CONSULTAS:
            cursor.execute(sql)
            datos[clave] = (cursor.fetchone() or {}) if modo == "one" else (cursor.fetchall() or [])
        return datos
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()
