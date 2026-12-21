"""Publicación directa y cola local. No genera transferencias MySQL."""
import hashlib, logging, threading, time
import rutas_recursos as rr
from database.db_connection import get_connection

log=logging.getLogger('obrevision.sync')
STATUS={'text':'Comprobando conexión MySQL…','connected':False,'pending':0}

def guardar_captura(cur, reciente, dispositivo, data):
    # Compatibilidad para llamadas antiguas. No se envían BLOB ni transferencias.
    data=bytes(data)
    if not data:return None
    sha=hashlib.sha256(data).hexdigest()
    rel=f'capturas/{int(reciente)}/{int(reciente)}-v1-{sha[:16]}.jpg'
    path=rr.validate(rel,'image/jpeg',data,sha,len(data));rr.atomic(path,data)
    cur.execute('UPDATE avistamientos_recientes SET ruta_relativa=%s,sha256=%s,tamano_bytes=%s WHERE id_reciente=%s',(rel,sha,len(data),reciente))
    return rel

def start_sync(stop):
    from services.cola_local import sincronizar, pendientes, limpiar_publicados, refrescar_catalogo, soltar_catalogo_vivo
    import os
    def work():
        while not stop.is_set():
            try:
                rr.prepare()
                limpiar_publicados()
                STATUS['pending']=len(pendientes())
                if os.getenv('OBREVISION_VISION_MODE')=='offline':
                    soltar_catalogo_vivo()
                    STATUS.update(text='Modo offline · capturas locales',connected=False)
                else:
                    cn=get_connection()
                    if cn is None:
                        soltar_catalogo_vivo()
                        STATUS.update(text='Sin MySQL · guardado local',connected=False)
                    else:
                        try:
                            try:refrescar_catalogo(cn)
                            except Exception as exc:
                                soltar_catalogo_vivo()
                                log.warning('Catálogo IA: %s',getattr(exc,'errno',type(exc).__name__))
                            n,err=sincronizar(cn,stop=stop)
                            STATUS.update(text=('MySQL conectado · '+err if err else 'MySQL conectado · sincronización local'),connected=True,pending=len(pendientes()))
                        finally:cn.close()
            except Exception as exc:
                soltar_catalogo_vivo()
                STATUS.update(text='Error de sincronización local: '+type(exc).__name__,connected=False)
                log.warning('Sincronización: %s (%s)',type(exc).__name__,getattr(exc,'errno',''))
            stop.wait(5)
    thread=threading.Thread(target=work,name='ObreVisionIAMedia',daemon=True);thread.start();return thread
