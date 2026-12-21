"""ObreVision · Preparar todo: MySQL + credenciales de los 3 paneles + asistente Quibar.

Se ejecuta con PREPARAR_TODO.bat, en ESTE equipo y con la MISMA cuenta de Windows que abre los paneles
(las credenciales quedan protegidas por Windows, DPAPI, y solo esa cuenta puede leerlas).

Qué hace, en orden:
  1. Pide la clave de root de MySQL (oculta; no se guarda en ningún lado).
  2. Revisa que exista la base obrevision_db.
  3. Crea o actualiza las 3 cuentas de aplicación con claves nuevas al azar y sus permisos mínimos:
       obrevision_app  (panel interactivo y asistente Quibar)
       obregestor_app  (ObreGestor)
       obrevision_ia   (detector de visión)
  4. Crea las tablas del asistente Quibar (panel_admin/database/asistente_quibar.sql).
  5. (Opcional) Saca de MySQL las imágenes antiguas guardadas como BLOB: primero las deja como archivo en
     panel_interactivo/contenido y solo después vacía el BLOB.
  6. Guarda las credenciales de cada panel protegidas por Windows y el PIN de salida del panel.
  7. Prueba cada cuenta y muestra un resumen.

Nunca imprime ni guarda claves en texto. Se puede ejecutar de nuevo: genera claves nuevas y las vuelve a guardar.
"""
from __future__ import annotations

import getpass
import hashlib
import importlib.util
import os
import secrets
import string
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PANEL = RAIZ / 'panel_interactivo'
ADMIN = RAIZ / 'panel_admin'
VISION = RAIZ / 'panel_vision_artificial'
ASISTENTE = RAIZ / 'panel_asistente_quibar'
CONTENIDO = PANEL / 'contenido'
SQL_ASISTENTE = ADMIN / 'database' / 'asistente_quibar.sql'
# Cambios de estructura que pide el código actual (repetibles: no hacen nada si ya están aplicados).
ACTUALIZACIONES = [ADMIN / 'database' / 'actualizar_especies.sql',
                   ADMIN / 'database' / 'asistente_modo_ciego.sql']     # 4.º apartado de Quibar: modo para personas ciegas
BASE = 'obrevision_db'
HOSTS = ('localhost', '127.0.0.1')
REGISTRO = RAIZ / 'preparar_todo.log'
BD_PRUEBA = RAIZ / 'base_datos' / 'obrevision_db_prueba.sql'


def _respaldo_mas_nuevo() -> Path:
    """Base que se importa si obrevision_db no existe. Primero un respaldo propio del centro (el bd*.sql más
    reciente de esta carpeta, que no se sube al repositorio); si no hay, la base de prueba del repositorio
    (base_datos/obrevision_db_prueba.sql: catálogo completo y usuarios de prueba, sin cuentas reales)."""
    candidatos = sorted(RAIZ.glob('bd*.sql'), key=lambda p: p.stat().st_mtime)
    return candidatos[-1] if candidatos else BD_PRUEBA


def _carpeta_temporal() -> str | None:
    """Carpeta temporal sin tildes ni eñes. La de Windows (C:\\Users\\<usuario>\\AppData\\Local\\Temp) puede tenerlas
    y el cliente mysql.exe no siempre abre esas rutas. Si la instalación misma tiene tildes, se usa la normal."""
    tmp = RAIZ / 'runtime' / 'tmp'
    if not str(tmp).isascii():
        return None
    try:
        tmp.mkdir(parents=True, exist_ok=True)
        return str(tmp)
    except OSError:
        return None


RESPALDO = _respaldo_mas_nuevo()

CUENTAS = {
    'interactivo': {'usuario': 'obrevision_app', 'rol': 'rol_obrevision_interactivo', 'carpeta': PANEL,
                    'config': PANEL / 'app' / 'secure_config.py'},
    'admin': {'usuario': 'obregestor_app', 'rol': 'rol_obrevision_admin', 'carpeta': ADMIN,
              'config': ADMIN / 'app' / 'secure_config.py'},
    'vision': {'usuario': 'obrevision_ia', 'rol': None, 'carpeta': VISION,
               'config': VISION / 'secure_config.py'},
}

