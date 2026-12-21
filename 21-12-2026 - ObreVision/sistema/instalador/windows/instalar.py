r"""ObreVision · Instalador para Windows de los 4 sistemas.

Se abre con INSTALAR_WINDOWS.bat (carpeta principal del proyecto). Primero copia el proyecto a C:\ObreVision
(la raíz del disco de Windows, al mismo nivel que "Program Files (x86)") y sigue desde ahí. Usa el Python 3.11
de 64 bits del equipo solo para crear los entornos; cada sistema queda con su propio .venv dentro de su carpeta.
Al volver a ejecutarlo desde la carpeta original, actualiza en C:\ObreVision solo los archivos más nuevos.

  INSTALAR_WINDOWS.bat               instalación o reparación completa (lo que ya está bien no se toca)
  INSTALAR_WINDOWS.bat entornos      solo los entornos de Python y los modelos
  INSTALAR_WINDOWS.bat bd            solo base de datos, cuentas, credenciales y PIN (PREPARAR_TODO)
  INSTALAR_WINDOWS.bat accesos       solo los accesos directos del Escritorio
  INSTALAR_WINDOWS.bat accesos-local solo los accesos de ESTA carpeta, sin copiar ni instalar
  INSTALAR_WINDOWS.bat jetson        conecta ObreGestor a la base de datos de la Jetson (por la red, con TLS)
  INSTALAR_WINDOWS.bat verificar     revisa todo sin cambiar nada
  INSTALAR_WINDOWS.bat ... --cpu     visor y Quibar sin GPU NVIDIA

Nunca muestra ni guarda contraseñas en texto. Registro: instalador_windows.log (sin claves).
Otra carpeta de destino: variable de entorno OBREVISION_DESTINO (p. ej. D:\ObreVision).
"""
from __future__ import annotations

import ctypes
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = Path(os.environ.get('OBREVISION_DESTINO') or (os.environ.get('SystemDrive', 'C:') + '\\ObreVision'))
ICONOS = RAIZ / 'iconos_acceso_rapido'
PANEL = RAIZ / 'panel_interactivo'
ADMIN = RAIZ / 'panel_admin'
VISION = RAIZ / 'panel_vision_artificial'
QUIBAR = RAIZ / 'panel_asistente_quibar'
REGISTRO = RAIZ / 'runtime_instalador' / 'instalador_windows.log'
SIN_VENTANA = 0x08000000

ACCION = next((a for a in sys.argv[1:] if not a.startswith('-')), 'todo').lower()


def carpeta_temporal_sin_tildes() -> None:
    """pip, el cliente mysql.exe y algunas librerías nativas fallan cuando la carpeta temporal de Windows tiene
    tildes, eñes u otros caracteres (C:\\Users\\Sebastián\\AppData\\Local\\Temp). Todo lo que este instalador
    ejecuta usa una carpeta corta dentro de la instalación (no se sube al repositorio)."""
    if not str(DESTINO).isascii():
        return
    tmp = DESTINO / 'runtime_instalador' / 'tmp'
    try:
        tmp.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    os.environ['TEMP'] = os.environ['TMP'] = str(tmp)
    import tempfile
    tempfile.tempdir = None
CPU = '--cpu' in sys.argv
pendientes: list[str] = []


