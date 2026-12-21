"""Reasocia el entorno Windows empaquetado a Python 3.11 x64, sin pip ni red."""
import os,struct,sys,venv,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VENV=ROOT/'.venv'
if os.name!='nt' or sys.version_info[:2]!=(3,11) or struct.calcsize('P')!=8:
    print('Se requiere Python 3.11 de 64 bits en Windows.');raise SystemExit(1)
if not (VENV/'Lib'/'site-packages'/'webview').is_dir():
    print('Falta .venv/Lib/site-packages. Extrae el ZIP completo.');raise SystemExit(1)
try:
    # Upgrade rewrites pyvenv.cfg and copies native launchers; preserves installed packages.
    venv.EnvBuilder(with_pip=False,upgrade=True).create(str(VENV))
    exe=VENV/'Scripts'/'python.exe'
    result=subprocess.run([str(exe),'-c','import webview, mysql.connector, psutil, bcrypt, PIL, openpyxl, dotenv; print("Entorno local listo.")'],cwd=ROOT)
    raise SystemExit(result.returncode)
except (OSError,ValueError) as e:
    print('No se pudo preparar el entorno local:',e);raise SystemExit(1)
