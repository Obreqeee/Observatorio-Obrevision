"""Prueba el importador con MySQL simulado (no realiza escrituras reales)."""
import importlib.util
import io
import sys
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('migrate_games',ROOT/'tools/migrar_minijuegos.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class FakeCursor:
 def __init__(self,driver):self.driver=driver
 def execute(self,sql,args=()):self.driver.sent.append((sql,args))
 def close(self):pass
class FakeDriver:
 def __init__(self):self.sent=[];self.commit_count=0
 def cursor(self):return FakeCursor(self)
 def commit(self):self.commit_count+=1
 def rollback(self):raise AssertionError('No rollback expected')
 def close(self):pass
class FakeRepo:
 def __init__(self):self.cn=FakeDriver()
 def query(self,sql,args=()):
  if 'COUNT(*)' in sql:return [{'n':0}]
  if 'codigo_panel FROM' in sql:return []
  return [{'ok':1}]
 def _connect(self):return self.cn
class GameMigrationTests(unittest.TestCase):
 def test_importer_six_games_and_three_configs(self):
  fake=FakeRepo()
  with patch.object(mod,'Repository',return_value=fake), patch.object(sys,'argv',['script','--aplicar']),redirect_stdout(io.StringIO()):
   mod.main()
  self.assertEqual(fake.cn.commit_count,1)
  self.assertEqual(len(fake.cn.sent),9)
  types=[x[1][1] for x in fake.cn.sent[:6]]
  self.assertEqual(types,['where','zoom','song','identify','image','quiz'])
  self.assertEqual([x[1][0] for x in fake.cn.sent[6:]],['where','zoom','identify'])
  self.assertFalse(any('audio_' in x[0] for x in fake.cn.sent))
 def test_dry_run_writes_nothing(self):
  fake=FakeRepo()
  with patch.object(mod,'Repository',return_value=fake), patch.object(sys,'argv',['script','--verificar']),redirect_stdout(io.StringIO()):
   mod.main()
  self.assertEqual(fake.cn.sent,[])
if __name__=='__main__':unittest.main()
