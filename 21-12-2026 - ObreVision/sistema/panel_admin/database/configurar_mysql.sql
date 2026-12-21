-- DBA: despues de importar bd_26-11.sql. Cambia la clave en AMBAS apariciones.
-- Si la cuenta existe, CREATE USER IF NOT EXISTS no cambia su clave.
USE obrevision_db;
CREATE ROLE IF NOT EXISTS 'rol_obrevision_admin';
CREATE USER IF NOT EXISTS 'obregestor_app'@'localhost' IDENTIFIED BY 'REEMPLAZAR_POR_CLAVE_ADMIN';
CREATE USER IF NOT EXISTS 'obregestor_app'@'127.0.0.1' IDENTIFIED BY 'REEMPLAZAR_POR_CLAVE_ADMIN';
-- CRUD administrativo y respaldos; sin DDL, GRANT OPTION ni permisos globales.
GRANT SELECT, INSERT, UPDATE, DELETE ON obrevision_db.* TO 'rol_obrevision_admin';
GRANT 'rol_obrevision_admin' TO 'obregestor_app'@'localhost', 'obregestor_app'@'127.0.0.1';
SET DEFAULT ROLE 'rol_obrevision_admin' TO 'obregestor_app'@'localhost', 'obregestor_app'@'127.0.0.1';
