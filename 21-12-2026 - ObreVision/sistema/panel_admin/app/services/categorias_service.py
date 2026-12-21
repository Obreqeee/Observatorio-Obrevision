"""Servicio de categorías de aves.

Incluye estado_registro (activo / deshabilitado / pendiente_eliminacion) y
trazabilidad de creación, modificación y visibilidad. Una categoría que no
está «activa» se mantiene oculta para los Sistemas 1 y 2.
"""
from app.database.db_connection import get_connection
from app.services import auditoria_service
from app.services.permisos_service import PermisoDenegado, requiere_operativo

ESTADOS_REGISTRO = ("activo", "deshabilitado", "pendiente_eliminacion")


def _estado(estado_registro, visible, motivo):
    estado = estado_registro if estado_registro in ESTADOS_REGISTRO else "activo"
    if estado == "pendiente_eliminacion" and len((motivo or "").strip()) < 5:
        raise ValueError("Indica el motivo de la eliminación (mínimo 5 caracteres).")
    return estado, bool(visible) and estado == "activo"


def listar_categorias(busqueda: str = ""):
    connection = get_connection()
    if connection is None:
        return []

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        query = """
            SELECT
                c.id_categoria,
                c.nombre_categoria,
                c.descripcion,
                c.visible,
                c.estado_registro,
                c.creado_en,
                c.actualizado_en,
                COUNT(e.id_especie) AS especies_asociadas
            FROM categorias_aves c
            LEFT JOIN especies e ON e.id_categoria = c.id_categoria
            WHERE (%s = '' OR c.nombre_categoria LIKE %s OR c.descripcion LIKE %s)
            GROUP BY
                c.id_categoria,
                c.nombre_categoria,
                c.descripcion,
                c.visible,
                c.estado_registro,
                c.creado_en,
                c.actualizado_en
            ORDER BY c.id_categoria ASC;
        """
        like = f"%{busqueda}%"
        cursor.execute(query, (busqueda, like, like))
        return cursor.fetchall()
    except Exception as error:
        print(f"Error listando categorías: {error}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def obtener_categorias_visibles():
    connection = get_connection()
    if connection is None:
        return []

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT id_categoria, nombre_categoria
            FROM categorias_aves
            WHERE visible = TRUE
            ORDER BY nombre_categoria ASC;
            """
        )
        return cursor.fetchall()
    except Exception as error:
        print(f"Error obteniendo categorías visibles: {error}")
        return []
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def crear_categoria(nombre_categoria: str, descripcion: str, visible: bool = True,
                    estado_registro: str = "activo", motivo_eliminacion: str = ""):
    try:
        requiere_operativo("crear categorías")
        estado, visible_final = _estado(estado_registro, visible, motivo_eliminacion)
    except (PermisoDenegado, ValueError) as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            INSERT INTO categorias_aves (nombre_categoria, descripcion, visible, estado_registro)
            VALUES (%s, %s, %s, %s);
            """,
            (nombre_categoria.strip(), descripcion.strip(), visible_final, estado),
        )
        nuevo_id = cursor.lastrowid
        registro = {"id_categoria": nuevo_id, "nombre_categoria": nombre_categoria.strip(),
                    "descripcion": descripcion.strip(), "visible": visible_final,
                    "estado_registro": estado}
        auditoria_service.registrar(
            "contenido", "categoria_creada",
            f"Categoría «{nombre_categoria.strip()}» creada (estado: {estado}).",
            entidad="categoria", id_entidad=nuevo_id, detalle=registro, cursor=cursor,
        )
        mensaje = "Categoría creada correctamente."
        if estado == "pendiente_eliminacion":
            from app.services.eliminacion_service import registrar_solicitud
            registrar_solicitud(cursor, "categoria", registro, motivo_eliminacion.strip(),
                                "activo", bool(visible))
            mensaje += " Quedó en espera de eliminación para ObreGestor-Admin."
        connection.commit()
        return True, mensaje
    except Exception as error:
        connection.rollback()
        if getattr(error, "errno", None) == 1062:
            return False, "Ya existe una categoría con ese nombre."
        return False, f"Error creando categoría: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def actualizar_categoria(id_categoria: int, nombre_categoria: str, descripcion: str, visible: bool,
                         estado_registro: str | None = None, motivo_eliminacion: str = ""):
    try:
        requiere_operativo("modificar categorías")
    except PermisoDenegado as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM categorias_aves WHERE id_categoria = %s FOR UPDATE",
                       (id_categoria,))
        anterior = cursor.fetchone()
        if not anterior:
            connection.rollback()
            return False, "La categoría ya no existe."
        anterior_estado = anterior.get("estado_registro") or "activo"
        try:
            estado, visible_final = _estado(
                estado_registro or anterior_estado, visible,
                # Si ya estaba en espera, no se vuelve a exigir el motivo.
                "motivo previo" if anterior_estado == "pendiente_eliminacion" else motivo_eliminacion)
        except ValueError as error:
            connection.rollback()
            return False, str(error)
        cursor.execute(
            """
            UPDATE categorias_aves
            SET nombre_categoria = %s, descripcion = %s, visible = %s,
                estado_registro = %s, actualizado_en = NOW()
            WHERE id_categoria = %s;
            """,
            (nombre_categoria.strip(), descripcion.strip(), visible_final, estado, id_categoria),
        )
        nuevo = {"nombre_categoria": nombre_categoria.strip(), "descripcion": descripcion.strip(),
                 "visible": visible_final, "estado_registro": estado}
        cambios = auditoria_service.diferencias(anterior, nuevo)
        mensaje = "Categoría actualizada correctamente."
        from app.services import eliminacion_service as ciclo
        solicitud = ciclo._pendiente(cursor, "categoria", id_categoria)
        if estado == "pendiente_eliminacion" and solicitud is None:
            ciclo.registrar_solicitud(cursor, "categoria", {**anterior, **nuevo},
                                      motivo_eliminacion.strip(), anterior_estado,
                                      anterior.get("visible"))
            mensaje += " Quedó en espera de eliminación para ObreGestor-Admin."
        elif estado != "pendiente_eliminacion" and solicitud is not None:
            cursor.execute(
                """UPDATE solicitudes_eliminacion SET estado = 'cancelada', resuelto_en = NOW(),
                          observacion_resolucion = 'Solicitud retirada al editar la categoría.'
                   WHERE id_solicitud = %s""", (solicitud["id_solicitud"],))
        auditoria_service.registrar(
            "contenido", "categoria_actualizada",
            f"Categoría «{nombre_categoria.strip()}» modificada ({len(cambios)} campo(s)).",
            entidad="categoria", id_entidad=id_categoria, detalle={"cambios": cambios},
            cursor=cursor,
        )
        connection.commit()
        return True, mensaje
    except Exception as error:
        connection.rollback()
        if getattr(error, "errno", None) == 1062:
            return False, "Ya existe una categoría con ese nombre."
        return False, f"Error actualizando categoría: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def alternar_visibilidad_categoria(id_categoria: int):
    try:
        requiere_operativo("cambiar la visibilidad de categorías")
    except PermisoDenegado as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT nombre_categoria, visible, estado_registro FROM categorias_aves "
            "WHERE id_categoria = %s FOR UPDATE", (id_categoria,))
        fila = cursor.fetchone()
        if not fila:
            connection.rollback()
            return False, "La categoría ya no existe."
        if not fila["visible"] and (fila["estado_registro"] or "activo") != "activo":
            connection.rollback()
            return False, ("La categoría está deshabilitada o en espera de eliminación. "
                           "Reactívala desde «Opciones» antes de hacerla visible.")
        cursor.execute(
            "UPDATE categorias_aves SET visible = NOT visible, actualizado_en = NOW() "
            "WHERE id_categoria = %s;", (id_categoria,))
        auditoria_service.registrar(
            "contenido", "visibilidad_cambiada",
            f"Categoría «{fila['nombre_categoria']}» {'ocultada' if fila['visible'] else 'publicada'}.",
            entidad="categoria", id_entidad=id_categoria,
            detalle={"visible": {"antes": bool(fila["visible"]), "despues": not bool(fila["visible"])}},
            cursor=cursor,
        )
        connection.commit()
        return True, "Visibilidad de categoría actualizada."
    except Exception as error:
        connection.rollback()
        return False, f"Error cambiando visibilidad: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
