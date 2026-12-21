"""Asistente Quibar: información, comportamiento y reportes administrados desde ObreGestor.

Tablas (database/asistente_quibar.sql): asistente_conocimiento, asistente_comportamiento y
asistente_reportes. MySQL guarda solo texto: ninguna imagen ni audio. El asistente
(panel_asistente_quibar) lee estas tablas cada minuto y guarda una copia para funcionar sin conexión.

Permisos: Guía y Desarrollador pueden revisar reportes y agregar información; el comportamiento
(personalidad, comunicación y wiki del sistema) solo lo cambia Desarrollador. Nunca se ejecuta SQL
que venga de la interfaz: solo consultas fijas con parámetros ligados.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request

from app.database.db_connection import get_connection
from app.services import sesion_service
from app.services.auditoria_service import registrar

ESTADOS_REPORTE = ('nuevo', 'revisado', 'corregido', 'descartado')
AMBITOS = ('especie', 'general')
FORMATOS = ('md', 'txt')
CLAVES = ('personalidad', 'comunicacion', 'sistema', 'accesible')
TITULOS = {'personalidad': 'Cómo se comporta (personalidad)', 'comunicacion': 'Cómo se comunica',
           'sistema': 'Wiki del sistema ObreVision', 'accesible': 'Modo para personas ciegas'}
# Personalidad y comunicación van al modelo en cada respuesta: el contexto (2048 tokens) obliga a un tope.
MAX_COMPORTAMIENTO = {'personalidad': 1200, 'comunicacion': 1200, 'sistema': 60000, 'accesible': 1200}
MAX_DOCUMENTO = 200_000
MIN_DOCUMENTO = 20
FALTAN_TABLAS = ('Faltan las tablas del asistente en MySQL. Ejecuta una vez el archivo '
                 'panel_admin/database/asistente_quibar.sql con el usuario root.')


class TablasFaltantes(RuntimeError):
    pass


def _conexion():
    con = get_connection()
    if con is None:
        raise RuntimeError('MySQL no está disponible.')
    return con


def _consultar(sql, params=(), una=False):
    con = _conexion()
    try:
        cur = con.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, 'errno', None) == 1146:
                raise TablasFaltantes(FALTAN_TABLAS) from None
            raise
        filas = cur.fetchall()
        return (filas[0] if filas else None) if una else filas
    finally:
        con.close()


def _escribir(actor, accion, descripcion, sql_params: list[tuple], entidad='asistente', id_entidad=None):
    """Ejecuta escrituras en una transacción, con su registro de auditoría."""
    sesion_service.iniciar(actor)
    con = _conexion()
    try:
        cur = con.cursor()
        ultimo = None
        try:
            for sql, params in sql_params:
                cur.execute(sql, params)
                ultimo = cur.lastrowid or ultimo
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, 'errno', None) == 1146:
                raise TablasFaltantes(FALTAN_TABLAS) from None
            raise
        registrar('contenido', accion, descripcion, entidad=entidad, id_entidad=id_entidad or ultimo, cursor=cur)
        con.commit()
        return ultimo
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _puede_editar(actor):
    if (actor or {}).get('rol') not in ('admin', 'obregestor_admin'):
        raise PermissionError('Operación no autorizada.')


def _solo_desarrollador(actor):
    if (actor or {}).get('rol') != 'obregestor_admin':
        raise PermissionError('El comportamiento de Quibar solo lo cambia Desarrollador.')


def _texto(valor, maximo, nombre, minimo=0):
    t = str(valor or '').replace('\r\n', '\n').replace('\r', '\n').replace('\x00', '').strip()
    if len(t) < minimo:
        raise ValueError(f'{nombre}: escribe al menos {minimo} caracteres.')
    if len(t) > maximo:
        raise ValueError(f'{nombre}: máximo {maximo:,} caracteres (tiene {len(t):,}).'.replace(',', '.'))
    return t


def _serializar(filas):
    return json.loads(json.dumps(filas, default=str))


# --------------------------------------------------------------------------------- estado
def _estado_servicio():
    """Estado del asistente que corre en este mismo equipo (puerto 8770, solo 127.0.0.1)."""
    puerto = int(os.environ.get('OBREVISION_ASISTENTE_PUERTO', '8770') or 8770)
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{puerto}/api/asistente/estado', timeout=1.5) as r:
            d = json.loads(r.read().decode('utf-8'))
        mod = d.get('modelos') or {}
        datos = d.get('datos') or {}
        base = datos.get('receptor') or {}
        return {'en_linea': True,
                'modelos': {k: (mod.get(k) or {}).get('estado', 'desconocido') for k in ('llm', 'stt', 'tts')},
                'detalle_modelos': {k: (mod.get(k) or {}).get('error') or (mod.get(k) or {}).get('detalle') or '' for k in ('llm', 'stt', 'tts')},
                'especies': datos.get('especies'), 'documentos': datos.get('documentos'), 'pasajes': datos.get('pasajes'),
                'fichas': datos.get('origen'), 'base': base.get('origen'), 'base_error': base.get('error') or '',
                'base_ultimo': base.get('ultimo'), 'reportes_pendientes': base.get('reportes_pendientes', 0)}
    except Exception:  # noqa: BLE001
        return {'en_linea': False}


def resumen():
    try:
        rep = _consultar("SELECT estado, COUNT(*) AS n FROM asistente_reportes GROUP BY estado")
        docs = _consultar("SELECT ambito, activo, COUNT(*) AS n FROM asistente_conocimiento GROUP BY ambito, activo")
        comp = _consultar("SELECT clave, version, actualizado_en FROM asistente_comportamiento")
        instaladas = True
    except TablasFaltantes:
        rep, docs, comp, instaladas = [], [], [], False
    return _serializar({
        'tablas': instaladas,
        'reportes': {r['estado']: int(r['n']) for r in rep},
        'documentos': {'especie': sum(int(d['n']) for d in docs if d['ambito'] == 'especie' and d['activo']),
                       'general': sum(int(d['n']) for d in docs if d['ambito'] == 'general' and d['activo']),
                       'inactivos': sum(int(d['n']) for d in docs if not d['activo'])},
        'comportamiento': comp,
        'servicio': _estado_servicio(),
    })


# ------------------------------------------------------------------------------- reportes
def reportes(estado=None, limite=300):
    params, filtro = [], ''
    if estado and estado != 'todos':
        if estado not in ESTADOS_REPORTE:
            raise ValueError('Estado no válido.')
        filtro, params = 'WHERE r.estado=%s', [estado]
    limite = max(1, min(int(limite or 300), 1000))
    filas = _consultar(f"""SELECT r.id_reporte, r.creado_en, r.pregunta, r.respuesta, r.tipo, r.ruta, r.campo, r.id_especie,
        COALESCE(e.nombre_comun, r.especies) AS especie, r.origen_respuesta, r.via, r.generado, r.estado, r.nota,
        r.revisado_en, u.usuario AS revisado_por
        FROM asistente_reportes r LEFT JOIN especies e ON e.id_especie=r.id_especie
        LEFT JOIN usuarios u ON u.id_usuario=r.revisado_por {filtro}
        ORDER BY (r.estado='nuevo') DESC, r.creado_en DESC LIMIT {limite}""", tuple(params))
    return _serializar(filas)


def reporte_actualizar(actor, data):
    _puede_editar(actor)
    ident = int(data.get('id_reporte') or 0)
    estado = str(data.get('estado') or '')
    if estado not in ESTADOS_REPORTE or not ident:
        raise ValueError('Reporte o estado no válido.')
    nota = _texto(data.get('nota'), 1000, 'Nota') or None
    _escribir(actor, 'asistente_reporte', f'Reporte {ident}: {estado}',
              [("UPDATE asistente_reportes SET estado=%s, nota=%s, revisado_por=%s, revisado_en=NOW() WHERE id_reporte=%s",
                (estado, nota, int(actor['id_usuario']), ident))], entidad='asistente_reporte', id_entidad=ident)
    return {'ok': True, 'mensaje': 'Reporte actualizado.'}


# ---------------------------------------------------------------------------- conocimiento
def especies_resumen():
    """Especies con la cantidad de información complementaria que tiene cada una."""
    try:
        cuenta = {int(r['id_especie']): int(r['n']) for r in _consultar(
            "SELECT id_especie, COUNT(*) AS n FROM asistente_conocimiento WHERE ambito='especie' AND activo=1 GROUP BY id_especie")}
    except TablasFaltantes:
        cuenta = {}
    esp = _consultar("""SELECT id_especie, nombre_comun, nombre_cientifico, visible, estado_registro FROM especies
        ORDER BY nombre_comun""")
    for e in esp:
        e['documentos'] = cuenta.get(int(e['id_especie']), 0)
    return _serializar(esp)


def wiki_especie(id_especie):
    """La ficha wiki que Quibar ya lee de la especie (los mismos campos que muestra el panel)."""
    fila = _consultar("""SELECT e.id_especie, e.nombre_comun, e.nombre_cientifico, c.nombre_categoria, e.descripcion, e.habitat,
        e.alimentacion, e.estado_conservacion, e.actividad, e.tipo_presencia, e.dato_curioso, e.visible
        FROM especies e LEFT JOIN categorias_aves c ON c.id_categoria=e.id_categoria WHERE e.id_especie=%s""",
                      (int(id_especie),), una=True)
    if not fila:
        raise LookupError('La especie no existe.')
    return _serializar(fila)


def documentos(ambito, id_especie=None):
    if ambito not in AMBITOS:
        raise ValueError('Ámbito no válido.')
    sql = """SELECT d.id_documento, d.ambito, d.id_especie, d.titulo, d.fuente, d.formato, d.origen, d.activo, d.version,
        CHAR_LENGTH(d.contenido) AS caracteres, d.actualizado_en, d.id_reporte, u.usuario AS actualizado_por
        FROM asistente_conocimiento d LEFT JOIN usuarios u ON u.id_usuario=COALESCE(d.actualizado_por, d.creado_por)
        WHERE d.ambito=%s"""
    params = [ambito]
    if ambito == 'especie':
        sql += ' AND d.id_especie=%s'
        params.append(int(id_especie or 0))
    sql += ' ORDER BY d.activo DESC, d.actualizado_en DESC'
    return _serializar(_consultar(sql, tuple(params)))


def documento(ident):
    fila = _consultar("""SELECT id_documento, ambito, id_especie, titulo, contenido, fuente, formato, origen, activo, version,
        id_reporte FROM asistente_conocimiento WHERE id_documento=%s""", (int(ident),), una=True)
    if not fila:
        raise LookupError('El documento no existe.')
    return _serializar(fila)


def documento_guardar(actor, data):
    _puede_editar(actor)
    ambito = str(data.get('ambito') or '')
    if ambito not in AMBITOS:
        raise ValueError('Ámbito no válido.')
    id_especie = int(data.get('id_especie') or 0) or None
    if ambito == 'especie' and not id_especie:
        raise ValueError('Elige la especie.')
    if ambito == 'general':
        id_especie = None
    titulo = _texto(data.get('titulo'), 160, 'Título', 3)
    contenido = _texto(data.get('contenido'), MAX_DOCUMENTO, 'Contenido', MIN_DOCUMENTO)
    fuente = _texto(data.get('fuente'), 255, 'Fuente') or None
    formato = str(data.get('formato') or 'md').lower()
    if formato not in FORMATOS:
        raise ValueError('Formato no válido: usa md o txt.')
    origen = str(data.get('origen') or 'manual')
    if origen not in ('manual', 'archivo', 'correccion'):
        origen = 'manual'
    id_reporte = int(data.get('id_reporte') or 0) or None
    sha = hashlib.sha256(contenido.encode('utf-8')).hexdigest()
    usuario = int(actor['id_usuario'])
    ident = int(data.get('id_documento') or 0)
    ops = []
    if ident:
        # MySQL aplica las asignaciones de izquierda a derecha: la versión se calcula ANTES de cambiar sha256 y titulo.
        ops.append(("""UPDATE asistente_conocimiento SET version=version+IF(COALESCE(sha256,'')<>%s OR titulo<>%s, 1, 0),
            ambito=%s, id_especie=%s, titulo=%s, contenido=%s, fuente=%s, formato=%s, sha256=%s, actualizado_por=%s
            WHERE id_documento=%s""",
                    (sha, titulo, ambito, id_especie, titulo, contenido, fuente, formato, sha, usuario, ident)))
        accion, desc = 'asistente_documento_editado', f'Información "{titulo}" ({ambito})'
    else:
        ops.append(("""INSERT INTO asistente_conocimiento (ambito, id_especie, titulo, contenido, fuente, formato, origen, id_reporte,
            sha256, creado_por, actualizado_por) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (ambito, id_especie, titulo, contenido, fuente, formato, origen, id_reporte, sha, usuario, usuario)))
        accion, desc = 'asistente_documento_creado', f'Información "{titulo}" ({ambito})'
    if id_reporte:
        ops.append(("UPDATE asistente_reportes SET estado='corregido', revisado_por=%s, revisado_en=NOW() WHERE id_reporte=%s",
                    (usuario, id_reporte)))
    nuevo = _escribir(actor, accion, desc, ops, entidad='asistente_documento', id_entidad=ident or None)
    return {'ok': True, 'id_documento': ident or nuevo,
            'mensaje': 'Información guardada. Quibar la usará en un minuto como máximo.'}


