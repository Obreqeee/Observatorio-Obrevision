"""CRUD del banco de preguntas de ObreVision / Sistema 3.

Compatible con el esquema ORIGINAL de obrevision_db.preguntas_quiz.
El minijuego del Sistema 2 consulta las preguntas marcadas activo=1.
No crea tablas, no modifica minijuegos_config y no necesita cambios SQL.
Todas las consultas son parametrizadas y cada operación vuelve a verificar en BD
que el usuario esté activo con rol admin u obregestor_admin.
"""
from __future__ import annotations

from typing import Any
from app.database.db_connection import get_connection
from app.services import auditoria_service

ROLES_AUTORIZADOS = ("admin", "obregestor_admin")
PAGINA_TAMANO = 8
DIFICULTADES = ("facil", "media", "dificil")
RESPUESTAS = ("A", "B", "C", "D")


class PreguntasError(Exception):
    """Error operativo/validación presentable al administrador."""


class AccesoDenegado(PreguntasError):
    """La sesión no puede administrar preguntas."""


def _id_actor(valor: Any) -> int:
    if isinstance(valor, bool):
        raise AccesoDenegado("Debes iniciar sesión para gestionar preguntas.")
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise AccesoDenegado("No se identificó una sesión de administrador.") from None
    if numero < 1:
        raise AccesoDenegado("No se identificó una sesión de administrador.")
    return numero


def _conexion():
    conexion = get_connection()
    if conexion is None:
        raise PreguntasError("No se pudo conectar a MySQL. Revisa el perfil seguro admin.")
    return conexion


def _cerrar(conexion, cursor):
    try:
        if cursor is not None:
            cursor.close()
    finally:
        if conexion is not None:
            conexion.close()


def _autorizar(cursor, id_actor, bloquear=False):
    # En escrituras se bloquea brevemente la fila del actor durante la transacción,
    # de modo que no se revoquen sus permisos entre la comprobación y el COMMIT.
    cursor.execute(
        "SELECT id_usuario, rol, activo, eliminado FROM usuarios WHERE id_usuario = %s LIMIT 1" +
        (" FOR UPDATE" if bloquear else ""),
        (id_actor,),
    )
    usuario = cursor.fetchone()
    if (not usuario or usuario.get("rol") not in ROLES_AUTORIZADOS
            or not bool(usuario.get("activo")) or bool(usuario.get("eliminado"))):
        raise AccesoDenegado("Tu usuario no tiene permisos activos para gestionar preguntas.")
    return usuario


def comprobar_acceso(id_usuario):
    actor = _id_actor(id_usuario)
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        return _autorizar(cursor, actor)
    except PreguntasError:
        raise
    except Exception as exc:
        raise PreguntasError(f"No fue posible comprobar los permisos: {exc}") from exc
    finally:
        _cerrar(conexion, cursor)


def obtener_opciones(id_usuario):
    """Carga especies y categorías para los dos filtros opcionales de la pregunta."""
    actor = _id_actor(id_usuario)
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        _autorizar(cursor, actor)
        cursor.execute(
            "SELECT id_categoria, nombre_categoria FROM categorias_aves "
            "WHERE visible = 1 ORDER BY nombre_categoria"
        )
        categorias = cursor.fetchall()
        cursor.execute(
            "SELECT id_especie, nombre_comun, id_categoria FROM especies "
            "WHERE visible = 1 ORDER BY nombre_comun"
        )
        especies = cursor.fetchall()
        return {"categorias": categorias, "especies": especies}
    except PreguntasError:
        raise
    except Exception as exc:
        raise PreguntasError(f"No se pudieron cargar especies/categorías: {exc}") from exc
    finally:
        _cerrar(conexion, cursor)


