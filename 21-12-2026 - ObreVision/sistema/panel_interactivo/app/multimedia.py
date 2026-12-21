"""Recuperación local de multimedia. Nunca modifica MySQL ni borra archivos."""
from __future__ import annotations
import hashlib
import os
import shutil
from pathlib import Path
from . import rutas_recursos as rr
from .repository import Repository

EXT={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp','audio/mpeg':'.mp3','audio/ogg':'.ogg','audio/wav':'.wav','audio/x-wav':'.wav'}
SPECS={
 'imagen_especie':('imagenes_especies','id_imagen','version_recurso','imagen_blob'),
 'recurso_interactivo':('recursos_interactivos','id_recurso','revision','contenido_blob'),
 'captura_ia':('avistamientos_recientes','id_reciente','version_recurso','imagen_blob'),
}

def desktop_path():
    if os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k,'Desktop')[0]))
        except OSError:pass
    return Path.home()/'Desktop'

def relative_path(kind,row,digest):
    _,pk,ver,_=SPECS[kind]; ident=int(row[pk]); name=f'{ident}-v{int(row[ver])}-{digest[:16]}{EXT[row["tipo_mime"]]}'
    if row.get('ruta_relativa'):return row['ruta_relativa']
    if kind=='imagen_especie':
        sub='iconos' if row['tipo_imagen']=='icono' else 'imagenes/'+(row.get('sexo') or 'no_especificado')
        return f'especies/{int(row["id_especie"])}/{sub}/{name}'
    if kind=='captura_ia':return f'capturas/{ident}/{name}'
    typ=row['tipo']; sid=row.get('id_especie'); cid=row.get('id_categoria')
    prefix={'fondo_categoria':f'categorias/{cid}/fondos','fondo_general':'fondos','icono_categoria':f'categorias/{cid}/iconos','icono_interfaz':'iconos_interfaz','audio_especie':f'especies/{sid}/audios','audio_ambiente':'audios/ambiente','audio_interfaz':'audios/efectos','audio_juego':'minijuegos','imagen_juego':'minijuegos','marca':'marca','otro':'otros'}[typ]
    return f'{prefix}/{name}'

def materializar(repo, kind, row):
    table,pk,ver,blobcol=SPECS[kind]
    mime=row.get('tipo_mime');route=row.get('ruta_relativa');sha=row.get('sha256') or row.get('sha_blob')
    if mime not in EXT:return None
    if route and not sha:return None
    if route and rr.read(route,mime,sha):return route,sha
    if sha and not route:
        rel=relative_path(kind,row,sha)
        if rr.read(rel,mime,sha):return rel,sha
    # Only recover bytes that belong to this exact published version.
    rows=repo.query(f'SELECT {blobcol} AS contenido FROM {table} WHERE {pk}=? AND {ver}=?',(row[pk],row[ver]))
    blob=rows[0].get('contenido') if rows else None
    if blob and (not sha or hashlib.sha256(bytes(blob)).hexdigest()==sha):
        data=bytes(blob)
    elif sha:
        rows=repo.query('SELECT c.contenido FROM transferencias_contenido c JOIN transferencias_recursos t USING(id_transferencia) WHERE t.sha256=? LIMIT 1',(sha,))
        data=bytes(rows[0]['contenido']) if rows and rows[0].get('contenido') else None
    else:data=None
    if not data:return None
    digest=hashlib.sha256(data).hexdigest()
    if sha and digest!=sha:return None
    rel=relative_path(kind,row,digest);path=rr.validate(rel,mime,data,digest,len(data))
    if path.exists() and path.read_bytes()!=data:return None
    if not path.exists():rr.atomic(path,data)
    return rel,digest


