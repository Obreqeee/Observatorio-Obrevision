"""Actualización segura de la estructura MySQL para el Centro ObreGestor.

Se ejecuta automáticamente al abrir el administrador. Es idempotente:
- crea tablas nuevas solo si no existen;
- agrega columnas solo si faltan (consulta INFORMATION_SCHEMA);
- nunca elimina tablas, columnas ni registros existentes.

Tablas nuevas:  auditoria_eventos, solicitudes_eliminacion, respaldos,
                configuracion_sistema.
Columnas nuevas: usuarios (contraseña temporal y eliminación lógica),
                 especies / categorias_aves (estado_registro).

Los Sistemas 1 y 2 no se ven afectados: siguen usando `visible`.
El mismo contenido está disponible en database/migraciones/ para aplicarlo
manualmente desde MySQL Workbench si la cuenta del .env no tiene permisos ALTER.
"""
from __future__ import annotations

import threading

from app.database.db_connection import get_connection, nombre_base_datos

ESQUEMA_VERSION = "2026.11-obregestor"

TABLAS_NUEVAS = {
    "auditoria_eventos": """
        CREATE TABLE IF NOT EXISTS `auditoria_eventos` (
          `id_evento` bigint NOT NULL AUTO_INCREMENT,
          `fecha_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
          `id_usuario` int DEFAULT NULL,
          `usuario` varchar(50) DEFAULT NULL,
          `rol` varchar(30) DEFAULT NULL,
          `categoria` varchar(30) NOT NULL,
          `accion` varchar(60) NOT NULL,
          `resultado` enum('exito','fallo','denegado') NOT NULL DEFAULT 'exito',
          `entidad` varchar(60) DEFAULT NULL,
          `id_entidad` varchar(64) DEFAULT NULL,
          `descripcion` varchar(500) NOT NULL,
          `detalle` mediumtext,
          `equipo` varchar(120) DEFAULT NULL,
          PRIMARY KEY (`id_evento`),
          KEY `idx_auditoria_fecha` (`fecha_hora`),
          KEY `idx_auditoria_usuario_fecha` (`id_usuario`,`fecha_hora`),
          KEY `idx_auditoria_categoria_fecha` (`categoria`,`fecha_hora`),
          KEY `idx_auditoria_login` (`usuario`,`accion`,`fecha_hora`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "solicitudes_eliminacion": """
        CREATE TABLE IF NOT EXISTS `solicitudes_eliminacion` (
          `id_solicitud` int NOT NULL AUTO_INCREMENT,
          `entidad` enum('especie','categoria') NOT NULL,
          `id_registro` int NOT NULL,
          `nombre_registro` varchar(150) NOT NULL,
          `motivo` varchar(500) NOT NULL,
          `estado` enum('pendiente','aprobada','rechazada','cancelada') NOT NULL DEFAULT 'pendiente',
          `estado_anterior` varchar(30) NOT NULL DEFAULT 'activo',
          `visible_anterior` tinyint NOT NULL DEFAULT '1',
          `solicitado_por` int DEFAULT NULL,
          `solicitado_por_usuario` varchar(50) DEFAULT NULL,
          `solicitado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
          `resuelto_por` int DEFAULT NULL,
          `resuelto_por_usuario` varchar(50) DEFAULT NULL,
          `resuelto_en` datetime DEFAULT NULL,
          `observacion_resolucion` varchar(500) DEFAULT NULL,
          `copia_registro` mediumtext,
          PRIMARY KEY (`id_solicitud`),
          KEY `idx_solicitudes_estado` (`estado`,`solicitado_en`),
          KEY `idx_solicitudes_registro` (`entidad`,`id_registro`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "respaldos": """
        CREATE TABLE IF NOT EXISTS `respaldos` (
          `id_respaldo` int NOT NULL AUTO_INCREMENT,
          `fecha_inicio` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
          `fecha_fin` datetime DEFAULT NULL,
          `tipo` enum('manual','automatico') NOT NULL DEFAULT 'manual',
          `alcance` varchar(30) NOT NULL,
          `archivo` varchar(255) DEFAULT NULL,
          `ruta` varchar(500) DEFAULT NULL,
          `tamano_bytes` bigint DEFAULT NULL,
          `sha256` char(64) DEFAULT NULL,
          `tablas` text,
          `filas_total` int DEFAULT NULL,
          `estado` enum('en_proceso','completado','error','depurado') NOT NULL DEFAULT 'en_proceso',
          `mensaje` varchar(500) DEFAULT NULL,
          `id_usuario` int DEFAULT NULL,
          `usuario` varchar(50) DEFAULT NULL,
          `equipo` varchar(120) DEFAULT NULL,
          PRIMARY KEY (`id_respaldo`),
          KEY `idx_respaldos_fecha` (`fecha_inicio`),
          KEY `idx_respaldos_tipo_estado` (`tipo`,`estado`,`fecha_inicio`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    "configuracion_sistema": """
        CREATE TABLE IF NOT EXISTS `configuracion_sistema` (
          `clave` varchar(80) NOT NULL,
          `valor` varchar(500) NOT NULL,
          `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          `actualizado_por` varchar(50) DEFAULT NULL,
          PRIMARY KEY (`clave`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
}

# (tabla, columna, definición completa para ALTER TABLE ... ADD COLUMN)
COLUMNAS_NUEVAS = (
    ("usuarios", "debe_cambiar_password",
     "`debe_cambiar_password` tinyint NOT NULL DEFAULT '0' AFTER `activo`"),
    ("usuarios", "password_temporal_expira",
     "`password_temporal_expira` datetime DEFAULT NULL AFTER `debe_cambiar_password`"),
    ("usuarios", "password_actualizado_en",
     "`password_actualizado_en` datetime DEFAULT NULL AFTER `password_temporal_expira`"),
    ("usuarios", "eliminado",
     "`eliminado` tinyint NOT NULL DEFAULT '0' AFTER `password_actualizado_en`"),
    ("usuarios", "eliminado_en",
     "`eliminado_en` datetime DEFAULT NULL AFTER `eliminado`"),
    ("usuarios", "eliminado_por",
     "`eliminado_por` int DEFAULT NULL AFTER `eliminado_en`"),
    ("especies", "estado_registro",
     "`estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') "
     "NOT NULL DEFAULT 'activo' AFTER `visible`"),
    ("categorias_aves", "estado_registro",
     "`estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') "
     "NOT NULL DEFAULT 'activo' AFTER `visible`"),
)

CONFIGURACION_INICIAL = (
    ("respaldo_auto_activo", "1"),
    ("respaldo_auto_frecuencia_horas", "24"),
    ("respaldo_auto_alcance", "general"),
    ("respaldo_auto_retencion", "10"),
    ("respaldo_directorio", ""),
    ("esquema_version", ESQUEMA_VERSION),
)

_lock = threading.Lock()
_estado = {"listo": False, "mensaje": ""}


class MigracionError(Exception):
    """La estructura necesaria no pudo prepararse."""


def _columnas_existentes(cursor, tabla):
    cursor.execute(
        """SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
           WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s""",
        (nombre_base_datos(), tabla),
    )
    return {fila[0] for fila in cursor.fetchall()}


def asegurar_esquema(forzar=False):
    """Prepara la BD una vez por ejecución. Lanza MigracionError si falla."""
    with _lock:
        if _estado["listo"] and not forzar:
            return _estado["mensaje"]
        conexion = get_connection()
        if conexion is None:
            raise MigracionError("No hay conexión con MySQL. Revisa el servidor y el perfil seguro de Windows.")
        cursor = None
        cambios = []
        try:
            cursor = conexion.cursor()
            for nombre, ddl in TABLAS_NUEVAS.items():
                cursor.execute(ddl)
            cache = {}
            for tabla, columna, definicion in COLUMNAS_NUEVAS:
                if tabla not in cache:
                    cache[tabla] = _columnas_existentes(cursor, tabla)
                if columna not in cache[tabla]:
                    cursor.execute(f"ALTER TABLE `{tabla}` ADD COLUMN {definicion}")
                    cache[tabla].add(columna)
                    cambios.append(f"{tabla}.{columna}")
            # Coherencia con datos previos: las fichas ocultas siguen "activas".
            cursor.executemany(
                "INSERT IGNORE INTO configuracion_sistema (clave, valor, actualizado_por) "
                "VALUES (%s, %s, 'sistema')",
                list(CONFIGURACION_INICIAL),
            )
            cursor.execute(
                "UPDATE configuracion_sistema SET valor = %s WHERE clave = 'esquema_version'",
                (ESQUEMA_VERSION,),
            )
            conexion.commit()
            mensaje = ("Estructura actualizada: " + ", ".join(cambios)) if cambios else "Estructura al día."
            _estado.update(listo=True, mensaje=mensaje)
            if cambios:
                print(f"[MIGRACION] {mensaje}")
            return mensaje
        except Exception as error:
            try:
                conexion.rollback()
            except Exception:
                pass
            raise MigracionError(
                "No se pudo preparar la base de datos para el Centro ObreGestor "
                f"({error}). Ejecuta database/migraciones/001_obregestor_trazabilidad.sql "
                "con una cuenta MySQL que tenga permisos CREATE y ALTER."
            ) from error
        finally:
            try:
                if cursor is not None:
                    cursor.close()
            finally:
                conexion.close()


def esquema_listo():
    return _estado["listo"]
