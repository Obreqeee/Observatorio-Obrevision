import json, unittest
from unittest.mock import MagicMock, patch
from app.services import moderacion_service as m, juegos_contenido_service as j
from app.media_v3 import safe_path

class Centralizado(unittest.TestCase):
    def test_snapshot(self):
        self.assertIsNone(m.snapshot('{"old":true}'))
        self.assertEqual(m.snapshot('{"version_moderacion":1,"items":[]}')['items'],[])
    def test_guide_cannot_finalize(self):
        con=MagicMock();cur=con.cursor.return_value;cur.lastrowid=21
        root={'id_imagen':9,'nombre_archivo':'ave.png','activo':1};items=[{'kind':'imagen','id':9,'visible':1}]
        with patch.object(m,'get_connection',return_value=con),patch.object(m,'requiere_operativo',return_value={'id_usuario':2,'usuario':'guia','rol':'admin'}),patch.object(m,'collect',return_value=(root,items)),patch.object(m,'pending_keys',return_value=set()),patch.object(m,'assert_no_transfers'),patch.object(m,'hide') as hide,patch.object(m,'finalize') as finalize,patch.object(m.auditoria_service,'registrar'):
            result=m.request('imagen',9,'Imagen duplicada');hide.assert_called_once_with(cur,items);finalize.assert_not_called();con.commit.assert_called_once();self.assertEqual(result['id_solicitud'],21)
    def test_developer_direct(self):
        con=MagicMock();cur=con.cursor.return_value;cur.lastrowid=22
        root={'id_imagen':9,'nombre_archivo':'ave.png','activo':1};items=[{'kind':'imagen','id':9,'visible':1}]
        with patch.object(m,'get_connection',return_value=con),patch.object(m,'requiere_operativo',return_value={'id_usuario':2,'usuario':'dev','rol':'obregestor_admin'}),patch.object(m,'collect',return_value=(root,items)),patch.object(m,'pending_keys',return_value=set()),patch.object(m,'assert_no_transfers'),patch.object(m,'hide'),patch.object(m,'finalize',return_value='retirado') as finalize,patch.object(m.auditoria_service,'registrar'):
            m.request('imagen',9,'Imagen duplicada');finalize.assert_called_once_with(cur,'imagen',9,items);con.commit.assert_called_once()
    def test_block_pending(self):
        with patch.object(m,'pending_keys',return_value={('especie',1)}):
            cur=MagicMock();cur.fetchone.return_value={'id_categoria':2};self.assertRaises(ValueError,m.assert_editable,cur,'imagen',9,species=1)
    def test_restore_prior_hidden(self):
        cur=MagicMock();m.restore(cur,[{'kind':'imagen','id':9,'visible':0}]);self.assertEqual(cur.execute.call_args.args[1],(0,9))
    def test_defaults(self):
        for code,kind in j.KINDS.items():j.validate(code,json.loads((j.BASE/j.GAME_FILES[code]).read_text()))
    def test_invalid_game(self):
        with self.assertRaises(ValueError):j.validate('where',{'escenas':[{'imagen':'../x.png','especie':1,'x':0,'y':0,'radio':.1}]})
    def test_canonical_path(self):
        self.assertEqual(safe_path('especies/1/iconos/x.png').name,'x.png')
        self.assertEqual(safe_path('capturas/2/2-v1-abc.jpg').name,'2-v1-abc.jpg')
        with self.assertRaises(ValueError):safe_path('especies/../secret.png')

    def test_published_image_uses_shared_path(self):
        from app import repository as repo
        from app.media_v3 import ROOT
        from hashlib import sha256
        p=next((ROOT/'especies').rglob('*.png'));data=p.read_bytes();route=p.relative_to(ROOT).as_posix()
        con=MagicMock();cur=con.cursor.return_value
        cur.fetchone.return_value={'ruta_relativa':route,'sha256':sha256(data).hexdigest(),'tamano_bytes':len(data),'tipo_mime':'image/png'}
        with patch.object(repo,'mysql_conn',return_value=con):self.assertEqual(repo.image_blob(1),(data,'image/png'))
        self.assertEqual(cur.execute.call_count,1);self.assertNotIn('imagen_blob',cur.execute.call_args.args[0])
