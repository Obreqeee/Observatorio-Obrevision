"""ObreVision 3.5: aplicación de escritorio mediante pywebview.

La interfaz HTML/CSS/JS se muestra en una ventana nativa a pantalla completa, sin
navegador visible. El servidor HTTP solo escucha en 127.0.0.1 y vive mientras esté
abierta la ventana.

  - Windows: WebView2 (CONFIGURAR_OBREVISION.bat).
"""
from __future__ import annotations

import os
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
from .rutas_recursos import DATA
LOG_DIR = DATA / 'logs'


def write_log(message: str) -> None:
    if sys.stdout is not None:
        try:
            print(message, flush=True)
        except (OSError, ValueError):
            pass
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (LOG_DIR / 'ultimo_inicio.log').open('a', encoding='utf-8') as fp:
            fp.write(time.strftime('%Y-%m-%d %H:%M:%S') + ' ' + message + '\n')
    except OSError:
        pass


def gui_backend() -> str:
    return 'edgechromium' if sys.platform == 'win32' else 'gtk'  # [obrevision-linux]


def _env_simple(nombre: str, largo: int = 20) -> str:
    """Valor corto de una variable de entorno, solo letras minúsculas, números y guiones."""
    valor = os.environ.get(nombre, '').strip().lower()
    return ''.join(c for c in valor if c.isalnum() or c == '-')[:largo]


def parametros_rendimiento() -> str:
    """Parámetros de la página que pone el lanzador de la Jetson (en Windows no se usan).

    OBREVISION_ADAPTAR=1  la página mide sus FPS mientras algo se mueve y, si no alcanza, cambia
                          solo los desenfoques y sombras más caros por equivalentes planos.
                          No limita FPS ni quita funciones ni animaciones.
    OBREVISION_RENDER     modo de dibujado de WebKitGTK elegido por el lanzador (gpu, shm, ...).
    OBREVISION_MEDIR=N    calibración: mide N segundos y envía el resultado a /api/rendimiento.
    OBREVISION_FPS=1      muestra el contador de FPS (F8) desde el inicio."""
    extra = ''
    if os.environ.get('OBREVISION_ADAPTAR', '').strip() == '1':
        extra += '&adaptar=1'
    render = _env_simple('OBREVISION_RENDER')
    if render:
        extra += '&render=' + render
    medir = os.environ.get('OBREVISION_MEDIR', '').strip()
    if medir.isdigit() and 3 <= int(medir) <= 120:
        extra += '&medir=' + medir
    if os.environ.get('OBREVISION_FPS', '').strip() == '1':
        extra += '&fps=1'
    return extra


def ajustar_webkit(window) -> None:
    """Linux (WebKitGTK): aceleración por hardware explícita y registro de versión y modo de dibujado."""
    try:
        import gi
        gi.require_version('WebKit2', '4.1')
        from gi.repository import GLib, WebKit2
    except Exception:  # noqa: BLE001
        return

    def buscar_vista():
        try:
            from webview.platforms.gtk import BrowserView
            vista = BrowserView.instances.get(window.uid)
            if vista is not None and getattr(vista, 'webview', None) is not None:
                return vista.webview
        except Exception:  # noqa: BLE001
            pass
        hijo = getattr(window, 'native', None)
        for _ in range(4):                       # Gtk.Window > ScrolledWindow > WebView
            if hijo is None or isinstance(hijo, WebKit2.WebView):
                break
            hijo = hijo.get_child() if hasattr(hijo, 'get_child') else None
        return hijo if isinstance(hijo, WebKit2.WebView) else None

    def aplicar():
        render = _env_simple('OBREVISION_RENDER') or 'predeterminado'
        try:
            vista = buscar_vista()
            version = f'{WebKit2.get_major_version()}.{WebKit2.get_minor_version()}.{WebKit2.get_micro_version()}'
            if vista is None:
                write_log(f'WebKitGTK {version}; modo de dibujado {render} (sin acceso a los ajustes de la vista).')
                return False
            ajustes = vista.get_settings()
            politica = (WebKit2.HardwareAccelerationPolicy.NEVER if render == 'software'
                        else WebKit2.HardwareAccelerationPolicy.ALWAYS)
            ajustes.set_hardware_acceleration_policy(politica)
            ajustes.set_enable_smooth_scrolling(True)
            write_log(f'WebKitGTK {version}; modo de dibujado {render}; aceleración por hardware '
                      f'{"apagada" if render == "software" else "siempre"}.')
        except Exception as exc:  # noqa: BLE001
            write_log(f'No se pudieron revisar los ajustes de WebKitGTK: {type(exc).__name__}')
        return False

    GLib.idle_add(aplicar)


