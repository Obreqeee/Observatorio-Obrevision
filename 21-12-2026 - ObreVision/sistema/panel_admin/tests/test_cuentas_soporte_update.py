"""Pruebas de lógica y autorización con conexiones simuladas (sin MySQL real)."""
import unittest
from unittest.mock import MagicMock, patch
from app.services import cuentas_service as cuentas
from app.services import usuarios_service as usuarios

GUIA={'id_usuario':2,'usuario':'guia','nombre':'Guía','rol':'admin'}
DEV={'id_usuario':1,'usuario':'dev','nombre':'Dev','rol':'obregestor_admin'}

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.cnx=MagicMock();self.cur=self.cnx.cursor.return_value
        self.addCleanup(patch.stopall)
        patch.object(usuarios,'_conectar',return_value=self.cnx).start()
        patch.object(cuentas.audit,'registrar').start()

    def test_guia_no_edita_cuenta_ajena(self):
        self.cur.fetchone.return_value={**GUIA,'activo':1,'eliminado':0}
        with self.assertRaises(usuarios.PermisoDenegado):
            cuentas.editar(GUIA,{'id_usuario':1,'nombre':'Nombre','usuario':'nuevo'})
        self.cnx.commit.assert_not_called()

    def test_perfil_usa_identidad_autenticada(self):
        self.cur.fetchone.side_effect=[{'password_hash':'hash','debe_cambiar_password':0},None]
        with patch.object(cuentas,'verificar_en_bd',return_value=GUIA),patch.object(usuarios,'_objetivo',return_value={**GUIA,'eliminado':0}),patch.object(cuentas,'_verificar_actual'):
            result=cuentas.editar(GUIA,{'id_usuario':1,'nombre':'Guía Actualizado','usuario':'guia_nuevo','actual':'x'},propio=True)
        self.assertEqual(result['actor']['id_usuario'],2)
        self.assertEqual(self.cur.execute.call_args.args[1],('Guía Actualizado','guia_nuevo',2));self.cnx.commit.assert_called_once()

    def test_password_incorrecta_no_actualiza(self):
        self.cur.fetchone.return_value={'usuario':'guia','password_hash':'hash','debe_cambiar_password':0}
        with patch.object(cuentas,'verificar_en_bd',return_value=GUIA),patch.object(cuentas.bcrypt,'checkpw',return_value=False):
            with self.assertRaises(ValueError):cuentas.cambiar_propia(GUIA,{'actual':'mal','nueva':'password12345','confirmacion':'password12345'})
        self.cnx.commit.assert_not_called();self.cnx.rollback.assert_called_once()

    def test_password_correcta_actualiza_hash_y_auditoria(self):
        self.cur.fetchone.return_value={'usuario':'guia','password_hash':'hash','debe_cambiar_password':0}
        with patch.object(cuentas,'verificar_en_bd',return_value=GUIA),patch.object(cuentas.bcrypt,'checkpw',return_value=True),patch.object(cuentas.bcrypt,'gensalt',return_value=b'salt'),patch.object(cuentas.bcrypt,'hashpw',return_value=b'newhash'):
            cuentas.cambiar_propia(GUIA,{'actual':'anterior1234','nueva':'password12345','confirmacion':'password12345'})
        self.assertEqual(self.cur.execute.call_args.args[1],('newhash',2));self.cnx.commit.assert_called_once()

if __name__=='__main__':unittest.main()
