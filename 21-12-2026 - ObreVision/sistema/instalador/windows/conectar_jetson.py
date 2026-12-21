"""Conecta ObreGestor (este PC) a la base de datos MySQL de la Jetson por la red local.

Lo abre "INSTALAR_WINDOWS.bat jetson" con el Python de panel_admin. Necesita:
  - la IP o el nombre que mostró el instalador de la Jetson al terminar;
  - el certificado obrevision-mysql-ca.pem que dejó el instalador de la Jetson (carpeta para_windows);
  - la clave de ObreGestor que se eligió en la Jetson.
La conexión va cifrada y se verifica que el servidor sea realmente la Jetson (TLS con su propia CA).
La clave queda protegida por Windows (DPAPI); no se muestra ni se guarda en texto.
"""
from __future__ import annotations

import getpass
import shutil
import string
import sys
import time
from pathlib import Path

ADMIN = Path.cwd()
RAIZ = ADMIN.parent
sys.path.insert(0, str(ADMIN))
from app import secure_config as sc  # noqa: E402

NOMBRE_CA = 'obrevision-mysql-ca.pem'


def preguntar(texto: str, defecto: str) -> str:
    return input(f'   {texto} [{defecto}]: ').strip().strip('"') or defecto


def buscar_ca() -> str:
    candidatos = [RAIZ / 'instalador' / NOMBRE_CA, RAIZ / NOMBRE_CA, RAIZ / 'para_windows' / NOMBRE_CA,
                  Path.home() / 'Downloads' / NOMBRE_CA, Path.home() / 'Desktop' / NOMBRE_CA]
    for letra in string.ascii_uppercase[3:]:            # pendrives: D:\ ... Z:\
        base = Path(f'{letra}:\\')
        candidatos += [base / NOMBRE_CA, base / 'para_windows' / NOMBRE_CA,
                       base / 'Proyecto de titulo - final conectado' / 'instalador_jetson' / 'para_windows' / NOMBRE_CA]
    for c in candidatos:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            continue
    return ''


def main() -> int:
    print(__doc__)
    try:
        previo = sc.load_profile('admin')
    except sc.CredentialError:
        previo = {}
    host_previo = previo.get('host') if previo.get('host', 'localhost') not in ('localhost', '127.0.0.1') else ''
    host = preguntar('IP o nombre de la Jetson (p. ej. 192.168.1.50 u obrevision-jetson.local)', host_previo or '')
    if not host:
        print('   Falta la IP o el nombre de la Jetson.')
        return 1
    puerto = int(preguntar('Puerto de MySQL', str(previo.get('port', 3306))))
    ca = preguntar('Ruta del certificado ' + NOMBRE_CA, buscar_ca() or previo.get('ssl_ca', ''))
    if not ca or not Path(ca).is_file():
        print(f'   No encuentro {NOMBRE_CA}. Cópialo desde la Jetson (carpeta para_windows del pendrive).')
        return 1
    usuario = preguntar('Usuario MySQL de ObreGestor', previo.get('user', 'obregestor_app'))

    # Copia local del certificado: así ObreGestor sigue funcionando al sacar el pendrive.
    destino_ca = sc.private_dir() / NOMBRE_CA
    destino_ca.parent.mkdir(parents=True, exist_ok=True)
    if Path(ca).resolve() != destino_ca.resolve():
        shutil.copyfile(ca, destino_ca)

    import mysql.connector
    for intento in range(3):
        clave = getpass.getpass('   Clave de ObreGestor elegida en la Jetson (oculta): ')
        datos = {'profile': 'admin', 'host': host, 'port': puerto, 'database': 'obrevision_db', 'user': usuario,
                 'password': clave, 'ssl_ca': str(destino_ca)}
        try:
            sc._validate('admin', datos)
            with mysql.connector.connect(**sc._ajustes(datos), connection_timeout=8, use_pure=True) as cn:
                with cn.cursor() as cur:
                    cur.execute('SELECT COUNT(*) FROM especies')
                    especies = cur.fetchone()[0]
                    cur.execute("SHOW STATUS LIKE 'Ssl_cipher'")
                    cifrado = (cur.fetchone() or ('', ''))[1]
            break
        except sc.CredentialError as exc:
            print(f'   {exc}')
            return 1
        except Exception as exc:  # noqa: BLE001
            texto = str(getattr(exc, 'msg', '') or exc)
            if 'certificate' in texto.lower() or 'hostname' in texto.lower() or 'ssl' in texto.lower():
                print('   El certificado no corresponde a ese nombre o IP. Usa exactamente la IP o el nombre que mostró '
                      'el instalador de la Jetson (si la IP cambió, en la Jetson: sudo obrevision-red).')
                return 1
            if 'Access denied' in texto:
                print(f'   Clave o usuario incorrectos (intento {intento + 1}/3).')
                continue
            print('   No hay conexión con MySQL de la Jetson. Revisa que esté encendida, en la misma red y que el '
                  'instalador haya abierto el puerto 3306 para este PC.')
            return 1
    else:
        return 1

    ruta = sc._path('admin')
    if ruta.exists():                                   # la configuración local anterior no se pierde
        ruta.replace(ruta.with_name(ruta.name + time.strftime('.antes-de-jetson-%Y%m%d-%H%M%S')))
    sc.save_profile('admin', datos)
    del clave, datos
    print(f'\n   Conectado a la Jetson ({especies} especies, cifrado {cifrado or "TLS"}).')
    print('   ObreGestor usará esta base desde ahora. Para volver a MySQL de este PC: INSTALAR_WINDOWS.bat bd')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nCancelado.')
        sys.exit(1)
