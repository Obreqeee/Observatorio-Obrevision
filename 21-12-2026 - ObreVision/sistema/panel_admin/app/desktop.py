"""ObreGestor desktop local: ventana pywebview local, con GTK en Linux y WebView2 en Windows."""
import os,sys,time,threading,traceback,urllib.request,socket
from pathlib import Path
from app.server import create_server, APP_EXIT, SESSIONS, AUTH_LOCK
ROOT=Path(__file__).resolve().parents[1]

def log(txt):
    try:
        folder=ROOT/'runtime'/'logs';folder.mkdir(parents=True,exist_ok=True)
        with (folder/'inicio.log').open('a',encoding='utf8') as fp:fp.write(time.strftime('%Y-%m-%d %H:%M:%S ') + txt+'\n')
    except OSError:pass

def main():
    import webview
    from app.media_v3 import ROOT as content
    if not content.is_dir():raise RuntimeError('Falta panel_interactivo/contenido junto a panel_admin')
    server=create_server(0);thread=threading.Thread(target=server.serve_forever,daemon=True,name='ObreGestorHTTP');thread.start()
    url=f'http://127.0.0.1:{server.server_address[1]}/'
    closing=threading.Event()
    try:
        with urllib.request.urlopen(url+'api/health',timeout=6) as response:
            if response.status!=200:raise RuntimeError('La API no responde')
        win=webview.create_window('ObreGestor · Administración',url,width=1440,height=900,min_size=(1000,680),resizable=True,confirm_close=False)
        def on_close():
            if closing.is_set() or not SESSIONS:return True
            def prompt():
                try:win.evaluate_js("if (typeof window.requestDesktopExit==='function') window.requestDesktopExit();")
                except Exception:pass
            threading.Thread(target=prompt,daemon=True,name='ObreGestorConfirmExit').start()
            return False
        # Un cierre nativo sin sesión podrá cerrarse desde control de escritorio tras aviso.
        # El comando Salir desde JS autoriza el cierre sin dejar MySQL abiertos.
        win.events.closing+=on_close
        def await_exit():
            APP_EXIT.wait();time.sleep(.25);closing.set()
            try:win.destroy()
            except Exception:log('No se pudo cerrar ventana: '+traceback.format_exc())
        threading.Thread(target=await_exit,daemon=True).start()
        def auto_backup_scheduler():
            # Programa de respaldos MySQL, validado por sus propios permisos.
            from app.server import repo
            if repo.MODE!='mysql':return
            from app.services.respaldo_service import respaldo_automatico_si_corresponde
            while not APP_EXIT.is_set():
                # Solo sesión Desarrollador verificada; el servicio comprueba permisos en BD.
                with AUTH_LOCK:
                    sess=next(iter(SESSIONS.values()),None)
                    if sess and time.monotonic()-sess['last']>3600:
                        SESSIONS.clear();sess=None
                if sess and sess['actor'].get('rol')=='obregestor_admin':
                    from app.services import sesion_service
                    try:
                        sesion_service.iniciar(sess['actor'])
                        respaldo_automatico_si_corresponde()
                    except Exception:
                        log('Respaldo automático: '+traceback.format_exc()[:800])
                    finally:
                        sesion_service.cerrar()
                APP_EXIT.wait(300)
        threading.Thread(target=auto_backup_scheduler,daemon=True,name='ObreGestorAutoBackup').start()
        def telemetry_admin():
            """Sample only our own process (real CPU/RAM); never infer other apps' metrics."""
            try:
                import psutil
                proc=psutil.Process(os.getpid())
                proc.cpu_percent(interval=None)
                cores=max(1,psutil.cpu_count() or 1)
            except Exception:
                return
            while not APP_EXIT.wait(30):
                if not SESSIONS:continue
                try:
                    cpu=max(0,min(100,proc.cpu_percent(interval=None)/cores))
                    ram=proc.memory_info().rss/(1024*1024)
                    from app.database.db_connection import get_connection
                    con=get_connection()
                    if con is None:continue
                    try:
                        cur=con.cursor(dictionary=True)
                        try:
                            from app.media_v3 import register
                            device=register(cur,'sistema_3_admin')
                            cur.execute('INSERT INTO telemetria_sistemas '
                              '(sistema,cpu_pct,ram_mb,equipo,id_dispositivo) VALUES (%s,%s,%s,%s,%s)',
                              ('administrativo',round(cpu,2),round(ram,2),f'{socket.gethostname()[:55]}:{os.getpid()}',device))
                            con.commit()
                        finally:cur.close()
                    except:con.rollback();raise
                    finally:con.close()
                except Exception:
                    # La tabla opcional depende de la migración 002; no bloquear la GUI.
                    pass
        threading.Thread(target=telemetry_admin,daemon=True,name='ObreGestorTelemetria').start()

        if sys.platform=='win32':webview.start(gui='edgechromium',debug=False)
        else:webview.start(gui='gtk',debug=False)
    finally:
        APP_EXIT.set();server.shutdown();server.server_close();thread.join(2)

if __name__=='__main__':
    try:main()
    except Exception:
        message=traceback.format_exc();log('ERROR DE INICIO:\n'+message)
        if sys.platform=='win32':
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,'ObreGestor no pudo iniciar. Revisa runtime\\logs\\inicio.log.\n\nComprueba pywebview y WebView2 Runtime.','ObreGestor - Error',0x10)
            except Exception:pass
        else:print(message,file=sys.stderr)
        sys.exit(1)
