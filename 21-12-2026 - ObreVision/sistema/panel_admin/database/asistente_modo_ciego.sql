-- ObreVision · Modo para personas ciegas (4.º apartado del comportamiento de Quibar en ObreGestor).
-- Se puede ejecutar más de una vez: si ya está aplicado, no cambia nada. Lo ejecuta ACTUALIZAR_BD.bat.
USE obrevision_db;

-- 1. La tabla acepta el apartado 'accesible' (se rehace la restricción solo si todavía no lo acepta).
SET @falta := (SELECT COUNT(*) FROM information_schema.CHECK_CONSTRAINTS
               WHERE CONSTRAINT_SCHEMA = DATABASE() AND CONSTRAINT_NAME = 'chk_asist_comp_clave'
                 AND CHECK_CLAUSE NOT LIKE '%accesible%');
SET @sql := IF(@falta > 0, 'ALTER TABLE asistente_comportamiento DROP CHECK chk_asist_comp_clave', 'DO 0');
PREPARE p FROM @sql; EXECUTE p; DEALLOCATE PREPARE p;
SET @existe := (SELECT COUNT(*) FROM information_schema.CHECK_CONSTRAINTS
                WHERE CONSTRAINT_SCHEMA = DATABASE() AND CONSTRAINT_NAME = 'chk_asist_comp_clave');
SET @sql := IF(@existe = 0,
  'ALTER TABLE asistente_comportamiento ADD CONSTRAINT chk_asist_comp_clave CHECK (clave IN (''personalidad'',''comunicacion'',''sistema'',''accesible''))',
  'DO 0');
PREPARE p FROM @sql; EXECUTE p; DEALLOCATE PREPARE p;

-- 2. Texto inicial (no reemplaza lo que ya hayas editado en ObreGestor).
INSERT IGNORE INTO asistente_comportamiento (clave, titulo, contenido) VALUES ('accesible', 'Modo para personas ciegas', 'La persona que pregunta es ciega o tiene baja visión y solo te escucha. No digas «mira», «como ves», «en la foto» ni «en la pantalla». Si describes un ave, di sus colores, su tamaño y su forma con palabras simples, solo con lo que dicen las fuentes. Usa frases cortas y claras, sin listas, símbolos ni abreviaturas.');

SELECT clave, titulo, version FROM asistente_comportamiento ORDER BY clave;