# ------------------------------------------------------------------------------------------- utilidades
def log(texto: str) -> None:
    try:
        REGISTRO.parent.mkdir(parents=True, exist_ok=True)
        with REGISTRO.open('a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + texto + '\n')
    except OSError:
        pass


def titulo(texto: str) -> None:
    print('\n' + '-' * 78 + f'\n {texto}\n' + '-' * 78)
    log('== ' + texto)


def ok(texto: str) -> None:
    print('   OK  ' + texto)
    log('OK ' + texto)


def aviso(texto: str, pendiente: bool = True) -> None:
    print('   !!  ' + texto)
    log('AVISO ' + texto)
    if pendiente:
        pendientes.append(texto)


def info(texto: str) -> None:
    print('       ' + texto)
    log('   ' + texto)


def si_no(texto: str, defecto: bool = True) -> bool:
    r = input(f'   {texto} [{"S/n" if defecto else "s/N"}]: ').strip().lower()
    return defecto if not r else r in ('s', 'si', 'sí', 'y', 'yes')


def ejecutar(cmd: list, cwd: Path | None = None, mostrar: bool = True, env: dict | None = None,
             timeout: int | None = None) -> int:
    """Ejecuta un programa mostrando su salida (pip, descargas). Devuelve el código de salida."""
    log('$ ' + ' '.join(str(c) for c in cmd))
    entorno = dict(os.environ, PYTHONUTF8='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    for clave in ('PYTHONHOME', 'PYTHONPATH'):
        entorno.pop(clave, None)
    if env:
        entorno.update(env)
    try:
        if mostrar:
            return subprocess.call([str(c) for c in cmd], cwd=cwd, env=entorno, timeout=timeout)
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=entorno, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout, creationflags=SIN_VENTANA)
        log(((r.stdout or '') + (r.stderr or ''))[-3000:])
        return r.returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        log(f'fallo al ejecutar: {exc}')
        return 1


def py_venv(carpeta: Path, ventana: bool = False) -> Path:
    return carpeta / '.venv' / 'Scripts' / ('pythonw.exe' if ventana else 'python.exe')


def prueba_import(carpeta: Path, modulos: str) -> bool:
    exe = py_venv(carpeta)
    if not exe.is_file():
        return False
    codigo = ('import sys,struct; assert struct.calcsize("P")==8; import ' + modulos)
    return ejecutar([exe, '-c', codigo], cwd=carpeta, mostrar=False, timeout=180) == 0


def hay_internet() -> bool:
    try:
        with urllib.request.urlopen('https://pypi.org/simple/pip/', timeout=8):
            return True
    except Exception:  # noqa: BLE001
        return False


def apartar(ruta: Path) -> None:
    """No se borra nada del usuario: el entorno roto queda con otro nombre y se puede eliminar a mano."""
    if ruta.exists():
        destino = ruta.with_name(ruta.name + time.strftime('.anterior-%Y%m%d-%H%M%S'))
        ruta.rename(destino)
        info(f'El entorno anterior quedó en {destino.name} (puedes borrarlo cuando todo funcione).')


def crear_venv(carpeta: Path) -> bool:
    apartar(carpeta / '.venv')
    if ejecutar([sys.executable, '-m', 'venv', carpeta / '.venv'], cwd=carpeta) != 0:
        aviso(f'{carpeta.name}: no se pudo crear .venv')
        return False
    ejecutar([py_venv(carpeta), '-m', 'pip', 'install', '--upgrade', 'pip', 'wheel'], cwd=carpeta)
    return True


# ------------------------------------------------------------------------------------------ comprobaciones
def comprobar_equipo() -> None:
    titulo('1. Comprobando el equipo')
    if os.name != 'nt':
        raise SystemExit('Este instalador es para Windows. En la Jetson usa instalador_jetson/instalar.sh')
    if sys.version_info[:2] != (3, 11) or struct.calcsize('P') != 8:
        raise SystemExit('Se necesita Python 3.11 de 64 bits (python.org, marcando "Add python.exe to PATH").')
    ok(f'Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().build}, Python {sys.version.split()[0]} 64 bits')
    faltan = [p.name for p in (PANEL, ADMIN, VISION, QUIBAR) if not p.is_dir()]
    if faltan:
        aviso('Faltan carpetas junto al instalador: ' + ', '.join(faltan) + '. Se instala lo que esté.')
    libre = shutil.disk_usage(RAIZ).free / 1e9
    if libre >= 8:
        ok(f'Espacio libre en el disco: {libre:.1f} GB')
    else:
        aviso(f'Espacio libre en el disco: {libre:.1f} GB (se recomiendan 8 GB)')
    if not str(DESTINO).isascii():
        aviso(f'La carpeta de destino {DESTINO} tiene tildes u otros caracteres especiales; algunas librerías de IA '
              'no la aceptan. Usa una ruta simple (por omisión C:\\ObreVision).')
    if len(str(RAIZ)) > 120:
        aviso('La carpeta está en una ruta muy larga; si pip falla, muévela más cerca de C:\\ (p. ej. C:\\ObreVision).')
    webview2 = version_webview2()
    if webview2:
        ok(f'Microsoft Edge WebView2 Runtime {webview2}')
    else:
        aviso('No encuentro Microsoft Edge WebView2 Runtime: el panel y ObreGestor no abrirán su ventana. '
              'El instalador puede intentar instalarlo.', pendiente=False)
    mysql = estado_mysql()
    if mysql:
        ok(f'MySQL: {mysql}')
    else:
        aviso('No encuentro el servicio MySQL en este PC (MySQL80). Instala MySQL Server 8.0 o, si la base vive '
              'en la Jetson, usa "INSTALAR_WINDOWS.bat jetson" para ObreGestor.', pendiente=False)
    gpu = gpu_nvidia()
    info(f'GPU NVIDIA: {gpu}' if gpu else 'Sin GPU NVIDIA detectada: el visor y Quibar usarán el procesador.')


def version_webview2() -> str:
    import winreg
    guid = r'{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    rutas = [(winreg.HKEY_LOCAL_MACHINE, rf'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{guid}'),
             (winreg.HKEY_LOCAL_MACHINE, rf'SOFTWARE\Microsoft\EdgeUpdate\Clients\{guid}'),
             (winreg.HKEY_CURRENT_USER, rf'Software\Microsoft\EdgeUpdate\Clients\{guid}')]
    for raiz, ruta in rutas:
        try:
            with winreg.OpenKey(raiz, ruta) as k:
                v = winreg.QueryValueEx(k, 'pv')[0]
                if v and v != '0.0.0.0':
                    return v
        except OSError:
            continue
    return ''


