-- ObreVision IA: los códigos deben coincidir EXACTAMENTE con best.pt.
-- No crea especies ni sobrescribe códigos diferentes asignados por el Guía.
-- Primero realiza un respaldo de obrevision_db.
USE obrevision_db;

UPDATE especies SET codigo_modelo='cisne_cuello_negro', reconocible_ia=1
WHERE nombre_comun='Cisne de cuello negro' AND (codigo_modelo IS NULL OR codigo_modelo='cisne_cuello_negro');
UPDATE especies SET codigo_modelo='gaviota_de_franklin', reconocible_ia=1
WHERE nombre_comun IN ('Gaviota de Franklin','Gaviota Franklin') AND (codigo_modelo IS NULL OR codigo_modelo='gaviota_de_franklin');
UPDATE especies SET codigo_modelo='huala', reconocible_ia=1
WHERE nombre_comun IN ('Huala','Hualá') AND (codigo_modelo IS NULL OR codigo_modelo='huala');
UPDATE especies SET codigo_modelo='pato_jergon', reconocible_ia=1
WHERE nombre_comun IN ('Pato jergón','Pato jergon') AND (codigo_modelo IS NULL OR codigo_modelo='pato_jergon');
UPDATE especies SET codigo_modelo='pato_cuchara', reconocible_ia=1
WHERE nombre_comun='Pato cuchara' AND (codigo_modelo IS NULL OR codigo_modelo='pato_cuchara');
UPDATE especies SET codigo_modelo='pato_rana', reconocible_ia=1
WHERE nombre_comun='Pato rana' AND (codigo_modelo IS NULL OR codigo_modelo='pato_rana');
UPDATE especies SET codigo_modelo='tagua_comun', reconocible_ia=1
WHERE nombre_comun IN ('Tagua común','Tagua comun') AND (codigo_modelo IS NULL OR codigo_modelo='tagua_comun');
UPDATE especies SET codigo_modelo='yeco', reconocible_ia=1
WHERE nombre_comun IN ('Yeco','Cormorán yeco','Cormoran yeco') AND (codigo_modelo IS NULL OR codigo_modelo='yeco');

-- Verificar que las OCHO clases tienen una especie visible y reconocible.
SELECT codigo_modelo, nombre_comun, id_especie, visible, reconocible_ia
FROM especies
WHERE codigo_modelo IN ('cisne_cuello_negro','gaviota_de_franklin','huala',
'pato_jergon','pato_cuchara','pato_rana','tagua_comun','yeco')
ORDER BY codigo_modelo;
-- Si salen menos de ocho, revisar especies faltantes con el Guía en ObreGestor.
