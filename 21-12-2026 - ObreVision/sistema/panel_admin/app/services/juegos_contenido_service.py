"""Edición de los tres documentos de minijuego que consume S2; sin SQL de cliente."""
import json,re
from pathlib import Path
from app import repository as repo
from app.services.permisos_service import requiere_operativo
from app.services.moderacion_service import assert_editable
from app.services import auditoria_service

KINDS={'where':'escenas','zoom':'fotos','identify':'rasgos'}
from app.media_v3 import ROOT
BASE=ROOT/'assets'/'minijuegos'
GAME_FILES={'where':'donde_esta/escenas.json','zoom':'zoom/fotos.json','identify':'identificar/rasgos.json'}

def list_docs():
    return repo.query('SELECT id_contenido,codigo_panel,tipo_contenido,id_especie,id_recurso,datos_json,orden,activo FROM contenidos_minijuego ORDER BY codigo_panel,orden,id_contenido')

def document(code):
    if code not in KINDS:raise ValueError('Este juego usa el catálogo, audios o banco de preguntas.')
    rows=[r for r in list_docs() if r['codigo_panel']==code and r['tipo_contenido']==KINDS[code]]
    raw=(next((r for r in rows if r['activo']),None) or (rows[0] if rows else None))
    if raw:
        return {'id':raw['id_contenido'],'activo':bool(raw['activo']),'data':json.loads(raw['datos_json']) if isinstance(raw['datos_json'],str) else raw['datos_json']}
    return {'id':None,'activo':True,'data':json.loads((BASE/GAME_FILES[code]).read_text('utf-8'))}

def validate(code,d):
    if code not in KINDS or not isinstance(d,dict):raise ValueError('Documento no válido.')
    if len(json.dumps(d,ensure_ascii=False).encode())>200000:raise ValueError('Documento demasiado extenso.')
    def filename(v):return isinstance(v,str) and bool(re.fullmatch(r'[\w .-]{1,160}\.(?:png|jpg|jpeg|webp)',v,re.I)) and '..' not in v
    def managed(v):return isinstance(v,dict) and type(v.get('id_recurso')) is int and v['id_recurso']>0
    if code=='where':
        entries=d.get('escenas')
        if not isinstance(entries,list) or len(entries)>300:raise ValueError('Se requiere una lista de escenas.')
        for s in entries:
            if not isinstance(s,dict) or not (filename(s.get('imagen')) or managed(s)) or type(s.get('especie')) is not int or s['especie']<=0 or any(type(s.get(k)) not in (int,float) or not 0<=s[k]<=1 for k in ('x','y','radio')) or not 0<s['radio']<=1:raise ValueError('Escena inválida: imagen, especie y coordenadas entre 0 y 1.')
    elif code=='zoom':
        v=d.get('fotos')
        if not isinstance(v,dict) or any(not str(k).isdigit() or not (filename(f) or managed(f)) for k,f in v.items()):raise ValueError('Las fotos deben asociar ID de especie y nombre de archivo.')
    else:
        qs=d.get('preguntas');sp=d.get('especies')
        if not isinstance(qs,list) or not isinstance(sp,dict):raise ValueError('Faltan preguntas o especies de rasgos.')
        allowed={}
        for q in qs:
            if not isinstance(q,dict) or not isinstance(q.get('id'),str) or not isinstance(q.get('texto'),str) or not isinstance(q.get('valores'),list):raise ValueError('Pregunta de rasgos inválida.')
            if any(not isinstance(v,dict) or not isinstance(v.get('id'),str) or not isinstance(v.get('texto'),str) for v in q['valores']):raise ValueError('Opción de rasgo inválida.')
            if q['id'] in allowed:raise ValueError('Identificador de rasgo repetido.')
            allowed[q['id']]={v['id'] for v in q['valores']}
        for k,traits in sp.items():
            if not str(k).isdigit() or not isinstance(traits,dict):raise ValueError('Especie de rasgos inválida.')
            for key,values in traits.items():
                if key not in allowed or not isinstance(values,list) or any(not isinstance(v,str) or v not in allowed[key] for v in values):raise ValueError('Valor de rasgo no definido.')
    return d

def save(p):
    code=p.get('code');d=validate(code,p.get('data'));ident=p.get('id');active=p.get('activo')
    if type(active) is not bool:raise ValueError('Estado inválido.')
    con=repo.mysql_conn();cur=con.cursor(dictionary=True)
    try:
        actor=requiere_operativo('editar contenido de juegos',cursor=cur)
        assert_editable(cur,'contenido_juego',ident)
        birds=([s['especie'] for s in d['escenas']] if code=='where' else [int(k) for k in d['fotos' if code=='zoom' else 'especies']])
        # Los documentos pueden contener rasgos de especies históricas; impedir nuevas ediciones durante revisión.
        for bird in birds:assert_editable(cur,'contenido_juego',ident,species=bird)
        refs=([s.get('id_recurso') for s in d['escenas']] if code=='where' else [s.get('id_recurso') for s in d['fotos'].values() if isinstance(s,dict)] if code=='zoom' else [])
        for rid in (r for r in refs if r is not None):
            assert_editable(cur,'contenido_juego',ident,resource=rid)
            cur.execute("SELECT id_recurso FROM recursos_interactivos WHERE id_recurso=%s AND tipo='imagen_juego' AND activo=1",(rid,))
            if not cur.fetchone():raise ValueError('Selecciona una imagen de juego publicada en la biblioteca.')
        if actor['rol']!='obregestor_admin':
            previous=document(code);before=previous['data']
            if previous['activo'] and not active:raise PermissionError('Solicita la eliminación para retirar un documento.')
            if code=='identify':
                if d['preguntas']!=before['preguntas'] or not set(before['especies'])<=set(d['especies']):raise PermissionError('El Guía puede editar rasgos, no retirar especies ni cambiar preguntas.')
            elif code=='where' and any(s not in d['escenas'] for s in before['escenas']):raise PermissionError('Solo el Desarrollador puede retirar escenas individuales.')
            elif code=='zoom' and not set(before['fotos'])<=set(d['fotos']):raise PermissionError('Solo el Desarrollador puede retirar fotos individuales.')
        data=json.dumps(d,ensure_ascii=False,allow_nan=False)
        if ident:
            cur.execute('SELECT codigo_panel,tipo_contenido FROM contenidos_minijuego WHERE id_contenido=%s FOR UPDATE',(int(ident),));r=cur.fetchone()
            if not r or r['codigo_panel']!=code or r['tipo_contenido']!=KINDS[code]:raise ValueError('Documento distinto al solicitado.')
            cur.execute('UPDATE contenidos_minijuego SET datos_json=%s,activo=%s WHERE id_contenido=%s',(data,int(active),int(ident)))
        else:
            cur.execute('SELECT id_contenido FROM contenidos_minijuego WHERE codigo_panel=%s AND tipo_contenido=%s FOR UPDATE',(code,KINDS[code]))
            if cur.fetchall():raise ValueError('Ya existe un documento; actualiza la vista.')
            cur.execute('INSERT INTO contenidos_minijuego(codigo_panel,tipo_contenido,datos_json,activo) VALUES (%s,%s,%s,%s)',(code,KINDS[code],data,int(active)));ident=cur.lastrowid
        auditoria_service.registrar('contenido','juego_contenido_guardado',f'Contenido {code} actualizado',entidad='contenido_juego',id_entidad=ident,cursor=cur)
        con.commit();return {'mensaje':'Contenido guardado. Actualiza el panel interactivo.'}
    except Exception:con.rollback();raise
    finally:cur.close();con.close()