def estado_mysql() -> str:
    # Detecta tambien servicios MySQL con nombres personalizados.
    try:
        consulta = ("Get-CimInstance Win32_Service | Where-Object { $_.PathName -match 'mysqld(?:\\.exe)?' } "
                    "| Select-Object Name,State | ConvertTo-Json -Compress")
        r = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',consulta],
                           capture_output=True, text=True, encoding='utf-8', errors='replace',
                           creationflags=SIN_VENTANA, timeout=25)
        if r.returncode == 0 and (r.stdout or '').strip():
            import json
            servicios = json.loads(r.stdout)
            if isinstance(servicios, dict): servicios = [servicios]
            if servicios:
                servicio = next((x for x in servicios if x.get('State') == 'Running'), servicios[0])
                estado = 'en ejecución' if servicio.get('State') == 'Running' else str(servicio.get('State','?'))
                return f"Servicio {servicio.get('Name','MySQL')} ({estado})"
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
        pass
    # sc.exe puede devolver texto en la pagina de codigos local, no UTF-8.
    # Leer bytes y consultar el estado numerico evita problemas regionales.
    estados = {1: 'detenido', 2: 'iniciando', 3: 'deteniéndose',
               4: 'en ejecución', 5: 'reanudando', 6: 'pausando', 7: 'pausado'}
    for servicio in ('MySQL80', 'MySQL84', 'MySQL'):
        try:
            r = subprocess.run(['sc.exe', 'query', servicio], capture_output=True,
                               creationflags=SIN_VENTANA, timeout=15)
        except (OSError, subprocess.TimeoutExpired) as exc:
            log(f'No se pudo consultar {servicio}: {exc}')
            continue
        if r.returncode != 0:
            continue
        salida = r.stdout or b''
        m = re.search(rb'(?im)^[ \t]*(?:STATE|ESTADO)[ \t]*:[ \t]*([1-7])\b', salida)
        if not m:
            m = re.search(rb'(?im)^[^:\r\n]+:[ \t]*([1-7])[ \t]+(?:STOPPED|START_PENDING|STOP_PENDING|RUNNING|CONTINUE_PENDING|PAUSE_PENDING|PAUSED)\b', salida)
        estado = estados[int(m.group(1))] if m else 'estado no identificado'
        return f'Servicio {servicio} ({estado})'
    return ''


def gpu_nvidia() -> str:
    exe = shutil.which('nvidia-smi')
    if not exe:
        return ''
    try:
        r = subprocess.run([exe, '--query-gpu=name', '--format=csv,noheader'], capture_output=True,
                           text=True, encoding='utf-8', errors='replace',
                           creationflags=SIN_VENTANA, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        log(f'No se pudo consultar GPU NVIDIA: {exc}')
        return ''
    salida = (r.stdout or '').strip()
    return salida.splitlines()[0] if r.returncode == 0 and salida else ''


# ------------------------------------------------------------------------------- copia a C:\ObreVision
def misma_ruta(a: Path, b: Path) -> bool:
    try:
        return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))
    except OSError:
        return False


def credenciales_de_este_equipo(carpeta: Path) -> bool:
    """True si las credenciales guardadas en esa carpeta se pueden abrir con ESTE usuario de ESTE equipo
    (Windows las cifra con DPAPI). Si la carpeta viene de otro PC, su runtime no sirve y no se copia:
    tendría claves ilegibles y el mismo número de instalación que el otro equipo."""
    archivos = list((carpeta / 'runtime').rglob('*.dpapi'))
    if not archivos:
        return False
    try:
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]
        datos = archivos[0].read_bytes()
        buf = ctypes.create_string_buffer(datos, len(datos))
        entrada = Blob(len(datos), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
        salida = Blob()
        ok_ = ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(entrada), None, None, None, None, 1,
                                                      ctypes.byref(salida))
        if ok_ and salida.pbData:
            ctypes.memset(salida.pbData, 0, salida.cbData)          # no se mira el contenido
            ctypes.windll.kernel32.LocalFree(ctypes.cast(salida.pbData, ctypes.c_void_p))
        return bool(ok_)
    except Exception:  # noqa: BLE001
        return False


