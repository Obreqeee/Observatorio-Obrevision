"""Trazabilidad de cuentas y acciones (tabla auditoria_eventos).

registrar() nunca interrumpe la operación principal: si MySQL falla, informa
por consola y continúa. Los detalles se guardan como JSON legible y se
eliminan automáticamente claves sensibles (contraseñas, hashes, BLOB).
"""
from __future__ import annotations

import getpass
import json
import socket
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.database.db_connection import get_connection
from app.services import sesion_service

CATEGORIAS = {
    "sesion": "Sesión",
    "usuarios": "Usuarios",
    "permisos": "Permisos",
    "contenido": "Contenido",
    "eliminacion": "Eliminación",
    "respaldo": "Respaldo",
    "exportacion": "Exportación",
    "sistema": "Sistema",
}
RESULTADOS = {"exito": "Éxito", "fallo": "Fallo", "denegado": "Denegado"}
PERIODOS = {
    "Hoy": 0,
    "Últimos 7 días": 7,
    "Últimos 30 días": 30,
    "Últimos 90 días": 90,
    "Todo el historial": None,
}
CLAVES_SENSIBLES = ("password", "contrasena", "contraseña", "hash", "blob", "clave_nueva")
PAGINA_TAMANO = 14


def _equipo():
    try:
        return f"{socket.gethostname()}/{getpass.getuser()}"[:120]
    except Exception:
        return "desconocido"


EQUIPO = _equipo()


def _limpiar(valor):
    if isinstance(valor, dict):
        return {
            str(k): ("[omitido]" if any(s in str(k).lower() for s in CLAVES_SENSIBLES) else _limpiar(v))
            for k, v in valor.items()
        }
    if isinstance(valor, (list, tuple, set)):
        return [_limpiar(v) for v in valor]
    if isinstance(valor, (bytes, bytearray, memoryview)):
        return f"[binario {len(valor)} bytes]"
    if isinstance(valor, (datetime, date)):
        return valor.isoformat(sep=" ") if isinstance(valor, datetime) else valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    return valor


def serializar_detalle(detalle):
    if detalle is None:
        return None
    try:
        texto = json.dumps(_limpiar(detalle), ensure_ascii=False, default=str, indent=1)
    except Exception:
        texto = str(detalle)
    return texto[:200_000]