PERMISOS = {
    'rol_obrevision_interactivo': [
        'SELECT ON {b}.categorias_aves', 'SELECT ON {b}.especies', 'SELECT ON {b}.imagenes_especies',
        'SELECT ON {b}.recursos_interactivos', 'SELECT ON {b}.avistamientos_recientes',
        'SELECT ON {b}.minijuegos_config', 'SELECT ON {b}.contenidos_minijuego', 'SELECT ON {b}.preguntas_quiz',
        'SELECT ON {b}.dispositivos', 'SELECT ON {b}.transferencias_recursos',
        'SELECT ON {b}.transferencias_contenido', 'SELECT ON {b}.transferencias_destinos',
        'INSERT ON {b}.eventos_interaccion', 'INSERT ON {b}.telemetria_sistemas', 'INSERT ON {b}.dispositivos',
        'UPDATE (estado,intentos,token_proceso,reserva_hasta,ultimo_intento_en,recibido_en,confirmado_en,ultimo_error) '
        'ON {b}.transferencias_destinos',
    ],
    'rol_obrevision_admin': ['SELECT, INSERT, UPDATE, DELETE ON {b}.*'],
    'obrevision_ia': [
        'SELECT ON {b}.especies', 'SELECT ON {b}.imagenes_especies', 'SELECT, INSERT ON {b}.dispositivos',
        'SELECT, INSERT ON {b}.avistamientos', 'SELECT, INSERT ON {b}.avistamientos_recientes',
        'INSERT ON {b}.eventos_interaccion', 'SELECT, INSERT, UPDATE ON {b}.sesiones_ia',
        'INSERT ON {b}.metricas_rendimiento_ia',
    ],
}

PIN_DEBILES = ('123456', '12345678', '123456789', '987654', '654321')
EXT = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp'}
avisos: list[str] = []


