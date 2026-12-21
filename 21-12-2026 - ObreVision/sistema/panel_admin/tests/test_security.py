import json, tempfile, unittest, os, sys, types, time, threading, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import secure_config as c
from app import server
from app.repository import plain

class CredentialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(c,'private_dir',return_value=Path(self.tmp.name)).start()
        # Test only the storage contract; DPAPI itself requires Windows.
        patch.object(c,'_crypt',side_effect=lambda data,decrypt=False: bytes(x^173 for x in data)).start()
    def data(self,profile='interactivo',user='app_one',pw='test-only-secret-483'):
        return dict(profile=profile,user=user,password=pw,host='127.0.0.1',port=3306,database='test',pin='617482')
    def test_round_trip_no_plaintext(self):
        data=self.data();c.save_profile('interactivo',data)
        self.assertNotIn(data['password'].encode(),c._path('interactivo').read_bytes())
        self.assertEqual(c.load_profile('interactivo'),data)
        self.assertNotIn('pin',c.mysql_settings('interactivo'))
    def test_missing_fails_closed(self):
        with patch.dict(os.environ,{'DB_PASSWORD':'legacy-secret'}):
            with self.assertRaises(c.CredentialError):c.mysql_settings('admin')
    def test_account_and_password_reuse_blocked(self):
        c.save_profile('interactivo',self.data())
        with self.assertRaises(c.CredentialError):c.save_profile('vision',self.data('vision','app_one','another-secret'))
        with self.assertRaises(c.CredentialError):c.save_profile('vision',self.data('vision','app_two'))
    def test_root_and_bad_pin_blocked(self):
        with self.assertRaises(c.CredentialError):c.save_profile('interactivo',self.data(user='ROOT'))
        with self.assertRaises(c.CredentialError):c.save_profile('interactivo',dict(self.data(),pin='12345'))
    def test_swapped_profile_rejected(self):
        c.save_profile('interactivo',self.data());c._path('admin').write_bytes(c._path('interactivo').read_bytes())
        with self.assertRaises(c.CredentialError):c.load_profile('admin')
    def test_redacts_error_and_serialization(self):
        c.save_profile('interactivo',self.data())
        out=c.safe_error(ValueError('rtsp://user:secret@localhost/live test-only-secret-483'))
        self.assertNotIn('secret',out)
        self.assertEqual(plain({'nested':{'PASSWORD':'hidden','password_hash':'hash','ok':1}}),{'nested':{'ok':1}})

class AuthTests(unittest.TestCase):
    def setUp(self):
        server.FAILURES.clear();server.AUTH_ATTEMPTS.clear();server.PENDING.clear();server.SESSIONS.clear()
        self.fake=types.ModuleType('app.services.auth_service')
        self.fake.autenticar=lambda u,p:{'ok':False,'mensaje':'Credenciales inválidas'}
        self.fake.cambiar_password_temporal=lambda *a:{'id_usuario':7,'usuario':'test','rol':'admin','nombre':'Test'}
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules,{'app.services.auth_service':self.fake}).start()
    def test_case_insensitive_limit(self):
        for n in range(5):
            with self.assertRaisesRegex(ValueError,'inválidas'):server.login('Test','fake')
        with self.assertRaisesRegex(ValueError,'Demasiados'):server.login('TEST','fake')
    def test_temporary_ticket_required_and_single_use(self):
        self.fake.autenticar=lambda u,p:{'ok':True,'requiere_cambio':True,'user':{'id_usuario':7}}
        with patch('app.transferencias_v3.start'):srv=server.create_server(0)
        t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        base=f'http://127.0.0.1:{srv.server_port}/api/'
        def post(path,data):
            q=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(q,timeout=5) as resp:return resp.status,json.load(resp)
            except urllib.error.HTTPError as e:return e.code,json.load(e)
        payload=dict(id_usuario=7,password_temporal='temporary',password_nueva='new',password_confirmacion='new')
        self.assertEqual(post('temporary-password',payload)[0],403)
        status,result=post('login',{'usuario':'test','password':'temporary'});self.assertEqual(status,200)
        payload['ticket']=result['ticket'];self.assertEqual(post('temporary-password',payload)[0],200)
        self.assertEqual(post('temporary-password',payload)[0],403)

if __name__=='__main__':unittest.main()