def registrar(categoria, accion, descripcion, *, resultado="exito", entidad=None,
              id_entidad=None, detalle=None, usuario=None, cursor=None):
    """Inserta un evento. `usuario` permite registrar intentos sin sesión.

    Si se entrega `cursor`, el evento queda en la misma transacción.
    """
    if categoria not in CATEGORIAS:
        categoria = "sistema"
    if resultado not in RESULTADOS:
        resultado = "exito"
    actor = usuario if usuario is not None else (sesion_service.actual() or {})
    valores = (
        actor.get("id_usuario"),
        (str(actor.get("usuario") or "")[:50] or None),
        (str(actor.get("rol") or "")[:30] or None),
        categoria,
        str(accion)[:60],
        resultado,
        (str(entidad)[:60] if entidad else None),
        (str(id_entidad)[:64] if id_entidad is not None else None),
        str(descripcion or "")[:500] or "Sin descripción",
        serializar_detalle(detalle),
        EQUIPO,
    )
    sql = """INSERT INTO auditoria_eventos
             (id_usuario, usuario, rol, categoria, accion, resultado, entidad,
              id_entidad, descripcion, detalle, equipo)
             VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
    if cursor is not None:
        cursor.execute(sql, valores)
        return True
    conexion = None
    cur = None
    try:
        conexion = get_connection()
        if conexion is None:
            print(f"[AUDITORIA] Sin conexión: {categoria}/{accion}")
            return False
        cur = conexion.cursor()
        cur.execute(sql, valores)
        conexion.commit()
        return True
    except Exception as error:
        print(f"[AUDITORIA] No se pudo registrar {categoria}/{accion}: {error}")
        return False
    finally:
        try:
            if cur is not None:
                cur.close()
        finally:
            if conexion is not None:
                conexion.close()


def diferencias(anterior: dict | None, nuevo: dict, campos=None):
    """Cambios campo a campo para registrar modificaciones de fichas."""
    anterior = anterior or {}
    campos = campos or nuevo.keys()
    cambios = {}
    for campo in campos:
        antes = anterior.get(campo)
        despues = nuevo.get(campo)
        if isinstance(antes, (int, bool)) and isinstance(despues, (int, bool)):
            iguales = int(antes) == int(despues)
        else:
            iguales = (antes if antes not in ("",) else None) == (despues if despues not in ("",) else None)
        if not iguales:
            cambios[campo] = {"antes": antes, "despues": despues}
    return cambios


def contar_fallos_recientes(usuario: str, minutos: int = 15) -> int:
    """Intentos fallidos recientes de una cuenta (bloqueo por fuerza bruta)."""
    conexion = get_connection()
    if conexion is None:
        return 0
    cursor = None
    try:
        cursor = conexion.cursor()
        usuario = str(usuario)[:50]
        # Se reinicia con un acceso exitoso o cuando ObreGestor restablece,
        # restaura o reactiva la cuenta (esos eventos tienen como autor al gestor).
        cursor.execute(
            """SELECT COUNT(*) FROM auditoria_eventos
               WHERE usuario = %s AND accion = 'login_fallido'
                 AND fecha_hora >= DATE_SUB(NOW(), INTERVAL %s MINUTE)
                 AND fecha_hora > COALESCE((
                     SELECT MAX(r.fecha_hora) FROM auditoria_eventos r
                     WHERE (r.usuario = %s AND r.accion = 'login_exitoso')
                        OR (r.entidad = 'usuario'
                            AND r.accion IN ('password_restablecida', 'usuario_restaurado', 'usuario_activado')
                            AND r.id_entidad = (SELECT CAST(u.id_usuario AS CHAR) FROM usuarios u
                                                WHERE u.usuario = %s LIMIT 1))
                 ), '1970-01-01')""",
            (usuario, int(minutos), usuario, usuario),
        )
        return int(cursor.fetchone()[0] or 0)
    except Exception as error:
        print(f"[AUDITORIA] No se pudo revisar intentos: {error}")
        return 0
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()


def _desde(periodo):
    dias = PERIODOS.get(periodo, 7)
    if dias is None:
        return None
    ahora = datetime.now()
    if dias == 0:
        return ahora.replace(hour=0, minute=0, second=0, microsecond=0)
    return ahora - timedelta(days=dias)


def _filtros(periodo="Últimos 7 días", id_usuario=None, categoria=None,
             resultado=None, busqueda=""):
    condiciones, parametros = [], []
    fecha = _desde(periodo)
    if fecha is not None:
        condiciones.append("a.fecha_hora >= %s")
        parametros.append(fecha)
    if id_usuario not in (None, ""):
        condiciones.append("a.id_usuario = %s")
        parametros.append(int(id_usuario))
    if categoria in CATEGORIAS:
        condiciones.append("a.categoria = %s")
        parametros.append(categoria)
    if resultado in RESULTADOS:
        condiciones.append("a.resultado = %s")
        parametros.append(resultado)
    busqueda = (busqueda or "").strip()[:100]
    if busqueda:
        patron = "%" + busqueda.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        condiciones.append("(a.descripcion LIKE %s OR a.accion LIKE %s OR a.usuario LIKE %s "
                           "OR a.entidad LIKE %s OR a.id_entidad LIKE %s)")
        parametros.extend([patron] * 5)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, parametros


def listar_eventos(*, periodo="Últimos 7 días", id_usuario=None, categoria=None,
                   resultado=None, busqueda="", pagina=1, tamano=PAGINA_TAMANO):
    from app.services.permisos_service import requiere_obregestor
    requiere_obregestor("consultar la trazabilidad", registrar_denegacion=False)
    where, parametros = _filtros(periodo, id_usuario, categoria, resultado, busqueda)
    pagina = max(1, int(pagina))
    tamano = max(1, min(100, int(tamano)))
    conexion = get_connection()
    if conexion is None:
        raise RuntimeError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(f"SELECT COUNT(*) AS total FROM auditoria_eventos a {where}", tuple(parametros))
        total = int(cursor.fetchone()["total"])
        paginas = max(1, (total + tamano - 1) // tamano)
        pagina = min(pagina, paginas)
        cursor.execute(
            f"""SELECT a.id_evento, a.fecha_hora, a.id_usuario, a.usuario, a.rol,
                       a.categoria, a.accion, a.resultado, a.entidad, a.id_entidad,
                       a.descripcion, a.detalle, a.equipo
                FROM auditoria_eventos a {where}
                ORDER BY a.fecha_hora DESC, a.id_evento DESC
                LIMIT %s OFFSET %s""",
            tuple(parametros) + (tamano, (pagina - 1) * tamano),
        )
        registros = cursor.fetchall()
        cursor.execute(
            f"""SELECT
                  SUM(CASE WHEN a.accion = 'login_exitoso' THEN 1 ELSE 0 END) AS logins_ok,
                  SUM(CASE WHEN a.accion IN ('login_fallido','login_bloqueado') THEN 1 ELSE 0 END) AS logins_fallo,
                  SUM(CASE WHEN a.resultado = 'denegado' THEN 1 ELSE 0 END) AS denegados,
                  COUNT(DISTINCT a.id_usuario) AS cuentas
                FROM auditoria_eventos a {where}""",
            tuple(parametros),
        )
        resumen = cursor.fetchone() or {}
        return {"registros": registros, "total": total, "pagina": pagina,
                "paginas": paginas, "resumen": resumen}
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()


def consulta_exportacion(periodo="Todo el historial", id_usuario=None, categoria=None,
                         resultado=None, busqueda=""):
    """SQL + parámetros para exportar exactamente lo filtrado."""
    where, parametros = _filtros(periodo, id_usuario, categoria, resultado, busqueda)
    sql = f"""SELECT a.id_evento, a.fecha_hora, a.id_usuario, a.usuario, a.rol, a.categoria,
                     a.accion, a.resultado, a.entidad, a.id_entidad, a.descripcion,
                     a.detalle, a.equipo
              FROM auditoria_eventos a {where}
              ORDER BY a.fecha_hora DESC, a.id_evento DESC"""
    return sql, parametros


def cuentas_para_filtro():
    conexion = get_connection()
    if conexion is None:
        return []
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute("SELECT id_usuario, usuario, nombre FROM usuarios ORDER BY usuario")
        return cursor.fetchall()
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            conexion.close()
