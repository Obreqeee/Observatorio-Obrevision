"""Confirm a guessed PIN cannot stop the local server, but the configured PIN can."""
import sys,json,threading,urllib.request,urllib.error,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.server import create_server
from unittest.mock import patch

class ExitTests(unittest.TestCase):
 def setUp(self):
  self.addCleanup(patch.stopall)
  patch('app.exit_control.load_profile',return_value={'pin':'618427'}).start()
  self.srv=create_server(0);self.port=self.srv.server_port
  self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):self.srv.shutdown();self.srv.server_close()
 def call(self,pin,origin=None,header=True):
  headers={'Content-Type':'application/json'}
  if header:headers['X-ObreVision-Exit']='1'
  if origin:headers['Origin']=origin
  req=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/exit',data=json.dumps({'pin':pin}).encode(),headers=headers,method='POST')
  try:
   with urllib.request.urlopen(req,timeout=5) as resp:return resp.status
  except urllib.error.HTTPError as e:return e.code
 def test_wrong_pin_rejected(self):
  self.assertEqual(self.call('00000'),403)
  self.assertFalse(self.srv.exit_event.is_set())
 def test_wrong_origin_rejected(self):
  self.assertEqual(self.call('618427','http://evil.invalid'),403)
  self.assertFalse(self.srv.exit_event.is_set())
 def test_missing_custom_header_rejected(self):
  self.assertEqual(self.call('618427',header=False),403)
  self.assertFalse(self.srv.exit_event.is_set())
 def test_correct_pin_exits(self):
  self.assertEqual(self.call('618427'),200)
  self.assertTrue(self.srv.exit_event.wait(.25))

if __name__=='__main__':unittest.main()
