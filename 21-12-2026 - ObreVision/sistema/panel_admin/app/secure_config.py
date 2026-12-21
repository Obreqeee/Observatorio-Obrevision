"""ObreVision: configuración privada por perfil de Windows (DPAPI, usuario actual)."""
from __future__ import annotations
import ctypes, getpass, json, os, sys, tempfile, warnings
try:
    from ctypes import wintypes
except (ImportError, ValueError):  # [obrevision-linux]
    class wintypes:  # solo para definir Blob fuera de Windows
        DWORD = ctypes.c_uint32; BOOL = ctypes.c_int
from pathlib import Path

PROFILES = {'interactivo':'obrevision_app','vision':'obrevision_ia','admin':'obregestor_app'}
class CredentialError(RuntimeError): pass

# [obrevision-linux] Linux: sin DPAPI. El perfil es JSON en un archivo 0600 dentro de una
# carpeta 0700 del usuario; se rechaza si otro usuario puede leerlo.
def _posix_crypt(data: bytes, decrypt=False) -> bytes:
    return bytes(data)

def _posix_harden(folder: Path) -> None:
    if os.name == 'nt': return
    base = private_dir()
    for p in [folder, *folder.parents]:
        try: os.chmod(p, 0o700)
        except OSError: pass
        if p == base: break

def _read_private(path: Path) -> bytes:
    if os.name != 'nt':
        st = os.stat(path)
        if st.st_uid != os.getuid():
            raise CredentialError('El archivo de credenciales pertenece a otro usuario.')
        if st.st_mode & 0o077:
            raise CredentialError('Permisos inseguros en credenciales: ejecuta chmod 600 ' + str(path))
    return path.read_bytes()

class Blob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]

def _crypt(data: bytes, decrypt=False) -> bytes:
    if os.name != 'nt':
        return _posix_crypt(data, decrypt)  # [obrevision-linux]
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buf = ctypes.create_string_buffer(data)
    inp = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    out = Blob()
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    try:
        if not fn(ctypes.byref(inp), None, None, None, None, 1, ctypes.byref(out)):
            raise CredentialError('Windows no pudo acceder al almacén seguro. Reconfigura con tu cuenta actual.')
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.memset(buf, 0, len(data))
        if out.pbData:
            if decrypt: ctypes.memset(out.pbData, 0, out.cbData)
            kernel.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))

def private_dir() -> Path:
    return Path(__file__).resolve().parents[1] / 'runtime' / 'configuracion'

def _path(profile):
    if profile not in PROFILES: raise CredentialError('Perfil desconocido.')
    ext = '.dpapi' if os.name == 'nt' else '.json'  # [obrevision-linux]
    local=private_dir() / 'credenciales' / (profile + ext)
    if profile=='interactivo' and not local.exists():
        sibling=Path(__file__).resolve().parents[2]/'panel_interactivo'/'runtime'/'configuracion'/'credenciales'/('interactivo'+ext)
        if sibling.is_file():return sibling
    return local

def _validate(profile, data):
    if profile not in PROFILES or not isinstance(data, dict) or data.get('profile') != profile:
        raise CredentialError('El perfil de credenciales no corresponde a este sistema.')
    for k in ('host','database','user','password'):
        if not isinstance(data.get(k),str) or not data[k].strip(): raise CredentialError('Configuración incompleta.')
    if data['host'].lower() not in ('127.0.0.1','localhost','::1'):
        # MySQL en otro equipo (p. ej. la Jetson): solo con TLS verificado contra la CA de ese servidor.
        ca=data.get('ssl_ca')
        if not isinstance(ca,str) or not Path(ca).is_file():
            raise CredentialError('MySQL remoto requiere el archivo CA del servidor para TLS verificado.')
    if data['user'].lower() == 'root': raise CredentialError('No se permite root como cuenta de aplicación.')
    if not isinstance(data.get('port'),int) or not 1 <= data['port'] <= 65535:
        raise CredentialError('Puerto MySQL inválido.')
    if profile == 'interactivo' and (not isinstance(data.get('pin'),str) or not data['pin'].isascii() or not data['pin'].isdigit() or not 6 <= len(data['pin']) <= 12):
        raise CredentialError('Configura un PIN numérico de 6 a 12 dígitos.')
    return data

def load_profile(profile):
    try:
        return _validate(profile,json.loads(_crypt(_read_private(_path(profile)), True)))
    except CredentialError: raise
    except (OSError, ValueError, TypeError):
        raise CredentialError('Credenciales no configuradas o dañadas. Ejecuta CONFIGURAR_CREDENCIALES.bat (Windows) u obrevision-credenciales admin (Linux).') from None

