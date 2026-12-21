"""Autenticación del Sistema 3 con trazabilidad y contraseña temporal.

- Registra cada inicio de sesión exitoso o fallido en auditoria_eventos.
- Bloquea una cuenta 15 minutos tras 5 intentos fallidos consecutivos.
- Si la cuenta tiene `debe_cambiar_password = 1` (restaurada o con clave
  restablecida), el acceso exige definir una contraseña nueva antes de abrir
  el panel. La contraseña temporal caduca según `password_temporal_expira`.
"""
from __future__ import annotations

import re
import hashlib

import bcrypt

from app.database.db_connection import get_connection
from app.services import auditoria_service

MAX_FALLOS_CUENTA = 5
MINUTOS_BLOQUEO = 15
LONGITUD_MINIMA = 12


class CambioPasswordError(Exception):
    """Error presentable en el formulario de contraseña nueva."""


def _cerrar(conexion, cursor):
    try:
        if cursor is not None:
            cursor.close()
    finally:
        if conexion is not None:
            try:
                conexion.close()
            except Exception:
                pass


def _publico(fila):
    return {
        "id_usuario": fila["id_usuario"],
        "nombre": fila["nombre"],
        "usuario": fila["usuario"],
        "rol": fila["rol"],
    }


def autenticar(usuario: str, password: str) -> dict:
    """Resultado: {ok, motivo, mensaje, user, requiere_cambio}.

    motivo ∈ {'ok', 'credenciales', 'bloqueada', 'temporal_expirada', 'conexion'}.
    Nunca revela si el usuario existe.
    """
    usuario = (usuario or "").strip()
    generico = {"ok": False, "motivo": "credenciales", "user": None,
                "requiere_cambio": False, "mensaje": "Credenciales inválidas."}
    if not usuario or not password or len(usuario) > 50 or len(password) > 128:
        return generico

    intento = {"id_usuario": None, "usuario": usuario[:50], "rol": None}
    if auditoria_service.contar_fallos_recientes(usuario, MINUTOS_BLOQUEO) >= MAX_FALLOS_CUENTA:
        auditoria_service.registrar(
            "sesion", "login_bloqueado",
            f"Acceso rechazado: cuenta '{usuario[:50]}' bloqueada por intentos fallidos.",
            resultado="denegado", entidad="usuario", usuario=intento,
        )
        return {**generico, "motivo": "bloqueada",
                "mensaje": f"Cuenta bloqueada temporalmente por intentos fallidos. "
                           f"Espera {MINUTOS_BLOQUEO} minutos o contacta a ObreGestor-Admin."}

    conexion = get_connection()
    if conexion is None:
        return {**generico, "motivo": "conexion",
                "mensaje": "No se pudo verificar el acceso. Revisa la conexión a MySQL."}
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """SELECT id_usuario, nombre, usuario, password_hash, rol, activo,
                      eliminado, debe_cambiar_password, password_temporal_expira,
                      (password_temporal_expira IS NOT NULL
                       AND password_temporal_expira < NOW()) AS temporal_vencida
               FROM usuarios WHERE usuario = %s LIMIT 1""",
            (usuario,),
        )
        fila = cursor.fetchone()
        valida = False
        if fila is not None:
            try:
                valida = bcrypt.checkpw(password.encode("utf-8"),
                                        str(fila["password_hash"]).encode("utf-8"))
            except ValueError:
                valida = False

        if fila is None or not valida or not fila["activo"] or fila["eliminado"]:
            if fila is None:
                razon = "usuario inexistente"
            elif not valida:
                razon = "contraseña incorrecta"
            elif fila["eliminado"]:
                razon = "cuenta eliminada"
            else:
                razon = "cuenta desactivada"
            if fila is not None:
                intento.update(id_usuario=fila["id_usuario"], rol=fila["rol"])
            auditoria_service.registrar(
                "sesion", "login_fallido",
                f"Inicio de sesión fallido para '{usuario[:50]}' ({razon}).",
                resultado="fallo", entidad="usuario",
                id_entidad=fila["id_usuario"] if fila else None,
                detalle={"razon": razon}, usuario=intento,
            )
            return generico

        user = _publico(fila)
        if fila["debe_cambiar_password"]:
            if fila["temporal_vencida"]:
                auditoria_service.registrar(
                    "sesion", "password_temporal_expirada",
                    f"'{fila['usuario']}' intentó ingresar con una contraseña temporal vencida.",
                    resultado="denegado", entidad="usuario", id_entidad=fila["id_usuario"],
                    usuario=user,
                )
                return {**generico, "motivo": "temporal_expirada",
                        "mensaje": "La contraseña temporal expiró. Solicita a ObreGestor-Admin una nueva."}
            auditoria_service.registrar(
                "sesion", "login_temporal",
                f"'{fila['usuario']}' ingresó con contraseña temporal; se exige contraseña nueva.",
                entidad="usuario", id_entidad=fila["id_usuario"], usuario=user,
            )
            return {"ok": True, "motivo": "ok", "user": user, "requiere_cambio": True,
                    "mensaje": "Ingrese contraseña nueva"}

        user["_credential_stamp"] = hashlib.sha256(str(fila["password_hash"]).encode()).hexdigest()
        cursor.execute("UPDATE usuarios SET ultimo_acceso = NOW() WHERE id_usuario = %s",
                       (fila["id_usuario"],))
        conexion.commit()
        # La trazabilidad usa su propia conexión: un fallo al registrarla no impide ingresar.
        auditoria_service.registrar(
            "sesion", "login_exitoso", f"Sesión iniciada con éxito por '{fila['usuario']}'.",
            entidad="usuario", id_entidad=fila["id_usuario"], usuario=user,
        )
        return {"ok": True, "motivo": "ok", "user": user, "requiere_cambio": False,
                "mensaje": "Acceso autorizado."}
    except Exception as error:
        try:
            conexion.rollback()
        except Exception:
            pass
        print(f"Error en autenticación: {error}")
        return {**generico, "motivo": "conexion",
                "mensaje": "No se pudo verificar el acceso. Revisa la conexión a MySQL."}
    finally:
        _cerrar(conexion, cursor)


