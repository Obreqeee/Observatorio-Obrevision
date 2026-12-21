"""Exportación a Excel (.xlsx) de cada panel o del sistema completo.

Exclusivo de ObreGestor-Admin. Cada exportación queda en la trazabilidad.
Las columnas binarias (imágenes) y los hashes de contraseña NUNCA se exportan.
Formato con identidad Colbún: encabezado azul #3662B2, filtros, paneles
inmovilizados y hoja «Resumen» con metadatos de la exportación.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.database.db_connection import get_connection
from app.services import auditoria_service, sesion_service
from app.services.permisos_service import requiere_obregestor

APP_DIR = Path(__file__).resolve().parents[2]
from app.media_v3 import ROOT as MEDIA_ROOT
LOGO_PATH = MEDIA_ROOT / "marca" / "admin" / "logo_obrevision.png"

PERIODOS = {
    "Todo el historial": None,
    "Hoy": 0,
    "Últimos 7 días": 7,
    "Últimos 30 días": 30,
    "Últimos 90 días": 90,
    "Último año": 365,
}

# clave -> (nombre de hoja, SQL base, columna de fecha para filtrar o None)
DATASETS = {
    "fichas": ("Fichas", """
        SELECT e.id_especie, e.nombre_comun, e.nombre_cientifico, c.nombre_categoria AS categoria,
               e.codigo_modelo, e.reconocible_ia, e.prioridad_ia, e.actividad, e.tipo_presencia,
               e.estado_conservacion, e.es_destacada, e.validacion_local, e.visible,
               e.estado_registro, e.descripcion, e.habitat, e.alimentacion, e.dato_curioso,
               e.creado_en, e.actualizado_en
        FROM especies e LEFT JOIN categorias_aves c ON c.id_categoria = e.id_categoria
        {where} ORDER BY e.id_especie""", None),
    "imagenes": ("Imágenes (metadatos)", """
        SELECT i.id_imagen, i.id_especie, e.nombre_comun AS especie, i.tipo_imagen, i.sexo,
               i.orden, i.nombre_archivo, i.tipo_mime, i.peso_kb, i.ancho_px, i.alto_px,
               i.es_principal, i.activo, i.creado_en, i.actualizado_en
        FROM imagenes_especies i LEFT JOIN especies e ON e.id_especie = i.id_especie
        {where} ORDER BY i.id_especie, i.tipo_imagen, i.sexo, i.orden""", None),
    "categorias": ("Categorías", """
        SELECT c.id_categoria, c.nombre_categoria, c.descripcion, c.visible, c.estado_registro,
               (SELECT COUNT(*) FROM especies e WHERE e.id_categoria = c.id_categoria) AS especies_asociadas,
               c.creado_en, c.actualizado_en
        FROM categorias_aves c {where} ORDER BY c.id_categoria""", None),
    "avistamientos": ("Avistamientos históricos", """
        SELECT a.id_avistamiento, a.fecha_hora, a.id_especie, e.nombre_comun AS especie,
               e.codigo_modelo, a.confianza, a.confianza_promedio, a.cantidad_detectada,
               a.origen, a.fuente_video, a.bbox, a.valido, a.validacion_avistamiento,
               d.nombre_dispositivo AS dispositivo, a.observacion, a.creado_en
        FROM avistamientos a
        LEFT JOIN especies e ON e.id_especie = a.id_especie
        LEFT JOIN dispositivos d ON d.id_dispositivo = a.id_dispositivo
        {where} ORDER BY a.fecha_hora DESC""", "a.fecha_hora"),
    "recientes": ("Evidencias recientes", """
        SELECT r.id_reciente, r.id_avistamiento, r.fecha_hora, r.id_especie,
               e.nombre_comun AS especie, r.codigo_modelo, r.confianza_maxima,
               r.confianza_promedio, r.cantidad_detectada, r.origen, r.fuente_video, r.bbox,
               r.tipo_mime, r.peso_kb, r.ancho_px, r.alto_px, r.expira_en
        FROM avistamientos_recientes r LEFT JOIN especies e ON e.id_especie = r.id_especie
        {where} ORDER BY r.fecha_hora DESC""", "r.fecha_hora"),
    "resumen_especies": ("Resumen por especie", """
        SELECT e.id_especie, e.nombre_comun AS especie, e.codigo_modelo,
               COUNT(a.id_avistamiento) AS eventos, COALESCE(SUM(a.cantidad_detectada),0) AS detecciones,
               AVG(a.confianza) AS confianza_media, MIN(a.confianza) AS confianza_minima,
               MAX(a.confianza) AS confianza_maxima, MIN(a.fecha_hora) AS primer_evento,
               MAX(a.fecha_hora) AS ultimo_evento
        FROM avistamientos a JOIN especies e ON e.id_especie = a.id_especie
        {where} GROUP BY e.id_especie, e.nombre_comun, e.codigo_modelo
        ORDER BY eventos DESC""", "a.fecha_hora"),
    "sesiones": ("Sesiones del modelo", """
        SELECT s.id_sesion, s.fecha_inicio, s.fecha_fin, s.estado, s.origen, s.fuente_video,
               s.nombre_modelo, s.hash_modelo_sha256, s.duracion_segundos, s.motivo_finalizacion,
               d.nombre_dispositivo AS dispositivo
        FROM sesiones_ia s LEFT JOIN dispositivos d ON d.id_dispositivo = s.id_dispositivo
        {where} ORDER BY s.fecha_inicio DESC""", "s.fecha_inicio"),
    "metricas": ("Hardware y rendimiento", """
        SELECT m.id_metrica, m.id_sesion, m.intervalo_inicio, m.intervalo_fin,
               m.cantidad_muestras_hardware, m.cpu_proceso_media_pct, m.cpu_proceso_max_pct,
               m.cpu_sistema_media_pct, m.ram_proceso_media_mb, m.ram_proceso_max_mb,
               m.gpu_utilizacion_media_pct, m.gpu_utilizacion_max_pct, m.vram_utilizada_media_mb,
               m.vram_utilizada_max_mb, m.temperatura_gpu_media_c, m.temperatura_gpu_max_c,
               m.temperatura_cpu_media_c, m.temperatura_cpu_max_c, m.fotogramas_analizados,
               m.inferencia_media_ms, m.inferencia_max_ms, m.eventos_ia_registrados,
               m.detecciones_reportadas, m.confianza_media_eventos, m.confianza_minima_eventos,
               m.confianza_maxima_eventos
        FROM metricas_rendimiento_ia m {where} ORDER BY m.intervalo_inicio DESC""",
        "m.intervalo_inicio"),
    "dispositivos": ("Dispositivos", """
        SELECT id_dispositivo, nombre_dispositivo, tipo_sistema, descripcion, ubicacion, activo,
               creado_en, actualizado_en
        FROM dispositivos {where} ORDER BY id_dispositivo""", None),
    "preguntas": ("Preguntas quiz", """
        SELECT p.id_pregunta, p.pregunta, p.alternativa_a, p.alternativa_b, p.alternativa_c,
               p.alternativa_d, p.respuesta_correcta, p.dificultad, p.activo,
               e.nombre_comun AS especie, c.nombre_categoria AS categoria, p.creado_en, p.actualizado_en
        FROM preguntas_quiz p
        LEFT JOIN especies e ON e.id_especie = p.id_especie
        LEFT JOIN categorias_aves c ON c.id_categoria = p.id_categoria
        {where} ORDER BY p.id_pregunta""", None),
    "usuarios": ("Usuarios", """
        SELECT id_usuario, nombre, usuario, rol, activo, eliminado, eliminado_en,
               debe_cambiar_password, password_temporal_expira, password_actualizado_en,
               creado_en, actualizado_en, ultimo_acceso
        FROM usuarios {where} ORDER BY id_usuario""", None),
    "auditoria": ("Trazabilidad", """
        SELECT a.id_evento, a.fecha_hora, a.id_usuario, a.usuario, a.rol, a.categoria, a.accion,
               a.resultado, a.entidad, a.id_entidad, a.descripcion, a.detalle, a.equipo
        FROM auditoria_eventos a {where} ORDER BY a.fecha_hora DESC, a.id_evento DESC""",
        "a.fecha_hora"),
    "solicitudes": ("Solicitudes eliminación", """
        SELECT s.id_solicitud, s.entidad, s.id_registro, s.nombre_registro, s.motivo, s.estado,
               s.solicitado_por_usuario, s.solicitado_en, s.resuelto_por_usuario, s.resuelto_en,
               s.observacion_resolucion
        FROM solicitudes_eliminacion s {where} ORDER BY s.solicitado_en DESC""", "s.solicitado_en"),
    "respaldos": ("Historial de respaldos", """
        SELECT id_respaldo, fecha_inicio, fecha_fin, tipo, alcance, archivo, tamano_bytes, sha256,
               filas_total, estado, mensaje, usuario, equipo
        FROM respaldos {where} ORDER BY fecha_inicio DESC""", "fecha_inicio"),
}

# Paneles del sistema -> conjuntos que se exportan juntos.
PANELES = {
    "fichas": ("Fichas educativas", ("fichas", "imagenes")),
    "categorias": ("Categorías", ("categorias",)),
    "avistamientos": ("Registro de avistamientos", ("avistamientos", "recientes", "resumen_especies")),
    "analitica": ("Analítica: modelo y hardware", ("sesiones", "metricas", "resumen_especies", "dispositivos")),
    "preguntas": ("Preguntas del quiz", ("preguntas",)),
    "usuarios": ("Usuarios y trazabilidad", ("usuarios", "auditoria")),
    "eliminaciones": ("Eliminaciones y respaldos", ("solicitudes", "respaldos")),
    "general": ("Sistema completo", tuple(DATASETS.keys())),
}

ETIQUETAS = {
    "id_especie": "ID especie", "id_categoria": "ID categoría", "nombre_comun": "Nombre común",
    "nombre_cientifico": "Nombre científico", "codigo_modelo": "Código modelo IA",
    "reconocible_ia": "Reconocible IA", "prioridad_ia": "Prioridad IA",
    "estado_conservacion": "Estado de conservación", "es_destacada": "Destacada",
    "validacion_local": "Validación local", "estado_registro": "Estado del registro",
    "descripcion": "Descripción", "habitat": "Hábitat", "alimentacion": "Alimentación",
    "dato_curioso": "Dato curioso", "creado_en": "Creado", "actualizado_en": "Actualizado",
    "nombre_categoria": "Categoría", "fecha_hora": "Fecha y hora", "confianza": "Confianza",
    "confianza_promedio": "Confianza promedio", "cantidad_detectada": "Cantidad detectada",
    "fuente_video": "Fuente de video", "validacion_avistamiento": "Validación",
    "observacion": "Observación", "id_avistamiento": "ID avistamiento", "ultimo_acceso": "Último acceso",
    "fecha_inicio": "Inicio", "fecha_fin": "Fin", "duracion_segundos": "Duración (s)",
    "intervalo_inicio": "Inicio intervalo", "intervalo_fin": "Fin intervalo",
    "inferencia_media_ms": "Inferencia media (ms)", "inferencia_max_ms": "Inferencia máx. (ms)",
    "descripcion_evento": "Descripción", "accion": "Acción", "categoria": "Categoría",
    "resultado": "Resultado", "usuario": "Usuario", "rol": "Rol", "equipo": "Equipo",
}

COLOR_ENCABEZADO = "3662B2"   # Azul secundario Colbún (botones)
COLOR_ACENTO = "00B2E6"       # Azul corporativo Colbún
COLOR_FILA_ALTERNA = "F7F9FB"
COLOR_TEXTO = "303840"
FUENTE = "Arial"              # Alternativa autorizada por el manual


class ExportacionError(Exception):
    """Error presentable al administrador."""


def _desde(periodo):
    dias = PERIODOS.get(periodo)
    if dias is None:
        return None
    ahora = datetime.now()
    if dias == 0:
        return ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    return ahora - timedelta(days=dias)


def consultar(clave, periodo="Todo el historial", cursor=None):
    """Filas (dict) y columnas de un conjunto de datos."""
    hoja, sql, columna_fecha = DATASETS[clave]
    desde = _desde(periodo)
    if desde is not None and columna_fecha:
        consulta, args = sql.format(where=f"WHERE {columna_fecha} >= %s"), (desde,)
    else:
        consulta, args = sql.format(where=""), ()
    propio = cursor is None
    conexion = None
    try:
        if propio:
            conexion = get_connection()
            if conexion is None:
                raise ExportacionError("No hay conexión con MySQL.")
            cursor = conexion.cursor(dictionary=True)
        cursor.execute(consulta, args)
        filas = cursor.fetchall()
        columnas = [d[0] for d in cursor.description] if cursor.description else []
        return columnas, filas
    finally:
        if propio:
            try:
                if cursor is not None:
                    cursor.close()
            finally:
                if conexion is not None:
                    conexion.close()


def _valor_celda(valor):
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (bytes, bytearray, memoryview)):
        return f"[binario {len(valor)} bytes]"
    if isinstance(valor, timedelta):
        return str(valor)
    if isinstance(valor, str):
        valor = ILLEGAL_CHARACTERS_RE.sub("", valor)
        return valor[:32000]
    return valor


def _etiqueta(columna):
    return ETIQUETAS.get(columna, columna.replace("_", " ").capitalize())


def escribir_libro(ruta, hojas, *, titulo, filtros=""):
    """hojas: lista de (nombre, columnas, filas). Devuelve {nombre: filas}."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    sesion = sesion_service.actual() or {}
    fuente_base = Font(name=FUENTE, size=10, color=COLOR_TEXTO)
    resumen.sheet_view.showGridLines = False
    resumen.column_dimensions["A"].width = 3
    resumen.column_dimensions["B"].width = 34
    resumen.column_dimensions["C"].width = 52
    resumen.row_dimensions[1].height = 6
    for col in range(1, 5):
        resumen.cell(row=1, column=col).fill = PatternFill("solid", fgColor=COLOR_ACENTO)
    fila_inicio = 3
    if LOGO_PATH.is_file():
        try:
            from openpyxl.drawing.image import Image as XLImage
            from PIL import Image as PILImage
            with PILImage.open(LOGO_PATH) as origen:
                miniatura = origen.convert("RGBA")
                miniatura.thumbnail((180, 70))
                temporal = Path(ruta).with_suffix(".logo.png")
                miniatura.save(temporal)
            imagen = XLImage(str(temporal))
            resumen.add_image(imagen, "B3")
            fila_inicio = 8
            libro._obrevision_logo_temporal = temporal
        except Exception as error:
            print(f"[EXPORTACION] Logo omitido: {error}")
    resumen.cell(row=fila_inicio, column=2, value=titulo).font = Font(
        name=FUENTE, size=16, bold=True, color=COLOR_ENCABEZADO)
    resumen.cell(row=fila_inicio + 1, column=2,
                 value="ObreVision · Centro de Visitantes Angostura · Colbún").font = Font(
        name=FUENTE, size=10, color="706F6F")
    metadatos = [
        ("Generado", datetime.now().strftime("%d-%m-%Y %H:%M:%S")),
        ("Generado por", f"{sesion.get('nombre') or '—'} ({sesion.get('usuario') or 'sistema'})"),
        ("Filtros", filtros or "Sin filtros"),
        ("Equipo", auditoria_service.EQUIPO),
    ]
    fila = fila_inicio + 3
    for clave, valor in metadatos:
        resumen.cell(row=fila, column=2, value=clave).font = Font(name=FUENTE, size=10, bold=True, color=COLOR_TEXTO)
        resumen.cell(row=fila, column=3, value=valor).font = fuente_base
        fila += 1
    fila += 1
    encabezado_fill = PatternFill("solid", fgColor=COLOR_ENCABEZADO)
    encabezado_font = Font(name=FUENTE, size=10, bold=True, color="FFFFFF")
    for col, texto in ((2, "Hoja"), (3, "Registros")):
        celda = resumen.cell(row=fila, column=col, value=texto)
        celda.fill, celda.font = encabezado_fill, encabezado_font
    fila_tabla = fila + 1

    borde = Border(bottom=Side(style="thin", color="E2E7EB"))
    alterna = PatternFill("solid", fgColor=COLOR_FILA_ALTERNA)
    conteos = {}
    usados = {"Resumen"}
    for nombre, columnas, filas in hojas:
        base = nombre[:31]
        nombre_hoja, n = base, 2
        while nombre_hoja in usados:
            nombre_hoja = f"{base[:28]} {n}"
            n += 1
        usados.add(nombre_hoja)
        hoja = libro.create_sheet(nombre_hoja)
        hoja.append([_etiqueta(c) for c in columnas] or ["Sin columnas"])
        for celda in hoja[1]:
            celda.fill, celda.font = encabezado_fill, encabezado_font
            celda.alignment = Alignment(vertical="center", wrap_text=True)
        hoja.row_dimensions[1].height = 30
        anchos = [len(_etiqueta(c)) + 2 for c in columnas]
        for indice, registro in enumerate(filas, start=2):
            valores = [_valor_celda(registro.get(c)) for c in columnas]
            hoja.append(valores)
            for j, valor in enumerate(valores):
                celda = hoja.cell(row=indice, column=j + 1)
                celda.font = fuente_base
                celda.border = borde
                if indice % 2 == 1:
                    celda.fill = alterna
                if isinstance(valor, datetime):
                    celda.number_format = "dd-mm-yyyy hh:mm:ss"
                elif isinstance(valor, date):
                    celda.number_format = "dd-mm-yyyy"
                largo = 19 if isinstance(valor, (datetime, date)) else len(str(valor)) if valor is not None else 0
                anchos[j] = max(anchos[j], min(60, largo + 2))
        for j, ancho in enumerate(anchos, start=1):
            hoja.column_dimensions[get_column_letter(j)].width = max(10, ancho)
        hoja.freeze_panes = "A2"
        if columnas and filas:
            hoja.auto_filter.ref = f"A1:{get_column_letter(len(columnas))}{len(filas) + 1}"
        conteos[nombre_hoja] = len(filas)
        resumen.cell(row=fila_tabla, column=2, value=nombre_hoja).font = fuente_base
        resumen.cell(row=fila_tabla, column=3, value=len(filas)).font = fuente_base
        fila_tabla += 1

    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    libro.save(ruta)
    temporal = getattr(libro, "_obrevision_logo_temporal", None)
    if temporal is not None:
        try:
            Path(temporal).unlink()
        except OSError:
            pass
    return conteos


