-- ObreVision 3.5.1: solo configuración inicial de los SEIS juegos existentes.
-- PREVIO: copia de seguridad y 23 tablas ya instaladas en obrevision_db.
-- NO guarda audios ni imágenes: los cantos siguen siendo archivos locales.
-- Repetible: no borra, no altera juegos administrados ni crea duplicados.
USE `obrevision_db`;
SET NAMES utf8mb4;
SELECT DATABASE() AS esquema_objetivo;
-- Aborta con error si falta el campo codigo_panel: actualizar la BD primero.

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('otro','where','¿Dónde está el ave?','Encuentra un ave en la escena del hábitat.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('otro','zoom','Zoom misterioso','Identifica el ave a partir de una fotografía ampliada.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('otro','song','¿Quién canta?','Reconoce el canto de las aves; audio local en el panel.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('identificacion','identify','¿Qué ave viste?','Identifica una especie mediante rasgos observados.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('identificacion','image','¿Qué ave es?','Reconoce la especie mediante una imagen.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

INSERT INTO `minijuegos_config` (`tipo_juego`,`codigo_panel`,`titulo`,`descripcion`,`dificultad`,`activo`)
VALUES ('quiz','quiz','Desafío de preguntas','Responde preguntas educativas sobre las aves.','media',1)
ON DUPLICATE KEY UPDATE `codigo_panel` = `codigo_panel`;

SELECT codigo_panel, titulo, tipo_juego, activo
FROM minijuegos_config WHERE codigo_panel IN ('where','zoom','song','identify','image','quiz')
ORDER BY FIELD(codigo_panel,'where','zoom','song','identify','image','quiz');
-- Deben aparecer 6 filas.
