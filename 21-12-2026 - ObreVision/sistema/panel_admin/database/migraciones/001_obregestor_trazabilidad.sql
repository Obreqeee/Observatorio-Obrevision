-- ObreVision · Sistema 3 · Migración Centro ObreGestor (2026.11-obregestor)
-- El administrador aplica esto AUTOMÁTICAMENTE al iniciar. Usa este archivo solo si
-- la cuenta MySQL del .env no tiene permisos CREATE/ALTER (ejecútalo con root en
-- MySQL Workbench sobre la base obrevision_db, UNA sola vez).
-- No elimina tablas, columnas ni datos. Los Sistemas 1 y 2 siguen usando `visible`.

USE `obrevision_db`;

-- Tabla nueva: auditoria_eventos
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Tabla nueva: solicitudes_eliminacion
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Tabla nueva: respaldos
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Tabla nueva: configuracion_sistema
CREATE TABLE IF NOT EXISTS `configuracion_sistema` (
  `clave` varchar(80) NOT NULL,
  `valor` varchar(500) NOT NULL,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `actualizado_por` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`clave`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Columnas nuevas (si alguna ya existe, MySQL mostrará «Duplicate column»: ignóralo).
ALTER TABLE `usuarios` ADD COLUMN `debe_cambiar_password` tinyint NOT NULL DEFAULT '0' AFTER `activo`;
ALTER TABLE `usuarios` ADD COLUMN `password_temporal_expira` datetime DEFAULT NULL AFTER `debe_cambiar_password`;
ALTER TABLE `usuarios` ADD COLUMN `password_actualizado_en` datetime DEFAULT NULL AFTER `password_temporal_expira`;
ALTER TABLE `usuarios` ADD COLUMN `eliminado` tinyint NOT NULL DEFAULT '0' AFTER `password_actualizado_en`;
ALTER TABLE `usuarios` ADD COLUMN `eliminado_en` datetime DEFAULT NULL AFTER `eliminado`;
ALTER TABLE `usuarios` ADD COLUMN `eliminado_por` int DEFAULT NULL AFTER `eliminado_en`;
ALTER TABLE `especies` ADD COLUMN `estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') NOT NULL DEFAULT 'activo' AFTER `visible`;
ALTER TABLE `categorias_aves` ADD COLUMN `estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') NOT NULL DEFAULT 'activo' AFTER `visible`;

-- Configuración inicial de respaldos automáticos
INSERT IGNORE INTO `configuracion_sistema` (`clave`, `valor`, `actualizado_por`) VALUES
  ('respaldo_auto_activo', '1', 'sistema'),
  ('respaldo_auto_frecuencia_horas', '24', 'sistema'),
  ('respaldo_auto_alcance', 'general', 'sistema'),
  ('respaldo_auto_retencion', '10', 'sistema'),
  ('respaldo_directorio', '', 'sistema'),
  ('esquema_version', '2026.11-obregestor', 'sistema');
