from database.db_connection import get_connection


COOLDOWN_SECONDS = 39  # el visor vuelve a guardar una especie tras 40 s de enfriamiento
RECENT_EXPIRATION_HOURS = 24
DEFAULT_DEVICE_NAME = "Sistema 1 - Detección IA"
ORIGENES_PERMITIDOS_IA = frozenset({"video_pregrabado", "camara"})


def normalizar_origen_y_fuente(origen: str, fuente_video: str):
    """Valida metadatos que se guardan en MySQL (NO es una URL RTSP).

    La fuente debe ser un nombre de archivo o alias estable, p.ej. 'cisne.mp4'
    o 'nvr_colbun_canal_01'. No almacenar rutas RTSP, usuarios ni claves.
    """
    if origen not in ORIGENES_PERMITIDOS_IA:
        raise ValueError("Origen IA inválido: use 'video_pregrabado' o 'camara'.")

    fuente = str(fuente_video or "").strip()
    if not fuente or len(fuente) > 255:
        raise ValueError("fuente_video debe ser un identificador de 1 a 255 caracteres.")
    if "://" in fuente or "@" in fuente or any(c in fuente for c in "\r\n\t"):
        raise ValueError("fuente_video no debe contener URLs, credenciales ni saltos de línea.")
    if origen == "camara" and ("/" in fuente or "\\" in fuente or "?" in fuente):
        raise ValueError("Use un alias de cámara (ej. 'nvr_canal_01'), nunca la ruta RTSP.")

    return origen, fuente


def obtener_id_especie(cursor, codigo_modelo: str):
    cursor.execute(
        """
        SELECT id_especie
        FROM especies
        WHERE codigo_modelo = %s
          AND reconocible_ia = 1
          AND visible = 1
        LIMIT 1;
        """,
        (codigo_modelo,),
    )
    row = cursor.fetchone()
    if not row:
        return None

    return row["id_especie"]


def obtener_o_crear_dispositivo(cursor):
    import socket
    import rutas_recursos as rr
    uid=rr.installation_uuid()
    cursor.execute('SELECT id_dispositivo,activo,tipo_sistema FROM dispositivos WHERE uuid_instalacion=%s',(uid,))
    row=cursor.fetchone()
    if not row:
        try:
            cursor.execute("INSERT INTO dispositivos (uuid_instalacion,nombre_dispositivo,tipo_sistema,activo) VALUES (%s,%s,'sistema_1_ia',1)",(uid,('Vision IA - '+socket.gethostname())[:100]))
        except Exception as exc:
            if getattr(exc,'errno',None)!=1062:raise
        cursor.execute('SELECT id_dispositivo,activo,tipo_sistema FROM dispositivos WHERE uuid_instalacion=%s FOR SHARE',(uid,))
        row=cursor.fetchone()
    if not row or not row['activo'] or row['tipo_sistema']!='sistema_1_ia':
        raise ValueError('Instalación IA no autorizada o deshabilitada')
    return int(row['id_dispositivo'])


def existe_registro_reciente(cursor, id_especie: int, origen: str, fuente_video: str):
    """Cooldown por especie + origen + fuente, sin cruzar pruebas y cámara."""
    cursor.execute(
        """
        SELECT id_avistamiento, fecha_hora
        FROM avistamientos
        WHERE id_especie = %s
          AND origen = %s
          AND fuente_video = %s
          AND fecha_hora >= DATE_SUB(NOW(), INTERVAL %s SECOND)
        ORDER BY fecha_hora DESC
        LIMIT 1;
        """,
        (id_especie, origen, fuente_video, COOLDOWN_SECONDS),
    )

    return cursor.fetchone()


def registrar_avistamiento_ia(
    codigo_modelo: str,
    confianza_maxima: float,
    confianza_promedio: float,
    cantidad_detectada: int,
    fuente_video: str,
    bbox: str,
    imagen_bytes: bytes | None,
    peso_kb: int | None,
    ancho_px: int | None,
    alto_px: int | None,
    origen: str = "video_pregrabado",
):
    """Entrada histórica, utiliza el mismo productor V3."""
    from services.descubrimientos_db import TrabajoDescubrimiento, guardar_descubrimiento
    try:
        caja=tuple(int(x.strip()) for x in bbox.split(',')) if isinstance(bbox,str) else tuple(bbox)
        if len(caja)!=4:raise ValueError('bbox inválido')
        return guardar_descubrimiento(TrabajoDescubrimiento(codigo_modelo,confianza_maxima,confianza_promedio,cantidad_detectada,caja,imagen_bytes or b'',ancho_px or 0,alto_px or 0,origen,fuente_video))
    except (ValueError,TypeError):return {'ok':False,'registrado':False,'motivo':'Metadatos inválidos'}
