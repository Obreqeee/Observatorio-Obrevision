"""Respaldos manuales y automáticos del sistema ObreVision.

Cada respaldo es un .zip con:
  respaldo.sql      Restaurable con MySQL Workbench / cliente mysql:
                    CREATE TABLE IF NOT EXISTS + REPLACE INTO por tabla.
                    Incluye imágenes (BLOB en hexadecimal). No borra filas
                    nuevas creadas después del respaldo.
  respaldo.xlsx     Copia legible para revisión (sin imágenes ni hashes).
  manifiesto.json   Fecha, alcance, tablas, filas y SHA-256 del .sql.

Alcances: fichas, categorias, avistamientos, analitica, usuarios, general.
Los respaldos automáticos se ejecutan mientras el administrador está abierto,
según la frecuencia configurada por ObreGestor-Admin. Un bloqueo MySQL
(GET_LOCK) impide que dos equipos respalden a la vez. La retención elimina
solo archivos de respaldos AUTOMÁTICOS antiguos; los manuales se conservan.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.database.db_connection import get_connection, nombre_base_datos
from app.services import auditoria_service, exportacion_service, sesion_service
from app.services.permisos_service import requiere_obregestor

APP_DIR = Path(__file__).resolve().parents[2]
from app.secure_config import private_dir
DIRECTORIO_PREDETERMINADO = private_dir() / "respaldos"

ALCANCES = {
    "fichas": ("Fichas educativas", ("categorias_aves", "especies", "imagenes_especies", "recursos_interactivos")),
    "categorias": ("Categorías", ("categorias_aves",)),
    "avistamientos": ("Registro de avistamientos",
                      ("dispositivos", "avistamientos", "avistamientos_recientes")),
    "analitica": ("Analítica: modelo, hardware e historial",
                  ("dispositivos", "sesiones_ia", "metricas_rendimiento_ia", "avistamientos")),
    "usuarios": ("Usuarios y trazabilidad", ("usuarios", "auditoria_eventos")),
    "general": ("Sistema completo", (
        "categorias_aves", "especies", "imagenes_especies", "dispositivos", "avistamientos",
        "avistamientos_recientes", "sesiones_ia", "metricas_rendimiento_ia", "preguntas_quiz",
        "minijuegos_config", "recursos_interactivos", "contenidos_minijuego", "configuracion_interactiva", "usuarios", "auditoria_eventos", "solicitudes_eliminacion",
        "configuracion_sistema", "respaldos",
    )),
}

# Conjuntos Excel equivalentes (legibles) para cada tabla respaldada.
EXCEL_POR_TABLA = {
    "categorias_aves": "categorias", "especies": "fichas", "imagenes_especies": "imagenes",
    "dispositivos": "dispositivos", "avistamientos": "avistamientos",
    "avistamientos_recientes": "recientes", "sesiones_ia": "sesiones",
    "metricas_rendimiento_ia": "metricas", "preguntas_quiz": "preguntas",
    "usuarios": "usuarios", "auditoria_eventos": "auditoria",
    "solicitudes_eliminacion": "solicitudes", "respaldos": "respaldos",
}

FRECUENCIAS = {
    "Cada 6 horas": 6,
    "Cada 12 horas": 12,
    "Diario": 24,
    "Cada 3 días": 72,
    "Semanal": 168,
}
LOTE_INSERT = 200
MAX_BYTES_SENTENCIA = 4 * 1024 * 1024   # muy por debajo del max_allowed_packet por defecto (64 MB)


class RespaldoError(Exception):
    """Error presentable al administrador."""


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
def _leer_config(cursor):
    cursor.execute("SELECT clave, valor FROM configuracion_sistema WHERE clave LIKE 'respaldo%'")
    filas = cursor.fetchall()
    datos = {}
    for fila in filas:
        if isinstance(fila, dict):
            datos[fila["clave"]] = fila["valor"]
        else:
            datos[fila[0]] = fila[1]
    return {
        "activo": datos.get("respaldo_auto_activo", "1") == "1",
        "frecuencia_horas": max(1, int(datos.get("respaldo_auto_frecuencia_horas", "24") or 24)),
        "alcance": datos.get("respaldo_auto_alcance", "general") if datos.get(
            "respaldo_auto_alcance", "general") in ALCANCES else "general",
        "retencion": max(1, min(200, int(datos.get("respaldo_auto_retencion", "10") or 10))),
        "directorio": datos.get("respaldo_directorio", "") or "",
    }


def obtener_configuracion():
    conexion = get_connection()
    if conexion is None:
        raise RespaldoError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        return _leer_config(cursor)
    finally:
        _cerrar(conexion, cursor)


def directorio_respaldos(config=None):
    config = config or obtener_configuracion()
    ruta = Path(config["directorio"]).expanduser() if config.get("directorio") else DIRECTORIO_PREDETERMINADO
    return ruta.resolve()


def guardar_configuracion(activo, frecuencia_horas, alcance, retencion, directorio):
    actor = requiere_obregestor("configurar los respaldos automáticos")
    if alcance not in ALCANCES:
        raise RespaldoError("Alcance de respaldo no válido.")
    frecuencia_horas = int(frecuencia_horas)
    retencion = int(retencion)
    if not 1 <= frecuencia_horas <= 24 * 31:
        raise RespaldoError("Frecuencia no válida.")
    if not 1 <= retencion <= 200:
        raise RespaldoError("La retención debe estar entre 1 y 200 respaldos.")
    directorio = (directorio or "").strip()
    if directorio:
        destino = Path(directorio).expanduser()
        try:
            destino.mkdir(parents=True, exist_ok=True)
            prueba = destino / ".obrevision_prueba"
            prueba.write_text("ok", encoding="utf-8")
            prueba.unlink()
        except OSError as error:
            raise RespaldoError(f"No se puede escribir en la carpeta elegida: {error}") from error
    valores = {
        "respaldo_auto_activo": "1" if activo else "0",
        "respaldo_auto_frecuencia_horas": str(frecuencia_horas),
        "respaldo_auto_alcance": alcance,
        "respaldo_auto_retencion": str(retencion),
        "respaldo_directorio": directorio,
    }
    conexion = get_connection()
    if conexion is None:
        raise RespaldoError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        anterior = _leer_config(cursor)
        cursor.executemany(
            """INSERT INTO configuracion_sistema (clave, valor, actualizado_por) VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE valor = VALUES(valor), actualizado_por = VALUES(actualizado_por)""",
            [(k, v, actor["usuario"]) for k, v in valores.items()],
        )
        auditoria_service.registrar(
            "respaldo", "configuracion_respaldo",
            f"Configuración de respaldos automáticos actualizada "
            f"({'activos' if activo else 'desactivados'}, cada {frecuencia_horas} h, "
            f"alcance {alcance}, retención {retencion}).",
            entidad="configuracion", detalle={"antes": anterior, "despues": valores}, cursor=cursor,
        )
        conexion.commit()
    finally:
        _cerrar(conexion, cursor)


# ---------------------------------------------------------------------------
# Generación del volcado SQL
# ---------------------------------------------------------------------------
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


def literal_sql(valor):
    """Convierte un valor Python a literal MySQL seguro."""
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "1" if valor else "0"
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, (float, Decimal)):
        texto = format(valor, "f") if isinstance(valor, Decimal) else repr(float(valor))
        return texto if texto not in ("nan", "inf", "-inf") else "NULL"
    if isinstance(valor, (bytes, bytearray, memoryview)):
        datos = bytes(valor)
        return "X'" + datos.hex() + "'" if datos else "''"
    if isinstance(valor, datetime):
        return "'" + valor.strftime("%Y-%m-%d %H:%M:%S") + "'"
    if isinstance(valor, date):
        return "'" + valor.strftime("%Y-%m-%d") + "'"
    if isinstance(valor, timedelta):
        total = int(valor.total_seconds())
        signo = "-" if total < 0 else ""
        total = abs(total)
        return f"'{signo}{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}'"
    if isinstance(valor, (set, frozenset)):
        valor = ",".join(sorted(str(v) for v in valor))
    texto = str(valor)
    reemplazos = {"\\": "\\\\", "'": "\\'", "\0": "\\0", "\n": "\\n", "\r": "\\r",
                  "\x1a": "\\Z", '"': '\\"'}
    return "'" + "".join(reemplazos.get(c, c) for c in texto) + "'"


def _tablas_existentes(cursor):
    cursor.execute(
        "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
        (nombre_base_datos(),),
    )
    return {(f["TABLE_NAME"] if isinstance(f, dict) else f[0]) for f in cursor.fetchall()}


def _volcar_tabla(cursor, tabla, salida):
    cursor.execute(f"SHOW CREATE TABLE `{tabla}`")
    fila = cursor.fetchone()
    ddl = fila["Create Table"] if isinstance(fila, dict) else fila[1]
    ddl = ddl.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", 1)
    salida.write(f"\n-- ----------------------------------------------------------\n")
    salida.write(f"-- Tabla `{tabla}`\n")
    salida.write(f"-- ----------------------------------------------------------\n")
    salida.write(ddl + ";\n\n")
    cursor.execute(f"SELECT * FROM `{tabla}`")
    columnas = [d[0] for d in (cursor.description or [])]
    lista_columnas = ", ".join(f"`{c}`" for c in columnas)
    filas = 0
    pendientes, tamano = [], 0

    def volcar():
        if pendientes:
            salida.write(f"REPLACE INTO `{tabla}` ({lista_columnas}) VALUES\n  ")
            salida.write(",\n  ".join(pendientes))
            salida.write(";\n")
            pendientes.clear()

    while True:
        lote = cursor.fetchmany(LOTE_INSERT)
        if not lote:
            break
        for registro in lote:
            celdas = registro.values() if isinstance(registro, dict) else registro
            fila_sql = "(" + ", ".join(literal_sql(v) for v in celdas) + ")"
            # Sentencias acotadas para no superar max_allowed_packet al restaurar.
            if pendientes and (tamano + len(fila_sql) > MAX_BYTES_SENTENCIA or len(pendientes) >= LOTE_INSERT):
                volcar()
                tamano = 0
            pendientes.append(fila_sql)
            tamano += len(fila_sql)
            filas += 1
    volcar()
    return filas


def _generar_sql(cursor, tablas):
    salida = io.StringIO()
    salida.write("-- ObreVision · Respaldo generado por el Sistema 3 (Administrador)\n")
    salida.write(f"-- Fecha: {datetime.now():%Y-%m-%d %H:%M:%S}\n")
    salida.write(f"-- Base de datos de origen: {nombre_base_datos()}\n")
    salida.write("-- Restaurar: seleccionar la base obrevision_db y ejecutar este archivo.\n")
    salida.write("-- Usa REPLACE INTO: reescribe filas con el mismo ID y no borra filas nuevas.\n\n")
    salida.write("SET NAMES utf8mb4;\nSET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0;\n")
    salida.write("SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO';\n")
    conteos = {}
    for tabla in tablas:
        conteos[tabla] = _volcar_tabla(cursor, tabla, salida)
    salida.write("\nSET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS;\nSET SQL_MODE=@OLD_SQL_MODE;\n")
    return salida.getvalue(), conteos


# ---------------------------------------------------------------------------
# Ejecución del respaldo
# ---------------------------------------------------------------------------
def crear_respaldo(alcance="general", tipo="manual", progreso=None):
    """Genera el .zip y lo registra. Devuelve dict con ruta, tamaño y conteos."""
    if alcance not in ALCANCES:
        raise RespaldoError("Alcance de respaldo no válido.")
    if tipo == "manual":
        requiere_obregestor("generar respaldos manuales")
    aviso = progreso or (lambda _p, _m: None)
    sesion = sesion_service.actual() or {}
    conexion = get_connection()
    if conexion is None:
        raise RespaldoError("No hay conexión con MySQL.")
    cursor = None
    id_respaldo = None
    try:
        cursor = conexion.cursor(dictionary=True)
        config = _leer_config(cursor)
        destino_dir = directorio_respaldos(config)
        destino_dir.mkdir(parents=True, exist_ok=True)
        existentes = _tablas_existentes(cursor)
        tablas = [t for t in ALCANCES[alcance][1] if t in existentes]
        sello = datetime.now()
        nombre = f"ObreVision_{alcance}_{sello:%Y%m%d_%H%M%S}_{tipo}.zip"
        ruta = destino_dir / nombre
        cursor.execute(
            """INSERT INTO respaldos (tipo, alcance, archivo, ruta, estado, id_usuario, usuario, equipo)
               VALUES (%s, %s, %s, %s, 'en_proceso', %s, %s, %s)""",
            (tipo, alcance, nombre, str(ruta), sesion.get("id_usuario"),
             sesion.get("usuario") or "sistema", auditoria_service.EQUIPO),
        )
        id_respaldo = cursor.lastrowid
        conexion.commit()

        aviso(10, "Leyendo tablas de MySQL...")
        # Lectura consistente de todas las tablas.
        cursor.execute("SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
        sql, conteos = _generar_sql(cursor, tablas)
        media_refs=[]
        for tabla, size in (('imagenes_especies','tamano_bytes'),('recursos_interactivos','peso_bytes')):
            if tabla in tablas:
                cursor.execute(f'SELECT ruta_relativa,sha256,{size} AS bytes FROM {tabla} WHERE ruta_relativa IS NOT NULL')
                media_refs.extend(cursor.fetchall())
        aviso(55, "Preparando copia legible en Excel...")
        hojas = []
        for tabla in tablas:
            clave = EXCEL_POR_TABLA.get(tabla)
            if clave:
                columnas, filas = exportacion_service.consultar(clave, cursor=cursor)
                hojas.append((exportacion_service.DATASETS[clave][0], columnas, filas))
        conexion.commit()

        sql_bytes = sql.encode("utf-8")
        sha = hashlib.sha256(sql_bytes).hexdigest()
        temporal_xlsx = destino_dir / f".tmp_{sello:%Y%m%d%H%M%S%f}.xlsx"
        try:
            exportacion_service.escribir_libro(
                temporal_xlsx, hojas, titulo=f"Respaldo · {ALCANCES[alcance][0]}",
                filtros=f"Respaldo {tipo} · {sello:%d-%m-%Y %H:%M}")
            aviso(80, "Comprimiendo archivo...")
            manifiesto = {
                "sistema": "ObreVision - Sistema 3",
                "id_respaldo": id_respaldo,
                "fecha": sello.isoformat(sep=" ", timespec="seconds"),
                "tipo": tipo,
                "alcance": alcance,
                "descripcion": ALCANCES[alcance][0],
                "base_datos": nombre_base_datos(),
                "tablas": conteos,
                "filas_total": sum(conteos.values()),
                "sha256_respaldo_sql": sha,
                "generado_por": sesion.get("usuario") or "sistema",
                "equipo": auditoria_service.EQUIPO,
                "restauracion": "Ejecutar respaldo.sql sobre obrevision_db (REPLACE INTO, no borra filas nuevas).",
            }
            parcial = ruta.with_suffix(".zip.part")
            with zipfile.ZipFile(parcial, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                zf.writestr("respaldo.sql", sql_bytes)
                zf.write(temporal_xlsx, "respaldo.xlsx")
                from app.media_v3 import read_local
                archivos={}
                for ref in media_refs:
                    rel=ref['ruta_relativa']
                    data=read_local(rel,ref['sha256'],ref['bytes'])
                    if not data:raise RespaldoError(f'Falta copia fuente de {rel}; respaldo multimedia incompleto.')
                    if rel not in archivos:
                        zf.writestr('contenido/'+rel,data)
                        archivos[rel]=hashlib.sha256(data).hexdigest()
                manifiesto['archivos_multimedia']=archivos
                manifiesto['nota_transferencias']='Cola temporal no incluida. Restaurar contenido/ dentro de panel_interactivo junto al SQL; volver a registrar equipos si corresponde.'
                zf.writestr("manifiesto.json", json.dumps(manifiesto, ensure_ascii=False, indent=2))
            os.replace(parcial, ruta)
        finally:
            for archivo in (temporal_xlsx, ruta.with_suffix(".zip.part")):
                try:
                    archivo.unlink()
                except OSError:
                    pass

        tamano = ruta.stat().st_size
        total = sum(conteos.values())
        cursor.execute(
            """UPDATE respaldos SET fecha_fin = NOW(), tamano_bytes = %s, sha256 = %s, tablas = %s,
                      filas_total = %s, estado = 'completado', mensaje = %s
               WHERE id_respaldo = %s""",
            (tamano, sha, json.dumps(conteos), total,
             f"{len(conteos)} tabla(s), {total} fila(s).", id_respaldo),
        )
        auditoria_service.registrar(
            "respaldo", "respaldo_automatico" if tipo == "automatico" else "respaldo_manual",
            f"Respaldo {tipo} «{ALCANCES[alcance][0]}» completado: {total} fila(s), "
            f"{tamano / 1024 / 1024:.2f} MB.",
            entidad="respaldo", id_entidad=id_respaldo,
            detalle={"archivo": nombre, "ruta": str(ruta), "tablas": conteos, "sha256": sha},
            cursor=cursor,
        )
        conexion.commit()
        aviso(100, "Respaldo completado.")
        return {"id_respaldo": id_respaldo, "ruta": str(ruta), "archivo": nombre,
                "tamano_bytes": tamano, "tablas": conteos, "filas_total": total, "sha256": sha}
    except Exception as error:
        try:
            conexion.rollback()
        except Exception:
            pass
        if id_respaldo is not None and cursor is not None:
            try:
                cursor.execute(
                    "UPDATE respaldos SET fecha_fin = NOW(), estado = 'error', mensaje = %s WHERE id_respaldo = %s",
                    (str(error)[:500], id_respaldo))
                conexion.commit()
            except Exception:
                pass
        auditoria_service.registrar(
            "respaldo", "respaldo_fallido", f"Respaldo {tipo} «{alcance}» falló: {str(error)[:300]}",
            resultado="fallo", entidad="respaldo", id_entidad=id_respaldo,
        )
        if isinstance(error, RespaldoError):
            raise
        raise RespaldoError(f"No se pudo generar el respaldo: {error}") from error
    finally:
        _cerrar(conexion, cursor)


def listar_respaldos(limite=60):
    requiere_obregestor("consultar los respaldos", registrar_denegacion=False)
    conexion = get_connection()
    if conexion is None:
        raise RespaldoError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """SELECT id_respaldo, fecha_inicio, fecha_fin, tipo, alcance, archivo, ruta,
                      tamano_bytes, sha256, filas_total, estado, mensaje, usuario, equipo
               FROM respaldos ORDER BY fecha_inicio DESC, id_respaldo DESC LIMIT %s""",
            (max(1, min(500, int(limite))),),
        )
        filas = cursor.fetchall()
        for fila in filas:
            fila["existe"] = bool(fila.get("ruta")) and Path(fila["ruta"]).is_file()
        return filas
    finally:
        _cerrar(conexion, cursor)


def verificar_respaldo(ruta):
    """Comprueba que el ZIP esté íntegro y que el SHA-256 coincida con el manifiesto."""
    requiere_obregestor("verificar respaldos", registrar_denegacion=False)
    ruta = Path(ruta)
    if not ruta.is_file():
        raise RespaldoError("El archivo de respaldo no existe en este equipo.")
    try:
        with zipfile.ZipFile(ruta) as zf:
            danado = zf.testzip()
            if danado:
                raise RespaldoError(f"El archivo está dañado ({danado}).")
            manifiesto = json.loads(zf.read("manifiesto.json").decode("utf-8"))
            sha = hashlib.sha256(zf.read("respaldo.sql")).hexdigest()
            for rel, expected in manifiesto.get('archivos_multimedia',{}).items():
                if hashlib.sha256(zf.read('contenido/'+rel)).hexdigest()!=expected:raise RespaldoError('Hash de archivo multimedia incorrecto.')
    except (zipfile.BadZipFile, KeyError, ValueError) as error:
        raise RespaldoError(f"El archivo no es un respaldo válido: {error}") from error
    if sha != manifiesto.get("sha256_respaldo_sql"):
        raise RespaldoError("La huella SHA-256 no coincide: el respaldo fue modificado o está dañado.")
    return manifiesto


def _ultimo_automatico(cursor):
    cursor.execute(
        """SELECT MAX(fecha_inicio) AS ultimo FROM respaldos
           WHERE tipo = 'automatico' AND estado = 'completado'"""
    )
    fila = cursor.fetchone()
    return fila["ultimo"] if isinstance(fila, dict) else fila[0]


def estado_automatico():
    conexion = get_connection()
    if conexion is None:
        raise RespaldoError("No hay conexión con MySQL.")
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        config = _leer_config(cursor)
        ultimo = _ultimo_automatico(cursor)
        proximo = (ultimo + timedelta(hours=config["frecuencia_horas"])) if ultimo else datetime.now()
        return {**config, "ultimo": ultimo, "proximo": proximo,
                "directorio_efectivo": str(directorio_respaldos(config))}
    finally:
        _cerrar(conexion, cursor)


def respaldo_automatico_si_corresponde():
    """Ejecuta el respaldo automático si venció el intervalo. Devuelve dict o None."""
    if not sesion_service.actual():
        return None
    conexion = get_connection()
    if conexion is None:
        return None
    cursor = None
    bloqueado = False
    try:
        cursor = conexion.cursor(dictionary=True)
        config = _leer_config(cursor)
        if not config["activo"]:
            return None
        ultimo = _ultimo_automatico(cursor)
        if ultimo and datetime.now() - ultimo < timedelta(hours=config["frecuencia_horas"]):
            return None
        cursor.execute("SELECT GET_LOCK('obrevision_respaldo_automatico', 0) AS ok")
        bloqueado = bool((cursor.fetchone() or {}).get("ok"))
        if not bloqueado:
            return None
        # Revalidar dentro del bloqueo: otro equipo pudo terminar recién.
        ultimo = _ultimo_automatico(cursor)
        conexion.commit()
        if ultimo and datetime.now() - ultimo < timedelta(hours=config["frecuencia_horas"]):
            return None
        resultado = crear_respaldo(config["alcance"], tipo="automatico")
        aplicar_retencion(config["retencion"])
        return resultado
    except Exception as error:
        print(f"[RESPALDO] Respaldo automático no realizado: {error}")
        return None
    finally:
        if bloqueado and cursor is not None:
            try:
                cursor.execute("SELECT RELEASE_LOCK('obrevision_respaldo_automatico')")
                cursor.fetchall()
            except Exception:
                pass
        _cerrar(conexion, cursor)


def aplicar_retencion(conservar):
    """Borra archivos de respaldos automáticos más antiguos que los `conservar` últimos."""
    conexion = get_connection()
    if conexion is None:
        return 0
    cursor = None
    depurados = 0
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """SELECT id_respaldo, ruta, archivo FROM respaldos
               WHERE tipo = 'automatico' AND estado = 'completado'
               ORDER BY fecha_inicio DESC, id_respaldo DESC"""
        )
        filas = cursor.fetchall()
        directorio = directorio_respaldos(_leer_config(cursor))
        for fila in filas[int(conservar):]:
            ruta = Path(fila["ruta"] or "")
            # Solo se depuran archivos presentes en ESTE equipo; los de otros
            # equipos se depuran cuando el administrador se abra allí.
            if not (ruta.is_file() and not ruta.is_symlink() and ruta.resolve().parent == directorio and ruta.suffix == ".zip" and ruta.name == fila["archivo"] and ruta.name.startswith("ObreVision_")):
                continue
            try:
                ruta.unlink()
            except OSError as error:
                print(f"[RESPALDO] No se pudo depurar {ruta}: {error}")
                continue
            cursor.execute(
                "UPDATE respaldos SET estado = 'depurado', mensaje = 'Archivo depurado por retención.' "
                "WHERE id_respaldo = %s", (fila["id_respaldo"],))
            depurados += 1
        if depurados:
            auditoria_service.registrar(
                "respaldo", "retencion_respaldos",
                f"Retención aplicada: {depurados} respaldo(s) automático(s) antiguo(s) depurado(s).",
                entidad="respaldo", detalle={"conservar": conservar, "depurados": depurados},
                cursor=cursor,
            )
        conexion.commit()
        return depurados
    finally:
        _cerrar(conexion, cursor)
