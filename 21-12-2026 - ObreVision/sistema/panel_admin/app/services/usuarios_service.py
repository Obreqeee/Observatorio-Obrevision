"""Gestión de usuarios del Sistema 3 de ObreVision.

Contrato de la BD (con la migración del Centro ObreGestor):
usuarios(id_usuario, nombre, usuario, password_hash, rol, activo,
         debe_cambiar_password, password_temporal_expira, password_actualizado_en,
         eliminado, eliminado_en, eliminado_por,
         creado_en, actualizado_en, ultimo_acceso).
Roles configurados en MySQL: admin y obregestor_admin.

Seguridad:
- Solo una cuenta ACTIVA, no eliminada y con rol obregestor_admin puede
  consultar, crear, activar/desactivar, cambiar rol, eliminar o restaurar.
- Las cuentas se eliminan de forma lógica (eliminado = 1) para poder
  restaurarlas; al restaurar se asigna una contraseña temporal que el usuario
  debe reemplazar en su siguiente inicio de sesión.
- Nunca se puede dejar el sistema sin un ObreGestor-Admin activo, ni aplicar
  sobre la propia cuenta acciones que quiten el acceso.
- Las consultas nunca exponen password_hash. Cada acción queda en la
  trazabilidad (auditoria_eventos).
"""
from __future__ import annotations

import re
import secrets
import string
from typing import Any

import bcrypt
from app.database.db_connection import get_connection
from app.services import auditoria_service

ROL_GESTOR = "obregestor_admin"
ROL_CREADO = "admin"
PAGINA_TAMANO = 10
HORAS_VALIDEZ_TEMPORAL = 72
FILTROS_ESTADO = ("vigentes", "eliminadas", "todas")


class GestionUsuariosError(Exception):
    """Error presentable de administración de usuarios."""


class PermisoDenegado(GestionUsuariosError):
    """No se ha comprobado la autorización del gestor."""


def _id_valido(id_actor: Any) -> int:
    if isinstance(id_actor, bool):
        raise PermisoDenegado("Debes iniciar sesión como ObreGestor-Admin.")
    try:
        numero = int(id_actor)
    except (TypeError, ValueError):
        raise PermisoDenegado("Debes iniciar sesión como ObreGestor-Admin.") from None
    if numero <= 0:
        raise PermisoDenegado("Debes iniciar sesión como ObreGestor-Admin.")
    return numero


def _conectar():
    cnx = get_connection()
    if cnx is None:
        raise GestionUsuariosError("No fue posible conectar con MySQL. Revisa el perfil seguro admin y el servidor.")
    return cnx


def _cerrar(cnx, cursor):
    try:
        if cursor is not None:
            cursor.close()
    finally:
        if cnx is not None:
            try:
                cnx.close()
            except Exception:
                pass


def _autorizar(cursor, id_actor: int) -> dict:
    cursor.execute(
        """SELECT id_usuario, nombre, usuario, rol, activo, eliminado
           FROM usuarios WHERE id_usuario = %s LIMIT 1""",
        (id_actor,),
    )
    row = cursor.fetchone()
    if (not row or row.get("rol") != ROL_GESTOR or not bool(row.get("activo"))
            or bool(row.get("eliminado"))):
        raise PermisoDenegado("Solo ObreGestor-Admin puede gestionar usuarios.")
    return row


def comprobar_acceso(id_actor: int) -> dict:
    """Retorna la identidad autorizada; si no, lanza PermisoDenegado."""
    id_actor = _id_valido(id_actor)
    cnx, cursor = None, None
    try:
        cnx = _conectar()
        cursor = cnx.cursor(dictionary=True)
        row = _autorizar(cursor, id_actor)
        return {k: row[k] for k in ("id_usuario", "nombre", "usuario", "rol")}
    except GestionUsuariosError:
        raise
    except Exception as error:
        raise GestionUsuariosError(f"No se pudo comprobar el permiso: {error}") from error
    finally:
        _cerrar(cnx, cursor)