def copiar_lanzadores() -> None:
    for nombre in ('instalador/windows/instalar.py', 'instalador/windows/conectar_jetson.py',
                   'INSTALAR_WINDOWS.bat', 'preparar_windows.ps1', 'MANTENIMIENTO.bat'):
        origen = RAIZ / nombre
        objetivo = DESTINO / nombre
        if origen.is_file():
            objetivo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origen, objetivo)
    for ico in ICONOS.glob('Suite_Colbun_*'):
        destino_ico = DESTINO / 'iconos_acceso_rapido' / ico.name
        destino_ico.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ico, destino_ico)


def instalar_en_destino() -> int:
    """Instalacion nueva/actualizacion; mantenimiento no recopia toda la suite."""
    existe_instalador = (DESTINO / 'instalador' / 'windows' / 'instalar.py').is_file()
    if ACCION == 'verificar':
        if existe_instalador:
            return relanzar()
        aviso(f'No hay instalacion en {DESTINO}. Ejecuta la instalacion completa primero.')
        resumen()
        return 1
    if ACCION != 'todo':
        if not existe_instalador:
            aviso(f'No hay instalacion en {DESTINO}. Ejecuta la instalacion completa primero.')
            return 1
        copiar_lanzadores()
        return relanzar()
    titulo(f'Copiando el proyecto a {DESTINO}')
    info(f'Desde: {RAIZ}')
    info('Cierra los paneles antes de actualizar.')
    excluir_dirs = ['__pycache__', '.venv.anterior-*', 'instalador_jetson', '_para_borrar',
                    '.venv', 'venv', 'runtime', 'runtime_instalador', '.pytest_cache', '.git']
    excluir_archivos = ['*.log', '*.pyc', '*.pyo', '*.dpapi', '*.dpapi.anterior', '*.lock']
    for carpeta in ('panel_interactivo','panel_admin','panel_vision_artificial','panel_asistente_quibar'):
        for config in ('.env',):
            if (DESTINO / carpeta / config).is_file():
                excluir_archivos.append(str(RAIZ / carpeta / config))
    info('Se conservan los entornos y runtime del destino; no se copian los del origen.')
    cmd = ['robocopy', str(RAIZ), str(DESTINO), '/E', '/XO', '/R:1', '/W:1', '/MT:8', '/NFL', '/NDL', '/NP', '/NJH',
           '/XD', *excluir_dirs, '/XF', *excluir_archivos]
    codigo = ejecutar(cmd, mostrar=False)
    if codigo >= 8:
        aviso(f'No se pudo copiar el proyecto a {DESTINO} (robocopy {codigo}).')
        resumen()
        return 1
    copiar_lanzadores()
    ok(f'Proyecto copiado/actualizado en {DESTINO}')
    return relanzar()


def relanzar() -> int:
    otros = [a for a in sys.argv[1:]]
    return subprocess.call([sys.executable, '-X', 'utf8', str(DESTINO / 'instalador' / 'windows' / 'instalar.py'), *otros],
                           cwd=str(DESTINO))


# ------------------------------------------------------------------------------------------------ entornos
IMPORTS = {
    'panel': 'clr, webview, mysql.connector, psutil, vosk, PIL, flask',
    'admin': 'clr, webview, mysql.connector, psutil, bcrypt, PIL, openpyxl, dotenv',
    # piper-tts >= 1.9 se llama piper_tts; las versiones anteriores, piper.
    'quibar': 'flask, waitress, numpy, mysql.connector, sounddevice, pywhispercpp, importlib.util as u; '
              'assert u.find_spec("piper") or u.find_spec("piper_tts")',
}


def entorno_simple(carpeta: Path, clave: str, nombre: str, internet: bool) -> None:
    if not carpeta.is_dir():
        return
    if prueba_import(carpeta, IMPORTS[clave]):
        ok(f'{nombre}: entorno .venv correcto')
        return
    # El ZIP del proyecto trae el entorno armado: a veces solo hay que reasociarlo al Python de este equipo.
    if (carpeta / 'tools' / 'preparar_entorno.py').is_file() and (carpeta / '.venv').is_dir():
        ejecutar([sys.executable, carpeta / 'tools' / 'preparar_entorno.py'], cwd=carpeta, mostrar=False)
        if prueba_import(carpeta, IMPORTS[clave]):
            ok(f'{nombre}: entorno incluido reasociado a este Python')
            return
    if not internet:
        aviso(f'{nombre}: el entorno no funciona y no hay Internet para rehacerlo.')
        return
    info(f'{nombre}: creando el entorno .venv e instalando librerías (unos minutos)...')
    if not crear_venv(carpeta):
        return
    if ejecutar([py_venv(carpeta), '-m', 'pip', 'install', '-r', carpeta / 'requirements.txt'], cwd=carpeta) != 0:
        aviso(f'{nombre}: pip no pudo instalar requirements.txt (revisa el mensaje de arriba).')
        return
    if prueba_import(carpeta, IMPORTS[clave]):
        ok(f'{nombre}: entorno .venv listo')
    else:
        aviso(f'{nombre}: las librerías no cargan después de instalar (ver registro).')


