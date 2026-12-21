"""Contrato de archivos V3, compartido por productor y receptor."""
import hashlib, os, re, tempfile, uuid
from pathlib import Path, PurePosixPath
from io import BytesIO

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent / 'panel_interactivo' / 'contenido'
RUNTIME = BASE / 'runtime'
FOLDERS = {'especies','imagenes','iconos','fondos','audios','categorias','iconos_interfaz','minijuegos','capturas','marca','otros'}
MAX = 8 * 1024 * 1024
EXT = {'image/png':'png','image/jpeg':'jpg','image/webp':'webp','audio/mpeg':'mp3','audio/wav':'wav','audio/x-wav':'wav','audio/ogg':'ogg'}

def safe_path(relative, root=None):
    root = Path(root or ROOT)
    if not isinstance(relative,str) or len(relative)>500 or not relative or '\\' in relative:
        raise ValueError('Ruta multimedia inválida')
    parts=relative.split('/')
    if len(parts)<2 or parts[0] not in FOLDERS or any(not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}',p) or p.endswith('.') or p.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for p in parts):
        raise ValueError('Ruta multimedia no autorizada')
    def check(p):
        if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()) or (p.exists() and getattr(p.lstat(),'st_file_attributes',0)&0x400):
            raise ValueError('Enlace no autorizado')
    check(root)
    p=root
    for part in parts:
        p=p/part;check(p)
    if not p.resolve().is_relative_to(root.resolve()):raise ValueError('Ruta fuera de contenido')
    return p

def validate(data,mime):
    if not data or len(data)>MAX or mime not in EXT:raise ValueError('Tamaño o tipo inválido')
    if mime.startswith('image/'):
        from PIL import Image
        with Image.open(BytesIO(data)) as im:
            if im.format != {'image/png':'PNG','image/jpeg':'JPEG','image/webp':'WEBP'}[mime] or im.width*im.height>25_000_000:raise ValueError('Imagen inválida')
            im.verify()
    elif mime in ('audio/wav','audio/x-wav'):
        import wave
        with wave.open(BytesIO(data),'rb') as w:
            if not w.getnframes() or len(w.readframes(w.getnframes()))!=w.getnframes()*w.getsampwidth()*w.getnchannels():raise ValueError('WAV inválido')
    elif mime=='audio/ogg' and not data.startswith(b'OggS'):raise ValueError('OGG inválido')
    elif mime=='audio/mpeg' and not (data.startswith(b'ID3') or len(data)>2 and data[0]==255 and data[1]&224==224):raise ValueError('MP3 inválido')

def digest(data):return hashlib.sha256(data).hexdigest()

def publish(relative,data,mime,sha,size,root=None):
    validate(data,mime)
    if len(data)!=int(size) or digest(data)!=sha:raise ValueError('Integridad SHA-256/tamaño incorrecta')
    p=safe_path(relative,root)
    if p.suffix.lower() not in ({'.jpg','.jpeg'} if mime=='image/jpeg' else {'.'+EXT[mime]}):raise ValueError('Extensión incompatible con MIME')
    if root is None and not ROOT.is_dir():raise ValueError('Falta panel_interactivo/contenido junto a panel_admin')
    if p.exists() and (p.stat().st_size!=int(size) or digest(p.read_bytes())!=sha):raise ValueError('Ruta ocupada por contenido diferente; usa otra versión')
    p.parent.mkdir(parents=True,exist_ok=True)
    p=safe_path(relative,root)
    if p.is_file() and p.stat().st_size==size and digest(p.read_bytes())==sha:return p
    fd,tmp=tempfile.mkstemp(prefix='.ov-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return p

def read_local(relative,sha=None,size=None,root=None):
    if not relative:return None
    try:
        p=safe_path(relative,root)
        if not p.is_file() or p.stat().st_size>MAX or (size is not None and p.stat().st_size!=int(size)):return None
        b=p.read_bytes()
        return b if b and (not sha or digest(b)==sha) else None
    except (OSError,ValueError):return None

def installation_uuid():
    # Identidad local, no distribuir este archivo ni copiarlo a otro equipo.
    p=RUNTIME/'uuid_instalacion.txt'
    p.parent.mkdir(parents=True,exist_ok=True)
    try:return str(uuid.UUID(p.read_text(encoding='ascii').strip()))
    except FileNotFoundError:
        ident=str(uuid.uuid4())
        try:
            with p.open('x',encoding='ascii') as f:f.write(ident)
            return ident
        except FileExistsError:return str(uuid.UUID(p.read_text(encoding='ascii').strip()))

def register(cur,role):
    import socket
    ident=installation_uuid()
    cur.execute('SELECT id_dispositivo,tipo_sistema,activo FROM dispositivos WHERE uuid_instalacion=%s',(ident,))
    row=cur.fetchone()
    if not row:
        cur.execute('INSERT INTO dispositivos (nombre_dispositivo,tipo_sistema,uuid_instalacion) VALUES (%s,%s,%s)',(socket.gethostname()[:100],role,ident))
        return cur.lastrowid
    if row['tipo_sistema']!=role or not row['activo']:raise ValueError('Dispositivo retirado o rol incorrecto')
    return row['id_dispositivo']