def export_rows(records, transfers, dest, install=True):
    """Writes validated bytes, archives old sightings outside runtime and returns guarded SQL."""
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    missing=[];updates=[];count=0; permanent=0
    # A transfer is only eligible if the bytes match the published row hash exactly.
    byhash={}
    for t in transfers:
        data=t.get('contenido')
        if data:
            data=bytes(data);sha=hashlib.sha256(data).hexdigest()
            if sha==t.get('sha256'):byhash[sha]=data
    for kind, row in records:
        table,pk,ver,blobcol=SPECS[kind]; ident=int(row[pk]); mime=row.get('tipo_mime');route=row.get('ruta_relativa'); expected=row.get('sha256')
        try:
            if mime not in EXT:raise ValueError('formato no admitido')
            data=rr.read(route,mime,expected) if route and expected else None
            blob=row.get(blobcol)
            if not data and blob:
                candidate=bytes(blob)
                if not route or (expected and hashlib.sha256(candidate).hexdigest()==expected):data=candidate
            if not data and expected:data=byhash.get(expected)
            if not data:raise ValueError('archivo no disponible')
            digest=hashlib.sha256(data).hexdigest()
            if expected and digest!=expected:raise ValueError('hash no coincide')
            rel=relative_path(kind,row,digest); local=rr.validate(rel,mime,data,digest,len(data))
            out=dest/rel
            # Existing files are not overwritten by different bytes.
            if out.exists() and out.read_bytes()!=data:raise ValueError('conflicto en copia de escritorio')
            if not out.exists():rr.atomic(out,data)
            if kind!='captura_ia':
                if install:
                    if local.exists() and local.read_bytes()!=data:raise ValueError('conflicto en contenido local')
                    if not local.exists():rr.atomic(local,data)
                permanent+=1
                if not route:
                    size_col='tamano_bytes' if kind=='imagen_especie' else 'peso_bytes'
                    # rel consists only of safe path segments validated above; no SQL input interpolated unvalidated.
                    updates.append(f"UPDATE {table} SET ruta_relativa='{rel}', sha256='{digest}', {size_col}={len(data)} WHERE {pk}={ident} AND {ver}={int(row[ver])} AND ruta_relativa IS NULL AND SHA2({blobcol},256)='{digest}' AND activo=1;")
            elif install and row.get('vigente'):
                if not local.exists():rr.atomic(local,data)
                elif local.read_bytes()!=data:raise ValueError('conflicto en captura local')
            count+=1
        except (ValueError,OSError,KeyError,TypeError) as e:
            missing.append(f'{table} {ident}: {e}')
    return count,permanent,missing,updates

def sql_text(updates):
    return '-- Ejecutar como DBA SOLO después de copiar y verificar los archivos de contenido.\n-- No elimina los BLOB originales; filas cambiadas no se tocan.\nUSE obrevision_db;\nSTART TRANSACTION;\n'+'\n'.join(updates)+'\nCOMMIT;\n'

def main():
    from .secure_config import safe_error
    try:
        repo=Repository();rr.prepare()
        records=[]
        for kind,(table,pk,ver,blobcol) in SPECS.items():
            if kind=='captura_ia':sql=f'SELECT *, (expira_en > NOW()) AS vigente FROM {table} WHERE imagen_blob IS NOT NULL OR ruta_relativa IS NOT NULL'
            else:sql=f'SELECT * FROM {table} WHERE activo=1'
            records.extend((kind,row) for row in repo.query(sql))
        transfers=repo.query('SELECT t.sha256,c.contenido FROM transferencias_recursos t JOIN transferencias_contenido c USING(id_transferencia)')
        dest=desktop_path()/'ObreVision_Multimedia'
        count,permanent,missing,updates=export_rows(records,transfers,dest)
        from .catalogo_local import exportar, ARCHIVO
        exportar(repo)
        if ARCHIVO.is_file():shutil.copy2(ARCHIVO,dest/'catalogo_local.json')
        shutil.copy2(rr.ROOT/'translations_en.json',dest/'translations_en.json')
        # Preserve bundled assets without overwriting the user's desktop edits.
        factory=rr.ROOT/'assets'
        for src in factory.rglob('*'):
            if not src.is_file():continue
            dst=dest/'assets'/src.relative_to(factory)
            if dst.exists():
                if dst.read_bytes()!=src.read_bytes():missing.append(f'Conflicto en copia de escritorio: {dst.relative_to(dest)}')
            else:
                dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        (dest/'publicar_rutas.sql').write_text(sql_text(updates),encoding='utf-8')
        (dest/'faltantes.txt').write_text('\n'.join(missing) or 'Sin faltantes.',encoding='utf-8')
        print(f'Exportados {count} archivos ({permanent} permanentes). Faltantes: {len(missing)}.\nEscritorio: {dest}\nContenido local: {rr.ROOT}')
        if missing:print('\n'.join(missing))
        print('No se modificó MySQL. publicar_rutas.sql es opcional y se ejecuta como DBA.')
        return 0 if not missing else 2
    except Exception as e:print('Error de extracción:',safe_error(e));return 1
if __name__=='__main__':raise SystemExit(main())
