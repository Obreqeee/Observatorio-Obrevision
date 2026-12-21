"""Resumen de datos reales y recepción de capturas destinada a ObreGestor."""
import time
from pathlib import Path
from app import repository as repo
from app.media_v3 import ROOT, read_local, publish, safe_path, digest

MIMES=('image/jpeg','image/png','image/webp')
def dashboard():
    result=repo.summary()
    result['recientes']=repo.query('''SELECT r.id_reciente,r.fecha_hora,r.confianza_maxima,r.cantidad_detectada,r.origen,e.nombre_comun,
         r.ruta_relativa,r.sha256,r.tamano_bytes,CASE WHEN OCTET_LENGTH(r.imagen_blob)>0 THEN 1 ELSE 0 END AS legado
         FROM avistamientos_recientes r JOIN especies e USING(id_especie)
         WHERE (r.expira_en IS NULL OR r.expira_en>NOW()) ORDER BY r.fecha_hora DESC LIMIT 12''')
    for r in result['recientes']:
        rel=r.pop('ruta_relativa');sha=r.pop('sha256');size=r.pop('tamano_bytes')
        r['foto']=bool(r.pop('legado') or read_local(rel,sha,size))
    result['cola']=repo.query("SELECT estado,COUNT(*) AS n FROM transferencias_recursos GROUP BY estado")
    result['solicitudes']=repo.query("SELECT COUNT(*) AS n FROM solicitudes_eliminacion WHERE estado='pendiente'")[0]['n']
    result['sistemas']=repo.query('''SELECT d.id_dispositivo,d.nombre_dispositivo,d.tipo_sistema,d.activo,
        MAX(t.fecha) AS ultima_muestra FROM dispositivos d LEFT JOIN telemetria_sistemas t USING(id_dispositivo)
        GROUP BY d.id_dispositivo,d.nombre_dispositivo,d.tipo_sistema,d.activo ORDER BY d.tipo_sistema,d.id_dispositivo''')
    return result

def capture(ident):
    cn=repo.mysql_conn();cur=cn.cursor(dictionary=True)
    try:
        cur.execute('''SELECT imagen_blob,tipo_mime,ruta_relativa,sha256,tamano_bytes FROM avistamientos_recientes
            WHERE id_reciente=%s AND (expira_en IS NULL OR expira_en>NOW())''',(int(ident),));r=cur.fetchone()
        if not r:return None
        mime=r['tipo_mime'] or 'image/jpeg'
        if mime not in MIMES:return None
        data=read_local(r['ruta_relativa'],r['sha256'],r['tamano_bytes']) or r['imagen_blob']
        return (bytes(data),mime) if data else None
    finally:cur.close();cn.close()

def receive_captures(cn,device):
    cur=cn.cursor(dictionary=True)
    try:
        cur.execute('''SELECT t.id_transferencia,t.id_recurso,t.ruta_relativa,t.tipo_mime,t.sha256,t.tamano_bytes
            FROM transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia)
            WHERE d.id_dispositivo=%s AND t.tipo_recurso='captura_ia' AND t.estado IN ('pendiente','en_proceso')
            AND t.expira_en>NOW(6) AND d.estado IN ('pendiente','error') AND d.intentos<10
            AND (d.ultimo_intento_en IS NULL OR d.ultimo_intento_en<NOW(6)-INTERVAL 5 SECOND)
            ORDER BY t.id_transferencia LIMIT 10 FOR UPDATE''',(device,))
        for t in cur.fetchall():
            tid=t['id_transferencia'];err=None
            try:
                cur.execute('SELECT ruta_relativa,sha256,tamano_bytes FROM avistamientos_recientes WHERE id_reciente=%s AND expira_en>NOW(6)',(t['id_recurso'],));meta=cur.fetchone()
                if not meta or any(meta[k]!=t[k] for k in ('ruta_relativa','sha256','tamano_bytes')):raise ValueError('Captura vencida o referencia distinta.')
                if not t['ruta_relativa'].startswith(f"capturas/{int(t['id_recurso'])}/"):raise ValueError('Ruta de captura inválida.')
                cur.execute('SELECT contenido FROM transferencias_contenido WHERE id_transferencia=%s',(tid,));r=cur.fetchone()
                if not r:raise ValueError('Contenido temporal ausente.')
                publish(t['ruta_relativa'],bytes(r['contenido']),t['tipo_mime'],t['sha256'],t['tamano_bytes'])
            except Exception as e:err=type(e).__name__+': '+(str(e)[:400] if isinstance(e,ValueError) else 'No se pudo guardar la captura')
            if err:cur.execute("UPDATE transferencias_destinos SET estado='error',intentos=intentos+1,ultimo_intento_en=NOW(6),ultimo_error=%s WHERE id_transferencia=%s AND id_dispositivo=%s",(err,tid,device))
            else:cur.execute("UPDATE transferencias_destinos SET estado='aplicado',intentos=intentos+1,ultimo_intento_en=NOW(6),recibido_en=NOW(6),confirmado_en=NOW(6),ultimo_error=NULL WHERE id_transferencia=%s AND id_dispositivo=%s",(tid,device))
        cn.commit()
        # La caducidad de la fila prevalece; limpiar solo archivos generados por IA y no enlaces.
        cur.execute("SELECT ruta_relativa FROM avistamientos_recientes WHERE (expira_en IS NULL OR expira_en>NOW()) AND ruta_relativa IS NOT NULL")
        active={r['ruta_relativa'] for r in cur.fetchall()};cn.commit()
        import re
        for p in (ROOT/'capturas').glob('*/*.jpg'):
            rel=p.relative_to(ROOT).as_posix()
            if re.fullmatch(r'capturas/(\d+)/\1-v1-[0-9a-f]{16}\.jpg',rel) and rel not in active:
                try:
                    q=safe_path(rel)
                    if q.stat().st_mtime<time.time()-60:q.unlink()
                except (OSError,ValueError):pass
    except Exception:cn.rollback();raise
    finally:cur.close()
