"""Información, comportamiento y reportes del asistente en MySQL, con copia en este equipo.

ObreGestor administra tres tablas (panel_admin/database/asistente_quibar.sql):
  asistente_conocimiento    información complementaria por especie y general (texto .md/.txt)
  asistente_comportamiento  1) personalidad, 2) forma de comunicarse, 3) wiki del sistema
  asistente_reportes        "No era lo que pregunté": pregunta y respuesta del turno reportado

Cada minuto este módulo lee la información y el comportamiento (solo SELECT) y los guarda en
datos/asistente_bd.json. Sin conexión, Quibar usa esa copia; si nunca se conectó, usa los archivos
de datos/conocimiento/ que trae la instalación. Los reportes se envían al momento y, si MySQL no
responde, quedan en runtime/reportes_pendientes.jsonl hasta que vuelva la conexión.
Solo consultas fijas y parametrizadas: el modelo de lenguaje nunca escribe SQL.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from pathlib import Path

from config import DATOS, RUNTIME
from .fichas import credenciales_mysql

log = logging.getLogger('obv.base')
CACHE = DATOS / 'asistente_bd.json'
PENDIENTES = RUNTIME / 'reportes_pendientes.jsonl'
INTERVALO_S = 60

SQL_DOCUMENTOS = """SELECT id_documento, ambito, id_especie, titulo, contenido, fuente, version, sha256
  FROM asistente_conocimiento WHERE activo=1 ORDER BY id_documento"""
SQL_COMPORTAMIENTO = "SELECT clave, contenido, version FROM asistente_comportamiento"
SQL_REPORTE = """INSERT IGNORE INTO asistente_reportes (uuid_reporte, creado_en, pregunta, respuesta, tipo, ruta, campo,
  id_especie, especies, origen_respuesta, via, generado) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
_lock_pendientes = threading.Lock()