def verificar_login(usuario: str, password: str):
    """Compatibilidad con la API anterior: dict de usuario o None."""
    resultado = autenticar(usuario, password)
    if resultado["ok"] and not resultado["requiere_cambio"]:
        return resultado["user"]
    return None


def validar_password_nueva(nueva: str, confirmacion: str, *, usuario: str = "",
                           anterior: str | None = None):
    if not isinstance(nueva, str) or len(nueva) < LONGITUD_MINIMA:
        raise CambioPasswordError(f"La contraseña nueva debe tener al menos {LONGITUD_MINIMA} caracteres.")
    if len(nueva) > 128 or len(nueva.encode("utf-8")) > 72:
        raise CambioPasswordError("La contraseña supera el límite de 72 bytes admitido por bcrypt.")
    if not re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]", nueva) or not re.search(r"\d", nueva):
        raise CambioPasswordError("Incluye al menos una letra y un número.")
    if nueva != confirmacion:
        raise CambioPasswordError("Las contraseñas nuevas no coinciden.")
    if usuario and nueva.strip().lower() == usuario.strip().lower():
        raise CambioPasswordError("La contraseña no puede ser igual al nombre de usuario.")
    if anterior is not None and nueva == anterior:
        raise CambioPasswordError("La contraseña nueva debe ser distinta de la temporal.")


def cambiar_password_temporal(id_usuario: int, temporal: str, nueva: str, confirmacion: str) -> dict:
    """Reemplaza la contraseña temporal. Devuelve el usuario listo para abrir sesión."""
    conexion = get_connection()
    if conexion is None:
        raise CambioPasswordError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """SELECT id_usuario, nombre, usuario, password_hash, rol, activo, eliminado,
                      debe_cambiar_password,
                      (password_temporal_expira IS NOT NULL
                       AND password_temporal_expira < NOW()) AS temporal_vencida
               FROM usuarios WHERE id_usuario = %s LIMIT 1 FOR UPDATE""",
            (int(id_usuario),),
        )
        fila = cursor.fetchone()
        if (not fila or not fila["activo"] or fila["eliminado"]
                or not fila["debe_cambiar_password"]):
            raise CambioPasswordError("La cuenta ya no requiere cambio de contraseña. Inicia sesión nuevamente.")
        if fila["temporal_vencida"]:
            raise CambioPasswordError("La contraseña temporal expiró. Solicita una nueva a ObreGestor-Admin.")
        if not bcrypt.checkpw(temporal.encode("utf-8"), str(fila["password_hash"]).encode("utf-8")):
            raise CambioPasswordError("La contraseña temporal ya no es válida. Inicia sesión nuevamente.")
        validar_password_nueva(nueva, confirmacion, usuario=fila["usuario"], anterior=temporal)
        hash_nuevo = bcrypt.hashpw(nueva.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")
        cursor.execute(
            """UPDATE usuarios
               SET password_hash = %s, debe_cambiar_password = 0,
                   password_temporal_expira = NULL, password_actualizado_en = NOW(),
                   ultimo_acceso = NOW()
               WHERE id_usuario = %s""",
            (hash_nuevo, fila["id_usuario"]),
        )
        user = _publico(fila)
        user["_credential_stamp"] = hashlib.sha256(hash_nuevo.encode()).hexdigest()
        conexion.commit()
        auditoria_service.registrar(
            "sesion", "password_actualizada",
            f"'{fila['usuario']}' reemplazó su contraseña temporal por una nueva.",
            entidad="usuario", id_entidad=fila["id_usuario"], usuario=user,
        )
        auditoria_service.registrar(
            "sesion", "login_exitoso", f"Sesión iniciada con éxito por '{fila['usuario']}'.",
            entidad="usuario", id_entidad=fila["id_usuario"], usuario=user,
        )
        return user
    except CambioPasswordError:
        conexion.rollback()
        raise
    except Exception as error:
        conexion.rollback()
        raise CambioPasswordError(f"No se pudo actualizar la contraseña: {error}") from error
    finally:
        _cerrar(conexion, cursor)


def registrar_cierre_sesion(user: dict | None):
    if user:
        auditoria_service.registrar(
            "sesion", "cierre_sesion", f"'{user.get('usuario')}' cerró sesión.",
            entidad="usuario", id_entidad=user.get("id_usuario"), usuario=user,
        )
