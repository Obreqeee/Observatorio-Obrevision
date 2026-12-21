"""ObreVision · cuentas MySQL y credenciales en la Jetson (lo llama instalar.sh como root).

Usa los MISMOS permisos mínimos que preparar_todo.py (se importan de ahí) y el cliente `mysql` como root por
el socket local (auth_socket), con el SQL por la entrada estándar: las claves nunca aparecen en la lista de
procesos ni en el registro.

  python3 bd_jetson.py cuentas --origen DIR --app DIR --usuario U [--subred 192.168.1.%] [--admin-red]
      Entrada estándar: línea 1 = PIN de salida (vacío = conservar el actual), línea 2 = clave de ObreGestor
      por red (vacía = no tocar la cuenta de red).
      - obrevision_app (panel) y obrevision_ia (visor): claves nuevas al azar en localhost y 127.0.0.1,
        guardadas en el archivo privado 0600 de cada panel (como el usuario U).
      - obregestor_app@'subred' con REQUIRE SSL: la usa ObreGestor desde el PC con Windows.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pwd
import subprocess
import sys
from pathlib import Path


def cargar_preparar_todo(origen: Path):
    spec = importlib.util.spec_from_file_location('preparar_todo_obv', origen / 'preparar_todo.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sql_texto(valor: str) -> str:
    return "'" + valor.replace('\\', '\\\\').replace("'", "''") + "'"


def mysql_root(sql: str) -> tuple[int, str]:
    cmd = ['mysql', '--protocol=socket', '-uroot', '--default-character-set=utf8mb4', '--force', '-N', '-B']
    if os.environ.get('OBV_MYSQL_DEFAULTS'):
        cmd = ['mysql', f'--defaults-extra-file={os.environ["OBV_MYSQL_DEFAULTS"]}', '--protocol=socket',
               '--default-character-set=utf8mb4', '--force', '-N', '-B']
    r = subprocess.run(cmd, input=sql, capture_output=True, text=True)
    return r.returncode, r.stderr


def guardar_perfil(app: Path, carpeta: str, usuario: str, datos: dict) -> str:
    """Guarda el perfil 0600 COMO el usuario del kiosco con el secure_config del propio panel."""
    py = app / carpeta / '.venv' / 'bin' / 'python'
    modulo = 'app.secure_config' if (app / carpeta / 'app' / 'secure_config.py').is_file() else 'secure_config'
    codigo = (
        'import json,sys\n'
        f'from {modulo} import save_profile, load_profile, CredentialError, _path\n'
        'd=json.loads(sys.stdin.read())\n'
        'if d.get("profile")=="interactivo" and not d.get("pin"):\n'
        '    try: d["pin"]=load_profile("interactivo")["pin"]\n'
        '    except Exception: sys.exit(3)\n'
        'p=_path(d["profile"])\n'
        'if p.exists(): p.replace(p.with_name(p.name+".anterior"))\n'
        'save_profile(d["profile"], d)\n'
        'print(d["profile"])\n')
    info = pwd.getpwnam(usuario)
    entorno = {'HOME': info.pw_dir, 'USER': usuario, 'LOGNAME': usuario, 'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8',
               'PYTHONNOUSERSITE': '1'}
    r = subprocess.run(['runuser', '-u', usuario, '--', 'env', '-i', *[f'{k}={v}' for k, v in entorno.items()],
                        str(py), '-c', codigo],
                       input=json.dumps(datos), capture_output=True, text=True, cwd=str(app / carpeta))
    if r.returncode == 3:
        return 'sin_pin'
    if r.returncode != 0:
        ultima = (r.stderr.strip().splitlines() or ['sin detalle'])[-1]
        return 'error: ' + ultima[:200]
    return 'ok'


def cuentas(a) -> int:
    origen, app = Path(a.origen), Path(a.app)
    pt = cargar_preparar_todo(origen)
    base, hosts = pt.BASE, pt.HOSTS
    lineas = sys.stdin.read().split('\n')
    pin = lineas[0].strip() if lineas else ''
    clave_admin = lineas[1] if len(lineas) > 1 else ''
    con_red = bool(a.subred and clave_admin)
    claves = {'interactivo': pt.clave_nueva(), 'vision': pt.clave_nueva()}
    sql = []
    for perfil in ('interactivo', 'vision'):
        c = pt.CUENTAS[perfil]
        u = c['usuario']
        for h in hosts:
            sql.append(f'CREATE USER IF NOT EXISTS {sql_texto(u)}@{sql_texto(h)} IDENTIFIED BY {sql_texto(claves[perfil])};')
            sql.append(f'ALTER USER {sql_texto(u)}@{sql_texto(h)} IDENTIFIED BY {sql_texto(claves[perfil])};')
        if c['rol']:
            sql.append(f"CREATE ROLE IF NOT EXISTS '{c['rol']}';")
            for permiso in pt.PERMISOS[c['rol']]:
                sql.append(f"GRANT {permiso.format(b=base)} TO '{c['rol']}';")
            for h in hosts:
                sql.append(f"GRANT '{c['rol']}' TO {sql_texto(u)}@{sql_texto(h)};")
                sql.append(f"SET DEFAULT ROLE '{c['rol']}' TO {sql_texto(u)}@{sql_texto(h)};")
        else:
            for permiso in pt.PERMISOS[u]:
                for h in hosts:
                    sql.append(f'GRANT {permiso.format(b=base)} TO {sql_texto(u)}@{sql_texto(h)};')
    if con_red:
        c = pt.CUENTAS['admin']
        u, h = c['usuario'], a.subred
        sql.append(f'CREATE USER IF NOT EXISTS {sql_texto(u)}@{sql_texto(h)} IDENTIFIED BY {sql_texto(clave_admin)} REQUIRE SSL;')
        sql.append(f'ALTER USER {sql_texto(u)}@{sql_texto(h)} IDENTIFIED BY {sql_texto(clave_admin)} REQUIRE SSL;')
        sql.append(f"CREATE ROLE IF NOT EXISTS '{c['rol']}';")
        for permiso in pt.PERMISOS[c['rol']]:
            sql.append(f"GRANT {permiso.format(b=base)} TO '{c['rol']}';")
        sql.append(f"GRANT '{c['rol']}' TO {sql_texto(u)}@{sql_texto(h)};")
        sql.append(f"SET DEFAULT ROLE '{c['rol']}' TO {sql_texto(u)}@{sql_texto(h)};")
    sql.append('FLUSH PRIVILEGES;')
    codigo, errores = mysql_root('\n'.join(sql) + '\n')
    del clave_admin
    n_err = sum(1 for linea in errores.splitlines() if linea.startswith('ERROR'))
    if n_err:
        # Solo el código de error, sin el texto de la sentencia (podría contener una clave).
        codigos = sorted({linea.split(':')[0] for linea in errores.splitlines() if linea.startswith('ERROR')})
        print(f'AVISO cuentas: {n_err} sentencia(s) con error ({", ".join(codigos)[:120]})')
    else:
        print('OK cuentas: obrevision_app y obrevision_ia' +
              (f', obregestor_app@{a.subred} (TLS obligatorio)' if con_red else ''))
    resultado = 0
    for perfil, carpeta in (('interactivo', 'panel_interactivo'), ('vision', 'panel_vision_artificial')):
        if not (app / carpeta).is_dir():
            continue
        datos = {'profile': perfil, 'host': '127.0.0.1', 'port': a.puerto, 'database': base,
                 'user': pt.CUENTAS[perfil]['usuario'], 'password': claves[perfil]}
        if perfil == 'interactivo':
            datos['pin'] = pin
        estado = guardar_perfil(app, carpeta, a.usuario, datos)
        if estado == 'ok':
            print(f'OK credenciales: {perfil} (archivo 0600 de {a.usuario})')
        elif estado == 'sin_pin':
            print(f'ERROR credenciales: {perfil} necesita un PIN (no había uno guardado)')
            resultado = 1
        else:
            print(f'ERROR credenciales: {perfil}: {estado}')
            resultado = 1
    claves.clear()
    return resultado


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='orden', required=True)
    c = sub.add_parser('cuentas')
    c.add_argument('--origen', required=True)
    c.add_argument('--app', required=True)
    c.add_argument('--usuario', required=True)
    c.add_argument('--puerto', type=int, default=3306)
    c.add_argument('--subred', default='')
    a = ap.parse_args()
    if a.orden == 'cuentas':
        return cuentas(a)
    return 2


if __name__ == '__main__':
    sys.exit(main())
