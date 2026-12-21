from datetime import datetime
from app.database.db_connection import get_connection
from app.services import auditoria_service
from app.services.permisos_service import PermisoDenegado, requiere_obregestor


def _fetchall_safe(cursor):
    try:
        return cursor.fetchall()
    except Exception:
        return []


def obtener_resumen_registros():
    """
    Resumen para la cabecera de la vista.
    Funciona cuando existe la tabla avistamientos_recientes.
    Si la tabla aún no existe, retorna valores en cero.
    """
    connection = get_connection()
    if connection is None:
        return {
            "total_recientes": 0,
            "especies_detectadas": 0,
            "promedio_confianza": 0,
        }

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_recientes,
                COUNT(DISTINCT id_especie) AS especies_detectadas,
                COALESCE(AVG(confianza_maxima), 0) AS promedio_confianza
            FROM avistamientos_recientes
            WHERE expira_en IS NULL OR expira_en >= NOW();
            """
        )
        row = cursor.fetchone() or {}
        return {
            "total_recientes": int(row.get("total_recientes") or 0),
            "especies_detectadas": int(row.get("especies_detectadas") or 0),
            "promedio_confianza": float(row.get("promedio_confianza") or 0),
        }

    except Exception as error:
        print(f"Resumen registros no disponible: {error}")
        return {
            "total_recientes": 0,
            "especies_detectadas": 0,
            "promedio_confianza": 0,
        }

    finally:
        try:
            if connection.is_connected():
                cursor.close()
                connection.close()
        except Exception:
            pass


def listar_avistamientos_recientes(busqueda: str = "", limite: int = 60):
    """
    Lista registros recientes de IA con imagen optimizada.
    Pensado para una tabla avistamientos_recientes.

    Retorna lista de dicts compatible con RegistrosHistoricosView.
    Si la tabla aún no existe, retorna lista vacía.
    """
    connection = get_connection()
    if connection is None:
        return []

    try:
        cursor = connection.cursor(dictionary=True)

        like = f"%{busqueda.strip()}%"
        busqueda_limpia = busqueda.strip()

        cursor.execute(
            """
            SELECT
                ar.id_avistamiento,
                ar.id_especie,
                COALESCE(ar.codigo_modelo, e.codigo_modelo) AS codigo_modelo,
                COALESCE(e.nombre_comun, ar.codigo_modelo, 'Especie no identificada') AS nombre_comun,
                e.nombre_cientifico,
                e.descripcion,
                e.habitat,
                e.alimentacion,
                e.dato_curioso,
                ar.fecha_hora,
                ar.confianza_maxima,
                ar.confianza_promedio,
                ar.cantidad_detectada,
                ar.fuente_video,
                ar.imagen_blob,
                ar.tipo_mime,
                ar.peso_kb,
                ar.ancho_px,
                ar.alto_px,
                ar.expira_en
            FROM avistamientos_recientes ar
            LEFT JOIN especies e
                ON e.id_especie = ar.id_especie
            WHERE
                (ar.expira_en IS NULL OR ar.expira_en >= NOW())
                AND (
                    %s = ''
                    OR e.nombre_comun LIKE %s
                    OR e.nombre_cientifico LIKE %s
                    OR ar.codigo_modelo LIKE %s
                    OR ar.fuente_video LIKE %s
                )
            ORDER BY ar.fecha_hora DESC
            LIMIT %s;
            """,
            (
                busqueda_limpia,
                like,
                like,
                like,
                like,
                int(limite),
            ),
        )

        return _fetchall_safe(cursor)

    except Exception as error:
        print(f"Listado de avistamientos recientes no disponible: {error}")
        return []

    finally:
        try:
            if connection.is_connected():
                cursor.close()
                connection.close()
        except Exception:
            pass


def eliminar_avistamientos_recientes_expirados():
    """
    Limpieza futura:
    elimina registros recientes cuyo expira_en ya venció.
    Las imágenes se eliminan junto con el registro reciente.
    El histórico operativo puede mantenerse en otra tabla sin imágenes.
    Exclusivo de ObreGestor-Admin (es una eliminación definitiva).
    """
    try:
        requiere_obregestor("eliminar evidencias vencidas")
    except PermisoDenegado as error:
        return False, str(error)
    connection = get_connection()
    if connection is None:
        return False, "No se pudo conectar a MySQL."

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            DELETE FROM avistamientos_recientes
            WHERE expira_en IS NOT NULL
              AND expira_en < NOW();
            """
        )
        total = cursor.rowcount
        auditoria_service.registrar(
            "eliminacion", "evidencias_vencidas_eliminadas",
            f"Se eliminaron {total} evidencia(s) reciente(s) vencida(s).",
            entidad="avistamientos_recientes", detalle={"filas": total}, cursor=cursor,
        )
        connection.commit()
        return True, f"Registros recientes expirados eliminados: {total}"

    except Exception as error:
        connection.rollback()
        return False, f"No se pudo eliminar registros expirados: {error}"

    finally:
        try:
            if connection.is_connected():
                cursor.close()
                connection.close()
        except Exception:
            pass
