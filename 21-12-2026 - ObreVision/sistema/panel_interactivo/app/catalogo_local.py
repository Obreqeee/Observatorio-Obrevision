"""Catálogo local: el panel funciona con o sin conexión a MySQL.

- Con MySQL: los datos salen de la base, como siempre. Cada vez que el catálogo
  cambia, se guarda una copia sin imágenes en contenido/catalogo_local.json
  (especies, categorías, fichas, preguntas, minijuegos y la ruta local de cada
  imagen). Las imágenes ya viven en contenido/ dentro de esta carpeta.
- Sin MySQL (servicio caído, sin credenciales o sin red): se responde con esa
  copia y con los archivos de contenido/. La interfaz muestra un aviso.

Este módulo nunca escribe en MySQL ni descarga nada.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime
from pathlib import Path

from . import rutas_recursos as rr
from .image_cache import media_url
from .repository import Repository

ARCHIVO = rr.ROOT / 'catalogo_local.json'
REVISAR_CADA_S = 5      # sin conexión: cada cuánto se vuelve a probar MySQL
EXPORTAR_CADA_S = 10     # con conexión: frecuencia máxima de actualización de la copia
EXT_POR_MIME = {'image/png': ('.png',), 'image/jpeg': ('.jpg', '.jpeg'), 'image/webp': ('.webp',)}

_lock = threading.Lock()
_estado = {'online': None, 'revisado': 0.0, 'motivo': '', 'catalogo_error': ''}
_cache = {'mtime': None, 'datos': None}
_export = {'ultimo': 0.0, 'firma': None, 'en_curso': False}


class SinDatosLocales(RuntimeError):
    """No hay MySQL ni copia local del catálogo."""


# ---------------------------------------------------------------------------
# Estado de la conexión
# ---------------------------------------------------------------------------
def _probar_mysql(fabrica) -> tuple[bool, str]:
    try:
        from .secure_config import CredentialError
    except Exception:
        return False, 'configuracion_ilegible'
    try:
        fabrica().query('SELECT 1 AS ok')
        return True, 'mysql'
    except CredentialError:
        return False, 'sin_credenciales'
    except (ImportError, RuntimeError) as exc:
        return False, 'falta_conector_mysql' if 'mysql-connector' in str(exc) else 'mysql_no_responde'
    except Exception as exc:
        codigo = getattr(exc, 'errno', None)
        return False, f'mysql_{codigo}' if isinstance(codigo, int) else 'mysql_no_responde'


def conectado(forzar: bool = False, fabrica=Repository) -> bool:
    ahora = time.monotonic()
    with _lock:
        vigente = _estado['online'] is not None and ahora - _estado['revisado'] < REVISAR_CADA_S
        if vigente and not forzar:
            return bool(_estado['online'])
        ok, motivo = _probar_mysql(fabrica)
        if ok != _estado['online']:
            print(f"[Catálogo] {'EN LÍNEA (MySQL)' if ok else 'SIN CONEXIÓN — usando datos locales'} ({motivo})", flush=True)
        _estado.update(online=ok, revisado=ahora, motivo=motivo)
        return ok


def marcar_caida(motivo: str = 'mysql_no_responde') -> None:
    with _lock:
        if _estado['online']:
            print(f'[Catálogo] MySQL dejó de responder ({motivo}): usando datos locales', flush=True)
        _estado.update(online=False, revisado=time.monotonic(), motivo=motivo)


def marcar_error_catalogo(error=''):
    with _lock:
        _estado['catalogo_error'] = error


def estado_catalogo_error():
    with _lock:
        return _estado['catalogo_error']


def codigo_error(exc):
    codigo = getattr(exc, 'errno', None)
    return f'{type(exc).__name__} (MySQL {codigo})' if isinstance(codigo, int) else type(exc).__name__


def motivo() -> str:
    return _estado['motivo']


# ---------------------------------------------------------------------------
# Copia local del catálogo
# ---------------------------------------------------------------------------
def leer():
    try:
        mtime = ARCHIVO.stat().st_mtime
    except OSError:
        return None
    with _lock:
        if _cache['mtime'] != mtime:
            try:
                datos = json.loads(ARCHIVO.read_text('utf-8'))
                if not isinstance(datos, dict) or datos.get('version') != 1:
                    raise ValueError('formato desconocido')
                _cache.update(mtime=mtime, datos=datos)
            except (OSError, ValueError) as exc:
                print('[Catálogo] Copia local ilegible:', exc)
                return None
        return _cache['datos']


def _firma(datos: dict) -> str:
    sin_fecha = {k: v for k, v in datos.items() if k != 'generado'}
    return hashlib.sha256(json.dumps(sin_fecha, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _texto(v):
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).decode('utf-8', 'replace')
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return v


def exportar(repo: Repository) -> bool:
    """Guarda la copia local desde MySQL (sin BLOB). Devuelve True si cambió."""
    q = repo.query
    datos = {
        'version': 1,
        'generado': datetime.now().isoformat(timespec='seconds'),
        'origen': 'mysql',
        'categorias': q('SELECT id_categoria,nombre_categoria,descripcion,visible FROM categorias_aves ORDER BY id_categoria'),
        'especies': repo.species_catalog_rows(include_hidden=True),
        'imagenes': q('''SELECT id_imagen,id_especie,tipo_imagen,sexo,orden,es_principal,activo,version_recurso,
                         ruta_relativa,sha256,tipo_mime,
                         CASE WHEN ruta_relativa IS NULL THEN SHA2(imagen_blob,256) END AS sha_blob
                         FROM imagenes_especies ORDER BY id_imagen'''),
        'recursos': q('''SELECT id_recurso,clave,tipo,id_categoria,id_especie,revision,activo,ruta_relativa,sha256,tipo_mime,
                         CASE WHEN ruta_relativa IS NULL THEN SHA2(contenido_blob,256) END AS sha_blob
                         FROM recursos_interactivos ORDER BY id_recurso'''),
        'quiz': q('''SELECT id_pregunta,id_especie,pregunta,alternativa_a,alternativa_b,alternativa_c,alternativa_d,
                     respuesta_correcta FROM preguntas_quiz WHERE activo=1 ORDER BY id_pregunta'''),
        'minijuegos': q('''SELECT id_minijuego,codigo_panel,titulo,descripcion,dificultad,tiempo_limite_segundos,activo
                           FROM minijuegos_config ORDER BY id_minijuego'''),
        'contenidos_minijuego': q('''SELECT id_contenido,codigo_panel,tipo_contenido,datos_json,activo,orden
                                     FROM contenidos_minijuego ORDER BY id_contenido'''),
    }
    from .multimedia import materializar
    for key,kind in (('imagenes','imagen_especie'),('recursos','recurso_interactivo')):
        for fila in datos[key]:
            if not fila.get('activo'):continue
            result=materializar(repo,kind,fila)
            if not result:
                print(f'[Catálogo] Archivo pendiente: {key} {fila.get("id_imagen",fila.get("id_recurso"))}; se conserva la copia anterior.')
                return False
            fila['ruta_relativa'],fila['sha256']=result
            fila.pop('sha_blob',None)
    for fila in datos['contenidos_minijuego']:
        fila['datos_json'] = _texto(fila.get('datos_json'))
    datos = json.loads(json.dumps(datos, ensure_ascii=False, default=str))
    if not datos['especies']:
        # Nunca reemplazar la copia local por un catálogo vacío (base recién creada o sin permisos).
        print('[Catálogo] MySQL respondió sin especies: se conserva la copia local existente.')
        return False
    firma = _firma(datos)
    previo = leer()
    if previo is not None and _firma(previo) == firma:
        return False
    rr.atomic(ARCHIVO, json.dumps(datos, ensure_ascii=False, indent=1).encode('utf-8'))
    print(f"[Catálogo] Copia local actualizada: {len(datos['especies'])} especies, {len(datos['imagenes'])} imágenes", flush=True)
    return True


def programar_exportacion(repo=None) -> None:
    """Actualiza la copia local en segundo plano, como máximo cada EXPORTAR_CADA_S.
    Solo con el repositorio MySQL real (nunca con dobles de prueba)."""
    if repo is not None and type(repo) is not Repository:
        return
    ahora = time.monotonic()
    with _lock:
        if _export['en_curso'] or (_export['ultimo'] and ahora - _export['ultimo'] < EXPORTAR_CADA_S):
            return
        _export['en_curso'] = True

    def trabajo():
        try:
            exportar(Repository())
        except Exception as exc:
            print('[Catálogo] No se pudo actualizar la copia local:', type(exc).__name__)
        finally:
            with _lock:
                _export.update(en_curso=False, ultimo=time.monotonic())
    threading.Thread(target=trabajo, daemon=True, name='ObreVisionCatalogoLocal').start()


def info(repo) -> dict:
    datos = leer() if isinstance(repo, RepositorioLocal) else None
    return {'offline': isinstance(repo, RepositorioLocal),
            'offlineReason': ('error_consulta' if _estado['online'] and estado_catalogo_error() else motivo()) if isinstance(repo, RepositorioLocal) else '',
            'snapshotDate': (datos or {}).get('generado', '')}


def repositorio(fabrica=Repository):
    """Repository (MySQL) si hay conexión; si no, RepositorioLocal."""
    if conectado(fabrica=fabrica):
        return fabrica()
    datos = leer()
    if datos is None:
        raise SinDatosLocales('Sin MySQL y sin contenido/catalogo_local.json')
    return RepositorioLocal(datos)


# ---------------------------------------------------------------------------
# Repositorio sin conexión: mismas respuestas que Repository, desde la copia
# ---------------------------------------------------------------------------
class RepositorioLocal(Repository):
    def __init__(self, datos: dict):
        super().__init__()
        self.driver = 'local'
        self.s = datos

    def query(self, sql, args=()):
        raise SinDatosLocales('consulta MySQL no disponible sin conexión')

    def execute(self, sql, args=()):
        raise SinDatosLocales('escritura MySQL no disponible sin conexión')

    def store_event(self, event):
        return None  # sin conexión no se registran eventos de interacción

    @staticmethod
    def _activo(fila, campo='activo'):
        return str(fila.get(campo, 1)) in ('1', 'True', 'true')

    def _visibles(self):
        cats = {int(c['id_categoria']) for c in self.s.get('categorias', []) if self._activo(c, 'visible')}
        return {int(e['id_especie']) for e in self.s.get('especies', [])
                if self._activo(e, 'visible') and (e.get('id_categoria') is None or int(e['id_categoria']) in cats)}

    def category_rows(self):
        return [c for c in self.s.get('categorias', []) if self._activo(c, 'visible')]

    def bird_rows(self):
        return [e for e in self.s.get('especies', []) if self._activo(e, 'visible')]

    @staticmethod
    def _ruta(img):
        return img.get('ruta_relativa') or img.get('ruta_local')

    def _imagen(self, ident):
        return next((i for i in self.s.get('imagenes', []) if int(i['id_imagen']) == int(ident) and self._activo(i)), None)

    def gallery(self, bird_id):
        filas = [i for i in self.s.get('imagenes', []) if int(i['id_especie']) == int(bird_id)
                 and self._activo(i) and i.get('tipo_imagen') == 'ficha' and self._ruta(i)]
        filas.sort(key=lambda i: (-int(i.get('es_principal') or 0), int(i.get('orden') or 0), int(i['id_imagen'])))
        return [dict(i, ruta_relativa=self._ruta(i)) for i in filas]

    def icon_map(self):
        filas = [i for i in self.s.get('imagenes', []) if self._activo(i) and i.get('tipo_imagen') == 'icono' and self._ruta(i)]
        filas.sort(key=lambda i: (-int(i.get('es_principal') or 0), int(i.get('orden') or 0), int(i['id_imagen'])))
        resultado = {}
        for i in filas:
            if rr.available(self._ruta(i)):
                resultado.setdefault(int(i['id_especie']), media_url('images',i['id_imagen'],i['version_recurso'],i.get('sha256') or i.get('sha_blob')))
        return resultado

    def image_blob(self, image_id):
        img = self._imagen(image_id)
        if not img or not self._ruta(img):
            return None
        mime = img.get('tipo_mime') or 'image/jpeg'
        sha = img.get('sha256') if img.get('ruta_relativa') else img.get('sha_blob')
        data = rr.read(self._ruta(img), mime, sha)
        return {'imagen_blob': data, 'tipo_mime': mime} if data else None

    def resources(self):
        filas = [r for r in self.s.get('recursos', []) if self._activo(r) and r.get('ruta_relativa')]
        filas.sort(key=lambda r: (-int(r.get('revision') or 0), -int(r['id_recurso'])))
        return [dict(id=r['id_recurso'], key=r['clave'], type=r['tipo'], categoryId=r['id_categoria'], birdId=r['id_especie'],
                     url=media_url('resources',r['id_recurso'],r['revision'],r.get('sha256'))) for r in filas if rr.available(r['ruta_relativa'])]

    def resource_blob(self, ident):
        r = next((x for x in self.s.get('recursos', []) if int(x['id_recurso']) == int(ident) and self._activo(x)), None)
        if not r or not r.get('ruta_relativa') or r.get('tipo_mime') not in rr.MIMES:
            return None
        data = rr.read(r['ruta_relativa'], r['tipo_mime'], r.get('sha256'))
        return {'imagen_blob': data, 'tipo_mime': r['tipo_mime']} if data else None

    def media_revision(self):
        filas = [(i['id_imagen'], i.get('version_recurso'), i.get('activo'), self._ruta(i),
                  rr.available(self._ruta(i)) if self._ruta(i) else False) for i in self.s.get('imagenes', [])]
        filas += [(r['id_recurso'],r.get('revision'),r.get('activo'),r.get('ruta_relativa')) for r in self.s.get('recursos',[])]
        return hashlib.sha256(json.dumps(filas, default=str).encode()).hexdigest()

    def quiz_rows(self):
        return list(self.s.get('quiz', []))

    def _live_captures(self, bird_id=None, limit=24):
        return []  # las capturas recientes del detector llegan solo con MySQL

    def sighting_image(self, sighting_id):
        return None

    def game_rows(self):
        codigos = ('where', 'zoom', 'song', 'identify', 'image', 'quiz')
        return [dict(code=r['codigo_panel'], title=r['titulo'], description=r.get('descripcion') or '',
                     difficulty=r.get('dificultad'), timeLimitSeconds=r.get('tiempo_limite_segundos'),
                     active=self._activo(r)) for r in self.s.get('minijuegos', []) if r.get('codigo_panel') in codigos]

    def game_content(self, code, kind):
        allowed = {('where', 'escenas'): 'donde_esta/escenas.json', ('zoom', 'fotos'): 'zoom/fotos.json',
                   ('identify', 'rasgos'): 'identificar/rasgos.json'}
        local = allowed.get((code, kind))
        if not local:
            return None
        filas = [c for c in self.s.get('contenidos_minijuego', []) if c.get('codigo_panel') == code and c.get('tipo_contenido') == kind]
        filas.sort(key=lambda c: (-int(self._activo(c)), int(c.get('orden') or 0), int(c.get('id_contenido') or 0)))
        if filas:
            if not self._activo(filas[0]):
                return {'escenas': []} if code == 'where' else {'fotos': {}} if code == 'zoom' else {'preguntas': [], 'especies': {}}
            value = filas[0].get('datos_json')
            data = json.loads(value) if isinstance(value, str) else value
        else:
            data = json.loads((rr.BASE / 'contenido/assets/minijuegos' / local).read_text('utf-8'))
        aves = {str(e['id_especie']) for e in self.bird_rows() if self._activo(e,'participa_minijuegos') and int(e['id_especie']) in self._visibles() and (e.get('juegos_especie') is None or code in str(e['juegos_especie']).split(','))}
        recursos = {int(r['id_recurso']) for r in self.s.get('recursos', []) if self._activo(r) and r.get('tipo') == 'imagen_juego'}
        def valido(v):
            return not isinstance(v, dict) or 'id_recurso' not in v or v['id_recurso'] in recursos
        if code == 'where':
            data['escenas'] = [r for r in data.get('escenas', []) if str(r.get('especie')) in aves and valido(r)]
        elif code == 'zoom':
            data['fotos'] = {k: v for k, v in data.get('fotos', {}).items() if str(k) in aves and valido(v)}
        else:
            data['especies'] = {k: v for k, v in data.get('especies', {}).items() if str(k) in aves}
        return data
