import json, threading, unittest, urllib.request
from unittest.mock import patch
from app import catalogo_local as cat, server
from app.repository import Repository

class MysqlError(Exception):
    def __init__(self, errno, message):
        super().__init__(message)
        self.errno = errno

class ConnectionRegressionTests(unittest.TestCase):
    def test_old_schema(self):
        repo=Repository()
        def query(sql):
            for col in ('participa_minijuegos','foto_minijuego_id','juegos_especie'):
                if col in sql: raise MysqlError(1054, f"Unknown column '{col}'")
            return [{'id_especie':1}]
        with patch.object(repo,'query',side_effect=query) as q:
            self.assertEqual(repo.species_catalog_rows(True),[{'id_especie':1,'participa_minijuegos':1,'foto_minijuego_id':None,'juegos_especie':None}])
            self.assertEqual(q.call_count,4)
    def test_current_schema(self):
        repo=Repository()
        with patch.object(repo,'query',return_value=[{'id_especie':1,'participa_minijuegos':0,'foto_minijuego_id':14}]):
            self.assertEqual(repo.bird_rows()[0]['foto_minijuego_id'],14)
            self.assertEqual(repo.bird_rows()[0]['participa_minijuegos'],0)
    def test_query_failure_does_not_hide_connection(self):
        class LiveRepo:
            driver='mysql'
            fails=True
            def query(self,*a): return [{'ok':1}]
            def catalog(self):
                if self.fails: raise MysqlError(1054,'unknown column')
                return {'birds':[]}
        with patch.object(server,'Repository',LiveRepo),patch.object(cat,'_estado',{'online':None,'revisado':0,'motivo':'','catalogo_error':''}),patch('app.sincronizacion.start_sync'),patch('app.stt.preload_in_background'),patch('app.tts.preload_in_background'),patch('app.telemetry_local.start_telemetry'):
            httpd=server.create_server(0)
            th=threading.Thread(target=httpd.serve_forever,daemon=True);th.start()
            try:
                def get(path):
                    with urllib.request.urlopen(f'http://127.0.0.1:{httpd.server_port}'+path,timeout=5) as r: return json.load(r)
                self.assertEqual(get('/api/catalog')['offlineReason'],'error_consulta')
                health=get('/api/health')
                self.assertTrue(health['mysqlConnected']);self.assertEqual(health['offlineReason'],'error_consulta')
                LiveRepo.fails=False
                self.assertFalse(get('/api/catalog')['offline'])
                self.assertFalse(get('/api/health')['offline'])
            finally: httpd.shutdown();httpd.server_close()
