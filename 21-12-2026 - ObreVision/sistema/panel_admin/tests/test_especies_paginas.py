import unittest,base64,io,wave,re
from unittest.mock import MagicMock,patch
from app.services import especies_service as wiki,especies_contenido as content,recursos_interactivos_service as media
ACTOR={'rol':'admin','id_usuario':1,'usuario':'prueba'}
class SpeciesPages(unittest.TestCase):
    def test_wiki_columns_independent(self):
        self.assertNotIn('participa_minijuegos',wiki.CAMPOS_FICHA)
        self.assertEqual(len(wiki._valores({},'activo',True)),17)
        self.assertEqual(len(wiki.CAMPOS_FICHA),17)
    def test_game_selection_without_migration(self):
        con=MagicMock();cur=con.cursor.return_value;cur.fetchone.return_value={'id_especie':1,'estado_registro':'activo'}
        with patch.object(content.repo,'mysql_conn',return_value=con),patch.object(content,'_actor'):
            with self.assertRaisesRegex(ValueError,'actualizar_especies.sql'):content.save_games(ACTOR,{'id_especie':1,'juegos':['zoom']})
        con.rollback.assert_called_once()
    def test_save_games(self):
        con=MagicMock();cur=con.cursor.return_value;cur.fetchone.return_value={'id_especie':1,'estado_registro':'activo','participa_minijuegos':1,'foto_minijuego_id':None,'juegos_especie':None}
        with patch.object(content.repo,'mysql_conn',return_value=con),patch.object(content,'_actor'),patch.object(content.auditoria_service,'registrar'):
            content.save_games(ACTOR,{'id_especie':1,'juegos':['zoom','quiz']})
        self.assertEqual(cur.execute.call_args.args[1],(1,None,'zoom,quiz',1));con.commit.assert_called_once()
    def test_audio_single_active(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*160)
        con=MagicMock();cur=con.cursor.return_value;cur.fetchone.return_value={'id_especie':1};cur.lastrowid=6
        with patch.object(media,'_conexion',return_value=con),patch('app.publicacion_local.save_shared',return_value=2),patch('app.services.auditoria_service.registrar'),patch.object(media.sesion_service,'iniciar'):
            result=media.guardar(ACTOR,{'tipo':'audio_canto','id_especie':1,'mime':'audio/wav','base64':base64.b64encode(b.getvalue()).decode()})
        self.assertEqual(result['clave'],'audio_canto:1');self.assertTrue(any('activo=0 WHERE id_especie' in c.args[0] and c.args[1]==(1,6) for c in cur.execute.call_args_list));con.commit.assert_called_once()
    def test_remove_image_resets_game_reference(self):
        con=MagicMock();cur=con.cursor.return_value;cur.fetchone.return_value={'id_especie':1,'estado_registro':'activo','foto_minijuego_id':7}
        with patch.object(content.repo,'mysql_conn',return_value=con),patch.object(content,'_actor'),patch.object(content,'_lock',return_value={'id_especie':1}),patch.object(content.auditoria_service,'registrar'):
            content.remove(ACTOR,{'tipo':'imagen','id':7,'id_especie':1})
        self.assertTrue(any('foto_minijuego_id=NULL' in c.args[0] for c in cur.execute.call_args_list));self.assertTrue(any('DELETE FROM imagenes_especies' in c.args[0] for c in cur.execute.call_args_list));con.commit.assert_called_once()