def show_startup_failure() -> None:
    """Sin consola no se ve el error: avisar que se guardó un registro."""
    if os.name != 'nt' or sys.stdout is not None:
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            None,
            'ObreVision no pudo iniciar la ventana de escritorio.\n\n'
            'Ejecuta ABRIR_OBREVISION.bat diagnostico y revisa\n'
            'el directorio de datos de ObreVision.\n\n'
            'Comprueba que Microsoft Edge WebView2 Runtime esté instalado.',
            'ObreVision - Error al iniciar',
            0x10,  # MB_ICONERROR
        )
    except Exception:
        pass


TITULO_VENTANA = 'ObreVision | Museo Interactivo'
_INSTANCIA = None          # se guarda mientras vive el panel: al liberarse, otro panel puede abrir


def instancia_unica() -> bool:
    """True si este es el único panel abierto en el equipo.

    Si ya hay uno (por ejemplo, dos clics seguidos en el acceso directo mientras el primero aún carga),
    se trae al frente el que está abierto y este se cierra sin abrir otra ventana."""
    global _INSTANCIA
    if sys.platform == 'win32':
        try:
            import ctypes
            k32 = ctypes.WinDLL('kernel32', use_last_error=True)
            k32.CreateMutexW.restype = ctypes.c_void_p
            mutex = k32.CreateMutexW(None, False, 'Local\\ObreVisionPanelInteractivo')
            if mutex and ctypes.get_last_error() == 183:          # ERROR_ALREADY_EXISTS
                k32.CloseHandle(ctypes.c_void_p(mutex))
                u32 = ctypes.WinDLL('user32')
                ventana = u32.FindWindowW(None, TITULO_VENTANA)
                if ventana:
                    u32.ShowWindow(ventana, 9)                       # SW_RESTORE
                    u32.SetForegroundWindow(ventana)
                return False
            _INSTANCIA = mutex
            return True
        except Exception:  # noqa: BLE001   sin la comprobación se sigue como antes
            return True
    try:
        import fcntl
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        archivo = open(LOG_DIR / 'panel.lock', 'w')
        fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _INSTANCIA = archivo
        return True
    except BlockingIOError:
        return False
    except Exception:  # noqa: BLE001
        return True


def usar_gpu_dedicada() -> None:
    """WebView2 (Windows): dibuja el panel con la tarjeta de video dedicada (NVIDIA/AMD) en notebooks
    con dos GPU; sin esto Windows suele usar la integrada y las animaciones se ponen lentas.
    OBREVISION_GPU=integrada lo desactiva. pywebview solo agrega --disable-features=ElasticOverscroll,
    que se conserva aquí porque esta variable reemplaza sus argumentos."""
    if sys.platform != 'win32' or os.environ.get('OBREVISION_GPU', '').strip().lower() == 'integrada':
        return
    actual = os.environ.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', '')
    extra = [a for a in ('--disable-features=ElasticOverscroll', '--force_high_performance_gpu') if a not in actual]
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = ' '.join([actual.strip(), *extra]).strip()


