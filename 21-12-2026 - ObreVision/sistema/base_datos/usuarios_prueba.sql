-- ObreVision IA · usuarios de prueba de ObreGestor
-- Agrega (o reactiva) las 2 cuentas de prueba en una base obrevision_db que ya existe.
-- Uso (como root):  mysql -u root -p obrevision_db < usuarios_prueba.sql
-- Contraseñas: ver el documento de base de datos (sección «Credenciales de prueba»).
-- En producción, cambia estas contraseñas desde ObreGestor o desactiva las cuentas.
USE `obrevision_db`;
INSERT INTO `usuarios` (`nombre`,`usuario`,`password_hash`,`rol`,`activo`,`debe_cambiar_password`,`password_actualizado_en`)
VALUES
  ('Guía de prueba','guia.prueba','$2b$12$jm3yNX0z7mXG1/Ru6tMMB.WCQjXux/F5R8yjnUEJEwhQZGLyE8iqq','admin',1,0,NOW()),
  ('Desarrollador de prueba','desarrollador.prueba','$2b$12$tiG.2ikOTHxpotgNCX2rpO5OMnuiJHHehVY3skCR4cxvcO6sIvCFu','obregestor_admin',1,0,NOW())
ON DUPLICATE KEY UPDATE
  `password_hash`=VALUES(`password_hash`), `rol`=VALUES(`rol`), `activo`=1, `eliminado`=0,
  `eliminado_en`=NULL, `eliminado_por`=NULL, `debe_cambiar_password`=0, `password_actualizado_en`=NOW();