def entorno_vision(internet: bool) -> None:
    if not VISION.is_dir():
        return
    vpy = py_venv(VISION)
    if vpy.is_file() and ejecutar([vpy, '-c', 'import torch, ultralytics, cv2, customtkinter, mysql.connector'],
                                  cwd=VISION, mostrar=False, timeout=300) == 0:
        dispositivo = subprocess.run([str(vpy), '-c', 'import torch;print("GPU "+torch.cuda.get_device_name(0) '
                                      'if torch.cuda.is_available() else "CPU")'], capture_output=True, text=True,
                                     cwd=VISION, encoding='utf-8', errors='replace',
                                      creationflags=SIN_VENTANA).stdout or ''
        dispositivo = dispositivo.strip()
        ok(f'Visor artificial: entorno correcto (YOLO en {dispositivo or "?"})')
        return
    if not internet:
        aviso('Visor artificial: falta el entorno y no hay Internet.')
        return
    info('Visor artificial: preparando PyTorch + YOLO (elige GPU NVIDIA si hay). Puede tardar 10-20 minutos.')
    accion = 'install-cpu' if CPU or not gpu_nvidia() else 'install'
    if ejecutar([sys.executable, VISION / 'entorno_windows.py', accion], cwd=VISION) != 0:
        aviso('Visor artificial: la instalación de PyTorch/YOLO falló (ver mensajes de arriba).')
    else:
        ok('Visor artificial: entorno listo y modelo probado')
    videos = VISION / 'videos_contingencia'
    videos.mkdir(exist_ok=True)
    if not any(p.suffix.lower() in ('.mp4', '.mkv', '.avi', '.mov') for p in videos.iterdir()):
        aviso('Visor artificial: la carpeta videos_contingencia está vacía (se usa si se cae la cámara).', pendiente=True)


def entorno_quibar(internet: bool) -> None:
    if not QUIBAR.is_dir():
        return
    if not prueba_import(QUIBAR, IMPORTS['quibar']):
        if not internet:
            aviso('Quibar: falta el entorno y no hay Internet.')
        else:
            info('Quibar: creando el entorno e instalando Flask, Whisper.cpp y Piper...')
            if crear_venv(QUIBAR):
                if ejecutar([py_venv(QUIBAR), '-m', 'pip', 'install', '-r', QUIBAR / 'requirements.txt'], cwd=QUIBAR) == 0:
                    ejecutar([py_venv(QUIBAR), '-m', 'pip', 'install', 'pywebview>=5,<7'], cwd=QUIBAR)
        if prueba_import(QUIBAR, IMPORTS['quibar']):
            ok('Quibar: entorno .venv listo')
        else:
            aviso('Quibar: las librerías no cargan (ver registro).')
    else:
        ok('Quibar: entorno .venv correcto')
    motor = QUIBAR / 'motor_llm' / 'llama-server.exe'
    if motor.is_file() and ejecutar([motor, '--version'], cwd=motor.parent, mostrar=False, timeout=60) == 0:
        ok('Quibar: motor llama-server listo')
    elif internet and py_venv(QUIBAR).is_file():
        info('Quibar: descargando el motor oficial llama.cpp...')
        cuda = [] if CPU or not gpu_nvidia() else ['--cuda']
        if ejecutar([py_venv(QUIBAR), 'descargar_motor.py', *cuda], cwd=QUIBAR) != 0 and cuda:
            ejecutar([py_venv(QUIBAR), 'descargar_motor.py'], cwd=QUIBAR)
        if motor.is_file():
            ok('Quibar: motor llama-server listo')
        else:
            aviso('Quibar: sin motor llama-server (responderá con frases fijas).')
    else:
        aviso('Quibar: falta motor_llm\\llama-server.exe (se necesita Internet para descargarlo).')
    if py_venv(QUIBAR).is_file():
        lista = subprocess.run([str(py_venv(QUIBAR)), 'descargar_modelos.py', '--lista'], capture_output=True,
                               text=True, cwd=QUIBAR, encoding='utf-8', errors='replace', creationflags=SIN_VENTANA)
        if lista.returncode == 0 and lista.stdout is not None and 'FALTA' not in lista.stdout:
            ok('Quibar: modelos completos (Whisper, Qwen 1.5B, voz de Quibar)')
        elif internet:
            info('Quibar: descargando los modelos que faltan (hasta 1,4 GB, se reanuda si se corta)...')
            if ejecutar([py_venv(QUIBAR), 'descargar_modelos.py'], cwd=QUIBAR) == 0:
                ok('Quibar: modelos descargados')
            else:
                aviso('Quibar: faltan modelos; vuelve a ejecutar el instalador para reanudar la descarga.')
        else:
            aviso('Quibar: faltan modelos y no hay Internet.')
        ejecutar([py_venv(QUIBAR), 'iniciar.py', '--diagnostico'], cwd=QUIBAR, mostrar=False, timeout=180)


