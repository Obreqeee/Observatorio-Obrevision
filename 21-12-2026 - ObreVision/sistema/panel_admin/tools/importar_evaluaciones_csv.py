"""Carga resultados revisados TP/FP/FN en la tabla opcional evaluaciones_ia.
CSV UTF-8 encabezado: modelo,especie_esperada,especie_detectada,resultado,contexto,fuente,detalle
Solo para evaluaciones con verdad-terreno, nunca supongas falsos positivos sin revisar.
"""
import argparse,csv,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.database.db_connection import get_connection

p=argparse.ArgumentParser();p.add_argument('archivo',type=Path);args=p.parse_args()
filas=list(csv.DictReader(args.archivo.open('r',encoding='utf-8-sig',newline='')))
if not filas:raise SystemExit('CSV vacío')
vals=[]
for i,r in enumerate(filas,2):
    if r.get('resultado') not in ('TP','FP','FN') or r.get('contexto') not in ('alejamiento','manada','postura_rara','otro') or not r.get('modelo','').strip():
        raise SystemExit(f'Fila {i}: modelo, resultado o contexto inválidos')
    vals.append(tuple(str(r.get(k,'')).strip()[:n] for k,n in [('modelo',120),('especie_esperada',100),('especie_detectada',100),('resultado',2),('contexto',15),('fuente',150),('detalle',250)]))
con=get_connection();cur=con.cursor()
try:
    cur.executemany('INSERT INTO evaluaciones_ia (modelo,especie_esperada,especie_detectada,resultado,contexto,fuente,detalle) VALUES (%s,%s,%s,%s,%s,%s,%s)',vals)
    con.commit();print('Evaluaciones importadas:',len(vals))
except:con.rollback();raise
finally:cur.close();con.close()
