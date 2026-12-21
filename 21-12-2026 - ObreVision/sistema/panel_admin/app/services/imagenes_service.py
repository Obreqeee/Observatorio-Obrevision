"""Servicios del Banco de Imágenes ObreVision.

Conserva las API antiguas (icono/ficha) y agrega gestión opcional de
fichas por sexo. No ejecuta migraciones automáticamente.
"""
from io import BytesIO
from pathlib import Path
from PIL import Image
from app.database.db_connection import get_connection
from app.services import auditoria_service
from app.services.permisos_service import PermisoDenegado, requiere_obregestor, requiere_operativo
from app.services.iconos_service import preparar_icono, adaptar_icono_512
from app.services.formato_universal_service import (
    adaptar_imagen_universal, verificar_archivo_adaptado,
)

SEXOS = ("macho", "hembra")
SEXO_LEGADO = "no_especificado"


def _conn():
    conn = get_connection()
    if conn is None:
        raise ConnectionError("No se pudo conectar a MySQL.")
    return conn


def _indices_unicos(conn):
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SHOW INDEX FROM imagenes_especies")
        grupos = {}
        for reg in cursor.fetchall():
            if int(reg["Non_unique"]) == 0:
                grupos.setdefault(reg["Key_name"], []).append((int(reg["Seq_in_index"]), reg["Column_name"]))
        return {nombre: tuple(c for _, c in sorted(columnas)) for nombre, columnas in grupos.items()}
    finally:
        cursor.close()


def _tiene_columna_sexo(conn):
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SHOW COLUMNS FROM imagenes_especies LIKE 'sexo'")
        return cursor.fetchone()
    finally:
        cursor.close()


def comprobar_soporte_sexo():
    """Sólo lectura. Nunca altera tablas, claves o índices."""
    conn = _conn()
    try:
        columna = _tiene_columna_sexo(conn)
        if not columna:
            return False, "La BD aún no incluye 'sexo' en imagenes_especies. Ejecuta la migración tras respaldarla."
        tipo = str(columna.get("Type", "")).lower()
        if tipo.startswith("enum(") and not all(f"'{sexo}'" in tipo for sexo in (*SEXOS, SEXO_LEGADO)):
            return False, "La columna 'sexo' no acepta los valores macho, hembra y no_especificado."
        indices = _indices_unicos(conn)
        esperado = {"id_especie", "tipo_imagen", "sexo", "orden"}
        correcto = any(len(cols) == 4 and set(cols) == esperado for cols in indices.values())
        legado = any(set(cols) == {"id_especie", "tipo_imagen", "orden"} and len(cols) == 3 for cols in indices.values())
        if not correcto or legado:
            return False, "Hay que reemplazar la clave única antigua por (id_especie, tipo_imagen, sexo, orden)."
        return True, "Base de datos preparada para fotografías de macho y hembra."
    finally:
        conn.close()


def listar_resumen_banco():
    """Devuelve una fila por especie, incluidos registros sin imágenes."""
    conn = _conn()
    try:
        hay_sexo = bool(_tiene_columna_sexo(conn))
        condicion_macho = "i.sexo = 'macho'" if hay_sexo else "1=0"
        condicion_hembra = "i.sexo = 'hembra'" if hay_sexo else "1=0"
        condicion_legacy = "(i.sexo IS NULL OR i.sexo NOT IN ('macho','hembra'))" if hay_sexo else "1=1"
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(f"""
                SELECT e.id_especie, e.nombre_comun, e.nombre_cientifico,
                       e.id_categoria, COALESCE(c.nombre_categoria, 'Sin categoría') AS nombre_categoria,
                       e.visible,
                       SUM(CASE WHEN i.activo = 1 AND i.tipo_imagen = 'ficha' AND {condicion_macho}
                           THEN 1 ELSE 0 END) AS total_macho,
                       SUM(CASE WHEN i.activo = 1 AND i.tipo_imagen = 'ficha' AND {condicion_hembra}
                           THEN 1 ELSE 0 END) AS total_hembra,
                       SUM(CASE WHEN i.activo = 1 AND i.tipo_imagen = 'ficha' AND {condicion_legacy}
                           THEN 1 ELSE 0 END) AS total_fichas_anteriores,
                       SUM(CASE WHEN i.activo = 1 AND i.tipo_imagen = 'icono'
                           THEN 1 ELSE 0 END) AS total_iconos,
                       GROUP_CONCAT(
                         CASE WHEN i.activo = 1 AND i.tipo_imagen = 'ficha' AND {condicion_legacy}
                           THEN i.orden ELSE NULL END
                         ORDER BY i.orden SEPARATOR ', '
                       ) AS ordenes_ficha
                FROM especies e
                LEFT JOIN categorias_aves c ON c.id_categoria = e.id_categoria
                LEFT JOIN imagenes_especies i ON i.id_especie = e.id_especie
                GROUP BY e.id_especie, e.nombre_comun, e.nombre_cientifico,
                         e.id_categoria, c.nombre_categoria, e.visible
                ORDER BY e.id_especie
            """)
            return cursor.fetchall()
        finally:
            cursor.close()
    finally:
        conn.close()