# ------------------------------------------------------------------------------------------- utilidades
def log(texto: str) -> None:
    try:
        with REGISTRO.open('a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + texto + '\n')
    except OSError:
        pass


SOLO_BD = '--solo-bd' in sys.argv          # ACTUALIZAR_BD.bat: solo estructura, asistente e imágenes
TOTAL = 5 if SOLO_BD else 8
_paso = [0]


def paso(texto: str) -> None:
    _paso[0] += 1
    print(f'\n[{_paso[0]}/{TOTAL}] {texto}')
    log(f'PASO {_paso[0]}: {texto}')


def ok(texto: str) -> None:
    print('   OK  ' + texto)
    log('OK ' + texto)


def aviso(texto: str) -> None:
    print('   !!  ' + texto)
    log('AVISO ' + texto)
    avisos.append(texto)


def detener(texto: str) -> None:
    print('\nNO SE PUDO TERMINAR: ' + texto)
    log('ERROR ' + texto)
    input('\nPresiona Enter para cerrar...')
    sys.exit(1)


def preguntar(texto: str, defecto: str) -> str:
    return input(f'   {texto} [{defecto}]: ').strip() or defecto


def oculto(texto: str) -> str:
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            return getpass.getpass('   ' + texto)
        except getpass.GetPassWarning:
            detener('esta consola no puede ocultar lo que escribes. Abre PREPARAR_TODO.bat con doble clic.')


def si_no(texto: str, defecto: bool = True) -> bool:
    r = input(f'   {texto} [{"S/n" if defecto else "s/N"}]: ').strip().lower()
    return defecto if not r else r in ('s', 'si', 'sí', 'y', 'yes')


def clave_nueva() -> str:
    """24 caracteres con mayúscula, minúscula, número y símbolo (cumple validate_password MEDIUM)."""
    simbolos = '-_.!@#%+='
    todos = string.ascii_letters + string.digits + simbolos
    while True:
        c = ''.join(secrets.choice(todos) for _ in range(24))
        if (any(x.islower() for x in c) and any(x.isupper() for x in c) and any(x.isdigit() for x in c)
                and any(x in simbolos for x in c)):
            return c


def cargar_config(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dividir_sql(texto: str) -> list[str]:
    """Separa un archivo .sql en sentencias respetando comillas y comentarios."""
    sentencias, actual, i, n = [], [], 0, len(texto)
    comilla = None
    while i < n:
        c = texto[i]
        if comilla:
            actual.append(c)
            if c == '\\' and comilla in "'\"" and i + 1 < n:
                actual.append(texto[i + 1]); i += 2; continue
            if c == comilla:
                if i + 1 < n and texto[i + 1] == comilla:
                    actual.append(texto[i + 1]); i += 2; continue
                comilla = None
            i += 1; continue
        if c in "'\"`":
            comilla = c; actual.append(c); i += 1; continue
        if c == '-' and texto.startswith('--', i) and (i + 2 >= n or texto[i + 2] in ' \t\r\n'):
            fin = texto.find('\n', i); i = n if fin < 0 else fin + 1; actual.append('\n'); continue
        if c == '#':
            fin = texto.find('\n', i); i = n if fin < 0 else fin + 1; actual.append('\n'); continue
        if c == '/' and texto.startswith('/*', i) and not texto.startswith('/*!', i):
            fin = texto.find('*/', i + 2); i = n if fin < 0 else fin + 2; actual.append(' '); continue
        if c == ';':
            s = ''.join(actual).strip()
            if s:
                sentencias.append(s)
            actual = []; i += 1; continue
        actual.append(c); i += 1
    s = ''.join(actual).strip()
    if s:
        sentencias.append(s)
    return sentencias


# -------------------------------------------------------------------------------------------- programa
def main() -> None:
    print('=' * 78)
    print(' ObreVision · ' + ('Actualizar la base de datos' if SOLO_BD else 'Preparar todo (MySQL, credenciales y asistente Quibar)'))
    print('=' * 78)
    print(' Usa la misma cuenta de Windows con la que vas a abrir los paneles.')
    print(' Nada de lo que escribas se muestra ni se guarda en texto.')
    log('---- inicio ----')

    faltan = [p.name for p in (PANEL, ADMIN, VISION) if not p.is_dir()]
    if faltan:
        detener('faltan carpetas junto a este archivo: ' + ', '.join(faltan))
    if not SQL_ASISTENTE.is_file():
        detener('falta panel_admin\\database\\asistente_quibar.sql')
    try:
        import mysql.connector
    except ImportError:
        detener('falta mysql-connector en el entorno de panel_interactivo (.venv).')

    # ---------------------------------------------------------------------------------------------- 1
    paso('Datos de MySQL')
    host = preguntar('Servidor MySQL', 'localhost')
    puerto = int(preguntar('Puerto', '3306'))
    root = preguntar('Usuario administrador de MySQL', 'root')
    clave_root = oculto(f'Contraseña de {root} (oculta): ')
    pin = ''
    if not SOLO_BD:
        print('   PIN para salir del modo kiosco del panel (6 a 12 números). Sin conexión con MySQL')
        print('   también sirve 123456, como pediste.')
    while not SOLO_BD:
        pin = oculto('PIN de salida (oculto): ')
        if not (pin.isascii() and pin.isdigit() and 6 <= len(pin) <= 12):
            print('   El PIN debe tener de 6 a 12 números.'); continue
        if len(set(pin)) < 3 or pin in PIN_DEBILES:
            print('   Elige un PIN menos predecible (no 123456, 654321, etc.).'); continue
        if pin != oculto('Repite el PIN: '):
            print('   No coinciden. Otra vez.'); continue
        break

    try:
        cn = mysql.connector.connect(host=host, port=puerto, user=root, password=clave_root,
                                     connection_timeout=8, use_pure=True, autocommit=True)
    except Exception as exc:  # noqa: BLE001
        msg = str(getattr(exc, 'msg', '') or exc.__class__.__name__)
        detener(f'no pude entrar a MySQL como {root}. ¿Está encendido el servicio MySQL80 y la clave es correcta? ({msg})')
    cur = cn.cursor()
    ok(f'Conectado a MySQL {getattr(cn, "server_info", "") or ""} como {root}.')

    # ---------------------------------------------------------------------------------------------- 2
    paso('Base de datos obrevision_db')
    cur.execute('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (BASE,))
    if not cur.fetchone()[0] and RESPALDO.is_file() and cliente_mysql():
        print(f'   No existe la base {BASE}. Está el respaldo {RESPALDO.name} en esta carpeta.')
        if si_no(f'¿Importarlo ahora en MySQL ({host})?', True):
            importar_respaldo(host, puerto, root, clave_root)
            cur.execute('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (BASE,))
            if cur.fetchone()[0]:
                ok(f'{RESPALDO.name} importado.')
                desactivar_dispositivos_de_otro_equipo(cur)
        cur.execute('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (BASE,))
    else:
        cur.execute('SELECT COUNT(*) FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (BASE,))
    del clave_root
    if not cur.fetchone()[0]:
        detener('no existe la base obrevision_db. Impórtala primero en MySQL Workbench: Server > Data Import > '
                f'"Import from Self-Contained File" > {RESPALDO} > Start Import. '
                'Luego vuelve a ejecutar PREPARAR_TODO.bat.')
    cur.execute('SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s', (BASE,))
    tablas = cur.fetchone()[0]
    cur.execute(f'SELECT COUNT(*) FROM {BASE}.especies')
    ok(f'obrevision_db existe: {tablas} tablas, {cur.fetchone()[0]} especies.')
    try:
        cur.execute('SELECT @@event_scheduler')
        if str(cur.fetchone()[0]).upper() != 'ON':
            cur.execute('SET PERSIST event_scheduler = ON')
            ok('Programador de eventos activado (borra los avistamientos de más de 24 h).')
        cur.execute("SELECT COUNT(*) FROM information_schema.EVENTS WHERE EVENT_SCHEMA=%s", (BASE,))
        ok(f'Eventos automáticos en la base: {cur.fetchone()[0]}.')
    except Exception as exc:  # noqa: BLE001
        aviso(f'No pude revisar el programador de eventos ({exc.__class__.__name__}).')

    # -------------------------------------------------------------------------------------- estructura
    paso('Actualizaciones de la estructura de la base')
    print('   (Conviene tener cerrados el panel y ObreGestor mientras corre este paso.)')
    for ruta in ACTUALIZACIONES:
        if not ruta.is_file():
            aviso(f'falta {ruta.name}; se omite.'); continue
        hechas, total = ejecutar_sql(cur, ruta)
        ok(f'{ruta.name}: {hechas}/{total} sentencias.')
    cur.execute(f'USE {BASE}')
    cur.execute("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='especies' "
                "AND COLUMN_NAME IN ('participa_minijuegos','foto_minijuego_id','juegos_especie')", (BASE,))
    columnas = cur.fetchone()[0]
    if columnas == 3:
        ok('Especies listas para los minijuegos por especie (3/3 columnas).')
    else:
        aviso(f'Especies: solo {columnas}/3 columnas de minijuegos. Revisa los avisos anteriores.')

    claves = {} if SOLO_BD else crear_cuentas(cur)

    # ---------------------------------------------------------------------------------------------- 4
    paso('Tablas del asistente Quibar')
    hechas, total = ejecutar_sql(cur, SQL_ASISTENTE)
    cur.execute(f'USE {BASE}')
    cur.execute('SELECT (SELECT COUNT(*) FROM asistente_comportamiento),(SELECT COUNT(*) FROM asistente_conocimiento),'
                '(SELECT COUNT(*) FROM asistente_reportes)')
    comp, docs, reps = cur.fetchone()
    ok(f'{hechas}/{total} sentencias. Comportamiento: {comp}, información: {docs}, '
       f'reportes: {reps}.')

    # ---------------------------------------------------------------------------------------------- 5
    paso('Imágenes antiguas guardadas dentro de MySQL')
    cur.execute('SELECT COUNT(*), COALESCE(SUM(LENGTH(imagen_blob)),0) FROM imagenes_especies WHERE LENGTH(imagen_blob)>0')
    n_blob, peso = cur.fetchone()
    if not n_blob:
        ok('No quedan imágenes dentro de MySQL: todas están como archivo.')
    else:
        print(f'   Hay {n_blob} imágenes ({peso / 1048576:.1f} MB) guardadas dentro de MySQL (formato antiguo).')
        print('   Se guardan como archivo en panel_interactivo\\contenido y después se vacían en MySQL.')
        print('   Si un archivo no coincide byte a byte, esa imagen NO se toca.')
        if si_no('¿Sacarlas de MySQL?', True):
            sacar_blobs(cn)
        else:
            ok('Se dejaron como estaban.')

    if not SOLO_BD:
        guardar_credenciales(claves, host, puerto, pin)
        probar_paneles()

    cur.execute('SELECT rol, COUNT(*) FROM usuarios WHERE activo=1 AND eliminado=0 GROUP BY rol')
    roles = {r: n for r, n in cur.fetchall()}
    cn.close()

    print('\n' + '=' * 78)
    if avisos:
        print(f' Terminado con {len(avisos)} aviso(s). Revisa las líneas marcadas con !! (también en preparar_todo.log).')
    else:
        print(' Todo listo.')
    print(f' Cuentas para entrar a ObreGestor: {roles.get("obregestor_admin", 0)} Desarrollador, '
          f'{roles.get("admin", 0)} Guía (son las mismas de antes).')
    print(' Ahora abre: panel_interactivo\\ABRIR_OBREVISION.bat y panel_admin\\ABRIR_OBREGESTOR.bat')
    if SOLO_BD:
        print(' (Solo se actualizó la base: las credenciales y el PIN no cambiaron.)')
    print('=' * 78)
    log('---- fin ---- avisos=%d' % len(avisos))
    input('\nPresiona Enter para cerrar...')


def cliente_mysql() -> str | None:
    """mysql.exe (Windows) o mysql (Linux): hace falta para importar el respaldo, que trae eventos con DELIMITER."""
    import glob
    import shutil
    encontrado = shutil.which('mysql')
    if encontrado:
        return encontrado
    for patron in (r'C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe',
                   r'C:\Program Files (x86)\MySQL\MySQL Server *\bin\mysql.exe'):
        candidatos = sorted(glob.glob(patron))
        if candidatos:
            return candidatos[-1]
    return None


def importar_respaldo(host: str, puerto: int, root: str, clave_root: str) -> None:
    """Importa el respaldo (bd*.sql) con el cliente mysql. La clave va en un archivo temporal privado que se borra
    al terminar (nunca en la línea de comandos ni en el registro)."""
    import subprocess
    exe = cliente_mysql()
    print(f'   Importando {RESPALDO.name} ({RESPALDO.stat().st_size / 1048576:.1f} MB); puede tardar un par de minutos...')
    fd, opciones = tempfile.mkstemp(prefix='obv-', suffix='.cnf', dir=_carpeta_temporal())
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            clave = clave_root.replace('\\', '\\\\').replace('"', '\\"')
            f.write(f'[client]\nuser="{root}"\npassword="{clave}"\nhost="{host}"\nport={int(puerto)}\n')
        with RESPALDO.open('rb') as entrada:
            proc = subprocess.run([exe, f'--defaults-extra-file={opciones}', '--default-character-set=utf8mb4'],
                                  stdin=entrada, capture_output=True, timeout=1800)
        if proc.returncode != 0:
            detalle = proc.stderr.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['sin detalle']
            aviso(f'La importación terminó con error: {detalle[0][:160]}')
    finally:
        try:
            os.remove(opciones)
        except OSError:
            pass


def desactivar_dispositivos_de_otro_equipo(cur) -> None:
    """El respaldo trae los paneles registrados en el equipo donde se exportó. Si quedan activos, ObreGestor
    espera que reciban cada imagen nueva. Se dejan inactivos (se conserva el historial); los paneles de este
    equipo se registran solos al abrirse."""
    try:
        cur.execute(f'UPDATE {BASE}.dispositivos SET activo=0 WHERE activo=1')
        ok(f'{cur.rowcount} dispositivo(s) del equipo de origen quedaron inactivos; los de este equipo se registran al abrir.')
    except Exception as exc:  # noqa: BLE001
        aviso(f'No pude desactivar los dispositivos de origen ({getattr(exc, "msg", exc.__class__.__name__)}).')


def ejecutar_sql(cur, ruta: Path) -> tuple[int, int]:
    """Ejecuta un archivo .sql completo; cada error queda como aviso y se sigue con la siguiente sentencia."""
    sentencias = dividir_sql(ruta.read_text(encoding='utf-8'))
    hechas = 0
    for s in sentencias:
        try:
            cur.execute(s)
            if cur.with_rows:
                cur.fetchall()
            hechas += 1
        except Exception as exc:  # noqa: BLE001
            aviso(f'{ruta.name}: {getattr(exc, "msg", exc.__class__.__name__)} en: {" ".join(s.split())[:70]}…')
    return hechas, len(sentencias)


def crear_cuentas(cur) -> dict:
    paso('Cuentas de aplicación y permisos (claves nuevas al azar)')
    claves = {perfil: clave_nueva() for perfil in CUENTAS}
    for perfil, c in CUENTAS.items():
        u = c['usuario']
        for h in HOSTS:
            cur.execute('CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s', (u, h, claves[perfil]))
            cur.execute('ALTER USER %s@%s IDENTIFIED BY %s', (u, h, claves[perfil]))
        if c['rol']:
            cur.execute(f"CREATE ROLE IF NOT EXISTS '{c['rol']}'")
        destino = f"'{c['rol']}'" if c['rol'] else None
        fallidos = 0
        for permiso in PERMISOS[c['rol'] or u]:
            objetivos = [destino] if destino else [f"'{u}'@'{h}'" for h in HOSTS]
            for obj in objetivos:
                try:
                    cur.execute(f'GRANT {permiso.format(b=BASE)} TO {obj}')
                except Exception as exc:  # noqa: BLE001
                    fallidos += 1
                    aviso(f'{u}: no se pudo dar "{permiso.format(b=BASE)}" ({getattr(exc, "msg", exc.__class__.__name__)})')
        if c['rol']:
            for h in HOSTS:
                cur.execute(f"GRANT '{c['rol']}' TO %s@%s", (u, h))
                cur.execute(f"SET DEFAULT ROLE '{c['rol']}' TO %s@%s", (u, h))
        ok(f'{u}: cuenta lista' + (f' ({fallidos} permisos con aviso)' if fallidos else '') + '.')
    return claves


def guardar_credenciales(claves: dict, host: str, puerto: int, pin: str) -> None:
    paso('Guardar credenciales protegidas por Windows')
    for perfil, c in CUENTAS.items():
        try:
            mod = cargar_config(c['config'], f'obv_cfg_{perfil}')
            carpeta = str(c['carpeta'].resolve())
            # El perfil anterior (creado en otra instalación) se aparta con extensión .anterior. También se
            # apartan otros perfiles de ESTA carpeta que ya no se puedan leer, porque bloquearían el guardado.
            for otro in CUENTAS:
                try:
                    ruta = mod._path(otro)
                except Exception:  # noqa: BLE001
                    continue
                if not ruta.exists() or not str(ruta.resolve()).startswith(carpeta):
                    continue
                legible = True
                if otro != perfil:
                    try:
                        mod.load_profile(otro)
                    except Exception:  # noqa: BLE001
                        legible = False
                if otro == perfil or not legible:
                    ruta.replace(ruta.with_name(ruta.name + '.anterior'))
            datos = {'profile': perfil, 'host': host, 'port': puerto, 'database': BASE,
                     'user': c['usuario'], 'password': claves[perfil]}
            if perfil == 'interactivo':
                datos['pin'] = pin
            mod.save_profile(perfil, datos)
            ok(f'{perfil}: guardado en {c["carpeta"].name}.')
        except Exception as exc:  # noqa: BLE001
            aviso(f'{perfil}: no se pudo guardar ({exc})')
    claves.clear()


def probar_paneles() -> None:
    import mysql.connector
    paso('Prueba de cada panel con su propia cuenta')
    pruebas = {
        'interactivo': ['SELECT COUNT(*) FROM especies', 'SELECT COUNT(*) FROM asistente_conocimiento WHERE activo=1'],
        'admin': ['SELECT COUNT(*) FROM especies', 'SELECT COUNT(*) FROM asistente_reportes',
                  "SELECT COUNT(*) FROM usuarios WHERE activo=1 AND eliminado=0"],
        'vision': ['SELECT COUNT(*) FROM especies'],
    }
    nombres = {'interactivo': 'Panel interactivo + Quibar', 'admin': 'ObreGestor', 'vision': 'Detector de visión'}
    for perfil, consultas in pruebas.items():
        try:
            mod = cargar_config(CUENTAS[perfil]['config'], f'obv_prueba_{perfil}')
            ajustes = mod.mysql_settings(perfil)
            with mysql.connector.connect(**ajustes, connection_timeout=6, use_pure=True) as c2:
                k = c2.cursor()
                res = []
                for q in consultas:
                    k.execute(q); res.append(str(k.fetchone()[0]))
            ok(f'{nombres[perfil]}: conecta ({" / ".join(res)}).')
        except Exception as exc:  # noqa: BLE001
            aviso(f'{nombres[perfil]}: NO conecta ({getattr(exc, "msg", exc)})')


def sacar_blobs(cn) -> None:
    cur = cn.cursor(dictionary=True)
    cur.execute('SELECT id_imagen, id_especie, tipo_imagen, sexo, version_recurso, tipo_mime, ruta_relativa, sha256 '
                'FROM imagenes_especies WHERE LENGTH(imagen_blob)>0 ORDER BY id_imagen')
    filas = cur.fetchall()
    movidas = escritas = saltadas = 0
    base = CONTENIDO.resolve()
    for f in filas:
        cur.execute('SELECT imagen_blob FROM imagenes_especies WHERE id_imagen=%s', (f['id_imagen'],))
        datos = bytes(cur.fetchone()['imagen_blob'])
        digest = hashlib.sha256(datos).hexdigest()
        mime = f['tipo_mime']
        if f['sha256'] and f['sha256'].lower() != digest:
            saltadas += 1; aviso(f'imagen {f["id_imagen"]}: el BLOB no coincide con su sha256 registrado; no se toca.'); continue
        if mime not in EXT:
            saltadas += 1; aviso(f'imagen {f["id_imagen"]}: formato {mime} no admitido; no se toca.'); continue
        rel = f['ruta_relativa']
        if not rel:
            sub = 'iconos' if f['tipo_imagen'] == 'icono' else 'imagenes/' + (f['sexo'] or 'no_especificado')
            rel = f'especies/{int(f["id_especie"])}/{sub}/{int(f["id_imagen"])}-v{int(f["version_recurso"])}-{digest[:16]}{EXT[mime]}'
        destino = (CONTENIDO / rel).resolve()
        if not destino.is_relative_to(base):
            saltadas += 1; aviso(f'imagen {f["id_imagen"]}: ruta fuera de contenido; no se toca.'); continue
        if destino.exists():
            if hashlib.sha256(destino.read_bytes()).hexdigest() != digest:
                saltadas += 1; aviso(f'imagen {f["id_imagen"]}: ya hay otro archivo en {rel}; no se toca.'); continue
        else:
            destino.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix='.tmp-')
            with os.fdopen(fd, 'wb') as out:
                out.write(datos); out.flush(); os.fsync(out.fileno())
            os.replace(tmp, destino)
            escritas += 1
        if hashlib.sha256(destino.read_bytes()).hexdigest() != digest:
            saltadas += 1; aviso(f'imagen {f["id_imagen"]}: no se pudo verificar el archivo; no se toca.'); continue
        cur.execute('UPDATE imagenes_especies SET ruta_relativa=COALESCE(ruta_relativa,%s), sha256=COALESCE(sha256,%s), '
                    'tamano_bytes=COALESCE(tamano_bytes,%s), imagen_blob=%s WHERE id_imagen=%s AND version_recurso=%s',
                    (rel, digest, len(datos), b'', f['id_imagen'], f['version_recurso']))
        movidas += 1
    ok(f'{movidas} imágenes quedaron solo como archivo ({escritas} archivos nuevos escritos), {saltadas} sin tocar.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nCancelado.')
        sys.exit(1)
