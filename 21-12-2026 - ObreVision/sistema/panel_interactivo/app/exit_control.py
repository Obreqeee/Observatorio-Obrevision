"""PIN de salida local con espera tras intentos fallidos.

- Con MySQL conectado: solo sirve el PIN institucional configurado (perfil cifrado).
- Sin conexión con MySQL: además del PIN institucional se acepta el PIN de respaldo
  PIN_SIN_CONEXION, para no dejar el kiosco bloqueado si la base de datos se cae.
"""
import hmac, threading, time
from .secure_config import load_profile, CredentialError
_lock=threading.Lock()
_failures=0
_until=0.0

PIN_SIN_CONEXION='123456'


def _iguales(a,b):
    return isinstance(a,str) and isinstance(b,str) and hmac.compare_digest(a.encode('utf-8'),b.encode('utf-8'))


def _mysql_conectado():
    """Prueba MySQL en el momento de salir. Ante cualquier error se considera sin conexión."""
    try:
        from . import catalogo_local
        return bool(catalogo_local.conectado(forzar=True))
    except Exception:
        return False


def verify_pin(candidate):
    global _failures,_until
    with _lock:
        if time.monotonic() < _until:return False
        configured=None
        try: configured=load_profile('interactivo')['pin']
        except CredentialError:
            # Panel aún sin configurar (sin perfil): se permite cerrar para no dejar
            # el kiosco bloqueado. Con perfil dañado o ilegible solo vale el PIN de respaldo.
            from .secure_config import _path
            if not _path('interactivo').exists():return True
        ok=configured is not None and _iguales(candidate,configured)
        if not ok and _iguales(candidate,PIN_SIN_CONEXION) and not _mysql_conectado():
            ok=True
            print('[Salida] PIN de respaldo aceptado: MySQL sin conexión.',flush=True)
        if ok:_failures=0;_until=0.0
        else:
            _failures+=1
            if _failures>=5:_until=time.monotonic()+30;_failures=0
        return ok

def new_exit_event():return threading.Event()
