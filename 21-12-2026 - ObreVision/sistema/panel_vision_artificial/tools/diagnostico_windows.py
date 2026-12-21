#!/usr/bin/env python3
"""Diagnóstico no destructivo, sin imprimir secretos ni modificar MySQL."""
import importlib
import os
import platform
import shutil
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
print('\nOBREVISION IA V3 | Diagnóstico Windows')
print('Python:',sys.version.split()[0], '| Arquitectura:',platform.machine(), '| Sistema:',platform.system())
print('SO:',platform.platform())
for modulo in ('cv2','torch','torchvision','ultralytics','customtkinter','PIL','mysql.connector','dotenv','psutil','webview'):
    try:
        mod=importlib.import_module(modulo)
        print(f'  {modulo:19s} OK',getattr(mod,'__version__',''))
    except Exception as e:
        print(f'  {modulo:19s} NO DISPONIBLE ({type(e).__name__}: {e})')
try:
    import torch
    print('PyTorch:',torch.__version__,'| CUDA compilada:',torch.version.cuda)
    print('CUDA disponible:',torch.cuda.is_available())
    if torch.cuda.is_available():print('GPU:',torch.cuda.get_device_name(0))
except Exception:pass
for modelo in ('best.pt','best2.pt','best3.pt'):
    f=ROOT/'assets'/'models'/modelo
    print('Modelo',modelo,':',f'{f.stat().st_size//1024//1024} MB' if f.is_file() else 'NO INSTALADO')
print('Ventana integrada: Tk/Pillow; probar en el escritorio')
sys.path.insert(0,str(ROOT))
from secure_config import load_profile, CredentialError
try:
    load_profile('vision'); print('Perfil MySQL: CONFIGURADO (sin mostrar datos)')
except CredentialError:
    print('Perfil MySQL: configurar con CONFIGURAR_VISION.bat, opción 2')
print('Visor: ventana Python única, sin navegador ni servidor web de video')
print('Si CUDA=False, se usará CPU. Para GPU NVIDIA comprueba PyTorch y el controlador.')