def start_app() -> int:
    if not instancia_unica():
        write_log('Ya hay un panel abierto: se trae al frente y no se abre otro.')
        return 0
    usar_gpu_dedicada()
    try:
        import webview
    except ImportError as exc:
        write_log('ERROR: pywebview no está instalado en este entorno de Python.')
        write_log('Ejecuta CONFIGURAR_OBREVISION.bat y después ABRIR_OBREVISION.bat.')
        raise RuntimeError('Falta pywebview') from exc

    from .server import create_server
    # Puerto fijo (solo 127.0.0.1) para que WebView2 recuerde el permiso del micrófono
    # del modo por voz entre reinicios; si está ocupado, se usa uno libre al azar.
    try:
        server = create_server(int(os.environ.get('OBREVISION_PORT', '8765')))
    except OSError:
        write_log('AVISO: puerto local ocupado; se usa uno libre (el permiso de micrófono se pedirá otra vez).')
        server = create_server(0)
    thread = threading.Thread(target=server.serve_forever, name='ObreVisionHTTP', daemon=True)
    # Asistente Quibar (../panel_asistente_quibar): se enciende en segundo plano y muere con el panel.
    from . import asistente
    if asistente.modo() == 'auto' and asistente.instalado():
        asistente.iniciar_en_fondo()
        write_log('Asistente Quibar: encendiendo en segundo plano.')
    elif not asistente.instalado():
        write_log('Asistente Quibar: no se encontró ../panel_asistente_quibar (la casita avisará que no está disponible).')
    url = f'http://127.0.0.1:{server.server_address[1]}/'
    closing_authorized = threading.Event()
    window = None
    try:
        thread.start()
        with urllib.request.urlopen(url, timeout=8) as response:
            if response.status != 200:
                raise RuntimeError(f'API no disponible: HTTP {response.status}')
        write_log(f'API local operativa en {url}; preparando ventana ({gui_backend() or "motor por defecto"}).')

        # OBREVISION_UI=liviano (Jetson): la página quita desenfoques y animaciones decorativas.
        modo_ui = os.environ.get('OBREVISION_UI', '').strip().lower()
        # La marca de versión cambia cada vez que se actualizan los archivos de static/: así WebView2
        # pide la página nueva aunque tenga guardada en caché una versión anterior.
        try:
            from .server import STATIC
            version = max(int(f.stat().st_mtime) for f in STATIC.iterdir() if f.is_file())
        except (OSError, ValueError, ImportError):
            version = int(time.time())
        url_ventana = url + f'?v={version}' + ('&modo=liviano' if modo_ui == 'liviano' else '') + parametros_rendimiento()
        if modo_ui == 'liviano':
            write_log('Interfaz en modo liviano (OBREVISION_UI=liviano).')
        window = webview.create_window(
            TITULO_VENTANA,
            url_ventana,
            fullscreen=True,
            resizable=True,
            min_size=(960, 650),
            confirm_close=False,
        )

        def request_exit_dialog():
            # Se ejecuta fuera del evento de cierre, que puede bloquear el hilo UI.
            try:
                window.run_js("if(typeof requestExit==='function'){requestExit();}")
            except Exception:
                write_log('El cuadro de salida no pudo abrirse desde el cierre nativo. Usa Esc.')

        def on_closing():
            # Cerrar mediante Alt+F4 o X requiere la misma confirmación que Esc.
            if closing_authorized.is_set() or server.exit_event.is_set():
                return True
            threading.Thread(target=request_exit_dialog, daemon=True, name='ObreVisionConfirmExit').start()
            return False

        window.events.closing += on_closing
        if gui_backend() == 'gtk':
            window.events.shown += lambda: ajustar_webkit(window)

        def await_authorized_exit():
            if not server.exit_event.wait():
                return
            # Dejar que la API alcance a responder y el UI muestre confirmación.
            time.sleep(0.35)
            closing_authorized.set()
            try:
                window.destroy()
            except Exception:
                write_log('No se pudo cerrar la ventana automáticamente:\n' + traceback.format_exc())

        monitor = threading.Thread(target=await_authorized_exit,
                                   name='ObreVisionExitMonitor', daemon=True)
        monitor.start()
        write_log('Abriendo ObreVision a pantalla completa (sin navegador).')
        # En Windows no permitir la caída silenciosa a MSHTML/Internet Explorer.
        # Perfil persistente: conserva el permiso de micrófono concedido una vez (Windows).
        options = {'debug': False, 'private_mode': False, 'storage_path': str(DATA / 'webview')}
        if gui_backend():
            options['gui'] = gui_backend()
        webview.start(**options)
        write_log('Ventana de ObreVision cerrada.')
        return 0
    except Exception:
        write_log('ERROR EN VENTANA DE ESCRITORIO:\n' + traceback.format_exc())
        write_log('Comprueba pywebview y Microsoft Edge WebView2 Runtime; ejecuta ABRIR_OBREVISION.bat diagnostico.')
        raise
    finally:
        try:
            asistente.detener()
        except Exception:
            write_log('No se pudo cerrar el asistente Quibar:\n' + traceback.format_exc())
        server.sync_stop.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


if __name__ == '__main__':
    try:
        sys.exit(start_app())
    except KeyboardInterrupt:
        write_log('El proceso fue interrumpido desde consola.')
    except SystemExit:
        # sys.exit(0) al cerrar normalmente no es un fallo de inicio.
        raise
    except BaseException:
        write_log('FALLO DE INICIO:\n' + traceback.format_exc())
        show_startup_failure()
        sys.exit(1)