def modelo_vosk() -> None:
    import tempfile
    import zipfile
    carpeta = PANEL / 'modelos'
    nombre = 'vosk-model-small-es-0.42'
    def valido(p):
        return (p / 'am' / 'final.mdl').is_file() and (p / 'conf' / 'model.conf').is_file()
    if carpeta.is_dir() and any(p.name.startswith('vosk-model') and valido(p) for p in carpeta.iterdir()):
        ok('Panel: modelo Vosk presente')
        return
    if not hay_internet():
        aviso('Vosk: falta modelo; se requiere Internet.')
        return
    if not si_no('Falta Vosk. Descargar el modelo espanol oficial?'):
        aviso('Vosk: descarga omitida.')
        return
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=carpeta) as tmp:
            temp = Path(tmp)
            archivo = temp / 'vosk.zip'
            url = 'https://alphacephei.com/vosk/models/' + nombre + '.zip'
            info('Descargando Vosk desde alphacephei.com...')
            with urllib.request.urlopen(url, timeout=60) as respuesta, archivo.open('wb') as f:
                shutil.copyfileobj(respuesta, f)
            with zipfile.ZipFile(archivo) as z:
                for miembro in z.infolist():
                    destino = (temp / miembro.filename).resolve()
                    if not destino.is_relative_to(temp.resolve()):
                        raise ValueError('Ruta insegura en ZIP Vosk')
                z.extractall(temp)
            if not valido(temp / nombre):
                raise ValueError('Modelo Vosk incompleto')
            apartar(carpeta / nombre)
            (temp / nombre).rename(carpeta / nombre)
        ok('Vosk instalado')
    except Exception as exc:
        aviso(f'Vosk: no se pudo instalar ({exc})')


def instalar_requisitos_sistema() -> None:
    """Solo en acciones de instalación. No se modifica un servicio MySQL existente."""
    titulo('Requisitos de Windows')
    winget = shutil.which('winget')
    def instalar_paquete(id_paquete, extra=()):
        if not winget:
            aviso('WinGet no disponible. Instala App Installer o el requisito desde su sitio oficial.')
            return False
        return ejecutar([winget,'install','--id',id_paquete,'--exact','--source','winget',
                         '--accept-package-agreements','--accept-source-agreements',*extra]) == 0
    if ACCION in ('todo','entornos') and not version_webview2():
        if si_no('Falta WebView2. Instalar ahora?'):
            instalar_paquete('Microsoft.EdgeWebView2Runtime', ('--silent',))
        if not version_webview2():
            aviso('WebView2 aun no disponible.')
    if ACCION in ('todo','bd') and not estado_mysql():
        if si_no('La base de datos estara en ESTE PC (no en Jetson)?', defecto=False):
            if si_no('Falta MySQL Server. Descargar e instalar?'):
                # Selecciona una version 8.4 LTS o 8.0 disponible en WinGet.
                version = None
                if winget:
                    try:
                        r = subprocess.run([winget,'show','--id','Oracle.MySQL','--exact','--source','winget',
                                            '--versions','--accept-source-agreements'],capture_output=True,text=True,
                                           encoding='utf-8',errors='replace',timeout=60)
                        candidatas = re.findall(r'(?m)^\s*(8\.(?:4|0)\.\d+)\s*$',r.stdout or '')
                        if candidatas:
                            version = max(candidatas,key=lambda v: tuple(map(int,v.split('.'))))
                    except (OSError, subprocess.TimeoutExpired):
                        aviso('No se pudo consultar WinGet.')
                if version:
                    instalar_paquete('Oracle.MySQL', ('--version',version,'--interactive'))
                else:
                    aviso('No se encontro MySQL 8.4/8.0 en WinGet. Usa el instalador oficial de MySQL Server.')
            if not estado_mysql():
                aviso('MySQL Server no tiene un servicio configurado. Completa MySQL Configurator y vuelve a ejecutar la instalacion.')
        else:
            info('Base remota: no se instala MySQL local. Usa Mantenimiento > Conectar a Jetson si corresponde.')

