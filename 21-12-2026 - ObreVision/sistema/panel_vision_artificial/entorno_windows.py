"""Instalacion directa de ObreVision para Windows x64 / Python 3.11.
No crea unidades, enlaces ni modifica el registro. No instala durante run.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent
# Pareja publicada por PyTorch para Python 3.11 Windows x64 (CPU / CUDA 12.8).
TORCH = '2.9.1'
VISION = '0.24.1'
MAX_APP = 80  # margen preventivo para cabeceras/DLL profundas en wheels
INDEX = 'https://download.pytorch.org/whl/'


def interpreter(app):
    return app / '.venv' / 'Scripts' / 'python.exe'


def guard_venv(app):
    target = app / '.venv'
    if target.exists() or target.is_symlink():
        attrs = getattr(target.lstat(), 'st_file_attributes', 0)
        if target.is_symlink() or attrs & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024):
            raise RuntimeError('.venv es un enlace a otra ubicacion; no se modifico.')
        if not target.is_dir() or not (target / 'pyvenv.cfg').is_file():
            raise RuntimeError('.venv no es un entorno reconocible; no se modifico.')
    return target


def check_install_path(app):
    # No cambiar automaticamente la ubicacion de los paneles. No intentar pip si
    # el arbol tiene la misma profundidad que produjo WinError 206.
    if len(str(app)) > MAX_APP:
        raise RuntimeError(f'Ruta fisica demasiado larga ({len(str(app))} caracteres). '
                           'Para instalar sin cambiar Windows, coloca los TRES paneles juntos '
                           r'en una carpeta definitiva corta, p. ej. C:\ObreVision. '
                           'No se ha modificado .venv. No se crean unidades alternativas.')
    temp = Path(tempfile.gettempdir())
    if len(str(temp.resolve())) > 95:
        raise RuntimeError('La carpeta temporal normal de Windows tiene una ruta demasiado larga. '
                           'No se ha modificado .venv.')


def env_local(app):
    e = os.environ.copy()
    for key in ('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV','__PYVENV_LAUNCHER__',
                'PIP_TARGET','PIP_PREFIX','PIP_USER','PIP_BUILD_TRACKER',
                'PIP_REQUIRE_VIRTUALENV','PIP_INDEX_URL','PIP_EXTRA_INDEX_URL',
                'PIP_NO_INDEX','PIP_FIND_LINKS','PIP_CONSTRAINT','PIP_CONFIG_FILE'):
        e.pop(key, None)
    yolo = app / 'runtime' / 'yolo'
    yolo.mkdir(parents=True, exist_ok=True)
    e.update(PYTHONNOUSERSITE='1', PIP_DISABLE_PIP_VERSION_CHECK='1',
             PIP_CONFIG_FILE=os.devnull, YOLO_CONFIG_DIR=str(yolo),
             YOLO_AUTOINSTALL='false', WANDB_MODE='offline')
    return e


def run(app, args, e, **kwargs):
    return subprocess.run([str(a) for a in args], cwd=app, env=e, check=True, **kwargs)


def capture(app, args, e):
    return run(app, args, e, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout


def native_files(app):
    """No explorar todo torch ni los caches de Python al iniciar.
    Examinar solo las ubicaciones de bibliotecas nativas conocidas.
    """
    venv = app / '.venv'
    site = venv / 'Lib' / 'site-packages'
    shallow = [venv, venv / 'Scripts', site, site / 'torch',
               site / 'torchvision', site / 'numpy', site / 'PIL',
               site / 'mysql' / 'connector', site / 'polars',
               site / 'polars_runtime_32']
    deep = [site / 'torch' / 'lib', site / 'torchvision' / 'lib',
            site / 'pythonnet' / 'runtime', site / 'clr_loader',
            site / 'webview' / 'lib', site / 'cv2',
            site / 'numpy' / '_core', site / 'numpy' / 'core']
    try:
        deep.extend(p for p in site.iterdir() if p.name.lower().endswith('.libs'))
    except OSError:
        pass
    seen = set()
    def linked(p):
        try:
            info = p.lstat()
            return p.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) &
                getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024))
        except OSError:
            return True
    for folder, recursive in [(p, False) for p in shallow] + [(p, True) for p in deep]:
        # Do not follow junctions/symlinks out of the panel.
        if not folder.is_dir() or any(linked(p) for p in (folder, *folder.parents) if p == venv or venv in p.parents):
            continue
        for root, dirs, files in os.walk(folder, followlinks=False):
            root = Path(root)
            dirs[:] = [d for d in dirs if recursive and d not in ('__pycache__','tests','test','include','licenses') and not linked(root/d)]
            for name in files:
                path = root / name
                if path.suffix.lower() in ('.dll', '.pyd') and path not in seen and not linked(path):
                    seen.add(path)
                    yield path


def remove_download_mark(path):
    # Windows stores the download mark as an NTFS alternate data stream.
    # Remove only that stream; never remove or alter the DLL itself.
    # The extended path prefix is a Win32 API syntax, not a mapped drive.
    name = os.path.abspath(str(path))
    if os.name == 'nt' and not name.startswith('\\\\?\\'):
        if name.startswith('\\\\'):
            name = '\\\\?\\UNC\\' + name[2:]
        else:
            name = '\\\\?\\' + name
    try:
        os.unlink(name + ':Zone.Identifier')
        return True
    except FileNotFoundError:
        return False  # already unblocked (or file disappeared)


def unblock(app, e):
    # Only local trusted package binaries; no policy or registry changes.
    if os.name != 'nt':
        return
    failed = 0
    for path in native_files(app):
        try:
            remove_download_mark(path)
        except OSError:
            failed += 1
    if failed:
        print(f'Aviso: no se pudo comprobar la marca de descarga de {failed} bibliotecas nativas; se verificaran los imports.', flush=True)


VALID_PYTHON = ('import os,sys; assert sys.version_info[:2]==(3,11) and sys.maxsize>2**32; '
                'assert sys.prefix!=sys.base_prefix and os.path.samefile(sys.prefix,sys.argv[1])')


def check_python(app, e):
    run(app, [interpreter(app), '-c', VALID_PYTHON, app/'.venv'], e)


def ensure(app, e, create=False):
    target = guard_venv(app)
    py = interpreter(app)
    if not target.exists():
        if not create:
            raise RuntimeError('Falta .venv. Ejecuta CONFIGURAR_VISION.bat, opcion 1.')
        run(app, [sys.executable, '-m', 'venv', target], e)
    if not py.is_file() and not create:
        raise RuntimeError('Entorno incompleto. Ejecuta la opcion 1 del configurador.')
    try:
        check_python(app, e)
    except (OSError, subprocess.CalledProcessError):
        if not create:
            raise RuntimeError('El Python de .venv no es utilizable en este equipo. Ejecuta la opcion 1.')
        print('Reparando el interprete de .venv, sin borrar las librerias existentes.', flush=True)
        run(app, [sys.executable, '-m', 'venv', '--upgrade', target], e)
        check_python(app, e)
    unblock(app, e)
    if create:
        try:
            run(app, [py, '-m', 'pip', '--version'], e)
        except (OSError, subprocess.CalledProcessError):
            run(app, [py, '-m', 'ensurepip', '--upgrade'], e)


def parse_nvidia_report(report):
    """nvidia-smi muestra CUDA Version o CUDA UMD Version segun el driver."""
    match = re.search(r'CUDA\s+(?:UMD\s+)?Version:\s*(\d+)\.(\d+)', report, re.I)
    return tuple(map(int, match.groups())) if match else None


def select_backend(app, e, force_cpu=False):
    if force_cpu:
        print('Modo CPU seleccionado expresamente.', flush=True)
        return 'cpu'
    exe = shutil.which('nvidia-smi')
    if not exe:
        exe = str(Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'nvidia-smi.exe')
    try:
        report = capture(app, [exe], e)
        cuda = parse_nvidia_report(report)
        if cuda and cuda >= (12, 8):
            # Ampere (RTX 30), Ada, Blackwell y otras GPUs compatibles con cu128.
            # La prueba real CUDA/NMS detectara una GPU no soportada por los wheels.
            print(f'NVIDIA detectada; driver anuncia CUDA {cuda[0]}.{cuda[1]}. Seleccion: CUDA 12.8.', flush=True)
            return 'cu128'
        print('NVIDIA detectada pero no se pudo confirmar soporte para CUDA 12.8. Seleccion: CPU.', flush=True)
    except (OSError, subprocess.CalledProcessError):
        print('No se detecto NVIDIA con nvidia-smi. Seleccion: CPU.', flush=True)
    return 'cpu'


PROBE = '''import json,sys
import torch,torchvision
from importlib.metadata import version
want=sys.argv[1]
if want!='cpu':
    assert torch.cuda.is_available(), 'CUDA no disponible; no se aceptara CPU como sustituto'
    device='cuda:0'
else:
    device='cpu'
# NMS real comprueba que torchvision y torch comparten backend compatible.
x=torch.ones((32,32),device=device)
assert float((x@x)[0,0])==32.0
b=torch.tensor([[0.,0.,4.,4.],[0.,0.,3.,3.]],device=device)
s=torch.tensor([.9,.8],device=device)
assert torchvision.ops.nms(b,s,.5).numel()>0
if device!='cpu': torch.cuda.synchronize()
print(json.dumps({'torch':version('torch'),'torchvision':version('torchvision'),
'cuda':torch.version.cuda,'device':torch.cuda.get_device_name(0) if device!='cpu' else 'CPU'}))
'''


def probe(app, e, backend):
    result = capture(app, [interpreter(app), '-c', PROBE, backend], e)
    return json.loads(result.strip().splitlines()[-1])


def torch_specs(backend):
    return [f'torch=={TORCH}+{backend}', f'torchvision=={VISION}+{backend}']


def pip_command(app, *args):
    return [interpreter(app), '-m', 'pip', '--disable-pip-version-check', 'install', *args]


def source_options(app, backend=None):
    wheelhouse = app / 'wheelhouse'
    if wheelhouse.is_dir() and any(wheelhouse.glob('*.whl')):
        return ['--no-index','--find-links',wheelhouse]
    return (['--index-url', 'https://pypi.org/simple', '--extra-index-url', INDEX + backend]
            if backend else ['--index-url', 'https://pypi.org/simple'])


def install(app, e, force_cpu=False):
    check_install_path(app)
    backend = select_backend(app, e, force_cpu)
    print('Entorno fisico:', app/'.venv', flush=True)
    ensure(app, e, create=True)
    py = interpreter(app)
    # Un entorno con aceleracion funcional no se reinstala. Un torch CPU no
    # satisface el objetivo CUDA aunque pip check diga que todo esta correcto.
    try:
        info = probe(app, e, backend)
        if force_cpu and info['cuda'] is not None:
            raise RuntimeError('Se solicito una instalacion exclusivamente CPU.')
        print('PyTorch existente verificado:', info, flush=True)
    except (OSError, subprocess.CalledProcessError, ValueError, RuntimeError) as exc:
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            print('Diagnostico previo de PyTorch:', exc.stderr.strip().splitlines()[-1], flush=True)
        print('Instalando pareja PyTorch/Torchvision:', ', '.join(torch_specs(backend)), flush=True)
        if '--no-index' not in source_options(app, backend):
            run(app, pip_command(app, '--index-url', 'https://pypi.org/simple', '--upgrade', 'pip', 'setuptools', 'wheel'), e)
        run(app, pip_command(app, *source_options(app, backend), *torch_specs(backend)), e)
        unblock(app, e)
        try:
            info = probe(app, e, backend)
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                print(exc.stderr, flush=True)
            raise RuntimeError('PyTorch se instalo pero no supero la prueba real del backend. '
                               'No se cambiara a CPU silenciosamente. Revisa el diagnostico. '
                               'La opcion 6 permite elegir CPU expresamente.') from exc
    # Mantener la pareja que acaba de pasar la prueba. Los requisitos de YOLO
    # no podran sustituirla con una build CPU de PyPI.
    specs = [f'torch=={info["torch"]}', f'torchvision=={info["torchvision"]}']
    run(app, pip_command(app, *source_options(app), '-r', app/'requirements.txt', *specs), e)
    unblock(app, e)
    run(app, [py,'-m','pip','check'], e)
    info = probe(app, e, backend)
    run(app, [py, '-c', 'import cv2,ultralytics,customtkinter,PIL,mysql.connector,dotenv,psutil,webview; import clr; print("Imports OK")'], e)
    print('PyTorch:',info['torch'],'| CUDA:',info['cuda'],'| Dispositivo verificado:',info['device'], flush=True)
    # Verificar el modelo original, no solo pip check/imports. No toca MySQL.
    model_env = dict(e, OBREVISION_VISION_MODE='offline')
    if backend == 'cpu':
        model_env['OBREVISION_DEVICE']='cpu'
    else:
        model_env['OBREVISION_DEVICE']='cuda'
    run(app, [py, app/'tools'/'probar_modelo.py'], model_env)
    print('LISTO: dependencias e inferencia verificadas dentro de .venv.', flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['install','install-cpu','run','path','gui'])
    p.add_argument('args',nargs=argparse.REMAINDER)
    a=p.parse_args()
    if os.name!='nt' or sys.version_info[:2]!=(3,11) or struct.calcsize('P')!=8:
        raise RuntimeError('Este instalador requiere Windows x64 y Python 3.11 x64. Jetson usa otro entorno.')
    if a.action=='path':
        print(APP/'.venv'); return 0
    # Preflight antes de crear incluso runtime para una instalacion con ruta larga.
    if a.action in ('install','install-cpu'):
        check_install_path(APP)
    e=env_local(APP)
    if a.action in ('install','install-cpu'):
        install(APP,e,force_cpu=a.action=='install-cpu'); return 0
    if not a.args:
        raise RuntimeError('Falta el programa a ejecutar.')
    ensure(APP,e)
    return subprocess.call([str(interpreter(APP)),*a.args],cwd=APP,env=e)


if __name__=='__main__':
    try: sys.exit(main())
    except (RuntimeError,OSError,subprocess.CalledProcessError,ValueError) as exc:
        print('ERROR:',exc,flush=True)
        sys.exit(1)