def listar_usuarios(id_actor: int, busqueda: str = "", pagina: int = 1,
                    tamano: int = PAGINA_TAMANO, estado: str = "vigentes") -> dict:
    """Paginación real en MySQL; entrega únicamente metadatos no sensibles."""
    id_actor = _id_valido(id_actor)
    pagina = max(1, int(pagina))
    tamano = max(1, min(50, int(tamano)))
    busqueda = (busqueda or "").strip()[:100]
    cnx, cursor = None, None
    try:
        cnx = _conectar()
        cursor = cnx.cursor(dictionary=True)
        _autorizar(cursor, id_actor)
        condiciones = []
        parametros = ()
        if estado == "vigentes":
            condiciones.append("eliminado = 0")
        elif estado == "eliminadas":
            condiciones.append("eliminado = 1")
        if busqueda:
            # Escapado de comodines para buscar texto literal.
            patron = "%" + (busqueda.replace("\\", "\\\\")
                           .replace("%", "\\%")
                           .replace("_", "\\_")) + "%"
            condiciones.append("(usuario LIKE %s OR nombre LIKE %s)")
            parametros = (patron, patron)
        filtro = (" WHERE " + " AND ".join(condiciones) + " ") if condiciones else ""

        cursor.execute("SELECT COUNT(*) AS total FROM usuarios" + filtro, parametros)
        total = int(cursor.fetchone()["total"])
        paginas = max(1, (total + tamano - 1) // tamano)
        pagina = min(pagina, paginas)
        desplazamiento = (pagina - 1) * tamano
        cursor.execute(
            """SELECT id_usuario, nombre, usuario, rol, activo, eliminado, eliminado_en,
                      debe_cambiar_password, password_temporal_expira, creado_en, ultimo_acceso
               FROM usuarios""" + filtro + " ORDER BY id_usuario DESC LIMIT %s OFFSET %s",
            parametros + (tamano, desplazamiento),
        )
        return {
            "registros": cursor.fetchall(),
            "total": total,
            "pagina": pagina,
            "paginas": paginas,
        }
    except GestionUsuariosError:
        raise
    except Exception as error:
        raise GestionUsuariosError(f"No se pudo consultar los usuarios: {error}") from error
    finally:
        _cerrar(cnx, cursor)


def validar_datos(nombre: str, usuario: str, contrasena: str) -> tuple[str, str]:
    nombre = (nombre or "").strip()
    usuario = (usuario or "").strip()
    if not 2 <= len(nombre) <= 100:
        raise GestionUsuariosError("El nombre completo debe tener entre 2 y 100 caracteres.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,50}", usuario, flags=re.ASCII):
        raise GestionUsuariosError("El usuario debe tener entre 3 y 50 caracteres; usa letras, números, punto, guion o guion bajo.")
    if not isinstance(contrasena, str) or len(contrasena) < 12:
        raise GestionUsuariosError("La contraseña debe tener al menos 12 caracteres.")
    if len(contrasena) > 128 or len(contrasena.encode("utf-8")) > 72:
        raise GestionUsuariosError("La contraseña supera el límite de 72 bytes admitido para bcrypt.")
    return nombre, usuario


def crear_usuario_admin(id_actor: int, nombre: str, usuario: str,
                        contrasena: str) -> int:
    """Solo crea rol admin, y comprueba el permiso nuevamente en la sentencia INSERT."""
    id_actor = _id_valido(id_actor)
    nombre, usuario = validar_datos(nombre, usuario, contrasena)
    cnx, cursor = None, None
    try:
        # No se cifra hasta verificar el rol, evitando trabajo innecesario.
        cnx = _conectar()
        cursor = cnx.cursor(dictionary=True)
        _autorizar(cursor, id_actor)
        cursor.execute("SELECT id_usuario, eliminado FROM usuarios WHERE usuario = %s LIMIT 1", (usuario,))
        existente = cursor.fetchone()
        if existente and existente.get("eliminado"):
            raise GestionUsuariosError(
                "Ese usuario pertenece a una cuenta eliminada. Restáurala desde el filtro "
                "«Cuentas eliminadas» en lugar de crear una nueva.")
        if existente:
            raise GestionUsuariosError("Ese nombre de usuario ya está registrado.")
        hash_seguro = bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
        # Insertar condicionado por el rol y el estado actuales del gestor.
        cursor.execute(
            """INSERT INTO usuarios (nombre, usuario, password_hash, rol, activo)
               SELECT %s, %s, %s, 'admin', 1
               FROM usuarios
               WHERE id_usuario = %s AND rol = 'obregestor_admin' AND activo = 1
                 AND eliminado = 0""",
            (nombre, usuario, hash_seguro, id_actor),
        )
        if cursor.rowcount != 1:
            cnx.rollback()
            raise PermisoDenegado("Tu sesión ya no tiene permisos para crear usuarios.")
        nuevo_id = int(cursor.lastrowid)
        auditoria_service.registrar(
            "usuarios", "usuario_creado",
            f"Cuenta Admin '{usuario}' creada ({nombre}).",
            entidad="usuario", id_entidad=nuevo_id,
            detalle={"usuario": usuario, "nombre": nombre, "rol": ROL_CREADO},
            cursor=cursor,
        )
        cnx.commit()
        return nuevo_id
    except GestionUsuariosError:
        if cnx is not None:
            cnx.rollback()
        raise
    except Exception as error:
        if cnx is not None:
            cnx.rollback()
        if getattr(error, "errno", None) == 1062:
            raise GestionUsuariosError("Ese nombre de usuario ya está registrado.") from None
        raise GestionUsuariosError(f"No se pudo crear el usuario: {error}") from error
    finally:
        _cerrar(cnx, cursor)


# ---------------------------------------------------------------------------
# Acciones del ObreGestor sobre cuentas existentes
# ---------------------------------------------------------------------------
ACCIONES_CUENTA = ("activar", "desactivar", "cambiar_rol", "restablecer",
                   "eliminar", "restaurar")


def generar_password_temporal(longitud: int = 14) -> str:
    """Contraseña temporal legible (sin caracteres ambiguos) con letras y números."""
    alfabeto = "".join(c for c in string.ascii_letters + string.digits if c not in "O0Il1")
    while True:
        clave = "".join(secrets.choice(alfabeto) for _ in range(max(12, longitud)))
        if (any(c.isdigit() for c in clave) and any(c.islower() for c in clave)
                and any(c.isupper() for c in clave)):
            return clave


def validar_password_temporal(clave: str):
    if not isinstance(clave, str) or len(clave) < 12:
        raise GestionUsuariosError("La contraseña temporal debe tener al menos 12 caracteres.")
    if len(clave.encode("utf-8")) > 72:
        raise GestionUsuariosError("La contraseña temporal supera el límite de 72 bytes.")
    if not re.search(r"[A-Za-z]", clave) or not re.search(r"\d", clave):
        raise GestionUsuariosError("La contraseña temporal debe incluir letras y números.")


def _objetivo(cursor, id_objetivo):
    cursor.execute(
        """SELECT id_usuario, nombre, usuario, rol, activo, eliminado
           FROM usuarios WHERE id_usuario = %s LIMIT 1 FOR UPDATE""",
        (int(id_objetivo),),
    )
    fila = cursor.fetchone()
    if not fila:
        raise GestionUsuariosError("La cuenta seleccionada ya no existe.")
    return fila


def _gestores_restantes(cursor, excluir_id):
    cursor.execute(
        """SELECT COUNT(*) AS total FROM usuarios
           WHERE rol = 'obregestor_admin' AND activo = 1 AND eliminado = 0
             AND id_usuario <> %s""",
        (int(excluir_id),),
    )
    return int(cursor.fetchone()["total"])


def _ejecutar_accion(id_actor, id_objetivo, accion, funcion):
    """Marco común: autoriza, bloquea la fila, ejecuta y confirma."""
    id_actor = _id_valido(id_actor)
    cnx, cursor = None, None
    try:
        cnx = _conectar()
        cursor = cnx.cursor(dictionary=True)
        # Serializa acciones de cuentas para preservar al último Desarrollador activo.
        cursor.execute("SELECT id_usuario FROM usuarios WHERE rol = %s AND activo = 1 AND eliminado = 0 ORDER BY id_usuario FOR UPDATE", (ROL_GESTOR,))
        cursor.fetchall()
        actor = _autorizar(cursor, id_actor)
        objetivo = _objetivo(cursor, id_objetivo)
        quita_acceso = accion in ("desactivar", "eliminar") or (
            accion == "cambiar_rol" and objetivo["rol"] == ROL_GESTOR)
        if quita_acceso and int(objetivo["id_usuario"]) == int(actor["id_usuario"]):
            raise GestionUsuariosError("No puedes aplicar esta acción sobre tu propia cuenta.")
        if (quita_acceso and objetivo["rol"] == ROL_GESTOR and objetivo["activo"]
                and not objetivo["eliminado"] and _gestores_restantes(cursor, objetivo["id_usuario"]) < 1):
            raise GestionUsuariosError("Debe existir al menos un ObreGestor-Admin activo.")
        resultado = funcion(cursor, actor, objetivo)
        cnx.commit()
        return resultado
    except GestionUsuariosError as error:
        if cnx is not None:
            cnx.rollback()
        if isinstance(error, PermisoDenegado):
            auditoria_service.registrar("permisos", "acceso_denegado",
                                        f"Acción de cuentas sin permiso: {accion}",
                                        resultado="denegado", entidad="usuario",
                                        id_entidad=id_objetivo)
        raise
    except Exception as error:
        if cnx is not None:
            cnx.rollback()
        raise GestionUsuariosError(f"No se pudo completar la acción: {error}") from error
    finally:
        _cerrar(cnx, cursor)


def cambiar_estado_usuario(id_actor: int, id_objetivo: int, activo: bool) -> str:
    accion = "activar" if activo else "desactivar"

    def aplicar(cursor, actor, objetivo):
        if objetivo["eliminado"]:
            raise GestionUsuariosError("La cuenta está eliminada; restáurala primero.")
        if bool(objetivo["activo"]) == bool(activo):
            return "La cuenta ya se encontraba en ese estado."
        cursor.execute("UPDATE usuarios SET activo = %s WHERE id_usuario = %s",
                       (1 if activo else 0, objetivo["id_usuario"]))
        auditoria_service.registrar(
            "usuarios", "usuario_activado" if activo else "usuario_desactivado",
            f"Cuenta '{objetivo['usuario']}' {'activada' if activo else 'desactivada'}.",
            entidad="usuario", id_entidad=objetivo["id_usuario"],
            detalle={"activo": {"antes": bool(objetivo["activo"]), "despues": bool(activo)}},
            cursor=cursor,
        )
        return f"Cuenta {'activada' if activo else 'desactivada'} correctamente."

    return _ejecutar_accion(id_actor, id_objetivo, accion, aplicar)


def cambiar_rol(id_actor: int, id_objetivo: int, rol_nuevo: str) -> str:
    # Política de instalación: únicamente SQL/DBA puede asignar rol Desarrollador.
    # Ni siquiera un desarrollador autenticado puede promocionar desde la aplicación.
    raise GestionUsuariosError('Los roles se administran únicamente desde MySQL por el responsable de la base de datos.')


def _asignar_temporal(cursor, id_usuario, temporal, horas):
    hash_temporal = bcrypt.hashpw(temporal.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
    cursor.execute(
        """UPDATE usuarios
           SET password_hash = %s, debe_cambiar_password = 1,
               password_temporal_expira = DATE_ADD(NOW(), INTERVAL %s HOUR), password_actualizado_en = NOW()
           WHERE id_usuario = %s""",
        (hash_temporal, int(horas), int(id_usuario)),
    )


def restablecer_password(id_actor: int, id_objetivo: int, temporal: str,
                         horas: int = HORAS_VALIDEZ_TEMPORAL) -> str:
    validar_password_temporal(temporal)

    def aplicar(cursor, actor, objetivo):
        if objetivo["eliminado"]:
            raise GestionUsuariosError("La cuenta está eliminada; usa Restaurar.")
        _asignar_temporal(cursor, objetivo["id_usuario"], temporal, horas)
        auditoria_service.registrar(
            "usuarios", "password_restablecida",
            f"Contraseña temporal asignada a '{objetivo['usuario']}' (válida {horas} h).",
            entidad="usuario", id_entidad=objetivo["id_usuario"],
            detalle={"validez_horas": horas}, cursor=cursor,
        )
        return (f"Contraseña temporal asignada. '{objetivo['usuario']}' deberá definir una "
                f"contraseña nueva al ingresar (validez: {horas} horas).")

    return _ejecutar_accion(id_actor, id_objetivo, "restablecer", aplicar)


def eliminar_usuario(id_actor: int, id_objetivo: int, motivo: str = "") -> str:
    motivo = (motivo or "").strip()[:300]

    def aplicar(cursor, actor, objetivo):
        if objetivo["eliminado"]:
            return "La cuenta ya estaba eliminada."
        cursor.execute(
            """UPDATE usuarios SET eliminado = 1, activo = 0, eliminado_en = NOW(),
                      eliminado_por = %s
               WHERE id_usuario = %s""",
            (actor["id_usuario"], objetivo["id_usuario"]),
        )
        auditoria_service.registrar(
            "usuarios", "usuario_eliminado",
            f"Cuenta '{objetivo['usuario']}' eliminada (restaurable)."
            + (f" Motivo: {motivo}" if motivo else ""),
            entidad="usuario", id_entidad=objetivo["id_usuario"],
            detalle={"usuario": objetivo["usuario"], "rol": objetivo["rol"], "motivo": motivo},
            cursor=cursor,
        )
        return "Cuenta eliminada. Puedes restaurarla desde «Cuentas eliminadas»."

    return _ejecutar_accion(id_actor, id_objetivo, "eliminar", aplicar)


def restaurar_usuario(id_actor: int, id_objetivo: int, temporal: str,
                      horas: int = HORAS_VALIDEZ_TEMPORAL) -> str:
    validar_password_temporal(temporal)

    def aplicar(cursor, actor, objetivo):
        if not objetivo["eliminado"]:
            raise GestionUsuariosError("La cuenta no está eliminada.")
        cursor.execute(
            """UPDATE usuarios SET eliminado = 0, activo = 1, eliminado_en = NULL,
                      eliminado_por = NULL
               WHERE id_usuario = %s""",
            (objetivo["id_usuario"],),
        )
        _asignar_temporal(cursor, objetivo["id_usuario"], temporal, horas)
        auditoria_service.registrar(
            "usuarios", "usuario_restaurado",
            f"Cuenta '{objetivo['usuario']}' restaurada con contraseña temporal (válida {horas} h).",
            entidad="usuario", id_entidad=objetivo["id_usuario"],
            detalle={"rol": objetivo["rol"], "validez_horas": horas}, cursor=cursor,
        )
        return (f"Cuenta restaurada. Al ingresar con la contraseña temporal, el sistema pedirá "
                f"«Ingrese contraseña nueva» (validez: {horas} horas).")

    return _ejecutar_accion(id_actor, id_objetivo, "restaurar", aplicar)