def _ajustes(data):
    settings={k:data[k] for k in ('host','port','database','user','password')}
    if data['host'].lower() not in ('127.0.0.1','localhost','::1'):
        settings.update(ssl_ca=data['ssl_ca'],ssl_verify_cert=True,ssl_verify_identity=True,ssl_disabled=False)
    return settings

def mysql_settings(profile):
    return _ajustes(load_profile(profile))

def save_profile(profile, data):
    _validate(profile,data)
    # Evita compartir una cuenta MySQL entre paneles en este perfil Windows.
    for other in PROFILES:
        if other == profile or not _path(other).exists(): continue
        old = load_profile(other)
        if old['user'].casefold() == data['user'].casefold():
            raise CredentialError('Usa una cuenta MySQL distinta para cada panel.')
        if old['password'] == data['password']:
            raise CredentialError('Usa una contraseña MySQL distinta para cada panel.')
    path = _path(profile)
    payload = _crypt(json.dumps(data,ensure_ascii=False).encode('utf-8'))
    path.parent.mkdir(parents=True,exist_ok=True); _posix_harden(path.parent)  # [obrevision-linux]
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as f: f.write(payload)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def configure(profile):
    # [obrevision-linux] también disponible en Linux (archivo 0600)
    if not sys.stdin.isatty(): raise CredentialError('Abre el configurador en una consola interactiva.')
    try: prev = load_profile(profile)
    except CredentialError: prev = {}
    def ask(label, default): return input(f'{label} [{default}]: ').strip() or str(default)
    print('\nPerfil:',profile, '— utiliza una cuenta MySQL exclusiva, previamente creada.')
    data={'profile':profile, 'host':ask('Servidor',prev.get('host','127.0.0.1')),
          'port':int(ask('Puerto',prev.get('port',3306))), 'database':ask('Base',prev.get('database','obrevision_db')),
          'user':ask('Usuario MySQL',prev.get('user',PROFILES[profile]))}
    if data['host'].lower() not in ('127.0.0.1','localhost','::1'):
        data['ssl_ca']=str(Path(ask('Ruta del certificado CA de MySQL',prev.get('ssl_ca',''))).strip(chr(34)).expanduser().resolve())
    def hidden(prompt):
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            try:return getpass.getpass(prompt)
            except getpass.GetPassWarning:raise CredentialError('No se puede ocultar la entrada en esta consola. Usa CMD de Windows.') from None
    data['password']=hidden('Contraseña MySQL (oculta): ')
    if data['password'] != hidden('Repite la contraseña: '): raise CredentialError('Las contraseñas no coinciden.')
    if profile=='interactivo':
        data['pin']=hidden('PIN de salida (6 a 12 dígitos, oculto): ')
        if data['pin'] != hidden('Repite el PIN: '): raise CredentialError('Los PIN no coinciden.')
        if len(set(data['pin']))<3 or data['pin'] in ('123456','12345678','123456789','987654','654321'):
            raise CredentialError('Elige un PIN menos predecible.')
    _validate(profile,data)
    try:
        import mysql.connector
        with mysql.connector.connect(**_ajustes(data),connection_timeout=5,use_pure=True) as cn:
            with cn.cursor() as cur:
                cur.execute('SELECT COUNT(*) FROM dispositivos');cur.fetchone()
    except Exception:
        raise CredentialError('No se pudo acceder a MySQL o al esquema importado. Revisa las credenciales y permisos.') from None
    save_profile(profile,data)
    print('Conexión MySQL comprobada. Credenciales guardadas ' + ('con DPAPI.' if os.name == 'nt' else 'en archivo privado (0600).'))

def safe_error(error):
    # MySQL/driver messages may expose connection details. Do not serialize them.
    if error.__class__.__module__.startswith(('mysql','pymysql')):
        return 'Error de MySQL. Comprueba conexión, esquema y permisos.'
    import re
    text=str(error)
    text=re.sub(r'(?i)(?:rtsp|https?)://[^\s<>"\']+', '[URL oculta]',text)
    for profile in PROFILES:
        try:
            data=load_profile(profile)
            for key in ('password','pin'):
                if data.get(key):text=text.replace(data[key],'[oculto]')
        except CredentialError:pass
    return text[:400] or 'No se pudo completar la operación.'

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('profile',choices=[*PROFILES,'todos']);p.add_argument('--check',action='store_true')
    a=p.parse_args(); selected=list(PROFILES) if a.profile=='todos' else [a.profile]
    try:
        for profile in selected:
            if a.check: load_profile(profile); print(profile+': configuración segura disponible.')
            else: configure(profile)
        return 0
    except (CredentialError,ValueError,OSError,KeyboardInterrupt,EOFError) as e:
        print(str(e) if isinstance(e,CredentialError) else 'Configuración cancelada o inválida. No se guardó el perfil actual.')
        return 1

if __name__=='__main__': raise SystemExit(main())