def listar_resumen_imagenes_especies(busqueda: str = ""):
    """API heredada, ampliada para categoría y fotografías por sexo."""
    try:
        registros = listar_resumen_banco()
        buscar = (busqueda or "").strip().casefold()
        salida = []
        for e in registros:
            if buscar and not any(buscar in str(e.get(k) or "").casefold() for k in
                                  ("nombre_comun", "nombre_cientifico", "id_especie")):
                continue
            e["total_fichas"] = int(e.get("total_fichas_anteriores") or 0) + int(e.get("total_macho") or 0) + int(e.get("total_hembra") or 0)
            salida.append(e)
        return salida
    except Exception as error:
        print(f"Error listando resumen de imágenes: {error}")
        return []


def listar_imagenes_por_especie(id_especie: int):
    try:
        conn = _conn()
    except ConnectionError as exc:
        print(exc)
        return []
    try:
        proyeccion = "sexo" if _tiene_columna_sexo(conn) else f"'{SEXO_LEGADO}' AS sexo"
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(f"""
                SELECT id_imagen, id_especie, tipo_imagen, {proyeccion}, orden,
                       nombre_archivo, tipo_mime, imagen_blob, peso_kb, ancho_px,
                       alto_px, es_principal, activo, creado_en, actualizado_en
                FROM imagenes_especies WHERE id_especie = %s
                ORDER BY tipo_imagen, sexo, orden
            """, (id_especie,))
            return cursor.fetchall()
        finally:
            cursor.close()
    except Exception as error:
        print(f"Error listando imágenes: {error}")
        return []
    finally:
        conn.close()


def obtener_imagenes_por_tipo(id_especie: int, tipo_imagen: str):
    """API antigua: 'ficha' devuelve sólo fichas sin sexo (compatibilidad S2)."""
    try:
        conn = _conn()
    except ConnectionError as exc:
        print(exc)
        return []
    try:
        hay_sexo = bool(_tiene_columna_sexo(conn))
        filtro = " AND (sexo IS NULL OR sexo NOT IN ('macho', 'hembra'))" if hay_sexo and tipo_imagen == "ficha" else ""
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(f"""
                SELECT id_imagen, id_especie, tipo_imagen, orden,
                       nombre_archivo, tipo_mime, imagen_blob, peso_kb, ancho_px,
                       alto_px, es_principal, activo, creado_en, actualizado_en
                FROM imagenes_especies
                WHERE id_especie = %s AND tipo_imagen = %s AND activo = TRUE {filtro}
                ORDER BY orden
            """, (id_especie, tipo_imagen))
            return cursor.fetchall()
        finally:
            cursor.close()
    except Exception as error:
        print(f"Error obteniendo imágenes por tipo: {error}")
        return []
    finally:
        conn.close()


def optimizar_imagen_para_bd(ruta_imagen: str, tipo_imagen: str, formato: str = "JPEG"):
    """Compatibilidad: iconos 512×512 no se aplanan ni se recomprimen."""
    if tipo_imagen == "icono":
        return preparar_icono(ruta_imagen, incluir_bytes=True)
    if tipo_imagen != "ficha" or formato not in ("JPEG", "WEBP"):
        raise ValueError("Tipo de imagen o formato inválido.")
    max_w, max_h, max_kb = 1024, 768, 420
    with Image.open(ruta_imagen) as original:
        imagen = original.convert("RGB")
    imagen.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    datos = b""
    for calidad in range(90, 44, -5):
        buffer = BytesIO()
        imagen.save(buffer, format=formato, quality=calidad, optimize=True)
        datos = buffer.getvalue()
        if len(datos) <= max_kb * 1024:
            break
    if len(datos) > max_kb * 1024:
        raise ValueError(f"La imagen optimizada supera {max_kb} KB; selecciona otra imagen.")
    return {
        "bytes": datos, "tipo_mime": "image/jpeg" if formato == "JPEG" else "image/webp",
        "peso_kb": (len(datos) + 1023) // 1024,
        "ancho_px": imagen.width, "alto_px": imagen.height,
    }


def adaptar_imagen_archivo(ruta_origen: str, ruta_destino: str, tipo_imagen: str):
    """Iconos: PNG sin marca. Fichas: JPEG universal obligatorio."""
    if tipo_imagen == "icono":
        return adaptar_icono_512(ruta_origen, ruta_destino)
    return adaptar_imagen_universal(ruta_origen, ruta_destino, tipo_imagen)


