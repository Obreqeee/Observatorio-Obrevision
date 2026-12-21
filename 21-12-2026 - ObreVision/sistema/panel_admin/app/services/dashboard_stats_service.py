"""Resumen del Inicio del panel administrativo de ObreVision.

Todas las estadísticas proceden de las tablas que YA existen en obrevision_db.
El catálogo incluye especies/categorías visibles y ocultas porque el panel es
administrativo; las habilitadas para IA deben estar visibles y tener código.
Los eventos son registros del sistema, NO un censo de aves en Angostura.
"""

from app.database.db_connection import get_connection


def obtener_resumen_dashboard():
    """Obtiene una fotografía coherente del catálogo y de los eventos del día.

    Lanza una excepción en caso de fallo de MySQL: la interfaz deberá mostrar
    'no disponible' y NO confundir errores de conexión con ceros reales.
    """
    conexion = get_connection()
    if conexion is None:
        raise ConnectionError("No se pudo establecer conexión con MySQL.")

    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) AS total FROM especies")
        total_especies = int(cursor.fetchone()["total"] or 0)

        cursor.execute("SELECT COUNT(*) AS total FROM categorias_aves")
        total_categorias = int(cursor.fetchone()["total"] or 0)

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM especies
            WHERE reconocible_ia = 1
              AND visible = 1
              AND codigo_modelo IS NOT NULL
              AND TRIM(codigo_modelo) <> ''
        """)
        especies_ia = int(cursor.fetchone()["total"] or 0)

        # Incluye categorías sin especies (se verán en la leyenda con cero).
        cursor.execute("""
            SELECT c.id_categoria, c.nombre_categoria,
                   COUNT(e.id_especie) AS cantidad
            FROM categorias_aves AS c
            LEFT JOIN especies AS e ON e.id_categoria = c.id_categoria
            GROUP BY c.id_categoria, c.nombre_categoria
            ORDER BY c.id_categoria ASC
        """)
        categorias = [
            {
                "nombre": str(fila["nombre_categoria"]),
                "cantidad": int(fila["cantidad"] or 0),
            }
            for fila in cursor.fetchall()
        ]

        # Especies sin asignación: necesarias para que la dona sume el total.
        cursor.execute("SELECT COUNT(*) AS total FROM especies WHERE id_categoria IS NULL")
        sin_categoria = int(cursor.fetchone()["total"] or 0)
        if sin_categoria:
            categorias.append({"nombre": "Sin categoría", "cantidad": sin_categoria})

        # Los eventos registrados en videos repetidos NO son observaciones
        # biológicas independientes. La fecha corresponde al servidor MySQL.
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM avistamientos
            WHERE fecha_hora >= CURDATE()
              AND fecha_hora < CURDATE() + INTERVAL 1 DAY
              AND origen IN ('video_pregrabado', 'camara')
              AND valido = 1
        """)
        eventos_hoy = int(cursor.fetchone()["total"] or 0)

        return {
            "total_especies": total_especies,
            "total_categorias": total_categorias,
            "especies_ia": especies_ia,
            "eventos_hoy": eventos_hoy,
            "categorias": categorias,
        }
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass
        try:
            conexion.close()
        except Exception:
            pass