def _patron(busqueda: str):
    texto = (busqueda or "").strip()[:120]
    return "%" + texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def listar_preguntas(id_usuario, *, busqueda="", dificultad="todas",
                     estado="todos", pagina=1, tamano=PAGINA_TAMANO):
    actor = _id_actor(id_usuario)
    try:
        pagina = max(1, int(pagina))
        tamano = max(1, min(25, int(tamano)))
    except (ValueError, TypeError) as exc:
        raise PreguntasError("Número de página incorrecto.") from exc
    if dificultad not in ("todas", *DIFICULTADES):
        raise PreguntasError("Filtro de dificultad no válido.")
    if estado not in ("todos", "activas", "inactivas"):
        raise PreguntasError("Filtro de estado no válido.")
    filtros, valores = [], []
    if busqueda and busqueda.strip():
        filtros.append("(p.pregunta LIKE %s OR e.nombre_comun LIKE %s)")
        valores.extend((_patron(busqueda), _patron(busqueda)))
    if dificultad != "todas":
        filtros.append("p.dificultad = %s")
        valores.append(dificultad)
    if estado != "todos":
        filtros.append("p.activo = %s")
        valores.append(1 if estado == "activas" else 0)
    where = " WHERE " + " AND ".join(filtros) if filtros else ""
    tablas = (" FROM preguntas_quiz p "
              "LEFT JOIN especies e ON p.id_especie = e.id_especie "
              "LEFT JOIN categorias_aves c ON p.id_categoria = c.id_categoria ")
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        _autorizar(cursor, actor)
        cursor.execute("SELECT COUNT(*) AS total" + tablas + where, tuple(valores))
        total = int(cursor.fetchone()["total"])
        paginas = max(1, (total + tamano - 1) // tamano)
        pagina = min(pagina, paginas)
        cursor.execute(
            "SELECT p.id_pregunta, p.pregunta, p.alternativa_a, p.alternativa_b, "
            "p.alternativa_c, p.alternativa_d, p.respuesta_correcta, p.dificultad, "
            "p.activo, p.id_especie, p.id_categoria, p.creado_en, "
            "e.nombre_comun AS especie, c.nombre_categoria AS categoria"
            + tablas + where + " ORDER BY p.id_pregunta DESC LIMIT %s OFFSET %s",
            tuple(valores) + (tamano, (pagina - 1) * tamano),
        )
        return {"registros": cursor.fetchall(), "total": total, "paginas": paginas,
                "pagina": pagina}
    except PreguntasError:
        raise
    except Exception as exc:
        raise PreguntasError(f"No fue posible consultar las preguntas: {exc}") from exc
    finally:
        _cerrar(conexion, cursor)


def _opcional_id(valor, etiqueta):
    if valor in (None, "", 0):
        return None
    if isinstance(valor, bool):
        raise PreguntasError(f"Selecciona {etiqueta} válida.")
    try:
        num = int(valor)
    except (TypeError, ValueError) as exc:
        raise PreguntasError(f"Selecciona {etiqueta} válida.") from exc
    if num <= 0:
        raise PreguntasError(f"Selecciona {etiqueta} válida.")
    return num


def validar_pregunta(datos):
    if not isinstance(datos, dict):
        raise PreguntasError("Los datos del formulario son inválidos.")
    pregunta = str(datos.get("pregunta") or "").strip()
    if not (10 <= len(pregunta) <= 1000):
        raise PreguntasError("La pregunta debe tener entre 10 y 1000 caracteres.")
    respuestas = {}
    for letra in "abcd":
        clave = f"alternativa_{letra}"
        texto = str(datos.get(clave) or "").strip()
        if not (2 <= len(texto) <= 255):
            raise PreguntasError(f"La alternativa {letra.upper()} debe tener entre 2 y 255 caracteres.")
        respuestas[clave] = texto
    if len({x.casefold() for x in respuestas.values()}) != 4:
        raise PreguntasError("Las cuatro alternativas deben ser diferentes.")
    correcta = str(datos.get("respuesta_correcta") or "").upper().strip()
    if correcta not in RESPUESTAS:
        raise PreguntasError("Selecciona cuál es la respuesta correcta (A, B, C o D).")
    dificultad = str(datos.get("dificultad") or "").lower().strip()
    if dificultad not in DIFICULTADES:
        raise PreguntasError("Selecciona una dificultad válida.")
    id_especie = _opcional_id(datos.get("id_especie"), "una especie")
    id_categoria = _opcional_id(datos.get("id_categoria"), "una categoría")
    return {"pregunta": pregunta, **respuestas, "respuesta_correcta": correcta,
            "dificultad": dificultad, "id_especie": id_especie,
            "id_categoria": id_categoria, "activo": 1 if bool(datos.get("activo", True)) else 0}


def _referencias(cursor, datos):
    categoria, especie = datos["id_categoria"], datos["id_especie"]
    if categoria is not None:
        cursor.execute("SELECT id_categoria FROM categorias_aves WHERE id_categoria = %s", (categoria,))
        if not cursor.fetchone():
            raise PreguntasError("La categoría seleccionada no existe.")
    if especie is not None:
        cursor.execute("SELECT id_especie, id_categoria FROM especies WHERE id_especie = %s", (especie,))
        fila = cursor.fetchone()
        if not fila:
            raise PreguntasError("La especie seleccionada no existe.")
        if categoria is not None and fila["id_categoria"] != categoria:
            raise PreguntasError("La especie no pertenece a la categoría seleccionada.")


def guardar_pregunta(id_usuario, datos, id_pregunta=None):
    """Crear/editar. La autorización se comprueba en BD antes de escribir."""
    actor = _id_actor(id_usuario)
    limpio = validar_pregunta(datos)
    if id_pregunta is not None:
        id_pregunta = _opcional_id(id_pregunta, "una pregunta")
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        _autorizar(cursor, actor, bloquear=True)
        _referencias(cursor, limpio)
        cursor.execute(
            "SELECT id_pregunta FROM preguntas_quiz WHERE pregunta = %s "
            "AND (%s IS NULL OR id_pregunta <> %s) LIMIT 1",
            (limpio["pregunta"], id_pregunta, id_pregunta),
        )
        if cursor.fetchone():
            raise PreguntasError("Ya existe una pregunta con ese mismo enunciado.")
        campos = ("id_especie", "id_categoria", "pregunta", "alternativa_a", "alternativa_b",
                  "alternativa_c", "alternativa_d", "respuesta_correcta", "dificultad", "activo")
        if id_pregunta is None:
            cursor.execute(
                "INSERT INTO preguntas_quiz (" + ",".join(campos) + ") VALUES (" +
                ",".join(["%s"] * len(campos)) + ")",
                tuple(limpio[c] for c in campos),
            )
            nuevo_id = int(cursor.lastrowid)
        else:
            cursor.execute("SELECT id_pregunta FROM preguntas_quiz WHERE id_pregunta = %s", (id_pregunta,))
            if not cursor.fetchone():
                raise PreguntasError("Esa pregunta ya no existe.")
            cursor.execute(
                "UPDATE preguntas_quiz SET " + ",".join(f"{campo} = %s" for campo in campos) +
                " WHERE id_pregunta = %s",
                tuple(limpio[c] for c in campos) + (id_pregunta,),
            )
            nuevo_id = id_pregunta
        auditoria_service.registrar(
            "contenido", "pregunta_creada" if id_pregunta is None else "pregunta_actualizada",
            f"Pregunta de quiz {'creada' if id_pregunta is None else 'modificada'}: "
            f"«{limpio['pregunta'][:120]}».",
            entidad="pregunta", id_entidad=nuevo_id,
            detalle={c: limpio[c] for c in campos}, cursor=cursor,
        )
        conexion.commit()
        return nuevo_id
    except PreguntasError:
        if conexion is not None:
            conexion.rollback()
        raise
    except Exception as exc:
        if conexion is not None:
            conexion.rollback()
        raise PreguntasError(f"No se pudo guardar la pregunta: {exc}") from exc
    finally:
        _cerrar(conexion, cursor)


def cambiar_estado(id_usuario, id_pregunta, activo):
    actor = _id_actor(id_usuario)
    identificador = _opcional_id(id_pregunta, "una pregunta")
    conexion = cursor = None
    try:
        conexion = _conexion()
        cursor = conexion.cursor(dictionary=True)
        _autorizar(cursor, actor, bloquear=True)
        cursor.execute(
            "UPDATE preguntas_quiz SET activo = %s WHERE id_pregunta = %s",
            (1 if activo else 0, identificador),
        )
        if cursor.rowcount != 1:
            raise PreguntasError("No se encontró la pregunta que deseas modificar.")
        auditoria_service.registrar(
            "contenido", "pregunta_estado",
            f"Pregunta {identificador} {'activada' if activo else 'desactivada'}.",
            entidad="pregunta", id_entidad=identificador, cursor=cursor,
        )
        conexion.commit()
    except PreguntasError:
        if conexion is not None:
            conexion.rollback()
        raise
    except Exception as exc:
        if conexion is not None:
            conexion.rollback()
        raise PreguntasError(f"No se pudo cambiar el estado: {exc}") from exc
    finally:
        _cerrar(conexion, cursor)