def documento_estado(actor, data):
    _puede_editar(actor)
    ident = int(data.get('id_documento') or 0)
    activo = 1 if data.get('activo') else 0
    _escribir(actor, 'asistente_documento_estado', f'Documento {ident} activo={activo}',
              [("UPDATE asistente_conocimiento SET activo=%s, actualizado_por=%s WHERE id_documento=%s",
                (activo, int(actor['id_usuario']), ident))], entidad='asistente_documento', id_entidad=ident)
    return {'ok': True, 'mensaje': 'Quibar ya no usará esta información.' if not activo else 'Quibar vuelve a usar esta información.'}


def documento_eliminar(actor, data):
    _puede_editar(actor)
    ident = int(data.get('id_documento') or 0)
    fila = _consultar('SELECT titulo FROM asistente_conocimiento WHERE id_documento=%s', (ident,), una=True)
    if not fila:
        raise LookupError('El documento no existe.')
    _escribir(actor, 'asistente_documento_eliminado', f'Información "{fila["titulo"]}" eliminada',
              [('DELETE FROM asistente_conocimiento WHERE id_documento=%s', (ident,))],
              entidad='asistente_documento', id_entidad=ident)
    return {'ok': True, 'mensaje': 'Información eliminada.'}


# --------------------------------------------------------------------------- comportamiento
def _predeterminado():
    """Texto original de cada apartado (el mismo que carga asistente_quibar.sql), para 'Restaurar'."""
    try:
        from pathlib import Path
        return json.loads((Path(__file__).with_name('asistente_predeterminado.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def comportamiento():
    pred = _predeterminado()
    filas = {f['clave']: f for f in _consultar(
        """SELECT c.clave, c.titulo, c.contenido, c.version, c.actualizado_en, u.usuario AS actualizado_por
           FROM asistente_comportamiento c LEFT JOIN usuarios u ON u.id_usuario=c.actualizado_por""")}
    return _serializar([dict(filas.get(k) or {'clave': k, 'titulo': TITULOS[k], 'contenido': '', 'version': 0},
                             maximo=MAX_COMPORTAMIENTO[k], predeterminado=pred.get(k, '')) for k in CLAVES])


def comportamiento_guardar(actor, data):
    _solo_desarrollador(actor)
    clave = str(data.get('clave') or '')
    if clave not in CLAVES:
        raise ValueError('Apartado no válido.')
    contenido = _texto(data.get('contenido'), MAX_COMPORTAMIENTO[clave], TITULOS[clave], 20)
    _escribir(actor, 'asistente_comportamiento', f'Comportamiento de Quibar: {TITULOS[clave]}',
              [("""INSERT INTO asistente_comportamiento (clave, titulo, contenido, actualizado_por) VALUES (%s,%s,%s,%s)
                   ON DUPLICATE KEY UPDATE contenido=VALUES(contenido), version=version+1, actualizado_por=VALUES(actualizado_por)""",
                (clave, TITULOS[clave], contenido, int(actor['id_usuario'])))], entidad='asistente_comportamiento')
    return {'ok': True, 'mensaje': 'Guardado. Quibar lo usará en un minuto como máximo.'}
