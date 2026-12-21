"""Servicio de fichas de especies.

Incluye estado_registro (activo / deshabilitado / pendiente_eliminacion) y
registra en la trazabilidad cada creación y modificación con el detalle
campo a campo. Si el estado no es «activo», la ficha se fuerza a oculta para
que los Sistemas 1 y 2 no la utilicen.
"""
from app.database.db_connection import get_connection
from app.services import auditoria_service
from app.services.permisos_service import PermisoDenegado, requiere_operativo

CAMPOS_FICHA = (
    "id_categoria", "nombre_comun", "nombre_cientifico", "codigo_modelo",
    "descripcion", "habitat", "alimentacion", "estado_conservacion", "actividad",
    "tipo_presencia", "reconocible_ia", "prioridad_ia", "es_destacada",
    "dato_curioso", "validacion_local", "visible", "estado_registro",
)
ESTADOS_REGISTRO = ("activo", "deshabilitado", "pendiente_eliminacion")


def _estado_y_visible(data):
    estado = data.get("estado_registro") or "activo"
    if estado not in ESTADOS_REGISTRO:
        estado = "activo"
    visible = bool(data.get("visible", True)) and estado == "activo"
    return estado, visible


def _validar_motivo(data, estado):
    motivo = (data.get("motivo_eliminacion") or "").strip()
    if estado == "pendiente_eliminacion" and len(motivo) < 5:
        raise ValueError("Indica el motivo de la eliminación (mínimo 5 caracteres).")
    return motivo




def listar_especies(busqueda: str = "", id_categoria=None, solo_visibles: bool = False):
    connection = get_connection()
    if connection is None:
        return []

    try:
        cursor = connection.cursor(dictionary=True)

        filtros = [
            "(%s = '' OR e.nombre_comun LIKE %s OR e.nombre_cientifico LIKE %s OR e.codigo_modelo LIKE %s)"
        ]
        params = [busqueda, f"%{busqueda}%", f"%{busqueda}%", f"%{busqueda}%"]

        if id_categoria not in (None, "", "Todas"):
            filtros.append("e.id_categoria = %s")
            params.append(id_categoria)

        if solo_visibles:
            filtros.append("e.visible = TRUE")

        where_sql = " AND ".join(filtros)

        query = f"""
            SELECT
                e.id_especie,
                e.id_categoria,
                c.nombre_categoria,
                e.nombre_comun,
                e.nombre_cientifico,
                e.codigo_modelo,
                e.descripcion,
                e.habitat,
                e.alimentacion,
                e.estado_conservacion,
                e.actividad,
                e.tipo_presencia,
                e.reconocible_ia,
                e.prioridad_ia,
                e.es_destacada,
                e.dato_curioso,
                e.validacion_local,
                e.visible,
                e.estado_registro,
                e.creado_en,
                e.actualizado_en
            FROM especies e
            LEFT JOIN categorias_aves c ON c.id_categoria = e.id_categoria
            WHERE {where_sql}
            ORDER BY e.id_especie ASC;
        """

        cursor.execute(query, tuple(params))
        return cursor.fetchall()
    except Exception as error:
        print(f"Error listando especies: {error}")
        return []
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()


