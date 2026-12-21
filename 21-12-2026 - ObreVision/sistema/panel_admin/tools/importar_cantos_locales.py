"""Registra en MySQL los cantos de aves que existen solo como archivo local.

La versión V12 de ObreVision trae cantos en panel_interactivo/contenido/especies/<id>/audios/canto/.
Este script los publica con el mismo servicio que usa ObreGestor (recursos_interactivos_service.guardar),
así quedan en la tabla recursos_interactivos con ruta, sha256 y auditoría, y el panel interactivo los
recibe al sincronizar. No guarda audio dentro de MySQL (solo la ruta y los metadatos).

Uso (desde la carpeta panel_admin):
    IMPORTAR_CANTOS_LOCALES.bat            -> importa
    IMPORTAR_CANTOS_LOCALES.bat simular    -> solo muestra lo que haría

Es idempotente: si una especie ya tiene un canto activo en MySQL, se omite.
Pide usuario y contraseña de una cuenta ObreGestor (Desarrollador o Guía); la contraseña no se muestra
ni se guarda.
"""
from __future__ import annotations

import base64
import getpass
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

from app.media_v3 import ROOT  # noqa: E402  (panel_interactivo/contenido)

MIMES = {'.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.ogg': 'audio/ogg'}
MAX_BYTES = 2_900_000


def buscar_cantos():
    """Devuelve {id_especie: Path} con un archivo de canto por especie (prioriza local-<id>.*)."""
    encontrados = {}
    carpeta = ROOT / 'especies'
    if not carpeta.is_dir():
        return encontrados
    for especie in sorted(carpeta.iterdir(), key=lambda p: (len(p.name), p.name)):
        if not especie.is_dir() or not especie.name.isdigit():
            continue
        canto = especie / 'audios' / 'canto'
        if not canto.is_dir():
            continue
        archivos = sorted(p for p in canto.iterdir() if p.is_file() and p.suffix.lower() in MIMES)
        if not archivos:
            continue
        preferido = next((p for p in archivos if p.stem == f'local-{especie.name}'), archivos[0])
        encontrados[int(especie.name)] = preferido
    return encontrados


def especies_con_canto_activo(con):
    cur = con.cursor()
    try:
        cur.execute("SELECT DISTINCT id_especie FROM recursos_interactivos "
                    "WHERE tipo='audio_especie' AND activo=1 AND id_especie IS NOT NULL "
                    "AND (clave IS NULL OR clave NOT LIKE 'audio_voz:%%')")
        return {int(r[0]) for r in cur.fetchall()}
    finally:
        cur.close()


def especies_existentes(con):
    cur = con.cursor()
    try:
        cur.execute('SELECT id_especie, nombre_comun FROM especies')
        return {int(r[0]): str(r[1] or '') for r in cur.fetchall()}
    finally:
        cur.close()


def main(argv):
    simular = any(a.lower() in ('simular', '--simular', '--dry-run') for a in argv)
    from app.database.db_connection import get_connection
    cantos = buscar_cantos()
    print(f'Carpeta de contenido: {ROOT}')
    print(f'Cantos locales encontrados: {len(cantos)}')
    if not cantos:
        return 0
    try:
        con = get_connection()
    except RuntimeError as exc:
        print('ERROR:', exc)
        return 2
    if con is None:
        print('ERROR: MySQL no está disponible.')
        return 2
    try:
        try:
            nombres = especies_existentes(con)
        except Exception:
            nombres = None
        if nombres is None:
            cur = con.cursor()
            try:
                cur.execute('SELECT id_especie FROM especies')
                nombres = {int(r[0]): '' for r in cur.fetchall()}
            finally:
                cur.close()
        ya = especies_con_canto_activo(con)
    finally:
        con.close()

    pendientes = []
    for especie, ruta in sorted(cantos.items()):
        etiqueta = f'especie {especie}' + (f' ({nombres.get(especie)})' if nombres.get(especie) else '')
        if especie not in nombres:
            print(f'  - {etiqueta}: no existe en MySQL, se omite.')
        elif especie in ya:
            print(f'  = {etiqueta}: ya tiene canto activo en MySQL, se omite.')
        elif ruta.stat().st_size > MAX_BYTES:
            print(f'  ! {etiqueta}: {ruta.name} supera 2,9 MB, se omite.')
        else:
            print(f'  + {etiqueta}: {ruta.relative_to(ROOT).as_posix()}')
            pendientes.append((especie, ruta))
    if not pendientes:
        print('No hay cantos pendientes de registrar.')
        return 0
    if simular:
        print(f'Simulación: se registrarían {len(pendientes)} cantos. No se cambió nada.')
        return 0

    from app.services import auth_service, recursos_interactivos_service, sesion_service
    print()
    print('Ingresa una cuenta de ObreGestor para firmar los cambios (queda en la auditoría).')
    usuario = input('Usuario: ').strip()
    clave = getpass.getpass('Contraseña (no se muestra): ')
    res = auth_service.autenticar(usuario, clave)
    del clave
    if not res.get('ok') or res.get('requiere_cambio'):
        print('ERROR:', res.get('mensaje') or 'No fue posible autenticar.',
              '(si la contraseña es temporal, cámbiala primero en ObreGestor)' if res.get('requiere_cambio') else '')
        return 3
    actor = res['user']
    if str(actor.get('rol') or '').lower() not in ('admin', 'obregestor_admin'):
        print('ERROR: la cuenta no tiene permiso para publicar recursos.')
        return 3
    sesion_service.iniciar(actor)
    ok = fallos = 0
    try:
        for especie, ruta in pendientes:
            datos = ruta.read_bytes()
            try:
                r = recursos_interactivos_service.guardar(actor, {
                    'tipo': 'audio_canto',
                    'id_especie': especie,
                    'mime': MIMES[ruta.suffix.lower()],
                    'base64': base64.b64encode(datos).decode('ascii'),
                    'nombre_archivo': ruta.name,
                    'titulo': f'Canto especie {especie}',
                })
                ok += 1
                print(f'  OK especie {especie}: {r.get("mensaje", "publicado")}')
            except Exception as exc:  # se informa y se sigue con las demás
                fallos += 1
                print(f'  ERROR especie {especie}: {type(exc).__name__}: {str(exc)[:200]}')
    finally:
        sesion_service.cerrar()
    print(f'Listo: {ok} registrados, {fallos} con error.')
    print('Abre ObreVision con MySQL conectado para que actualice su copia local (catalogo_local.json).')
    return 0 if fallos == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
