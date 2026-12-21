-- Ejecutar una vez en Workbench como administrador. Cambiar la clave antes de ejecutar.
USE obrevision_db;
CREATE USER IF NOT EXISTS 'obrevision_ia'@'localhost' IDENTIFIED BY 'REEMPLAZAR_POR_CLAVE_PROPIA';
GRANT SELECT ON obrevision_db.especies TO 'obrevision_ia'@'localhost';
GRANT SELECT ON obrevision_db.imagenes_especies TO 'obrevision_ia'@'localhost';
GRANT SELECT, INSERT ON obrevision_db.dispositivos TO 'obrevision_ia'@'localhost';
GRANT SELECT, INSERT ON obrevision_db.avistamientos TO 'obrevision_ia'@'localhost';
GRANT SELECT, INSERT ON obrevision_db.avistamientos_recientes TO 'obrevision_ia'@'localhost';
GRANT INSERT ON obrevision_db.eventos_interaccion TO 'obrevision_ia'@'localhost';
GRANT SELECT, INSERT, UPDATE ON obrevision_db.sesiones_ia TO 'obrevision_ia'@'localhost';
GRANT INSERT ON obrevision_db.metricas_rendimiento_ia TO 'obrevision_ia'@'localhost';
-- Si la cuenta ya existía, conservar su clave. No se toca el catálogo ni las transferencias.
SHOW GRANTS FOR 'obrevision_ia'@'localhost';
