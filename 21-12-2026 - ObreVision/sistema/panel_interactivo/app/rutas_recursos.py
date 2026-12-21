"""Almacenamiento local por instalación; nunca interpreta rutas como órdenes de SO."""
from pathlib import Path, PurePosixPath
import hashlib, os, re, tempfile, json, uuid, stat
from . import config_local
BASE = Path(__file__).resolve().parents[1]
DATA = BASE / 'runtime'
ROOT = BASE / 'contenido'
MAX_BYTES = 8*1024*1024
MIMES = {'image/png':{'.png'},'image/jpeg':{'.jpg','.jpeg'},'image/webp':{'.webp'},'audio/mpeg':{'.mp3'},'audio/ogg':{'.ogg'},'audio/wav':{'.wav'},'audio/x-wav':{'.wav'}}
FOLDERS = ('assets','especies','imagenes/especies','iconos/especies','iconos/categorias','audios/especies','categorias','fondos','iconos_interfaz','audios/ambiente','audios/efectos','minijuegos','capturas','marca','otros')

def prepare():
    for sub in FOLDERS: (ROOT/sub).mkdir(parents=True,exist_ok=True)
    for sub in ('configuracion','transferencias','logs'): (DATA/sub).mkdir(parents=True,exist_ok=True)

def resolve(relative):
    if not isinstance(relative,str) or len(relative)>500 or not relative or '\\' in relative: raise ValueError('ruta relativa inválida')
    parts=relative.split('/')
    if len(parts)<2 or parts[0] not in {x.split('/')[0] for x in FOLDERS}: raise ValueError('directorio no permitido')
    for part in parts:
        if not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}',part) or part.endswith('.') or part.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}: raise ValueError('segmento inválido')
    if ROOT.is_symlink() or (ROOT.exists() and getattr(ROOT.lstat(),'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024)):
        raise ValueError('raíz de contenido no permitida')
    path=ROOT.joinpath(*parts)
    # No enlaces simbólicos ni junctions que redirijan a otra carpeta.
    for p in [ROOT.joinpath(*parts[:i]) for i in range(1,len(parts)+1)]:
        if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()): raise ValueError('enlace no permitido')
        if p.exists() and getattr(p.lstat(),'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024):raise ValueError('punto de reanálisis no permitido')
    if not path.resolve().is_relative_to(ROOT.resolve()): raise ValueError('ruta fuera del contenido')
    return path

def validate(relative,mime,blob,sha,size):
    path=resolve(relative)
    if mime not in MIMES or path.suffix.lower() not in MIMES[mime]: raise ValueError('formato no permitido')
    if not 0<len(blob)<=MAX_BYTES or len(blob)!=size or hashlib.sha256(blob).hexdigest()!=str(sha).lower(): raise ValueError('tamaño o SHA-256 incorrecto')
    if mime.startswith('image/'):
        from PIL import Image
        from io import BytesIO
        with Image.open(BytesIO(blob)) as im:
            if im.format != {'image/png':'PNG','image/jpeg':'JPEG','image/webp':'WEBP'}[mime] or im.width*im.height>25000000: raise ValueError('imagen inválida')
            im.verify()
    elif mime in ('audio/wav','audio/x-wav'):
        if not(blob[:4]==b'RIFF' and blob[8:12]==b'WAVE'): raise ValueError('WAV inválido')
    elif mime=='audio/ogg' and blob[:4]!=b'OggS': raise ValueError('OGG inválido')
    elif mime=='audio/mpeg' and not(blob[:3]==b'ID3' or (len(blob)>1 and blob[0]==255 and blob[1]&224==224)): raise ValueError('MP3 inválido')
    return path

def atomic(path, blob):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.tmp-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(blob); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def read(relative,mime,sha=None):
    if not relative or mime not in MIMES:return None
    try:
        path=resolve(relative)
        if path.suffix.lower() not in MIMES[mime] or path.stat().st_size>MAX_BYTES:return None
        blob=path.read_bytes()
        if not blob or (sha and hashlib.sha256(blob).hexdigest()!=str(sha).lower()):return None
        return blob
    except (OSError,ValueError):return None

def installation_uuid():
    prepare(); p=DATA/'configuracion'/'uuid_instalacion.txt'
    try:return str(uuid.UUID(p.read_text('ascii').strip()))
    except FileNotFoundError:
        value=str(uuid.uuid4())
        try:
            with p.open('x',encoding='ascii') as f:f.write(value)
        except FileExistsError:return str(uuid.UUID(p.read_text('ascii').strip()))
        return value

def species_dirs(ident):
    for sub in ('imagenes','iconos','audios'):resolve(f'especies/{int(ident)}/{sub}').mkdir(parents=True,exist_ok=True)


def available(relative):
    if not relative:return True  # BLOB legado; se consulta sólo cuando se muestra
    try:return resolve(relative).is_file()
    except (ValueError,OSError):return False


def asset_path(relative):
    path=resolve('assets/'+relative)
    if not path.is_file() or path.suffix.lower() not in {'.png','.jpg','.jpeg','.webp','.svg','.mp3','.wav','.ogg','.json','.woff','.woff2'}:
        raise ValueError('Recurso estático no disponible')
    return path
