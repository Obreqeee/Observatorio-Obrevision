#!/usr/bin/env python3
"""Registra mediciones REALES del proceso indicado en MySQL, sin acceso a Internet.

Se ejecuta en el MISMO Windows/Ubuntu/Jetson que el proceso monitoreado.
No adivina GPU ni FPS: quedan como NULL hasta que el proceso los reporte.

Ejemplo: python tools/monitor_proceso.py --sistema interactivo --pid 1234 --intervalo 15
"""
from __future__ import annotations
import argparse
import os
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sistema', required=True, choices=('vision', 'interactivo', 'administrativo'))
    p.add_argument('--pid', type=int, required=True, help='PID del proceso Python que se desea medir')
    p.add_argument('--intervalo', type=float, default=15.0, help='Segundos entre muestras')
    a = p.parse_args()
    if a.pid <= 0 or a.intervalo < 2 or a.intervalo > 3600:
        p.error('PID positivo e intervalo entre 2 y 3600 segundos')
    import psutil
    from app.database.db_connection import get_connection
    try:
        proc = psutil.Process(a.pid)
        start = proc.create_time()
        proc.cpu_percent(None)
    except (psutil.NoSuchProcess, psutil.AccessDenied) as exc:
        p.error(f'No se puede acceder al proceso: {exc}')
    # Nombre del dispositivo y PID evitan atribuir muestras entre ejecuciones.
    equipo = f'{socket.gethostname()[:55]}:{a.pid}'[:80]
    cpus = max(1, os.cpu_count() or 1)
    print(f'Midiendo {a.sistema} en {equipo}. CPU porcentual respecto a todo el equipo; Ctrl+C para salir.', flush=True)
    try:
        while True:
            time.sleep(a.intervalo)
            try:
                if not proc.is_running() or proc.create_time() != start or proc.status() == psutil.STATUS_ZOMBIE:
                    print('El proceso finalizó.');break
                cpu = min(100.0, max(0.0, proc.cpu_percent(None)/cpus))
                ram_mb = proc.memory_info().rss / (1024*1024)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                print('Proceso inaccesible o finalizado.');break
            try:
                conn = get_connection()
                try:
                    cur = conn.cursor()
                    try:
                        cur.execute('INSERT INTO telemetria_sistemas '
                                    '(sistema,cpu_pct,ram_mb,equipo) VALUES (%s,%s,%s,%s)',
                                    (a.sistema, round(cpu,2), round(ram_mb,2), equipo))
                        conn.commit()
                    finally:
                        cur.close()
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    conn.close()
                print(f'{a.sistema} · CPU {cpu:.1f}% · RAM {ram_mb:.1f} MB · {equipo}', flush=True)
            except Exception as exc:
                # Falta de conexión NO debe detener el sistema monitoreado ni inventar muestras.
                print(f'No se registró la muestra: {exc}', file=sys.stderr, flush=True)
    except KeyboardInterrupt:
        print('\nMonitoreo detenido.')


if __name__ == '__main__':
    main()
