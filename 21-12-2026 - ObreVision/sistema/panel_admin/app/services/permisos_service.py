"""Permisos por rol del Sistema 3.

Rol admin (operativo):        listar, crear, modificar, deshabilitar y
                              SOLICITAR eliminación.
Rol obregestor_admin:         todo lo anterior + eliminar definitivamente,
                              gestionar usuarios, trazabilidad, respaldos y
                              exportaciones a Excel.

La comprobación se hace siempre contra MySQL (cuenta activa, no eliminada y
con el rol requerido), nunca solo con el menú visible.
"""
from __future__ import annotations

from app.database.db_connection import get_connection
from app.services import sesion_service
from app.services.sesion_service import ROL_ADMIN, ROL_GESTOR

ROLES_OPERATIVOS = (ROL_ADMIN, ROL_GESTOR)


class PermisoDenegado(Exception):
    """La sesión actual no puede ejecutar la acción solicitada."""


def verificar_en_bd(cursor, id_usuario, roles=ROLES_OPERATIVOS, bloquear=False):
    cursor.execute(
        "SELECT id_usuario, usuario, nombre, rol, activo, eliminado FROM usuarios "
        "WHERE id_usuario = %s LIMIT 1" + (" FOR UPDATE" if bloquear else ""),
        (int(id_usuario),),
    )
    fila = cursor.fetchone()
    if isinstance(fila, (tuple, list)):
        fila = dict(zip(("id_usuario", "usuario", "nombre", "rol", "activo", "eliminado"), fila))
    if (not fila or not bool(fila.get("activo")) or bool(fila.get("eliminado"))
            or fila.get("rol") not in roles):
        return None
    return fila


def _requiere(roles, accion, registrar_denegacion=True, cursor=None):
    sesion = sesion_service.actual()
    if not sesion:
        raise PermisoDenegado("No hay una sesión iniciada.")
    propia = cursor is None
    conexion = None
    try:
        if propia:
            conexion = get_connection()
            if conexion is None:
                raise PermisoDenegado("No se pudo verificar el permiso: sin conexión a MySQL.")
            cursor = conexion.cursor(dictionary=True)
        fila = verificar_en_bd(cursor, sesion["id_usuario"], roles)
    finally:
        if propia:
            try:
                if cursor is not None:
                    cursor.close()
            finally:
                if conexion is not None:
                    conexion.close()
    if fila is None:
        if registrar_denegacion:
            from app.services import auditoria_service
            auditoria_service.registrar(
                "permisos", "acceso_denegado",
                f"Intento sin permiso: {accion}", resultado="denegado",
            )
        if tuple(roles) == (ROL_GESTOR,):
            raise PermisoDenegado(f"Solo ObreGestor-Admin puede {accion}.")
        raise PermisoDenegado(f"Tu cuenta no tiene permisos activos para {accion}.")
    return fila


def requiere_obregestor(accion, *, registrar_denegacion=True, cursor=None):
    return _requiere((ROL_GESTOR,), accion, registrar_denegacion, cursor)


def requiere_operativo(accion, *, registrar_denegacion=True, cursor=None):
    return _requiere(ROLES_OPERATIVOS, accion, registrar_denegacion, cursor)
