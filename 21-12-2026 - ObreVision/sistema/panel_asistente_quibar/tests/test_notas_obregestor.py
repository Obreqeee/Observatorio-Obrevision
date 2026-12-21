"""Notas cortas cargadas en ObreGestor sin secciones (##): deben encontrarse por su tema."""
import unittest

from nlu import temas as T
from recuperacion.documentos import Conocimiento


class PruebaNotasCortas(unittest.TestCase):
    def test_nota_sin_seccion_toma_el_tema_del_titulo_y_del_texto(self):
        temas = Conocimiento._temas_trozo('apareamiento', '', 'el ruido de apareamiento del huala es cau cau cau cauu')
        self.assertIn('reproduccion', temas)
        self.assertIn('vocalizacion', temas)

    def test_aparecer_no_es_reproduccion(self):
        self.assertNotIn('reproduccion', T.de_pasaje('', 'Puede bucear y aparecer lejos del punto donde se sumergió.'))
        self.assertEqual(T.de_consulta('¿cuándo aparece la huala?', 3), [])

    def test_pregunta_por_el_sonido_del_apareamiento(self):
        self.assertEqual(T.de_consulta('¿Qué ruido hace la huala cuando se aparea?', 3), ['reproduccion', 'vocalizacion'])


if __name__ == '__main__':
    unittest.main()