def instalar_entornos() -> None:
    titulo('2. Entornos de Python de cada sistema')
    internet = hay_internet()
    info('Internet: ' + ('disponible' if internet else 'NO disponible (solo se revisa lo que ya está)'))
    entorno_simple(PANEL, 'panel', 'Panel interactivo', internet)
    modelo_vosk()
    entorno_simple(ADMIN, 'admin', 'ObreGestor', internet)
    entorno_vision(internet)
    entorno_quibar(internet)


# ---------------------------------------------------------------------------------------- base de datos
def base_de_datos() -> None:
    titulo('3. Base de datos, cuentas, credenciales y PIN (PREPARAR_TODO)')
    if not estado_mysql():
        aviso('No hay MySQL en este PC: se omite. Si la base vive en la Jetson, ejecuta INSTALAR_WINDOWS.bat jetson.',
              pendiente=False)
        return
    if not py_venv(PANEL).is_file():
        aviso('Falta el entorno del panel interactivo: no se puede preparar la base.')
        return
    if not (RAIZ / 'preparar_todo.py').is_file():
        aviso('Falta preparar_todo.py; no se puede configurar la base.')
        return
    info('Se abre PREPARAR_TODO: pide la clave de root de MySQL (oculta, no se guarda) y el PIN de salida.')
    info('Si la base obrevision_db no existe, ofrece importar el respaldo bd*.sql más reciente de esta carpeta '
         'o, si no hay, la base de prueba base_datos\\obrevision_db_prueba.sql.')
    codigo = ejecutar([py_venv(PANEL), '-X', 'utf8', RAIZ / 'preparar_todo.py'], cwd=RAIZ)
    if codigo == 0:
        ok('Base y credenciales preparadas')
    else:
        aviso('PREPARAR_TODO terminó con error (revisa preparar_todo.log).')


# ---------------------------------------------------------------------------------- ObreGestor -> Jetson
def conectar_jetson() -> None:
    titulo('ObreGestor con la base de datos de la Jetson (red local, TLS verificado)')
    if not prueba_import(ADMIN, 'mysql.connector'):
        aviso('Falta el entorno de ObreGestor. Ejecuta primero INSTALAR_WINDOWS.bat entornos.')
        return
    codigo = ejecutar([py_venv(ADMIN), '-X', 'utf8', Path(__file__).with_name('conectar_jetson.py')], cwd=ADMIN)
    if codigo == 0:
        ok('ObreGestor quedó conectado a la Jetson')
    else:
        aviso('No se configuró la conexión con la Jetson.')


# ----------------------------------------------------------------------------------------- accesos directos
# (nombre, programa, ícono de iconos_acceso_rapido). La ventana del .bat se abre minimizada: solo lanza la app.
ACCESOS = [
    ('Panel interactivo', PANEL / 'ABRIR_OBREVISION.bat', 'Suite_Colbun_Interactivo.ico'),
    ('Panel administrativo', ADMIN / 'ABRIR_OBREGESTOR.bat', 'Suite_Colbun_Administrativo.ico'),
    ('Visión artificial', VISION / 'ABRIR_DETECTOR.bat', 'Suite_Colbun_Vision.ico'),
]
# Accesos con nombres de versiones anteriores del instalador (se quitan para no duplicar).
ACCESOS_ANTIGUOS = {
    'Panel interactivo': ('ObreVision - Panel Interactivo', 'ObreVision - Panel interactivo'),
    'Panel administrativo': ('ObreGestor - Panel Admin', 'ObreGestor'),
    'Visión artificial': ('ObreVision - Visión Artificial', 'ObreVision - Visor artificial'),
}


def escritorio() -> Path:
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and buf.value:
        return Path(buf.value)
    return Path.home() / 'Desktop'


def accesos_directos() -> None:
    titulo('4. Accesos directos en el Escritorio')
    destino = escritorio()
    for nombre, objetivo, icono in ACCESOS:
        if not objetivo.is_file():
            aviso(f'No está {objetivo.name}: no se crea el acceso {nombre}')
            continue
        ico = ICONOS / icono
        lnk = destino / f'{nombre}.lnk'
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:OBV_LNK);"
              "$s.TargetPath=$env:OBV_DESTINO;$s.WorkingDirectory=$env:OBV_CARPETA;"
              "if(Test-Path -LiteralPath $env:OBV_ICONO){$s.IconLocation=$env:OBV_ICONO+',0'};"
              "$s.WindowStyle=7;$s.Save()")
        codigo = ejecutar(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', ps], mostrar=False,
                          env={'OBV_LNK': str(lnk), 'OBV_DESTINO': str(objetivo), 'OBV_CARPETA': str(objetivo.parent),
                               'OBV_ICONO': str(ico)})
        if codigo == 0 and lnk.is_file():
            if not ico.is_file():
                aviso(f'{nombre}: creado, pero sin su ícono (falta iconos_acceso_rapido\\{icono})')
                continue
            ok(nombre)
            for viejo in ACCESOS_ANTIGUOS.get(nombre, ()):
                try:
                    (destino / f'{viejo}.lnk').unlink(missing_ok=True)
                except OSError:
                    aviso(f'No se pudo quitar el acceso antiguo {viejo}', pendiente=False)
        else:
            aviso(f'No se pudo crear el acceso {nombre}')


