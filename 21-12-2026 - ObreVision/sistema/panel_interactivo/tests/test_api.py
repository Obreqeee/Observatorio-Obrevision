"""Pruebas de contrato con repositorio simulado. No prueban MySQL físico."""
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

os.environ['OBREVISION_TELEMETRIA']='0'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import server
from app.repository import Repository

class FakeRepo:
    driver='mysql'
    events=[]
    def query(self,sql,args=()):return [{'ok':1}]
    def catalog(self):return {'birds':[{'id':1,'name':'Cisne'}],'categories':[{'id':1,'name':'Acuáticas'}],'recentCount':0,'quizCount':0}
    def quiz(self):return []
    def recents(self):return []
    def recent_feed(self):return {'items':[]}
    def game_rows(self):return [{'code':'song','title':'¿Quién canta?','active':True}, {'code':'where','title':'¿Dónde está el ave?','active':False}]
    def game_content(self,code,kind):
        if (code,kind)==('identify','rasgos'):
            return {'preguntas':[],'especies':{}}
        return None
    def detail(self,ident):return {'id':ident,'captures':[],'photos':[]} if ident==1 else None
    def image_blob(self,ident):return None
    def sighting_image(self,ident):return None
    def resource_blob(self,ident):return {'imagen_blob':b'ID3sample','tipo_mime':'audio/mpeg'} if ident==2 else None
    def store_event(self,data):
        if data['type'] not in ('juego_inicio','ficha_abierta'):raise ValueError('bad event')
        FakeRepo.events.append(data)

class ApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch=patch.object(server,'Repository',FakeRepo)
        cls.patch.start()
        cls.httpd=server.create_server(0)
        cls.base='http://127.0.0.1:'+str(cls.httpd.server_port)
        cls.thread=threading.Thread(target=cls.httpd.serve_forever,daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown();cls.httpd.server_close();cls.patch.stop()
    def get(self,path):
        with urllib.request.urlopen(self.base+path,timeout=5) as r:return r.status,json.loads(r.read())
    def event(self,data,header='1',origin=None):
        headers={'Content-Type':'application/json','X-ObreVision-Event':header}
        if origin:headers['Origin']=origin
        req=urllib.request.Request(self.base+'/api/event',data=json.dumps(data).encode(),headers=headers,method='POST')
        try:
            with urllib.request.urlopen(req,timeout=5) as r:return r.status
        except urllib.error.HTTPError as ex:return ex.code
    def test_local_health(self):
        status,data=self.get('/api/health');self.assertEqual((status,data['driver']), (200,'mysql'))
    def test_catalog_contract(self):
        status,data=self.get('/api/catalog');self.assertEqual((status,data['birds'][0]['id']),(200,1))
    def test_recent_feed(self):
        status,data=self.get('/api/recent');self.assertEqual((status,data),(200,{'items':[]}))
    def test_game_config_active(self):
        status,data=self.get('/api/games');self.assertEqual(status,200)
        self.assertTrue(data['items'][0]['active']);self.assertFalse(data['items'][1]['active'])
    def test_editorial_content(self):
        status,data=self.get('/api/game-content/identify/rasgos');self.assertEqual((status,data['especies']),(200,{}))
        with self.assertRaises(urllib.error.HTTPError) as cm:self.get('/api/game-content/song/sonidos')
        self.assertEqual(cm.exception.code,404)
    def test_static_audio_local(self):
        if not (Path(__file__).resolve().parents[1]/'contenido/assets/audio/huala.mp3').is_file():
            self.skipTest('El ZIP fuente no incluye el MP3 original de la huala')
        with urllib.request.urlopen(self.base+'/assets/audio/huala.mp3',timeout=5) as r:
            self.assertEqual(r.status,200);self.assertGreater(len(r.read()),5000)
    def test_managed_audio_head_and_get(self):
        req=urllib.request.Request(self.base+'/api/resources/2?v=1',method='HEAD')
        with urllib.request.urlopen(req,timeout=5) as r:
            self.assertEqual(r.headers['Content-Type'],'audio/mpeg');self.assertEqual(r.read(),b'')
        with urllib.request.urlopen(self.base+'/api/resources/2?v=1',timeout=5) as r:self.assertEqual(r.read(),b'ID3sample')
    def test_invalid_event_no_header(self):
        self.assertEqual(self.event({'type':'juego_inicio'},header='0'),403)
    def test_cross_origin_rejected(self):
        self.assertEqual(self.event({'type':'juego_inicio'},origin='http://evil.invalid'),403)
    def test_event_captured_in_mock(self):
        FakeRepo.events.clear()
        data={'session':'23b82c3f-c11e-4c55-a562-120da08a59fc','type':'juego_inicio','game':'song'}
        self.assertEqual(self.event(data),200)
        self.assertEqual(FakeRepo.events[0]['game'],'song')
    def test_bad_event_rejected(self):
        self.assertEqual(self.event({'type':'nonsense'}),400)
    def test_static_path_private_file_not_served(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(self.base+'/.env',timeout=5)
        self.assertEqual(cm.exception.code,404)

class RepoValidationTests(unittest.TestCase):
    def test_invalid_driver_unsupported(self):
        with self.assertRaises(ValueError):Repository(driver='sqlite')
    def test_no_external_audio_blob(self):
        r=Repository()
        with patch.object(r,'query',return_value=[]) as q:
            data=r.game_content('identify','rasgos')
            self.assertIn('especies',data)
            self.assertNotIn('audio',str(q.call_args))
    def test_recent_feed_all_active_ids(self):
        r=Repository()
        rows=[dict(id_reciente=i,id_especie=1,nombre_comun='Cisne',fecha_hora='2026-11-24 03:00:00',confianza_maxima=.92,origen='camara',expira_en='2026-11-25 03:00:00',expires_ms=1795586400000,has_image=i%2) for i in range(1,62)]
        with patch.object(r,'query',return_value=rows) as q:
            feed=r.recent_feed()['items']
            self.assertEqual(len(feed),61)
            self.assertEqual(feed[0]['imageUrl'],'/api/sightings/1/image')
            self.assertIsNone(feed[1]['imageUrl'])
            self.assertEqual(feed[0]['expiresAt'],1795586400000)
            self.assertIn('r.expira_en > NOW()',q.call_args[0][0])
            self.assertNotIn('LIMIT',q.call_args[0][0])
            self.assertIn("'camara','video_pregrabado'",q.call_args[0][0])
            r.captures_for_species(1)
            self.assertEqual(q.call_args[0][1],(1,))
    def test_expired_capture_not_served(self):
        r=Repository()
        with patch.object(r,'query',return_value=[]) as q:
            self.assertIsNone(r.sighting_image(55))
            self.assertIn('expira_en > NOW()',q.call_args[0][0])
    def test_mysql_game_rows(self):
        r=Repository()
        rows=[{'codigo_panel':'song','titulo':'¿Quién canta?','descripcion':'Audio local',
                'dificultad':'facil','tiempo_limite_segundos':None,'activo':1}]
        with patch.object(r,'query',return_value=rows):
            self.assertEqual(r.game_rows()[0]['code'],'song')
            self.assertTrue(r.game_rows()[0]['active'])
    def test_event_contract(self):
        r=Repository(); data={'type':'juego_inicio','game':'song','session':'23b82c3f-c11e-4c55-a562-120da08a59fc'}
        with patch.object(r,'execute') as execute:
            r.store_event(data)
            self.assertIn('eventos_interaccion',execute.call_args[0][0])
            self.assertEqual(execute.call_args[0][1][3],'song')
        with self.assertRaises(ValueError):r.store_event({**data,'type':'alerta_inventada'})

if __name__=='__main__':unittest.main()