def obtener_especie_por_id(id_especie: int):
    connection = get_connection()
    if connection is None:
        return None

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT *
            FROM especies
            WHERE id_especie = %s
            LIMIT 1;
            """,
            (id_especie,),
        )
        return cursor.fetchone()
    except Exception as error:
        print(f"Error obteniendo especie: {error}")
        return None
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()


def _valores(data, estado, visible):
    return (
        data.get("id_categoria"),
        data.get("nombre_comun"),
        data.get("nombre_cientifico"),
        data.get("codigo_modelo") or None,
        data.get("descripcion"),
        data.get("habitat"),
        data.get("alimentacion"),
        data.get("estado_conservacion"),
        data.get("actividad") or "diurna",
        data.get("tipo_presencia") or "frecuente",
        data.get("reconocible_ia", False),
        data.get("prioridad_ia") or "no_aplica",
        data.get("es_destacada", False),
        data.get("dato_curioso"),
        data.get("validacion_local") or "pendiente",
        visible,
        estado,
    )


def crear_especie(data: dict):
    try:
        requiere_operativo("crear fichas")
        estado, visible = _estado_y_visible(data)
        motivo = _validar_motivo(data, estado)
    except (PermisoDenegado, ValueError) as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        data = dict(data, foto_minijuego_id=None)
        cursor.execute(
            """
            INSERT INTO especies (
                id_categoria, nombre_comun, nombre_cientifico, codigo_modelo,
                descripcion, habitat, alimentacion, estado_conservacion,
                actividad, tipo_presencia, reconocible_ia, prioridad_ia,
                es_destacada, dato_curioso, validacion_local, visible,
                estado_registro
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s
            );
            """,
            _valores(data, estado, visible),
        )
        nuevo_id = cursor.lastrowid
        registro = {**{c: data.get(c) for c in CAMPOS_FICHA},
                    "id_especie": nuevo_id, "visible": visible, "estado_registro": estado}
        auditoria_service.registrar(
            "contenido", "especie_creada",
            f"Ficha «{data.get('nombre_comun')}» creada (estado: {estado}).",
            entidad="especie", id_entidad=nuevo_id, detalle=registro, cursor=cursor,
        )
        mensaje = "Especie creada correctamente."
        if estado == "pendiente_eliminacion":
            from app.services.eliminacion_service import registrar_solicitud
            registrar_solicitud(cursor, "especie", registro, motivo, "activo", bool(data.get("visible", True)))
            mensaje += " Quedó en espera de eliminación para ObreGestor-Admin."
        connection.commit()
        return True, mensaje
    except Exception as error:
        connection.rollback()
        return False, f"Error creando especie: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def actualizar_especie(id_especie: int, data: dict):
    try:
        requiere_operativo("modificar fichas")
        estado, visible = _estado_y_visible(data)
        motivo = (data.get("motivo_eliminacion") or "").strip()
    except PermisoDenegado as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM especies WHERE id_especie = %s FOR UPDATE", (id_especie,))
        anterior = cursor.fetchone()
        if not anterior:
            connection.rollback()
            return False, "La especie ya no existe."
        if (estado == "pendiente_eliminacion" and anterior.get("estado_registro") != "pendiente_eliminacion"
                and len(motivo) < 5):
            connection.rollback()
            return False, "Indica el motivo de la eliminación (mínimo 5 caracteres)."
        cursor.execute(
            """
            UPDATE especies
            SET
                id_categoria = %s,
                nombre_comun = %s,
                nombre_cientifico = %s,
                codigo_modelo = %s,
                descripcion = %s,
                habitat = %s,
                alimentacion = %s,
                estado_conservacion = %s,
                actividad = %s,
                tipo_presencia = %s,
                reconocible_ia = %s,
                prioridad_ia = %s,
                es_destacada = %s,
                dato_curioso = %s,
                validacion_local = %s,
                visible = %s,
                estado_registro = %s,
                actualizado_en = NOW()
            WHERE id_especie = %s;
            """,
            _valores(data, estado, visible) + (id_especie,),
        )
        nuevo = {**{c: data.get(c) for c in CAMPOS_FICHA}, "visible": visible,
                 "estado_registro": estado}
        nuevo["codigo_modelo"] = nuevo.get("codigo_modelo") or None
        cambios = auditoria_service.diferencias(anterior, nuevo, CAMPOS_FICHA)
        anterior_estado = anterior.get("estado_registro") or "activo"
        mensaje = "Especie actualizada correctamente."
        from app.services import eliminacion_service as ciclo
        solicitud = ciclo._pendiente(cursor, "especie", id_especie)
        if estado == "pendiente_eliminacion" and solicitud is None:
            ciclo.registrar_solicitud(cursor, "especie", {**anterior, **nuevo, "id_especie": id_especie},
                                      motivo, anterior_estado, anterior.get("visible"))
            mensaje += " Quedó en espera de eliminación para ObreGestor-Admin."
        elif estado != "pendiente_eliminacion" and solicitud is not None:
            cursor.execute(
                """UPDATE solicitudes_eliminacion SET estado = 'cancelada', resuelto_en = NOW(),
                          observacion_resolucion = 'Solicitud retirada al editar la ficha.'
                   WHERE id_solicitud = %s""", (solicitud["id_solicitud"],))
        auditoria_service.registrar(
            "contenido", "especie_actualizada",
            f"Ficha «{data.get('nombre_comun')}» modificada ({len(cambios)} campo(s)).",
            entidad="especie", id_entidad=id_especie, detalle={"cambios": cambios},
            cursor=cursor,
        )
        connection.commit()
        return True, mensaje
    except Exception as error:
        connection.rollback()
        return False, f"Error actualizando especie: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def alternar_visibilidad_especie(id_especie: int):
    try:
        requiere_operativo("cambiar la visibilidad de fichas")
    except PermisoDenegado as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT nombre_comun, visible, estado_registro FROM especies WHERE id_especie = %s FOR UPDATE",
            (id_especie,),
        )
        fila = cursor.fetchone()
        if not fila:
            connection.rollback()
            return False, "La especie ya no existe."
        if not fila["visible"] and (fila["estado_registro"] or "activo") != "activo":
            connection.rollback()
            return False, ("La ficha está deshabilitada o en espera de eliminación. "
                           "Reactívala desde «Opciones» antes de hacerla visible.")
        cursor.execute(
            "UPDATE especies SET visible = NOT visible, actualizado_en = NOW() WHERE id_especie = %s;",
            (id_especie,),
        )
        auditoria_service.registrar(
            "contenido", "visibilidad_cambiada",
            f"Ficha «{fila['nombre_comun']}» {'ocultada' if fila['visible'] else 'publicada'} en el catálogo.",
            entidad="especie", id_entidad=id_especie,
            detalle={"visible": {"antes": bool(fila["visible"]), "despues": not bool(fila["visible"])}},
            cursor=cursor,
        )
        connection.commit()
        return True, "Visibilidad de especie actualizada."
    except Exception as error:
        connection.rollback()
        return False, f"Error cambiando visibilidad: {error}"
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def contar_especies_visibles():
    connection = get_connection()
    if connection is None:
        return 0

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM especies WHERE visible = TRUE;")
        return cursor.fetchone()[0]
    except Exception as error:
        print(f"Error contando especies: {error}")
        return 0
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()