def nombre_sugerido(panel):
    etiqueta = panel if panel in PANELES else "personalizado"
    return f"ObreVision_{etiqueta}_{datetime.now():%Y%m%d_%H%M}.xlsx"


def exportar_panel(panel, ruta, periodo="Todo el historial"):
    """Exporta un panel (o 'general') a `ruta`. Devuelve resumen."""
    if panel not in PANELES:
        raise ExportacionError("Panel no reconocido.")
    requiere_obregestor("exportar información a Excel")
    titulo, claves = PANELES[panel]
    if periodo not in PERIODOS:
        periodo = "Todo el historial"
    conexion = get_connection()
    if conexion is None:
        raise ExportacionError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        hojas = []
        for clave in claves:
            columnas, filas = consultar(clave, periodo, cursor=cursor)
            hojas.append((DATASETS[clave][0], columnas, filas))
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()
    return _guardar_y_registrar(ruta, hojas, titulo=f"Exportación · {titulo}",
                                filtros=f"Período: {periodo}", alcance=panel)


def exportar_consulta(nombre_hoja, sql, parametros, ruta, *, titulo, filtros, alcance):
    """Exporta una consulta ya filtrada (p. ej. la trazabilidad visible en pantalla)."""
    requiere_obregestor("exportar información a Excel")
    conexion = get_connection()
    if conexion is None:
        raise ExportacionError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(sql, tuple(parametros))
        filas = cursor.fetchall()
        columnas = [d[0] for d in cursor.description] if cursor.description else []
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()
    return _guardar_y_registrar(ruta, [(nombre_hoja, columnas, filas)], titulo=titulo,
                                filtros=filtros, alcance=alcance)


def _guardar_y_registrar(ruta, hojas, *, titulo, filtros, alcance):
    ruta = str(ruta)
    if not ruta.lower().endswith(".xlsx"):
        ruta += ".xlsx"
    try:
        conteos = escribir_libro(ruta, hojas, titulo=titulo, filtros=filtros)
    except PermissionError as error:
        auditoria_service.registrar("exportacion", "exportacion_excel",
                                    f"Exportación fallida ({alcance}): archivo en uso.",
                                    resultado="fallo", detalle={"ruta": ruta})
        raise ExportacionError("No se pudo escribir el archivo. ¿Está abierto en Excel?") from error
    total = sum(conteos.values())
    auditoria_service.registrar(
        "exportacion", "exportacion_excel",
        f"Exportación a Excel «{alcance}»: {total} registro(s) en {len(conteos)} hoja(s).",
        entidad="exportacion", id_entidad=alcance,
        detalle={"archivo": Path(ruta).name, "ruta": ruta, "hojas": conteos, "filtros": filtros},
    )
    return {"ruta": ruta, "hojas": conteos, "total": total}
