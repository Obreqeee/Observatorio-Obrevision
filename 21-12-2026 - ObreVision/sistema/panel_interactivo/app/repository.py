"""Repositorio MySQL del panel interactivo. Sin base de datos de demostración."""
from __future__ import annotations
import json
import os
from pathlib import Path
from . import config_local
from .secure_config import mysql_settings
import re
from . import rutas_recursos as rr
from .image_cache import media_url

BASE = Path(__file__).resolve().parents[1]

class Repository:
    def __init__(self, driver=None):
        self.driver = (driver or os.getenv('OBREVISION_DB', 'mysql')).lower()
        if self.driver != 'mysql':
            raise ValueError('ObreVision Interactivo requiere MySQL; SQLite no es compatible en esta version.')
        self.en = json.loads((BASE/'contenido/translations_en.json').read_text('utf-8'))

    def _connect(self):
        try:
            import mysql.connector
        except ImportError as exc:
            raise RuntimeError('Instala mysql-connector-python en el entorno del panel.') from exc
        return mysql.connector.connect(
            **mysql_settings('interactivo'), connection_timeout=5,
            charset='utf8mb4', use_pure=True)

    def query(self, sql, args=()):
        conn=self._connect()
        try:
            cur=conn.cursor(dictionary=True)
            try:
                cur.execute(sql.replace('?', '%s'),args)
                return cur.fetchall()
            finally:cur.close()
        finally:conn.close()

    def execute(self, sql, args=()):
        conn=self._connect()
        try:
            cur=conn.cursor()
            try:
                cur.execute(sql.replace('?', '%s'),args)
                conn.commit()
            finally:cur.close()
        finally:conn.close()

    def game_rows(self):
        rows=self.query('''SELECT codigo_panel,titulo,descripcion,dificultad,
                       tiempo_limite_segundos,activo
                       FROM minijuegos_config
                       WHERE codigo_panel IN ('where','zoom','song','identify','image','quiz')
                       ORDER BY id_minijuego''')
        return [dict(code=r['codigo_panel'],title=r['titulo'],description=r['descripcion'] or '',
                     difficulty=r['dificultad'],timeLimitSeconds=r['tiempo_limite_segundos'],
                     active=bool(r['activo'])) for r in rows]

    def game_content(self, code, kind):
        allowed={('where','escenas'):'donde_esta/escenas.json', ('zoom','fotos'):'zoom/fotos.json', ('identify','rasgos'):'identificar/rasgos.json'}
        local=allowed.get((code,kind))
        if not local:return None
        rows=self.query("SELECT datos_json,activo FROM contenidos_minijuego WHERE codigo_panel=? AND tipo_contenido=? ORDER BY activo DESC,orden,id_contenido",(code,kind))
        if rows:
            if not rows[0]['activo']:
                return {'escenas':[]} if code=='where' else {'fotos':{}} if code=='zoom' else {'preguntas':[],'especies':{}}
            value=rows[0]['datos_json']
            if isinstance(value,(bytes,bytearray)):value=value.decode('utf-8')
            data=json.loads(value) if isinstance(value,str) else value
        else:
            data=json.loads((BASE/'contenido/assets/minijuegos'/local).read_text('utf-8'))
        # OBREGESTOR_MODERACION_V4: aplicar visibilidad también a referencias JSON.
        visible_categories={r['id_categoria'] for r in self.category_rows()}
        birds={str(r['id_especie']) for r in self.bird_rows() if r['id_categoria'] in visible_categories and int(r.get('participa_minijuegos',1)) and (r.get('juegos_especie') is None or code in str(r['juegos_especie']).split(','))}
        assets={int(r['id_recurso']) for r in self.query("SELECT id_recurso FROM recursos_interactivos WHERE activo=1 AND tipo='imagen_juego'")}
        def valid_asset(value):
            return not isinstance(value,dict) or 'id_recurso' not in value or value['id_recurso'] in assets
        if code=='where':data['escenas']=[r for r in data.get('escenas',[]) if str(r.get('especie')) in birds and valid_asset(r)]
        elif code=='zoom':data['fotos']={k:v for k,v in data.get('fotos',{}).items() if str(k) in birds and valid_asset(v)}
        else:data['especies']={k:v for k,v in data.get('especies',{}).items() if str(k) in birds}
        return data

    def store_event(self, event):
        allowed={'catalogo_cargado','categoria_abierta','ficha_abierta',
                 'juego_inicio','juego_respuesta','juego_fin','error_interfaz'}
        kind=event.get('type')
        if kind not in allowed:raise ValueError('tipo_evento no permitido')
        code=event.get('game')
        if code is not None and code not in ('where','zoom','song','identify','image','quiz'):
            raise ValueError('codigo_juego no permitido')
        def num(name):
            val=event.get(name)
            if val in (None, ''):return None
            if not isinstance(val,int) or isinstance(val,bool) or not 0<=val<=1000000:
                raise ValueError(f'{name} fuera de rango')
            return val
        outcome=event.get('result')
        if outcome is not None and outcome not in ('correcto','incorrecto','finalizado','incompleto','error'):
            raise ValueError('resultado no permitido')
        session=event.get('session')
        if not isinstance(session,str) or not re.fullmatch(r'[0-9a-fA-F-]{36}',session):
            raise ValueError('sesion inválida')
        self.execute('''INSERT INTO eventos_interaccion
                  (id_dispositivo,sesion_anonima,tipo_evento,codigo_juego,id_categoria,id_especie,
                   resultado,duracion_ms)
                  VALUES (?,?,?,?,?,?,?,?)''',(
                  int(os.environ['OBREVISION_DISPOSITIVO_ID']) if os.getenv('OBREVISION_DISPOSITIVO_ID','').strip() else None,
                  session,kind,code,num('category'),num('bird'),outcome,num('durationMs')))

    def category_rows(self):
        return self.query('SELECT id_categoria,nombre_categoria,descripcion FROM categorias_aves WHERE visible=1 ORDER BY id_categoria')

    def species_catalog_rows(self, include_hidden=False):
        cols = 'id_especie,id_categoria,nombre_comun,nombre_cientifico,descripcion,habitat,alimentacion,estado_conservacion,dato_curioso,visible'
        tail = ' FROM especies' + ('' if include_hidden else ' WHERE visible=1') + ' ORDER BY id_especie'
        # El catálogo anterior sigue siendo válido si aún falta la migración de juegos.
        optional = ['participa_minijuegos', 'foto_minijuego_id', 'juegos_especie']
        while True:
            try:
                rows = self.query('SELECT ' + ','.join([cols]+optional) + tail)
                return [{'participa_minijuegos':1, 'foto_minijuego_id':None, 'juegos_especie':None, **r} for r in rows]
            except Exception as exc:
                missing = next((k for k in optional if k in str(exc)), None)
                if getattr(exc, 'errno', None) != 1054 or missing is None:
                    raise
                optional.remove(missing)

    def bird_rows(self):
        return self.species_catalog_rows()

    def gallery(self, bird_id):
        return self.query("SELECT id_imagen,sexo,orden,nombre_archivo,version_recurso,ruta_relativa,sha256 FROM imagenes_especies WHERE id_especie=? AND activo=1 AND tipo_imagen='ficha' ORDER BY es_principal DESC,orden,id_imagen",(bird_id,))

    def _media(self,table,pk,blob_col,ident,condition,allowed):
        rows=self.query(f'SELECT ruta_relativa,sha256,tipo_mime FROM {table} WHERE {pk}=? AND {condition}',(ident,))
        if not rows:return None
        row=rows[0];mime=row['tipo_mime'] or 'image/jpeg'
        if mime not in allowed:return None
        data=rr.read(row['ruta_relativa'],mime,row['sha256'])
        if data is None and not row['ruta_relativa']:
            from .multimedia import materializar
            kind={'imagenes_especies':'imagen_especie','recursos_interactivos':'recurso_interactivo','avistamientos_recientes':'captura_ia'}[table]
            ver='revision' if kind=='recurso_interactivo' else 'version_recurso'
            cols=(',id_especie,tipo_imagen,sexo' if kind=='imagen_especie' else ',tipo,id_especie,id_categoria' if kind=='recurso_interactivo' else '')
            meta=self.query(f'SELECT {pk},{ver},ruta_relativa,sha256,tipo_mime{cols}, CASE WHEN ruta_relativa IS NULL THEN SHA2({blob_col},256) END AS sha_blob FROM {table} WHERE {pk}=? AND {condition}',(ident,))
            if meta:
                result=materializar(self,kind,meta[0])
                if result:data=rr.read(result[0],mime,result[1])
        return {'imagen_blob':data,'tipo_mime':mime} if data else None

    def image_blob(self,image_id):
        return self._media('imagenes_especies','id_imagen','imagen_blob',image_id,'activo=1',{'image/png','image/jpeg','image/webp'})

    def resource_blob(self,ident):
        return self._media('recursos_interactivos','id_recurso','contenido_blob',ident,'activo=1',rr.MIMES)

    def resources(self):
        rows=self.query('SELECT id_recurso,clave,tipo,id_categoria,id_especie,revision,ruta_relativa,sha256,tipo_mime FROM recursos_interactivos WHERE activo=1 ORDER BY revision DESC,id_recurso DESC')
        return [dict(id=r['id_recurso'],key=r['clave'],type=r['tipo'],categoryId=r['id_categoria'],birdId=r['id_especie'],url=media_url('resources',r['id_recurso'],r['revision'],r.get('sha256'))) for r in rows if rr.available(r['ruta_relativa'])]

    def icon_map(self):
        rows=self.query("SELECT id_imagen,id_especie,version_recurso,ruta_relativa,sha256 FROM imagenes_especies WHERE activo=1 AND tipo_imagen='icono' ORDER BY es_principal DESC,orden,id_imagen")
        result={}
        for r in rows:
            if rr.available(r['ruta_relativa']):result.setdefault(r['id_especie'],media_url('images',r['id_imagen'],r['version_recurso'],r.get('sha256')))
        return result

    def media_revision(self):
        # Incluye versiones de fotografías; no descarga BLOBs para sondear cambios.
        rows=self.query("SELECT id_imagen,version_recurso,activo,ruta_relativa,sha256,actualizado_en FROM imagenes_especies ORDER BY id_imagen")
        import hashlib
        for row in rows:row['local_available']=rr.available(row['ruta_relativa'])
        return hashlib.sha256(json.dumps(rows,default=str,sort_keys=True).encode()).hexdigest()

    def quiz_rows(self):
        return self.query('''SELECT id_pregunta,id_especie,pregunta,alternativa_a,alternativa_b,
           alternativa_c,alternativa_d,respuesta_correcta FROM preguntas_quiz WHERE activo=1 ORDER BY id_pregunta''')

    def _live_captures(self, bird_id=None, limit=24):
        # Solo capturas reales creadas por cámara/detector; no fotos educativas.
        sql = '''SELECT r.id_reciente,r.id_especie,s.nombre_comun,r.fecha_hora,
                         r.confianza_maxima,r.origen,r.expira_en,r.ruta_relativa,
                         UNIX_TIMESTAMP(r.expira_en) * 1000 AS expires_ms,
                         CASE WHEN (r.imagen_blob IS NOT NULL OR r.ruta_relativa IS NOT NULL) AND COALESCE(NULLIF(r.tipo_mime,''), 'image/jpeg') IN ('image/jpeg','image/png','image/webp') THEN 1 ELSE 0 END AS has_image
                 FROM avistamientos_recientes r
                 JOIN especies s ON s.id_especie = r.id_especie
                 JOIN categorias_aves c ON c.id_categoria = s.id_categoria
                 WHERE s.visible = 1 AND c.visible = 1
                   AND r.expira_en > NOW() AND r.origen IN ('camara','video_pregrabado')'''
        args=[]
        if bird_id is not None:
            sql+=' AND r.id_especie = ?';args.append(int(bird_id))
        sql+=' ORDER BY r.fecha_hora DESC,r.id_reciente DESC'
        if limit is not None:sql+=' LIMIT '+str(max(1,min(50,int(limit))))
        rows=self.query(sql,tuple(args))
        return [{'id':int(x['id_reciente']),'id_especie':int(x['id_especie']),
                 'nombre_comun':x['nombre_comun'], 'time':str(x['fecha_hora']),
                 'origin':x['origen'], 'confidence':float(x['confianza_maxima']) if x['confianza_maxima'] is not None else None,
                 'imageUrl':f'/api/sightings/{int(x["id_reciente"])}/image' if x['has_image'] and rr.available(x.get('ruta_relativa')) else None,
                 'expira_en':str(x['expira_en']), 'expiresAt':int(x['expires_ms'])} for x in rows]

    def recents(self):
        return self._live_captures(limit=50)

    def recent_feed(self):
        # All active IDs, not only the 50 most recent, so unread counts are exact.
        # No binary images are sent in this response.
        items=self._live_captures(limit=None)
        return {'items':items}

    def captures_for_species(self, bird_id):
        return self._live_captures(bird_id,limit=None)

    def sighting_image(self,sighting_id):
        condition="""expira_en > NOW() AND origen IN ('camara','video_pregrabado') AND id_especie IN (SELECT s.id_especie FROM especies s JOIN categorias_aves c ON c.id_categoria=s.id_categoria WHERE s.visible=1 AND c.visible=1)"""
        row=self._media('avistamientos_recientes','id_reciente','imagen_blob',int(sighting_id),condition,{'image/jpeg','image/png','image/webp'})
        return {'bytes':row['imagen_blob'],'mime':row['tipo_mime']} if row else None

    def catalog(self):
        categories=[{'id':r['id_categoria'],'name':r['nombre_categoria'],'description':r['descripcion']} for r in self.category_rows()]
        species=[]
        icons=self.icon_map()
        for row in self.bird_rows():
            rr.species_dirs(row['id_especie'])
            bird=self.format_bird(row,icons)
            species.append(bird)
        return {'categories':categories,'birds':species, 'recentCount':len(self.recents()), 'quizCount':len(self.quiz_rows()),'resources':self.resources(),'mediaRevision':self.media_revision()}

    def format_bird(self,row,icons=None):
        ident=int(row['id_especie'])
        e=self.en.get(str(ident),{})
        return {
            'id':ident,'gameEnabled':bool(int(row.get('participa_minijuegos',1))),'gamePhotoId':row.get('foto_minijuego_id'),'gameCodes':None if row.get('juegos_especie') is None else str(row['juegos_especie']).split(','),'categoryId':int(row['id_categoria'] or 0),'name':row['nombre_comun'],
            'nameEn':e.get('nombre_comun',row['nombre_comun']),
            'scientific':row['nombre_cientifico'] or '',
            'description':row['descripcion'] or '', 'descriptionEn':e.get('descripcion',row['descripcion'] or ''),
            'habitat':row['habitat'] or '', 'habitatEn':e.get('habitat',row['habitat'] or ''),
            'food':row['alimentacion'] or '', 'foodEn':e.get('alimentacion',row['alimentacion'] or ''),
            'curiosity':row['dato_curioso'] or '', 'curiosityEn':e.get('dato_curioso',row['dato_curioso'] or ''),
            'conservation':row['estado_conservacion'] or '',
            'image':(icons or {}).get(ident,'/assets/bird-placeholder.svg'),
        }

    def detail(self,ident):
        rows=[r for r in self.bird_rows() if int(r['id_especie'])==int(ident)]
        if not rows:return None
        bird=self.format_bird(rows[0],self.icon_map());bird['captures']=self.captures_for_species(ident)
        bird['photos']=[{'id':int(x['id_imagen']),'sex':x['sexo'] or '',
            'url':media_url('images',x['id_imagen'],x['version_recurso'],x.get('sha256') or x.get('sha_blob'))} for x in self.gallery(ident) if rr.available(x['ruta_relativa'])]
        return bird

    def quiz(self):
        return [{'id':int(r['id_pregunta']),'birdId':r['id_especie'],
                 'question':r['pregunta'],'choices':[r[f'alternativa_{c}'] for c in 'abcd'],
                 'correct': 'ABCD'.index(str(r['respuesta_correcta']).strip().upper())}
                for r in self.quiz_rows()]

QUIZ_EN={
 1:{'question':'What is the main color of the black-necked swan’s body plumage (excluding the neck and head)?',
    'choices':['Black','White','Grey','Brown']},
 2:{'question':'What distinctive feature does the black-necked swan have at the base of its bill?',
    'choices':['A yellow crest','A blue spot','A black throat pouch','A red knob']},
 3:{'question':'What is the natural geographic range of this species?',
    'choices':['Southern South America','North America','Central African savanna','Southeast Asia']},
}
