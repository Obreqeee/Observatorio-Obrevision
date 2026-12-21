import json, threading, unittest, urllib.request, urllib.error, hashlib
from unittest.mock import patch
from app import catalogo_local as cat, server, rutas_recursos as rr

class OfflineCatalogTests(unittest.TestCase):
    def test_catalog_and_media_without_mysql(self):
        with patch.object(cat,'conectado',return_value=False), patch('app.sincronizacion.start_sync',return_value=None), patch('app.stt.preload_in_background'), patch('app.tts.preload_in_background'):
            httpd=server.create_server(0)
            th=threading.Thread(target=httpd.serve_forever,daemon=True);th.start()
            self.addCleanup(httpd.server_close);self.addCleanup(httpd.shutdown)
            base=f'http://127.0.0.1:{httpd.server_port}'
            def get(path):
                with urllib.request.urlopen(base+path,timeout=4) as r:return r.read()
            catalog=json.loads(get('/api/catalog'))
            self.assertTrue(catalog['offline']);self.assertEqual(len(catalog['birds']),17)
            self.assertEqual(len(catalog['categories']),8)
            self.assertEqual(len(json.loads(get('/api/quiz'))['items']),3)
            self.assertEqual(len(json.loads(get('/api/games'))['items']),6)
            for bird in catalog['birds']:
                self.assertGreater(len(get(bird['image'])),100)
                detail=json.loads(get(f"/api/species/{bird['id']}"));self.assertEqual(detail['id'],bird['id'])
                for photo in detail['photos']:self.assertGreater(len(get(photo['url'])),100)
            for row in cat.leer()['imagenes']:
                if row['activo']:self.assertEqual(hashlib.sha256(get(f"/api/images/{row['id_imagen']}")).hexdigest(),row['sha256'])
            for asset in (rr.ROOT/'assets').rglob('*'):
                if asset.is_file() and asset.suffix.lower()!='.txt':self.assertEqual(get('/assets/'+asset.relative_to(rr.ROOT/'assets').as_posix()),asset.read_bytes())
            for bad in ('/assets/../catalogo_local.json','/assets/%2e%2e/catalogo_local.json','/catalogo_local.json','/assets/lucide/'):
                with self.assertRaises(urllib.error.HTTPError) as cm:get(bad)
                self.assertEqual(cm.exception.code,404)
            self.assertEqual(json.loads(get('/api/health'))['driver'],'local')
