"""Importa los seis juegos y contenidos editoriales locales a MySQL.

Desde raíz: python tools/migrar_minijuegos.py --verificar
            python tools/migrar_minijuegos.py --aplicar
No copia audios a MySQL. Solo INSERT si falta el registro; NO sobrescribe cambios.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.repository import Repository

GAMES=[
 ('where','otro','¿Dónde está el ave?','Encuentra un ave en la escena del hábitat.'),
 ('zoom','otro','Zoom misterioso','Identifica el ave a partir de una fotografía ampliada.'),
 ('song','otro','¿Quién canta?','Reconoce el canto de las aves; audio local.'),
 ('identify','identificacion','¿Qué ave viste?','Identifica una especie mediante rasgos observados.'),
 ('image','identificacion','¿Qué ave es?','Reconoce la especie mediante una imagen.'),
 ('quiz','quiz','Desafío de preguntas','Responde preguntas educativas sobre las aves.')]
CONTENT=[
 ('where','escenas','donde_esta/escenas.json'),
 ('zoom','fotos','zoom/fotos.json'),
 ('identify','rasgos','identificar/rasgos.json')]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    opts=parser.add_mutually_exclusive_group(required=True)
    opts.add_argument('--verificar',action='store_true',help='Solo consulta la BD y revisa los JSON')
    opts.add_argument('--aplicar',action='store_true',help='Inserta SOLO los registros faltantes')
    args=parser.parse_args()
    repo=Repository()
    repo.query('SELECT 1 AS ok')
    present={r['codigo_panel'] for r in repo.query('SELECT codigo_panel FROM minijuegos_config WHERE codigo_panel IS NOT NULL')}
    cfg=[]
    for code,typ,title,description in GAMES:
        cfg.append((code,code not in present))
    payloads=[]
    for code,kind,path in CONTENT:
        p=ROOT/'contenido/assets/minijuegos'/path
        d=json.loads(p.read_text('utf-8'))
        if not isinstance(d,dict):raise ValueError(f'Formato inválido: {p}')
        n=repo.query('SELECT COUNT(*) AS n FROM contenidos_minijuego WHERE codigo_panel=? AND tipo_contenido=?',(code,kind))[0]['n']
        payloads.append((code,kind,d,int(n)==0))
    print('Configuración juegos:',', '.join(f'{k}: {"INSERT" if add else "existente"}' for k,add in cfg))
    print('Contenido editorial:',', '.join(f'{k}/{v}: {"INSERT" if add else "existente"}' for k,v,_,add in payloads))
    if args.verificar:
        print('No se realizaron cambios.')
        return
    # Una transacción para esta corrida; NO tocar filas administradas.
    cn=repo._connect()
    try:
        cur=cn.cursor()
        for code,typ,title,description in GAMES:
            cur.execute("""INSERT INTO minijuegos_config
                (tipo_juego,codigo_panel,titulo,descripcion,dificultad,activo)
                VALUES (%s,%s,%s,%s,'media',1)
                ON DUPLICATE KEY UPDATE codigo_panel=codigo_panel""",
                (typ,code,title,description))
        for code,kind,blob,add in payloads:
            if not add:continue
            cur.execute("""INSERT INTO contenidos_minijuego
                (codigo_panel,tipo_contenido,datos_json,orden,activo)
                VALUES (%s,%s,%s,1,1)""",(code,kind,json.dumps(blob,ensure_ascii=False)))
        cn.commit()
    except Exception:
        cn.rollback()
        raise
    finally:
        try:cur.close()
        except Exception:pass
        cn.close()
    print('Migración completada. No se almacenaron archivos de audio.')

if __name__=='__main__':
    main()