# ------------------------------------------------------------------------------------------------ revisión
def verificar() -> None:
    titulo('5. Revisión final')
    for carpeta, clave, nombre in ((PANEL, 'panel', 'Panel interactivo'), (ADMIN, 'admin', 'ObreGestor'),
                                   (QUIBAR, 'quibar', 'Quibar')):
        if carpeta.is_dir():
            if prueba_import(carpeta, IMPORTS[clave]):
                ok(f'{nombre}: librerías OK')
            else:
                aviso(f'{nombre}: librerías con problemas')
    if VISION.is_dir():
        bien = py_venv(VISION).is_file() and ejecutar([py_venv(VISION), '-c', 'import torch, ultralytics, cv2'],
                                                      cwd=VISION, mostrar=False, timeout=300) == 0
        if bien:
            ok('Visor artificial: librerías OK')
        else:
            aviso('Visor artificial: librerías con problemas')
        if not (VISION / 'assets' / 'models' / 'best.pt').is_file():
            aviso('Visor artificial: falta assets\\models\\best.pt')
    for carpeta, perfil, nombre, modulo in ((PANEL, 'interactivo', 'Panel interactivo', 'app.secure_config'),
                                            (ADMIN, 'admin', 'ObreGestor', 'app.secure_config'),
                                            (VISION, 'vision', 'Visor artificial', 'secure_config')):
        if not py_venv(carpeta).is_file():
            continue
        cmd = [py_venv(carpeta), '-m', modulo, perfil, '--check'] if '.' in modulo else \
            [py_venv(carpeta), 'secure_config.py', perfil, '--check']
        bien = ejecutar(cmd, cwd=carpeta, mostrar=False, timeout=60) == 0
        if bien:
            ok(f'{nombre}: credenciales MySQL guardadas (DPAPI)')
        else:
            aviso(f'{nombre}: credenciales MySQL sin configurar: INSTALAR_WINDOWS.bat bd (o jetson para ObreGestor)')


def resumen() -> None:
    print('\n' + '=' * 78)
    if pendientes:
        print(f' Terminado con {len(pendientes)} pendiente(s):')
        for p in pendientes:
            print('   - ' + p)
    else:
        print(' Todo listo.')
    print(f' Programas en {RAIZ}. Abre los sistemas con los 3 accesos del Escritorio.')
    print(' Registro: runtime_instalador/instalador_windows.log')
    print('=' * 78)
    log(f'---- fin ({ACCION}) pendientes={len(pendientes)}')


def main() -> int:
    print('=' * 78)
    print(' ObreVision · Instalador para Windows (panel, ObreGestor, visor artificial y Quibar)')
    print('=' * 78)
    log(f'---- inicio: {ACCION} {"--cpu" if CPU else ""}')
    if ACCION not in ('todo', 'entornos', 'bd', 'accesos', 'accesos-local', 'jetson', 'verificar'):
        print(__doc__)
        return 1
    if ACCION == 'accesos-local':
        if os.name != 'nt':
            print('Esta opción solo funciona en Windows.')
            return 1
        accesos_directos()
        resumen()
        return 1 if pendientes else 0
    comprobar_equipo()
    carpeta_temporal_sin_tildes()
    if not misma_ruta(RAIZ, DESTINO):
        return instalar_en_destino()
    if ACCION in ('todo', 'entornos', 'bd'):
        instalar_requisitos_sistema()
    if ACCION in ('todo', 'entornos'):
        instalar_entornos()
    if ACCION in ('todo', 'bd'):
        base_de_datos()
    if ACCION == 'jetson':
        conectar_jetson()
    if ACCION in ('todo', 'accesos'):
        accesos_directos()
    if ACCION in ('todo', 'verificar', 'entornos', 'bd', 'jetson'):
        verificar()
    resumen()
    return 1 if pendientes else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nCancelado.')
        sys.exit(1)
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - cualquier fallo inesperado queda en el registro, no solo en pantalla
        import traceback
        detalle = traceback.format_exc()
        log('ERROR inesperado:\n' + detalle)
        print('\n[ERROR] El instalador se detuvo por un fallo inesperado:\n' + detalle)
        print(f'Queda guardado en {REGISTRO}')
        sys.exit(1)
