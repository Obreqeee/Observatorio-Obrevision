"""Verifica carga y una inferencia sintética con los pesos locales. No usa MySQL."""
from pathlib import Path
import os
os.environ.setdefault('YOLO_AUTOINSTALL','false')
from ultralytics import YOLO
import numpy as np
import torch
p=Path(__file__).resolve().parents[1]/'assets/models/best.pt'
if not p.is_file():raise SystemExit('Falta best.pt')
m=YOLO(str(p))
preferencia=os.getenv('OBREVISION_DEVICE','auto').lower()
if preferencia=='cuda' and not torch.cuda.is_available():
    raise RuntimeError('Se solicito CUDA pero no esta disponible.')
device=0 if preferencia!='cpu' and torch.cuda.is_available() else 'cpu'
print('PyTorch:',torch.__version__,'| CUDA:',torch.version.cuda, '| GPU:',torch.cuda.get_device_name(0) if device==0 else 'CPU')
print('Modelo:',p.name,'| Dispositivo:',device,'| Clases:',m.names)
r=m.predict(np.zeros((320,320,3),dtype=np.uint8),imgsz=320,device=device,verbose=False,save=False)
assert len(r)==1
print('Inferencia de prueba OK. Abre el detector y selecciona un video real para evaluar reconocimiento.')

# Prueba adicional con una fotografía educativa que ya existe en el interactivo.
# Es una prueba rápida de inferencia, no una evaluación de precisión.
import json, cv2
root=p.parents[3]/'panel_interactivo'/'contenido'
try:
    catalog=json.loads((root/'catalogo_local.json').read_text(encoding='utf-8'))
    photos=[i for i in catalog.get('imagenes',[]) if i.get('tipo_imagen')=='ficha' and i.get('ruta_relativa')]
    for i in photos:
        path=(root/i['ruta_relativa']).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():continue
        frame=cv2.imdecode(np.frombuffer(path.read_bytes(),dtype=np.uint8),cv2.IMREAD_COLOR)
        if frame is None:continue
        result=m.predict(frame,imgsz=640,device=device,verbose=False,save=False)[0]
        print('Foto de prueba:',path.name)
        print('Detecciones:',[(m.names[int(c)],round(float(v),3)) for c,v in zip(result.boxes.cls,result.boxes.conf)])
        break
except (OSError,ValueError,KeyError):
    print('No se encontró una foto educativa local; la inferencia sintética ya fue comprobada.')
