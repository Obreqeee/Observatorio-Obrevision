"""Recursos visuales administrables de ObreVision.

Los cantos y voces se guardan cuando el esquema MySQL los admite. Nunca ejecutar SQL
procedente de la UI; solo argumentos ligados y claves validadas.
"""
import base64
import binascii
import hashlib
import re

from app.database.db_connection import get_connection
from app.services import sesion_service
from app.media_v3 import EXT as EXTENSIONES, read_local
VISUALES=("fondo_categoria","fondo_general","icono_categoria","icono_interfaz","imagen_juego")
AUDIOS={"audio_canto":"canto","audio_voz":"voz"}
from io import BytesIO
from PIL import Image

TIPOS = frozenset(VISUALES) | frozenset(AUDIOS)
MIMES = EXTENSIONES
MAX_BYTES = 2_900_000


def tipos_audio_disponibles(con):
    return {'audio_canto':'audio_especie','audio_voz':'audio_especie'}


def capacidades():
    con = _conexion()
    try: return tipos_audio_disponibles(con)
    finally: con.close()


def _conexion():
    con = get_connection()
    if con is None:
        raise RuntimeError('MySQL no está disponible.')
    return con


def _imagen_valida(blob, mime):
    if mime not in ('image/png','image/jpeg','image/webp') or not blob or len(blob) > MAX_BYTES:
        raise ValueError('Selecciona un PNG, JPG o WebP de máximo 2,9 MB.')
    ok = (mime == 'image/png' and blob.startswith(b'\x89PNG\r\n\x1a\n')) or (mime == 'image/jpeg' and blob.startswith(b'\xff\xd8\xff')) or (mime == 'image/webp' and len(blob) >= 12 and blob[:4] == b'RIFF' and blob[8:12] == b'WEBP')
    if not ok:
        raise ValueError('El contenido no corresponde al formato de imagen declarado.')
    with Image.open(BytesIO(blob)) as im:
        if im.width * im.height > 50_000_000: raise ValueError('Imagen demasiado grande.')
        im.verify()


def _audio_valido(blob, mime):
    if not blob or len(blob)>MAX_BYTES: raise ValueError('Audio de máximo 2,9 MB.')
    if mime in ('audio/wav','audio/x-wav'):
        import wave
        try:
            with wave.open(BytesIO(blob),'rb') as w:
                if not w.getnframes() or not w.getframerate() or len(w.readframes(w.getnframes())) != w.getnframes()*w.getsampwidth()*w.getnchannels(): raise ValueError('WAV vacío o truncado.')
        except (wave.Error,EOFError) as exc: raise ValueError('WAV PCM inválido.') from exc
    elif mime=='audio/ogg' and blob.startswith(b'OggS'): pass
    elif mime=='audio/mpeg' and (blob.startswith(b'ID3') or (len(blob)>2 and blob[0]==255 and blob[1]&224==224)): pass
    else: raise ValueError('El archivo no corresponde a MP3, WAV PCM u OGG.')


def listar():
    con = _conexion()
    try:
        cur = con.cursor(dictionary=True)
        try:
            cur.execute('''SELECT id_recurso,clave,tipo,id_categoria,id_especie,titulo,
                nombre_archivo,tipo_mime,peso_bytes,revision,activo,actualizado_en
                FROM recursos_interactivos
                WHERE tipo IN ('fondo_categoria','fondo_general','icono_categoria','icono_interfaz','imagen_juego','audio_especie')
                ORDER BY tipo,id_categoria,id_especie,clave''')
            return cur.fetchall()
        finally:
            cur.close()
    finally:
        con.close()


def leer(id_recurso):
    con = _conexion()
    try:
        cur = con.cursor(dictionary=True)
        try:
            cur.execute('SELECT tipo_mime,ruta_relativa,sha256,peso_bytes FROM recursos_interactivos WHERE id_recurso=%s LIMIT 1', (int(id_recurso),))
            r = cur.fetchone()
            if not r or r['tipo_mime'] not in MIMES:
                return None
            data=read_local(r['ruta_relativa'],r['sha256'],r['peso_bytes'])
            if not data and not r['ruta_relativa']:
                cur.execute('SELECT contenido_blob FROM recursos_interactivos WHERE id_recurso=%s AND ruta_relativa IS NULL',(int(id_recurso),))
                legacy=cur.fetchone();data=legacy.get('contenido_blob') if legacy else None
            return (bytes(data),r['tipo_mime']) if data else None
        finally:
            cur.close()
    finally:
        con.close()


