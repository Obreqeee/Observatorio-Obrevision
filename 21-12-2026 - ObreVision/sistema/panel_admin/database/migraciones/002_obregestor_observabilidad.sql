-- Ejecutar SOLO en obrevision_db restaurada en un entorno de prueba.
-- No borra tablas ni registros. Compatible con MySQL 8.
CREATE TABLE IF NOT EXISTS `evaluaciones_ia` (
  `id_evaluacion` BIGINT NOT NULL AUTO_INCREMENT,
  `modelo` VARCHAR(120) NOT NULL,
  `especie_esperada` VARCHAR(100) NOT NULL DEFAULT '',
  `especie_detectada` VARCHAR(100) NOT NULL DEFAULT '',
  `resultado` ENUM('TP','FP','FN') NOT NULL,
  `contexto` ENUM('alejamiento','manada','postura_rara','otro') NOT NULL DEFAULT 'otro',
  `fuente` VARCHAR(150) DEFAULT NULL,
  `detalle` VARCHAR(250) DEFAULT NULL,
  `evaluado_en` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_evaluacion`), KEY `idx_eval_contexto` (`contexto`,`resultado`),
  KEY `idx_eval_modelo_fecha` (`modelo`,`evaluado_en`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS `telemetria_sistemas` (
  `id_muestra` BIGINT NOT NULL AUTO_INCREMENT,
  `sistema` ENUM('vision','interactivo','administrativo') NOT NULL,
  `cpu_pct` DECIMAL(6,2) DEFAULT NULL,
  `ram_mb` DECIMAL(12,2) DEFAULT NULL,
  `gpu_pct` DECIMAL(6,2) DEFAULT NULL,
  `latencia_ms` DECIMAL(12,3) DEFAULT NULL,
  `fps` DECIMAL(9,2) DEFAULT NULL,
  `equipo` VARCHAR(80) DEFAULT NULL,
  `fecha` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_muestra`), KEY `idx_telemetria_fecha` (`sistema`,`fecha`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
