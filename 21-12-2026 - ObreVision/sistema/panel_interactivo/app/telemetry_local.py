"""Muestreo REAL de CPU/RAM del proceso Python. No inventa FPS ni GPU."""
from __future__ import annotations
import os
import platform
import socket
import threading
import time

_started=False
_lock=threading.Lock()

def start_telemetry():
    global _started
    if os.environ.get('OBREVISION_TELEMETRIA', '0') != '1':return
    try:import psutil
    except ImportError:
        print('Telemetria inactiva: instala psutil.');return
    with _lock:
        if _started:return
        _started=True
    def work():
        from .repository import Repository
        process=psutil.Process(os.getpid())
        process.cpu_percent(None)  # priming; no guardar el 0 inicial como medida
        interval=max(15,min(3600,int(os.environ.get('OBREVISION_TELEMETRIA_INTERVALO','60'))))
        while True:
            time.sleep(interval)
            try:
                cpu=process.cpu_percent(None)
                mem=process.memory_info().rss/(1024*1024)
                device=int(os.environ['OBREVISION_DISPOSITIVO_ID']) if os.environ.get('OBREVISION_DISPOSITIVO_ID','').strip() else None
                Repository().execute("""INSERT INTO telemetria_sistemas
                    (sistema,cpu_pct,ram_mb,equipo,id_dispositivo,sistema_operativo,
                    arquitectura,nombre_proceso,version_aplicacion)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    ('interactivo',round(cpu,2),round(mem,2),socket.gethostname()[:80],device,
                     platform.platform()[:100],platform.machine()[:32],'ObreVision Python', '3.5.3'))
            except Exception as exc:
                print('Telemetria no guardada:',type(exc).__name__,str(exc)[:120])
    threading.Thread(target=work,daemon=True,name='ObreVisionTelemetria').start()