def _escribir_atomico(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(ruta.name + '.tmp')
    tmp.write_text(texto, encoding='utf-8')
    os.replace(tmp, ruta)


def _conectar():
    cred = credenciales_mysql()
    if not cred:
        return None
    import mysql.connector
    return mysql.connector.connect(**cred, connection_timeout=4, use_pure=True)


def leer_copia() -> dict | None:
    """La última información recibida de MySQL (None si nunca se sincronizó)."""
    try:
        datos = json.loads(CACHE.read_text(encoding='utf-8'))
        return datos if isinstance(datos.get('documentos'), list) else None
    except (OSError, ValueError, AttributeError):
        return None


# ------------------------------------------------------------------------------- reportes
def _fila_reporte(r: dict) -> tuple:
    return (r['uuid'], r['creado_en'], str(r.get('pregunta') or '')[:600], str(r.get('respuesta') or '')[:4000],
            (r.get('tipo') or '')[:20] or None, (r.get('ruta') or '')[:20] or None, (r.get('campo') or '')[:40] or None,
            r.get('id_especie'), (r.get('especies') or '')[:255] or None, (r.get('origen') or '')[:160] or None,
            (r.get('via') or '')[:10] or None, 1 if r.get('generado') else 0)


def _encolar(r: dict) -> None:
    with _lock_pendientes:
        PENDIENTES.parent.mkdir(parents=True, exist_ok=True)
        with open(PENDIENTES, 'a', encoding='utf-8') as f:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def reportar(registro: dict) -> None:
    """Envía un reporte "No era lo que pregunté" sin bloquear la conversación."""
    r = dict(registro)
    r.setdefault('uuid', str(uuid.uuid4()))
    r.setdefault('creado_en', time.strftime('%Y-%m-%d %H:%M:%S'))

    def enviar():
        try:
            cn = _conectar()
            if cn is None:
                raise ConnectionError('sin credenciales')
            with cn:
                cur = cn.cursor()
                cur.execute(SQL_REPORTE, _fila_reporte(r))
                cn.commit()
            log.info('Reporte enviado a MySQL.')
        except Exception as exc:  # noqa: BLE001
            log.info('Reporte en cola local (%s).', type(exc).__name__)
            _encolar(r)
    threading.Thread(target=enviar, name='reporte', daemon=True).start()


def enviar_pendientes(cn) -> int:
    """Manda los reportes guardados sin conexión. Los repetidos se ignoran (uuid único)."""
    with _lock_pendientes:
        if not PENDIENTES.is_file():
            return 0
        lineas = [l for l in PENDIENTES.read_text(encoding='utf-8').splitlines() if l.strip()]
        enviados, quedan = 0, []
        cur = cn.cursor()
        for linea in lineas:
            try:
                cur.execute(SQL_REPORTE, _fila_reporte(json.loads(linea)))
                enviados += 1
            except ValueError:
                continue                         # línea dañada: se descarta
            except Exception:  # noqa: BLE001
                quedan.append(linea)
        cn.commit()
        if quedan:
            _escribir_atomico(PENDIENTES, '\n'.join(quedan) + '\n')
        else:
            PENDIENTES.unlink(missing_ok=True)
        return enviados


def pendientes() -> int:
    try:
        return sum(1 for l in PENDIENTES.read_text(encoding='utf-8').splitlines() if l.strip())
    except OSError:
        return 0


# --------------------------------------------------------------------- sincronización
class Sincronizador:
    """Trae información y comportamiento desde MySQL y avisa cuando algo cambió."""

    def __init__(self, al_cambiar=lambda datos: None):
        self.al_cambiar = al_cambiar
        copia = leer_copia()
        self.firma = (copia or {}).get('firma', '')
        self.estado = {'conectado': False, 'error': '', 'ultimo': None, 'documentos': len((copia or {}).get('documentos', [])),
                       'origen': 'copia de MySQL' if copia else 'archivos de la instalación',
                       'reportes_pendientes': pendientes()}
        self._parar = threading.Event()

    def ciclo(self) -> bool:
        """Una pasada. True si la información cambió."""
        cn = _conectar()
        if cn is None:
            self.estado.update(conectado=False, error='sin credenciales MySQL')
            return False
        with cn:
            cur = cn.cursor(dictionary=True)
            try:
                cur.execute(SQL_DOCUMENTOS); documentos = cur.fetchall()
                cur.execute(SQL_COMPORTAMIENTO); comportamiento = {f['clave']: f for f in cur.fetchall()}
                cn.commit()                                  # cierra la lectura antes de enviar reportes
            except Exception as exc:  # noqa: BLE001
                if getattr(exc, 'errno', None) == 1146:          # tabla inexistente
                    self.estado.update(conectado=True, error='faltan las tablas del asistente (asistente_quibar.sql)')
                    return False
                raise
            enviados = enviar_pendientes(cn)
        docs = [{'id': int(d['id_documento']), 'ambito': d['ambito'], 'id_especie': d['id_especie'],
                 'titulo': d['titulo'], 'contenido': d['contenido'] or '', 'fuente': d.get('fuente') or '',
                 'version': int(d['version'])} for d in documentos]
        comp = {k: {'contenido': v['contenido'] or '', 'version': int(v['version'])} for k, v in comportamiento.items()}
        firma = hashlib.sha256(json.dumps([docs, sorted(comp.items())], ensure_ascii=False, sort_keys=True,
                                          default=str).encode('utf-8')).hexdigest()
        self.estado.update(conectado=True, error='', ultimo=time.strftime('%H:%M:%S'), documentos=len(docs),
                           origen='MySQL', reportes_pendientes=pendientes())
        if enviados:
            log.info('%d reportes pendientes enviados a MySQL.', enviados)
        if firma == self.firma:
            return False
        datos = {'firma': firma, 'actualizado': time.strftime('%Y-%m-%d %H:%M:%S'), 'documentos': docs, 'comportamiento': comp}
        _escribir_atomico(CACHE, json.dumps(datos, ensure_ascii=False, indent=1))
        self.firma = firma
        self.al_cambiar(datos)
        return True

    def iniciar(self):
        def trabajo():
            while not self._parar.is_set():
                try:
                    if self.ciclo():
                        log.info('Información del asistente actualizada desde MySQL (%d documentos).', self.estado['documentos'])
                except Exception as exc:  # noqa: BLE001
                    self.estado.update(conectado=False, error=type(exc).__name__, reportes_pendientes=pendientes())
                    log.info('Sin MySQL para el asistente: %s', type(exc).__name__)
                self._parar.wait(INTERVALO_S)
        threading.Thread(target=trabajo, name='base-asistente', daemon=True).start()

    def detener(self):
        self._parar.set()
