-- Ejecutar una vez como administrador MySQL, con los paneles cerrados.
USE obrevision_db;
SET @sql=IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='especies' AND column_name='participa_minijuegos'),'SELECT 1','ALTER TABLE especies ADD COLUMN participa_minijuegos TINYINT(1) NOT NULL DEFAULT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql=IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='especies' AND column_name='foto_minijuego_id'),'SELECT 1','ALTER TABLE especies ADD COLUMN foto_minijuego_id INT NULL');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql=IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='especies' AND column_name='juegos_especie'),'SELECT 1','ALTER TABLE especies ADD COLUMN juegos_especie VARCHAR(100) NULL');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
-- Una sola pista activa por especie: conserva el canto si existe; luego la última subida.
START TRANSACTION;
UPDATE recursos_interactivos r JOIN (SELECT id_recurso FROM (SELECT id_recurso, ROW_NUMBER() OVER(PARTITION BY id_especie ORDER BY (clave LIKE 'audio_canto:%') DESC, actualizado_en DESC,id_recurso DESC) AS n FROM recursos_interactivos WHERE tipo='audio_especie' AND activo=1 AND id_especie IS NOT NULL) AS ranked WHERE n>1) AS extra ON extra.id_recurso=r.id_recurso SET r.activo=0 WHERE r.id_recurso=extra.id_recurso;
COMMIT;
SHOW COLUMNS FROM especies WHERE Field IN ('participa_minijuegos','foto_minijuego_id','juegos_especie');
