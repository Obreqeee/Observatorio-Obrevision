-- Ejecutar con ambos paneles cerrados, después de respaldar la BD.
USE obrevision_db;
SET @prev_safe = @@SQL_SAFE_UPDATES;
SET SQL_SAFE_UPDATES=0;
-- Migración repetible (MySQL 8).
SET @sql = IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='especies' AND column_name='participa_minijuegos'), 'SELECT 1', 'ALTER TABLE especies ADD COLUMN participa_minijuegos TINYINT(1) NOT NULL DEFAULT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
SET @sql = IF(EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema=DATABASE() AND table_name='especies' AND column_name='foto_minijuego_id'), 'SELECT 1', 'ALTER TABLE especies ADD COLUMN foto_minijuego_id INT NULL');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
START TRANSACTION;
-- Solo cola multimedia educativa antigua; conservar capturas IA, historial y rutas publicadas.
UPDATE transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia)
SET d.estado='cancelado', d.token_proceso=NULL,d.reserva_hasta=NULL
WHERE t.tipo_recurso IN ('imagen_especie','recurso_interactivo') AND t.estado IN ('pendiente','en_proceso','error') AND d.estado IN ('pendiente','en_proceso','recibido','error');
-- No borrar cargas inéditas: conservar temporalmente sus binarios para recuperación.
-- Los reenvíos solo duplican una versión ya publicada.
DELETE c FROM transferencias_contenido c JOIN transferencias_recursos t USING(id_transferencia)
WHERE t.tipo_recurso IN ('imagen_especie','recurso_interactivo') AND t.operacion='sincronizar' AND t.estado IN ('pendiente','en_proceso','error');
UPDATE transferencias_recursos SET estado='cancelado'
WHERE tipo_recurso IN ('imagen_especie','recurso_interactivo') AND estado IN ('pendiente','en_proceso','error');
COMMIT;
SET SQL_SAFE_UPDATES=@prev_safe;
SELECT estado,COUNT(*) AS cantidad FROM transferencias_recursos GROUP BY estado;
SELECT COUNT(*) AS imagenes_con_binario FROM imagenes_especies WHERE OCTET_LENGTH(imagen_blob)>0;
