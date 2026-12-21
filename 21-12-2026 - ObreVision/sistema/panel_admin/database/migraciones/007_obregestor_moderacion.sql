-- Aplicar con cuenta DBA, sobre copia de seguridad. MySQL 8. No elimina registros.
USE obrevision_db;
ALTER TABLE solicitudes_eliminacion
 MODIFY entidad ENUM('especie','categoria','imagen','recurso','pregunta','contenido_juego') NOT NULL,
 MODIFY id_registro BIGINT UNSIGNED NOT NULL;
-- Si el usuario se conecta desde otro host, adaptar los GRANT al host exacto.
GRANT SELECT, INSERT, UPDATE ON obrevision_db.solicitudes_eliminacion TO 'obregestor_app'@'localhost';
GRANT SELECT, UPDATE, DELETE ON obrevision_db.imagenes_especies TO 'obregestor_app'@'localhost';
GRANT SELECT, UPDATE, DELETE ON obrevision_db.recursos_interactivos TO 'obregestor_app'@'localhost';
GRANT SELECT, UPDATE, DELETE ON obrevision_db.preguntas_quiz TO 'obregestor_app'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON obrevision_db.contenidos_minijuego TO 'obregestor_app'@'localhost';
GRANT SELECT, UPDATE, DELETE ON obrevision_db.especies TO 'obregestor_app'@'localhost';
GRANT SELECT, UPDATE, DELETE ON obrevision_db.categorias_aves TO 'obregestor_app'@'localhost';
GRANT SELECT ON obrevision_db.avistamientos_recientes TO 'obregestor_app'@'localhost';
GRANT SELECT ON obrevision_db.avistamientos TO 'obregestor_app'@'localhost';
GRANT SELECT, INSERT ON obrevision_db.telemetria_sistemas TO 'obregestor_app'@'localhost';
GRANT SELECT, INSERT ON obrevision_db.auditoria_eventos TO 'obregestor_app'@'localhost';
SHOW COLUMNS FROM solicitudes_eliminacion;
