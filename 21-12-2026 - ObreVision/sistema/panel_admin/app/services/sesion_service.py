"""Identidad activa por hilo del administrador (una sesión HTTP por ejecución).

Se establece tras una autenticación exitosa y se limpia al cerrar sesión.
Los servicios la consultan para registrar trazabilidad y verificar permisos
sin cambiar sus firmas públicas. La autorización real siempre se vuelve a
comprobar en MySQL (ver permisos_service).
"""
from __future__ import annotations

import threading

ROL_GESTOR = "obregestor_admin"
ROL_ADMIN = "admin"
ETIQUETAS_ROL = {ROL_ADMIN: "Guía", ROL_GESTOR: "Desarrollador"}

_local = threading.local()


def iniciar(usuario: dict):
    if not isinstance(usuario, dict) or not usuario.get("id_usuario"):
        raise ValueError("Sesión inválida.")
    _local.actual = {
            "id_usuario": int(usuario["id_usuario"]),
            "usuario": str(usuario.get("usuario") or ""),
            "nombre": str(usuario.get("nombre") or ""),
            "rol": str(usuario.get("rol") or "").strip().lower(),
        }


def cerrar():
    _local.actual = None


def actual() -> dict | None:
    datos=getattr(_local, "actual", None)
    return dict(datos) if datos else None


def id_actual():
    sesion = actual()
    return sesion["id_usuario"] if sesion else None


def es_obregestor(usuario: dict | None = None) -> bool:
    datos = usuario if usuario is not None else actual()
    return bool(datos) and str(datos.get("rol") or "").strip().lower() == ROL_GESTOR


def etiqueta_rol(rol) -> str:
    return ETIQUETAS_ROL.get(str(rol or "").strip().lower(), "Usuario")