def guardar_imagen_especie(
    id_especie: int, ruta_imagen: str, tipo_imagen: str, orden: int,
    es_principal: bool = False, sexo: str | None = None,
):
    """Guarda/reemplaza 1 icono, 3 fichas legadas o 3 fichas por sexo.

    sexo=None conserva la API previa. Para fichas por sexo requiere migración
    con clave única de cuatro campos; jamás se reemplazan silenciosamente datos.
    """
    try:
        requiere_operativo("guardar imágenes")
    except PermisoDenegado as error:
        return False, str(error)
    if tipo_imagen not in ("icono", "ficha"):
        return False, "Tipo de imagen inválido."
    if tipo_imagen == "icono":
        if sexo in SEXOS:
            return False, "Los iconos no se clasifican por sexo."
        orden, es_principal = 1, True
    elif orden not in (1, 2, 3):
        return False, "Orden inválido: debe ser 1, 2 o 3."
    if sexo is not None and sexo not in SEXOS:
        return False, "Sexo inválido."
    if sexo is not None:
        if tipo_imagen != "ficha":
            return False, "Las imágenes por sexo deben ser de ficha."
        try:
            listo, mensaje = comprobar_soporte_sexo()
        except Exception as error:
            return False, f"No se pudo revisar la estructura MySQL: {error}"
        if not listo:
            return False, mensaje

    # La publicación nueva acepta formatos originales y normaliza a WebP.
    # Los adaptadores históricos se conservan para herramientas antiguas.
    try:
        from app.services.imagen_importacion import normalizar, MAX_ENTRADA
        path = Path(ruta_imagen)
        if not 0 < path.stat().st_size <= MAX_ENTRADA:
            raise ValueError('Selecciona una imagen de hasta 6 MB.')
        info = normalizar(path.read_bytes(), tipo_imagen, path.name)
        conn = _conn()
    except Exception as error:
        return False, f"No se pudo admitir la imagen: {error}"
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            from app.publicacion_local import save_shared as enqueue
            sex=sexo or SEXO_LEGADO
            cursor.execute("""INSERT INTO imagenes_especies (id_especie,tipo_imagen,sexo,orden,nombre_archivo,tipo_mime,imagen_blob,peso_kb,ancho_px,alto_px,es_principal,activo)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,0)
                ON DUPLICATE KEY UPDATE id_imagen=LAST_INSERT_ID(id_imagen)""",
                (id_especie,tipo_imagen,sex,orden,info.get('nombre_archivo',Path(ruta_imagen).name),info['tipo_mime'],b'',info['peso_kb'],info['ancho_px'],info['alto_px'],es_principal))
            ident=cursor.lastrowid
            folder=f'iconos/especies/{int(id_especie)}' if tipo_imagen=='icono' else f'imagenes/especies/{int(id_especie)}/{sex}'
            tid=enqueue(cursor,'imagen_especie',ident,folder,info['bytes'],info['tipo_mime'])
            auditoria_service.registrar('contenido','imagen_publicada',f'Versión {tid} de imagen {ident}',entidad='especie',id_entidad=id_especie,cursor=cursor)
            conn.commit()
            return True, f'Imagen publicada localmente (versión {tid}).'
        finally:
            cursor.close()
    except Exception as error:
        conn.rollback()
        return False, f"Error guardando imagen: {error}"
    finally:
        conn.close()


def guardar_imagen_sexo(id_especie: int, ruta_imagen: str, sexo: str, orden: int):
    return guardar_imagen_especie(id_especie, ruta_imagen, "ficha", orden, False, sexo=sexo)


def alternar_estado_imagen(id_imagen: int):
    try:
        requiere_operativo("activar o desactivar imágenes")
        conn = _conn()
    except Exception as error:
        return False, str(error)
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            from app.publicacion_local import set_shared_active as hide_or_restore
            cursor.execute('SELECT activo FROM imagenes_especies WHERE id_imagen=%s FOR UPDATE',(id_imagen,))
            row=cursor.fetchone()
            if not row:raise ValueError('No se encontró la imagen.')
            tid=hide_or_restore(cursor,'imagen_especie',id_imagen,not bool(row['activo']))
            auditoria_service.registrar('contenido','imagen_estado',f'Estado solicitado para imagen {id_imagen}, versión {tid}',entidad='imagen',id_entidad=id_imagen,cursor=cursor)
            conn.commit()
            return True, 'Cambio en cola.' if tid else 'Estado actualizado.'
        finally:
            cursor.close()
    except Exception as error:
        conn.rollback()
        return False, f"Error actualizando imagen: {error}"
    finally:
        conn.close()


def eliminar_imagen_especie(id_imagen: int):
    """Eliminación permanente: exclusiva de ObreGestor-Admin."""
    try:
        requiere_obregestor("eliminar imágenes")
        conn = _conn()
    except Exception as error:
        return False, str(error)
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            from app.publicacion_local import set_shared_active as hide_or_restore
            tid=hide_or_restore(cursor,'imagen_especie',id_imagen,False)
            auditoria_service.registrar('eliminacion','imagen_baja_logica',f'Baja lógica de imagen {id_imagen}, versión {tid}',entidad='imagen',id_entidad=id_imagen,cursor=cursor)
            conn.commit()
            return True, 'Baja lógica solicitada; copia recuperable conservada.'
        finally:
            cursor.close()
    except Exception as error:
        conn.rollback()
        return False, f"Error eliminando imagen: {error}"
    finally:
        conn.close()


def contar_imagenes_activas():
    try:
        conn = _conn()
    except Exception as error:
        print(error)
        return 0
    try:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM imagenes_especies WHERE activo = TRUE")
            return int(cursor.fetchone()[0])
        finally:
            cursor.close()
    except Exception as error:
        print(f"Error contando imágenes: {error}")
        return 0
    finally:
        conn.close()
