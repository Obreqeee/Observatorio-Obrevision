"""Asistente Quibar (panel_asistente_quibar) como servicio local del panel interactivo.

El asistente es un sistema aparte, con su propio entorno de Python y sus modelos (Whisper, Qwen,
Piper), en la carpeta hermana ../panel_asistente_quibar. El panel lo enciende en segundo plano,
lo deja atado a su propio proceso (si el panel se cierra o se cae, el asistente se cierra) y
reenvía /asistente/* a su servidor local (solo 127.0.0.1).

Configuración en panel_interactivo/.env (opcional):
  OBREVISION_ASISTENTE=auto        lo enciende al abrir el panel (por omisión)
  OBREVISION_ASISTENTE=al_entrar   lo enciende la primera vez que alguien entra al refugio
  OBREVISION_ASISTENTE=no          no lo usa (la casita avisa que no está disponible)
  OBREVISION_ASISTENTE_PUERTO=8770
"""
from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CARPETA = BASE.parent / 'panel_asistente_quibar'
HOST = '127.0.0.1'
log = logging.getLogger('obrevision.asistente')

_lock = threading.Lock()
_proceso: subprocess.Popen | None = None
_job = None
_desde = 0.0


def modo() -> str:
    m = os.environ.get('OBREVISION_ASISTENTE', 'auto').strip().lower()
    return m if m in ('auto', 'al_entrar', 'no') else 'auto'


def puerto() -> int:
    try:
        return int(os.environ.get('OBREVISION_ASISTENTE_PUERTO', '8770'))
    except ValueError:
        return 8770


def _python() -> Path | None:
    if os.name == 'nt':
        for nombre in ('pythonw.exe', 'python.exe'):
            p = CARPETA / '.venv' / 'Scripts' / nombre
            if p.is_file():
                return p
        return None
    p = CARPETA / '.venv' / 'bin' / 'python'
    return p if p.is_file() else None


def instalado() -> bool:
    return (CARPETA / 'iniciar.py').is_file() and _python() is not None


def disponible(timeout: float = 0.4) -> bool:
    """True si el servidor del asistente responde en su puerto."""
    try:
        with socket.create_connection((HOST, puerto()), timeout=timeout):
            return True
    except OSError:
        return False


def _atar_al_panel(proc: subprocess.Popen):
    """Windows: Job Object con KILL_ON_JOB_CLOSE. Si el panel se cierra o se cae, el asistente muere."""
    if os.name != 'nt':
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ('a', 'b', 'c', 'd', 'e', 'f')]

        class BASICA(ctypes.Structure):
            _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                        ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                        ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                        ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD),
                        ('SchedulingClass', wintypes.DWORD)]

        class EXTENDIDA(ctypes.Structure):
            _fields_ = [('BasicLimitInformation', BASICA), ('IoInfo', IO), ('ProcessMemoryLimit', ctypes.c_size_t),
                        ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                        ('PeakJobMemoryUsed', ctypes.c_size_t)]

        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.OpenProcess.restype = wintypes.HANDLE
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        info = EXTENDIDA()
        info.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        h = k32.OpenProcess(0x0001 | 0x0100, False, proc.pid)   # PROCESS_TERMINATE | PROCESS_SET_QUOTA
        if h:
            k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(h))
            k32.CloseHandle(wintypes.HANDLE(h))
        return job                                             # el handle vive mientras viva el panel
    except Exception:  # noqa: BLE001
        log.warning('No se pudo atar el asistente al panel (se cerrará igual al salir).')
        return None


def _morir_con_el_panel():  # pragma: no cover - solo Linux
    try:
        import ctypes
        import signal
        ctypes.CDLL('libc.so.6').prctl(1, signal.SIGTERM)       # PR_SET_PDEATHSIG
    except Exception:  # noqa: BLE001
        pass


def iniciar() -> bool:
    """Enciende el asistente si está instalado y aún no responde. No bloquea esperando los modelos."""
    global _proceso, _job, _desde
    if modo() == 'no':
        return False
    if disponible():
        return True
    with _lock:
        if _proceso is not None and _proceso.poll() is None:
            return True
        py = _python()
        if not (CARPETA / 'iniciar.py').is_file() or py is None:
            return False
        entorno = dict(os.environ, OBV_PUERTO=str(puerto()), OBV_HOST=HOST, PYTHONIOENCODING='utf-8')
        for clave in ('PYTHONHOME', 'PYTHONPATH'):            # el asistente usa solo su propio entorno
            entorno.pop(clave, None)
        kw = {}
        if os.name == 'nt':
            kw['creationflags'] = 0x08000000                   # CREATE_NO_WINDOW
        else:
            kw['preexec_fn'] = _morir_con_el_panel
        try:
            _proceso = subprocess.Popen([str(py), 'iniciar.py', '--sin-ventana'], cwd=str(CARPETA), env=entorno,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, **kw)
        except OSError as exc:
            log.warning('No se pudo iniciar el asistente Quibar: %s', exc)
            _proceso = None
            return False
        _job = _atar_al_panel(_proceso)
        _desde = time.monotonic()
        return True


def iniciar_en_fondo() -> None:
    """Enciende el asistente desde un hilo que vive mientras viva el asistente.

    En Linux, la señal de "el padre murió" (PR_SET_PDEATHSIG) se dispara cuando termina el HILO que creó
    el proceso, no el programa: por eso este hilo espera al asistente en vez de terminar enseguida."""
    def trabajo():
        if iniciar():
            p = _proceso
            if p is not None:
                try:
                    p.wait()
                except Exception:  # noqa: BLE001
                    pass
    threading.Thread(target=trabajo, name='ObreVisionAsistente', daemon=True).start()


def estado() -> dict:
    vivo = _proceso is not None and _proceso.poll() is None
    return {
        'modo': modo(),
        'instalado': instalado(),
        'disponible': disponible(),
        'iniciando': vivo and not disponible(0.1),
        'segundos': round(time.monotonic() - _desde, 1) if vivo else None,
    }


def detener() -> None:
    """Cierra el asistente si lo encendió este panel."""
    global _proceso
    with _lock:
        p, _proceso = _proceso, None
    if p is None or p.poll() is not None:
        return
    try:
        p.terminate()
        p.wait(timeout=6)
    except Exception:  # noqa: BLE001
        try:
            p.kill()
        except Exception:  # noqa: BLE001
            pass


def actualizar_ahora(timeout: float = 30.0) -> dict:
    """Pide a Quibar que traiga ya desde MySQL sus fichas e información (botón «Actualizar el sistema»).

    Si Quibar no está encendido no hay nada que refrescar: al encenderse lee MySQL igual."""
    if modo() == 'no' or not instalado():
        return {'estado': 'no_instalado'}
    if not disponible():
        return {'estado': 'apagado'}
    import http.client
    import json
    cn = http.client.HTTPConnection(HOST, puerto(), timeout=timeout)
    try:
        cn.request('POST', '/api/asistente/actualizar', body=b'{}', headers={'Content-Type': 'application/json'})
        r = cn.getresponse()
        datos = json.loads(r.read() or b'{}')
        if r.status == 404:
            return {'estado': 'version_antigua'}
        datos['estado'] = 'actualizado' if r.status == 200 else 'ocupado' if r.status == 409 else 'error'
        return datos
    except (OSError, ValueError, http.client.HTTPException) as exc:
        log.warning('Quibar no respondió al actualizar: %s', type(exc).__name__)
        return {'estado': 'sin_respuesta'}
    finally:
        cn.close()
