-- Ejecutar una vez con el DBA sobre la base de ObreVision (no requiere cambiar los permisos de la aplicación).
CREATE TABLE IF NOT EXISTS obregestor_soporte (
 id_incidencia INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
 id_autor INT NOT NULL,
 autor VARCHAR(50) NOT NULL,
 tipo ENUM('error','sugerencia') NOT NULL,
 prioridad ENUM('baja','media','alta') NOT NULL DEFAULT 'media',
 titulo VARCHAR(150) NOT NULL,
 descripcion TEXT NOT NULL,
 estado ENUM('pendiente','en_revision','resuelto') NOT NULL DEFAULT 'pendiente',
 respuesta TEXT NULL,
 creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 actualizado_por VARCHAR(50) NULL,
 KEY idx_soporte_autor (id_autor, creado_en),
 KEY idx_soporte_estado (estado, creado_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
