"""Ciclo de vida de fichas (especies) y categorías.

Estados (columna estado_registro):
  activo                 -> en uso; `visible` decide si aparece en el catálogo.
  deshabilitado          -> fuera de uso; se fuerza visible = 0.
  pendiente_eliminacion  -> en espera de que ObreGestor-Admin lo elimine;
                            se fuerza visible = 0 y existe una solicitud.

Cualquier rol operativo puede deshabilitar, reactivar y solicitar eliminación.
SOLO ObreGestor-Admin aprueba (borra definitivamente) o rechaza solicitudes.
Antes de borrar se guarda una copia JSON del registro en la solicitud.
"""
from __future__ import annotations

import json

from app.database.db_connection import get_connection
from app.services import auditoria_service, sesion_service
from app.services.permisos_service import PermisoDenegado, requiere_obregestor, requiere_operativo

ESTADOS = {
    "activo": "Activo",
    "deshabilitado": "Deshabilitado",
    "pendiente_eliminacion": "En espera de eliminación",
}

ENTIDADES = {
    "especie": {
        "tabla": "especies", "id": "id_especie", "nombre": "nombre_comun",
        "etiqueta": "Ficha de especie",
    },
    "categoria": {
        "tabla": "categorias_aves", "id": "id_categoria", "nombre": "nombre_categoria",
        "etiqueta": "Categoría",
    },
}


class CicloVidaError(Exception):
    """Error presentable al administrador."""


def _conf(entidad):
    if entidad not in ENTIDADES:
        raise CicloVidaError("Tipo de registro no válido.")
    return ENTIDADES[entidad]


def _conexion():
    conexion = get_connection()
    if conexion is None:
        raise CicloVidaError("No hay conexión con MySQL.")
    return conexion


def _cerrar(conexion, cursor):
    try:
        if cursor is not None:
            cursor.close()
    finally:
        if conexion is not None:
            conexion.close()


def _leer(cursor, conf, id_registro, bloquear=True):
    cursor.execute(
        f"SELECT * FROM `{conf['tabla']}` WHERE `{conf['id']}` = %s LIMIT 1"
        + (" FOR UPDATE" if bloquear else ""),
        (int(id_registro),),
    )
    fila = cursor.fetchone()
    if not fila:
        raise CicloVidaError("El registro ya no existe.")
    return fila


def _pendiente(cursor, entidad, id_registro):
    cursor.execute(
        """SELECT * FROM solicitudes_eliminacion
           WHERE entidad = %s AND id_registro = %s AND estado = 'pendiente'
           ORDER BY id_solicitud DESC LIMIT 1""",
        (entidad, int(id_registro)),
    )
    return cursor.fetchone()


