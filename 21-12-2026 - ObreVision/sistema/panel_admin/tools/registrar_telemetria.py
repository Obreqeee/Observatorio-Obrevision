"""Registrar una muestra real desde cada proceso, para la analítica unificada.
Ejemplo: python3 tools/registrar_telemetria.py --sistema vision --cpu 25 --ram-mb 430 --gpu 55 --latencia-ms 80
No calcula GPU ni CPU por sí solo: pasar valores efectivamente medidos.
"""
import argparse,sys,socket
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.database.db_connection import get_connection
p=argparse.ArgumentParser()
p.add_argument('--sistema',choices=('vision','interactivo','administrativo'),required=True)
for nombre in ('cpu','ram-mb','gpu','latencia-ms','fps'):p.add_argument('--'+nombre,type=float)
a=p.parse_args();values=[a.cpu,a.ram_mb,a.gpu,a.latencia_ms,a.fps]
if any(x is not None and x<0 for x in values):p.error('No se aceptan valores negativos.')
for n in (a.cpu,a.gpu):
    if n is not None and n>100:p.error('Porcentajes fuera de rango 0-100.')
con=get_connection();cur=con.cursor()
try:
    cur.execute('INSERT INTO telemetria_sistemas(sistema,cpu_pct,ram_mb,gpu_pct,latencia_ms,fps,equipo) VALUES (%s,%s,%s,%s,%s,%s,%s)', (a.sistema,*values,socket.gethostname()[:80]))
    con.commit();print('Muestra real registrada para',a.sistema)
except:con.rollback();raise
finally:cur.close();con.close()