def guardar(actor, data):
    if actor.get('rol') not in ('admin', 'obregestor_admin'):
        raise PermissionError('Cuenta no autorizada para editar recursos.')
    tipo = str(data.get('tipo') or '').strip()
    if tipo not in TIPOS:
        raise ValueError('Tipo de recurso no admitido.')
    audio = tipo in AUDIOS
    especie = data.get('id_especie')
    especie = int(especie) if especie not in (None,'') else None
    if audio and (especie is None or especie <= 0): raise ValueError('Selecciona una especie.')
    if not audio and especie is not None: raise ValueError('Este recurso no requiere especie.')
    categoria = data.get('id_categoria')
    categoria = int(categoria) if categoria not in (None, '') else None
    if tipo in ('fondo_categoria', 'icono_categoria') and not categoria:
        raise ValueError('Selecciona una categoría.')
    if tipo not in ('fondo_categoria','icono_categoria') and categoria is not None:
        raise ValueError('Este tipo de recurso no requiere categoría.')
    # Identidad estable para cada fondo/icono. Un reemplazo incrementa revision.
    codigo = str(data.get('clave') or '').strip().lower()
    if categoria is None and not audio and not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,100}', codigo):
        raise ValueError('Indica una clave de al menos tres caracteres para recursos generales.')
    clave = f'audio_canto:{especie}' if audio else (f'{tipo}:{categoria}' if categoria else f'{tipo}:{codigo}')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.:-]{2,139}', clave):
        raise ValueError('La clave del recurso no es válida.')
    mime = str(data.get('mime') or '')
    try:
        blob = base64.b64decode(str(data.get('base64') or ''), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('La imagen codificada no es válida.')
    if audio:
        _audio_valido(blob, mime)
        filename = str(data.get('nombre_archivo') or f'{clave}.{MIMES[mime]}').split('/')[-1].split('\\')[-1][:180]
    else:
        from app.services.imagen_importacion import normalizar
        info = normalizar(blob, tipo, data.get('nombre_archivo') or clave)
        blob, mime, filename = info['bytes'], info['tipo_mime'], info['nombre_archivo']
    titulo = str(data.get('titulo') or clave)[:150]
    con = _conexion()
    try:
        if audio:
            # La clave conserva canto/voz; el ENUM V3 usa audio_especie.
            tipo='audio_especie'
        cur = con.cursor(dictionary=True)
        try:
            from app.publicacion_local import save_shared as enqueue
            if audio:
                cur.execute('SELECT id_especie FROM especies WHERE id_especie=%s FOR UPDATE',(especie,))
                if not cur.fetchone():raise ValueError('La especie no existe.')
            cur.execute("""INSERT INTO recursos_interactivos (clave,tipo,id_categoria,id_especie,titulo,nombre_archivo,tipo_mime,contenido_blob,peso_bytes,revision,activo)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,1,0)
                ON DUPLICATE KEY UPDATE id_recurso=LAST_INSERT_ID(id_recurso)""",(clave,tipo,categoria,especie,titulo,filename,mime,b'',len(blob)))
            ident=cur.lastrowid
            folder=(f'audios/especies/{especie}/{clave.split(":")[0].removeprefix("audio_")}' if audio else
                f'fondos/categorias/{categoria}' if tipo=='fondo_categoria' else 'fondos/general' if tipo=='fondo_general' else
                f'iconos/categorias/{categoria}' if tipo=='icono_categoria' else 'iconos/interfaz' if tipo=='icono_interfaz' else 'imagenes/juegos')
            tid=enqueue(cur,'recurso_interactivo',ident,folder,blob,mime)
            cur.execute('UPDATE recursos_interactivos SET titulo=%s WHERE id_recurso=%s',(titulo,ident))
            if audio:
                cur.execute("UPDATE recursos_interactivos SET activo=0 WHERE id_especie=%s AND tipo='audio_especie' AND id_recurso<>%s",(especie,ident))
            from app.services.auditoria_service import registrar
            sesion_service.iniciar(actor)
            registrar('contenido','recurso_publicado',f'Recurso {clave}, versión {tid}',entidad='recurso',cursor=cur)
            con.commit()
            return {'mensaje':f'Recurso publicado localmente (versión {tid}).','clave':clave}
        finally:
            cur.close()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def estado(actor, ident, activo):
    if actor.get('rol') not in ('admin', 'obregestor_admin'):
        raise PermissionError('Cuenta no autorizada para administrar recursos.')
    if type(activo) is not bool:
        raise ValueError('El estado debe ser verdadero o falso.')
    con = _conexion()
    try:
        cur=con.cursor(dictionary=True)
        try:
            from app.publicacion_local import set_shared_active as hide_or_restore
            # Serializar cambios de audio con la publicación de nuevas pistas.
            cur.execute('SELECT tipo,id_especie FROM recursos_interactivos WHERE id_recurso=%s',(int(ident),))
            target=cur.fetchone()
            if not target:raise ValueError('Recurso inexistente')
            if target['tipo']=='audio_especie' and target['id_especie'] is not None:
                cur.execute('SELECT id_especie FROM especies WHERE id_especie=%s FOR UPDATE',(target['id_especie'],));cur.fetchone()
                if activo:
                    cur.execute("UPDATE recursos_interactivos SET activo=0 WHERE tipo='audio_especie' AND id_especie=%s AND id_recurso<>%s",(target['id_especie'],int(ident)))
            tid=hide_or_restore(cur,'recurso_interactivo',int(ident),activo)
            from app.services.auditoria_service import registrar
            sesion_service.iniciar(actor)
            registrar('contenido','recurso_interactivo_estado',f'Recurso {int(ident)} activo={activo}, versión {tid}',entidad='recurso',cursor=cur)
            con.commit()
            return {'mensaje':'Cambio en cola.' if tid else 'Estado actualizado.'}
        finally:
            cur.close()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