def registrar_solicitud(cursor, entidad, fila, motivo, estado_anterior, visible_anterior):
    """Inserta la solicitud dentro de una transacción ya abierta."""
    conf = _conf(entidad)
    sesion = sesion_service.actual() or {}
    cursor.execute(
        """INSERT INTO solicitudes_eliminacion
           (entidad, id_registro, nombre_registro, motivo, estado_anterior,
            visible_anterior, solicitado_por, solicitado_por_usuario)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (entidad, fila[conf["id"]], str(fila[conf["nombre"]])[:150], motivo[:500],
         estado_anterior if estado_anterior in ("activo", "deshabilitado") else "activo",
         1 if visible_anterior else 0, sesion.get("id_usuario"), sesion.get("usuario")),
    )
    return cursor.lastrowid


def cambiar_estado(entidad: str, id_registro: int, nuevo_estado: str, motivo: str = ""):
    """Deshabilitar, reactivar o dejar en espera de eliminación. Retorna (ok, mensaje)."""
    conf = _conf(entidad)
    if nuevo_estado not in ESTADOS:
        return False, "Estado no válido."
    motivo = (motivo or "").strip()
    if nuevo_estado == "pendiente_eliminacion" and len(motivo) < 5:
        return False, "Indica el motivo de la eliminación (mínimo 5 caracteres)."
    conexion = cursor = None
    try:
        requiere_operativo("cambiar el estado de un registro")
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        fila = _leer(cursor, conf, id_registro)
        anterior = fila.get("estado_registro") or "activo"
        nombre = fila[conf["nombre"]]
        if anterior == nuevo_estado:
            return True, f"«{nombre}» ya estaba en estado {ESTADOS[nuevo_estado].lower()}."

        solicitud = _pendiente(cursor, entidad, id_registro)
        if nuevo_estado == "pendiente_eliminacion":
            if solicitud is None:
                registrar_solicitud(cursor, entidad, fila, motivo, anterior, fila.get("visible"))
            cursor.execute(
                f"UPDATE `{conf['tabla']}` SET estado_registro = 'pendiente_eliminacion', "
                f"visible = 0, actualizado_en = NOW() WHERE `{conf['id']}` = %s",
                (int(id_registro),),
            )
            accion, texto = "eliminacion_solicitada", "quedó en espera de eliminación"
            categoria = "eliminacion"
        else:
            if solicitud is not None:
                sesion = sesion_service.actual() or {}
                cursor.execute(
                    """UPDATE solicitudes_eliminacion
                       SET estado = 'cancelada', resuelto_por = %s, resuelto_por_usuario = %s,
                           resuelto_en = NOW(), observacion_resolucion = %s
                       WHERE id_solicitud = %s""",
                    (sesion.get("id_usuario"), sesion.get("usuario"),
                     "Solicitud retirada al cambiar el estado del registro.",
                     solicitud["id_solicitud"]),
                )
            if nuevo_estado == "deshabilitado":
                cursor.execute(
                    f"UPDATE `{conf['tabla']}` SET estado_registro = 'deshabilitado', visible = 0, "
                    f"actualizado_en = NOW() WHERE `{conf['id']}` = %s",
                    (int(id_registro),),
                )
                accion, texto = "registro_deshabilitado", "fue deshabilitado"
            else:
                # Se reactiva sin publicarlo automáticamente: queda oculto
                # hasta que un administrador marque «Visible».
                cursor.execute(
                    f"UPDATE `{conf['tabla']}` SET estado_registro = 'activo', "
                    f"actualizado_en = NOW() WHERE `{conf['id']}` = %s",
                    (int(id_registro),),
                )
                accion, texto = "registro_reactivado", "fue reactivado (oculto hasta marcar Visible)"
            categoria = "contenido"
        auditoria_service.registrar(
            categoria, accion, f"{conf['etiqueta']} «{nombre}» {texto}."
            + (f" Motivo: {motivo}" if motivo else ""),
            entidad=entidad, id_entidad=id_registro,
            detalle={"estado": {"antes": anterior, "despues": nuevo_estado}, "motivo": motivo},
            cursor=cursor,
        )
        conexion.commit()
        return True, f"«{nombre}» {texto}."
    except (CicloVidaError, PermisoDenegado) as error:
        if conexion is not None:
            conexion.rollback()
        return False, str(error)
    except Exception as error:
        if conexion is not None:
            conexion.rollback()
        return False, f"No se pudo cambiar el estado: {error}"
    finally:
        _cerrar(conexion, cursor)


def contar_pendientes():
    conexion = get_connection()
    if conexion is None:
        return 0
    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute("SELECT COUNT(*) FROM solicitudes_eliminacion WHERE estado = 'pendiente'")
        return int(cursor.fetchone()[0] or 0)
    except Exception:
        return 0
    finally:
        _cerrar(conexion, cursor)


def listar_solicitudes(estado="pendiente", limite=200):
    requiere_obregestor("ver la lista de eliminaciones", registrar_denegacion=False)
    conexion = _conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        filtro = "WHERE s.estado = %s" if estado in ("pendiente", "aprobada", "rechazada", "cancelada") else ""
        args = (estado,) if filtro else ()
        cursor.execute(
            f"""SELECT s.id_solicitud, s.entidad, s.id_registro, s.nombre_registro, s.motivo,
                       s.estado, s.estado_anterior, s.solicitado_por_usuario, s.solicitado_en,
                       s.resuelto_por_usuario, s.resuelto_en, s.observacion_resolucion,
                       CASE s.entidad
                         WHEN 'especie' THEN (SELECT COUNT(*) FROM avistamientos a
                                              WHERE a.id_especie = s.id_registro)
                         ELSE (SELECT COUNT(*) FROM especies e
                               WHERE e.id_categoria = s.id_registro)
                       END AS dependencias,
                       CASE s.entidad
                         WHEN 'especie' THEN (SELECT COUNT(*) FROM imagenes_especies i
                                              WHERE i.id_especie = s.id_registro)
                         ELSE 0
                       END AS imagenes
                FROM solicitudes_eliminacion s {filtro}
                ORDER BY s.solicitado_en DESC, s.id_solicitud DESC LIMIT %s""",
            args + (max(1, min(1000, int(limite))),),
        )
        return cursor.fetchall()
    finally:
        _cerrar(conexion, cursor)


def _bloqueos_especie(cursor, id_especie):
    cursor.execute("SELECT COUNT(*) AS n FROM avistamientos WHERE id_especie = %s", (id_especie,))
    historicos = int(cursor.fetchone()["n"])
    cursor.execute("SELECT COUNT(*) AS n FROM avistamientos_recientes WHERE id_especie = %s",
                   (id_especie,))
    recientes = int(cursor.fetchone()["n"])
    return historicos, recientes


def aprobar(id_solicitud: int, observacion: str = ""):
    """Elimina definitivamente el registro. Solo ObreGestor-Admin. Retorna (ok, mensaje)."""
    observacion = (observacion or "").strip()[:500]
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        actor = requiere_obregestor("eliminar registros definitivamente", cursor=cursor)
        cursor.execute("SELECT * FROM solicitudes_eliminacion WHERE id_solicitud = %s FOR UPDATE",
                       (int(id_solicitud),))
        solicitud = cursor.fetchone()
        if not solicitud or solicitud["estado"] != "pendiente":
            raise CicloVidaError("La solicitud ya fue resuelta.")
        entidad = solicitud["entidad"]
        conf = _conf(entidad)
        try:
            fila = _leer(cursor, conf, solicitud["id_registro"])
        except CicloVidaError:
            fila = None
        if fila is not None and entidad == "especie":
            historicos, recientes = _bloqueos_especie(cursor, fila["id_especie"])
            if historicos or recientes:
                raise CicloVidaError(
                    f"«{fila['nombre_comun']}» tiene {historicos} avistamiento(s) histórico(s) y "
                    f"{recientes} evidencia(s) reciente(s). Para conservar el historial de la IA "
                    "no puede eliminarse: rechaza la solicitud y mantenla deshabilitada.")
        copia = None
        if fila is not None:
            copia = json.dumps(auditoria_service._limpiar(fila), ensure_ascii=False, default=str)
            cursor.execute(f"DELETE FROM `{conf['tabla']}` WHERE `{conf['id']}` = %s",
                           (solicitud["id_registro"],))
        cursor.execute(
            """UPDATE solicitudes_eliminacion
               SET estado = 'aprobada', resuelto_por = %s, resuelto_por_usuario = %s,
                   resuelto_en = NOW(), observacion_resolucion = %s, copia_registro = %s
               WHERE id_solicitud = %s""",
            (actor["id_usuario"], actor["usuario"], observacion or None, copia,
             solicitud["id_solicitud"]),
        )
        auditoria_service.registrar(
            "eliminacion", "registro_eliminado",
            f"{conf['etiqueta']} «{solicitud['nombre_registro']}» eliminada definitivamente "
            f"(solicitada por {solicitud['solicitado_por_usuario'] or 'desconocido'}).",
            entidad=entidad, id_entidad=solicitud["id_registro"],
            detalle={"id_solicitud": solicitud["id_solicitud"], "motivo": solicitud["motivo"],
                     "observacion": observacion, "registro": json.loads(copia) if copia else None},
            cursor=cursor,
        )
        conexion.commit()
        return True, f"«{solicitud['nombre_registro']}» fue eliminado definitivamente."
    except (CicloVidaError, PermisoDenegado) as error:
        if conexion is not None:
            conexion.rollback()
        return False, str(error)
    except Exception as error:
        if conexion is not None:
            conexion.rollback()
        return False, f"No se pudo eliminar: {error}"
    finally:
        _cerrar(conexion, cursor)


def rechazar(id_solicitud: int, observacion: str = ""):
    """Rechaza y devuelve el registro a su estado anterior. Solo ObreGestor-Admin."""
    observacion = (observacion or "").strip()[:500]
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        actor = requiere_obregestor("rechazar solicitudes de eliminación", cursor=cursor)
        cursor.execute("SELECT * FROM solicitudes_eliminacion WHERE id_solicitud = %s FOR UPDATE",
                       (int(id_solicitud),))
        solicitud = cursor.fetchone()
        if not solicitud or solicitud["estado"] != "pendiente":
            raise CicloVidaError("La solicitud ya fue resuelta.")
        conf = _conf(solicitud["entidad"])
        estado = solicitud["estado_anterior"] if solicitud["estado_anterior"] in ("activo", "deshabilitado") else "activo"
        visible = 1 if (estado == "activo" and solicitud["visible_anterior"]) else 0
        cursor.execute(
            f"UPDATE `{conf['tabla']}` SET estado_registro = %s, visible = %s, actualizado_en = NOW() "
            f"WHERE `{conf['id']}` = %s AND estado_registro = 'pendiente_eliminacion'",
            (estado, visible, solicitud["id_registro"]),
        )
        cursor.execute(
            """UPDATE solicitudes_eliminacion
               SET estado = 'rechazada', resuelto_por = %s, resuelto_por_usuario = %s,
                   resuelto_en = NOW(), observacion_resolucion = %s
               WHERE id_solicitud = %s""",
            (actor["id_usuario"], actor["usuario"], observacion or None, solicitud["id_solicitud"]),
        )
        auditoria_service.registrar(
            "eliminacion", "eliminacion_rechazada",
            f"Solicitud de eliminación de «{solicitud['nombre_registro']}» rechazada; "
            f"el registro vuelve a estado {ESTADOS[estado].lower()}.",
            entidad=solicitud["entidad"], id_entidad=solicitud["id_registro"],
            detalle={"id_solicitud": solicitud["id_solicitud"], "observacion": observacion},
            cursor=cursor,
        )
        conexion.commit()
        return True, f"Solicitud rechazada. «{solicitud['nombre_registro']}» vuelve a {ESTADOS[estado].lower()}."
    except (CicloVidaError, PermisoDenegado) as error:
        if conexion is not None:
            conexion.rollback()
        return False, str(error)
    except Exception as error:
        if conexion is not None:
            conexion.rollback()
        return False, f"No se pudo rechazar: {error}"
    finally:
        _cerrar(conexion, cursor)


def eliminar_directo(entidad: str, id_registro: int, motivo: str):
    """ObreGestor elimina sin esperar: crea la solicitud y la aprueba (queda trazada)."""
    conf = _conf(entidad)
    motivo = (motivo or "").strip()
    if len(motivo) < 5:
        return False, "Indica el motivo de la eliminación (mínimo 5 caracteres)."
    try:
        requiere_obregestor("eliminar registros definitivamente")
    except PermisoDenegado as error:
        return False, str(error)
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        fila = _leer(cursor, conf, id_registro)
        if entidad == "especie":
            historicos, recientes = _bloqueos_especie(cursor, fila["id_especie"])
            if historicos or recientes:
                conexion.rollback()
                return False, (
                    f"«{fila['nombre_comun']}» tiene {historicos} avistamiento(s) histórico(s) y "
                    f"{recientes} evidencia(s) reciente(s). Para conservar el historial de la IA "
                    "no puede eliminarse; puedes dejarla deshabilitada.")
        solicitud = _pendiente(cursor, entidad, id_registro)
        if solicitud is None:
            id_solicitud = registrar_solicitud(cursor, entidad, fila, motivo,
                                               fila.get("estado_registro") or "activo",
                                               fila.get("visible"))
            cursor.execute(
                f"UPDATE `{conf['tabla']}` SET estado_registro = 'pendiente_eliminacion', visible = 0 "
                f"WHERE `{conf['id']}` = %s", (int(id_registro),))
        else:
            id_solicitud = solicitud["id_solicitud"]
        conexion.commit()
    except Exception as error:
        if conexion is not None:
            conexion.rollback()
        return False, f"No se pudo preparar la eliminación: {error}"
    finally:
        _cerrar(conexion, cursor)
    ok, mensaje = aprobar(id_solicitud, "Eliminación directa de ObreGestor-Admin.")
    if not ok:
        mensaje += " La solicitud quedó pendiente en el Centro ObreGestor."
    return ok, mensaje
