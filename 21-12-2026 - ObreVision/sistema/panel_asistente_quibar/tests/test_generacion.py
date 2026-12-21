import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generacion import llm  # noqa: E402
from respuestas import Cerebro, Contexto  # noqa: E402


class ModeloFalso:
    def __init__(self, salida): self.salida, self.ultima = salida, None
    def create_chat_completion(self, messages, stream=False, **kw):
        self.ultima = messages
        return iter([{'choices': [{'delta': {'content': self.salida}}]}])


class PruebaRutaGenerada(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def responder(self, salida, pregunta='¿Por qué el flamenco es rosado?'):
        llm._modelo = ModeloFalso(salida)
        try:
            return self.c.responder(pregunta, Contexto()), llm._modelo.ultima
        finally:
            llm._modelo = None

    def test_valida_se_dice(self):
        r, msgs = self.responder('Los flamencos nacen grises. Se vuelven rosados por los carotenoides de los crustáceos que comen.')
        self.assertEqual(r.ruta, 'generado'); self.assertEqual(r.especies, [15])
        self.assertIn('FUENTES', msgs[-1]['content']); self.assertIn('carotenoides', msgs[-1]['content'])

    def test_otra_especie_se_bloquea(self):
        r, _ = self.responder('Igual que la tagua común, el flamenco se pone rosado por los crustáceos.')
        self.assertNotEqual(r.ruta, 'generado'); self.assertNotIn('tagua', r.texto.lower())
        self.assertIn(r.ruta, ('extracto', 'plantilla')); self.assertIn('carotenoides', r.texto)   # respaldo exacto

    def test_numero_inventado_se_bloquea(self):
        r, _ = self.responder('El flamenco tarda 3 años en volverse rosado por los carotenoides.')
        self.assertNotEqual(r.ruta, 'generado'); self.assertNotIn('3 años', r.texto)

    def test_no_se_activa_respaldo(self):
        r, _ = self.responder('NO_SE')
        self.assertIn(r.ruta, ('extracto', 'plantilla')); self.assertIn('carotenoides', r.texto)

    def test_preguntas_simples_tambien_las_redacta_el_modelo(self):
        # Antes se leía el campo textual de la ficha; ahora lo redacta el modelo con ese campo como fuente.
        r, msgs = self.responder('La tagua es vegetariana: come brotes tiernos de plantas acuáticas, semillas y algunos '
                                 'invertebrados del barro. ¿Te cuento de su nido?', '¿Qué come la tagua común?')
        self.assertEqual(r.ruta, 'generado'); self.assertEqual(r.especies, [3])
        self.assertIn('Alimentación', msgs[-1]['content'])      # el dato exacto viaja como fuente
        self.assertIn('Brotes tiernos', msgs[-1]['content'])

    def test_respuesta_adornada_sin_respaldo_se_rechaza(self):
        # Paráfrasis que agrega detalles que las fuentes no dicen (bucear, orilla, nidos de totora...).
        r, _ = self.responder('La tagua arranca plantas buceando cerca de la orilla y arma nidos enormes con totora seca.',
                              '¿Qué come la tagua común?')
        self.assertEqual(r.ruta, 'plantilla'); self.assertIn('Brotes tiernos', r.texto)

    def test_si_el_modelo_inventa_cae_a_la_ficha_exacta(self):
        r, _ = self.responder('La tagua come 12 kilos de brotes al día.', '¿Qué come la tagua común?')
        self.assertEqual(r.ruta, 'plantilla'); self.assertNotIn('12 kilos', r.texto)
        self.assertIn('Brotes tiernos', r.texto)

    def test_comparacion_con_modelo(self):
        r, _ = self.responder('El pato rana es un buceador pequeño, mientras que el pato cuchara se reconoce por su pico en forma de espátula.',
                              'Diferencia entre el pato rana y el pato cuchara')
        self.assertEqual(r.ruta, 'generado')


if __name__ == '__main__':
    unittest.main(verbosity=2)


class ModeloSecuencia:
    """Modelo SIMULADO que devuelve una respuesta distinta en cada llamada (no es Qwen)."""
    def __init__(self, salidas): self.salidas, self.llamadas = list(salidas), []
    def create_chat_completion(self, messages, stream=False, **kw):
        self.llamadas.append({'messages': messages, **kw})
        texto = self.salidas.pop(0) if self.salidas else 'NO_SE'
        return iter([{'choices': [{'delta': {'content': texto}}]}])


class PruebaRegeneracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, salidas, pregunta='¿Qué come la tagua común?'):
        llm._modelo = m = ModeloSecuencia(salidas)
        try:
            return self.c.responder(pregunta, Contexto()), m
        finally:
            llm._modelo = None

    def test_saludo_se_corrige_en_el_segundo_intento(self):
        r, m = self.con(['¡Hola! Soy Quibar. La tagua come brotes tiernos.',
                         'La tagua come brotes tiernos de vegetación acuática, semillas y pequeños invertebrados del barro.'])
        self.assertEqual(r.ruta, 'generado'); self.assertEqual(len(m.llamadas), 2)
        self.assertIn('CORRECCIÓN', m.llamadas[1]['messages'][-1]['content'])
        self.assertLess(m.llamadas[1]['temperature'], m.llamadas[0]['temperature'])

    def test_no_se_no_reintenta_y_usa_el_respaldo(self):
        r, m = self.con(['NO_SE'])
        self.assertEqual(len(m.llamadas), 1); self.assertEqual(r.ruta, 'plantilla')

    def test_dos_fallas_usan_las_fuentes(self):
        r, m = self.con(['Igual que el pato rana, la tagua come peces.', 'La tagua y el pato rana comen peces grandes.'])
        self.assertEqual(len(m.llamadas), 2); self.assertNotEqual(r.ruta, 'generado'); self.assertIn('Brotes tiernos', r.texto)

    def test_parametros_y_detencion(self):
        _, m = self.con(['La tagua come brotes tiernos de vegetación acuática y semillas.'])
        kw = m.llamadas[0]
        self.assertIn('<|im_end|>', kw['stop']); self.assertLessEqual(kw['max_tokens'], 140)
        self.assertEqual(kw['messages'][0]['role'], 'system'); self.assertNotIn('Hola', kw['messages'][0]['content'][:20])

    def test_comparacion_incompleta_se_reintenta(self):
        r, m = self.con(['El pato rana tiene cola rígida y bucea para comer.',
                         'El pato rana tiene cola rígida y bucea para comer; el pato cuchara tiene un pico largo y espatulado y filtra el agua.'],
                        '¿Cuál es la diferencia entre el pato rana y el pato cuchara?')
        self.assertEqual(len(m.llamadas), 2); self.assertEqual(r.ruta, 'generado')


class PruebaFases(unittest.TestCase):
    def test_avisa_generando_solo_si_usa_el_modelo(self):
        c = Cerebro()
        fases = []
        llm._modelo = ModeloSecuencia(['La tagua come brotes tiernos de vegetación acuática y semillas.'])
        try:
            c.responder('¿Qué come la tagua común?', Contexto(), fase=fases.append)
        finally:
            llm._modelo = None
        self.assertEqual(fases, ['generando'])
        fases.clear()
        c.responder('hola', Contexto(), fase=fases.append)        # sin modelo: no pasa por "generando"
        self.assertEqual(fases, [])


class FallasVistasConQwenReal(unittest.TestCase):
    """Respuestas malas que dio Qwen real (evaluación del 05-12), repetidas con un modelo SIMULADO."""
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, pregunta, salida):
        llm._modelo = m = ModeloSecuencia([salida, salida])
        try:
            return self.c.responder(pregunta, Contexto()), m
        finally:
            llm._modelo = None

    def test_pico_azul_atribuido_a_otra_ave_se_rechaza(self):
        r, _ = self.con('¿Qué ave tiene el pico azul?', 'La gaviota de Franklin tiene el pico azul.')
        self.assertEqual(r.especies, [4]); self.assertNotIn('gaviota', r.texto.lower()); self.assertIn('pico azul', r.texto)

    def test_la_mas_grande_no_usa_el_modelo(self):
        r, m = self.con('¿Qué ave es la más grande?', 'El pato rana es la ave más grande entre las que mencionaste.')
        self.assertEqual(m.llamadas, []); self.assertIn('tamaño', r.texto); self.assertNotIn('pato rana es', r.texto)

    def test_la_mas_bonita_es_cuestion_de_gustos(self):
        r, m = self.con('¿Cuál es el ave más bonita?', 'El cisne de cuello negro es una especie común.')
        self.assertEqual(m.llamadas, []); self.assertIn('gustos', r.texto)

    def test_lista_por_contenido_completa(self):
        r, m = self.con('¿Qué ave come peces?', 'Gaviota de Franklin come peces.')
        self.assertEqual(m.llamadas, []); self.assertEqual(len(r.especies), 5)

    def test_agresiva_incompleta_cae_al_documento(self):
        r, m = self.con('¿Qué ave es la más agresiva de la zona?',
                        'El pato rana puede competir durante el cortejo y la garza grande puede defender puntos de pesca.')
        self.assertEqual(len(m.llamadas), 2); self.assertIn('tagua', r.texto.lower())

    def test_una_ave_se_corrige(self):
        r, _ = self.con('¿Qué come la tagua común?', 'La tagua común es una ave que come brotes tiernos de vegetación acuática y semillas.')
        self.assertIn('un ave', r.texto); self.assertNotIn('una ave', r.texto)



class FallasBateriaQwen(unittest.TestCase):
    """Respuestas malas de Qwen real en evaluacion/prueba_modelo.py (10-12), con un modelo SIMULADO."""
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, pregunta, salida, mem=None):
        llm._modelo = m = ModeloSecuencia([salida, salida])
        try:
            return self.c.responder(pregunta, mem or Contexto()), m
        finally:
            llm._modelo = None

    def test_nombre_cientifico_inventado(self):
        r, _ = self.con('¿Está en peligro el cisne de cuello negro?',
                        'El cisne de cuello negro, o Ciconia cristata, se clasifica como Preocupación Menor.')
        self.assertNotEqual(r.ruta, 'generado'); self.assertNotIn('Ciconia', r.texto)

    def test_alias_inventado(self):
        r, _ = self.con('¿Qué tan común es el pato anteojillo en Angostura?',
                        'El pato anteojillo, también conocido como Pavo real, se ve ocasionalmente en Angostura.')
        self.assertNotIn('Pavo real', r.texto)

    def test_nombre_del_proyecto(self):
        r, _ = self.con('el flamengo xq es rosado', 'El flamenco chileno, también conocido como ObreVision, tiene plumaje rosado pálido.')
        self.assertNotIn('ObreVision', r.texto)

    def test_contradice_dia_noche(self):
        mem = Contexto()
        self.c.responder('háblame de la lechuza blanca', mem); self.c.responder('¿y el huairavo es nocturno?', mem)
        r, _ = self.con('¿En qué se diferencian los dos?', 'El huairavo está activo de noche, mientras que la lechuza blanca '
                        'caza principalmente roedores durante el día.', mem)
        self.assertNotIn('durante el día', r.texto)

    def test_foto_y_frecuencia_sin_modelo(self):
        r, m = self.con('Muéstrame una foto de la tagua común', 'La tagua (Ortalis elegans) vive en Norteamérica.')
        self.assertEqual(m.llamadas, []); self.assertTrue(r.ficha)
        mem = Contexto()
        self.c.responder('¿Qué come el pato cuchara?', mem); self.c.responder('¿y el jergón?', mem)
        r, m = self.con('¿cuál de los dos es más común aquí?', 'El pato cuchara es más común por su tamaño.', mem)
        self.assertEqual(m.llamadas, []); self.assertIn('más fácil ver el pato jergón', r.texto)

    def test_sin_reintento_si_el_primero_fue_lento(self):
        import respuestas
        antes, respuestas.REINTENTO_MAX_S = respuestas.REINTENTO_MAX_S, -1
        try:
            r, m = self.con('¿Qué come la tagua común?', '¡Hola! La tagua come brotes.')
        finally:
            respuestas.REINTENTO_MAX_S = antes
        self.assertEqual(len(m.llamadas), 1); self.assertNotEqual(r.ruta, 'generado')


class FallasSegundaCorrida(unittest.TestCase):
    """Segunda corrida de prueba_modelo.py con Qwen real (10-12), repetida con un modelo SIMULADO."""
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, pregunta, salida):
        llm._modelo = m = ModeloSecuencia([salida, salida])
        try:
            return self.c.responder(pregunta, Contexto()), m
        finally:
            llm._modelo = None

    def test_si_cuando_el_material_dice_que_no(self):
        r, _ = self.con('¿El yeco es un pato?', 'Sí, el yeco se llama cormorán yeco en la literatura anterior.')
        self.assertNotEqual(r.ruta, 'generado'); self.assertIn('no es un pato', r.texto)

    def test_meses_inventados(self):
        r, _ = self.con('¿Cómo se reproduce el pato rana?', 'El pato rana se reproduce entre mayo y julio y el macho infla el cuello.')
        self.assertNotIn('mayo', r.texto)

    def test_menciona_las_fichas(self):
        r, _ = self.con('¿Qué come el cisne de cuello negro?', 'El cisne de cuello negro, como mencionado en las fichas ampliadas, come algas.')
        self.assertNotIn('ficha', r.texto.lower())

    def test_cuantos_sin_cifra_no_usa_el_modelo(self):
        r, m = self.con('¿Cuántos huevos pone exactamente la garza grande?', 'La garza grande puede reproducirse sola.')
        self.assertEqual(m.llamadas, []); self.assertIn('No tengo esa cifra', r.texto)


class AjusteFinalCoherencia(unittest.TestCase):
    """Poda de oraciones sin respaldo y sí/no sin registro (calibrado con respuestas reales de Qwen, 10-12)."""
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, pregunta, salida):
        llm._modelo = m = ModeloSecuencia([salida, salida])
        try:
            return self.c.responder(pregunta, Contexto()), m
        finally:
            llm._modelo = None

    def test_se_poda_la_oracion_inventada_y_queda_lo_natural(self):
        r, _ = self.con('¿Qué come la huala?', 'La huala se alimenta principalmente de peces pequeños, pancoras y alevines. '
                        'También puede cazar ranas gigantes y serpientes del bosque en las noches de invierno.')
        self.assertEqual(r.ruta, 'generado'); self.assertIn('peces pequeños', r.texto); self.assertNotIn('serpientes', r.texto)

    def test_se_corta_la_cola_inventada(self):
        from generacion.validacion import podar, _raices
        nombres = set().union(*(_raices(self.c.fichas.nombre(i)) for i in self.c.fichas.especies))
        fuentes = 'El flamenco chileno incorpora carotenoides de los crustáceos que come; el color no demuestra la salud.'
        texto = ('El flamenco chileno incorpora carotenoides de los crustáceos que come y por eso se ve rosado, '
                 'pero indica adaptaciones como una mejor visibilidad para capturar presas o evitar predadores.')
        podado = podar(texto, fuentes, '¿por qué el flamenco es rosado?', nombres)
        self.assertNotIn('visibilidad', podado); self.assertIn('carotenoides', podado)

    def test_si_no_sin_registro_no_usa_el_modelo(self):
        r, m = self.con('¿El pato cuchara bucea?', 'Sí, el pato cuchara bucea para obtener alimento.')
        self.assertEqual(m.llamadas, []); self.assertIn('no lo tengo registrado', r.texto)
        self.assertNotIn('cisne', r.texto.lower())

    def test_si_no_con_registro_sigue_al_modelo(self):
        r, m = self.con('¿La lechuza blanca caza ratones?', 'Sí, la lechuza blanca caza principalmente ratones y pequeños roedores silvestres.')
        self.assertEqual(len(m.llamadas), 1); self.assertEqual(r.ruta, 'generado')

    def test_material_enfocado_sin_otras_aves(self):
        _, m = self.con('¿Qué come el yeco?', 'El yeco se alimenta principalmente de peces que persigue bajo el agua.')
        fuentes = m.llamadas[0]['messages'][-1]['content'].split('<<<')[1]
        self.assertNotIn('tagua', fuentes.lower()); self.assertIn('peces', fuentes)


class TerceraCorrida(unittest.TestCase):
    """Tercera corrida con Qwen real (10-12, 21:00), repetida con un modelo SIMULADO."""
    @classmethod
    def setUpClass(cls): cls.c = Cerebro()

    def con(self, pregunta, salida, mem=None):
        llm._modelo = m = ModeloSecuencia([salida, salida])
        try:
            return self.c.responder(pregunta, mem or Contexto()), m
        finally:
            llm._modelo = None

    def test_contradiccion_en_clausula_sin_nombre(self):
        mem = Contexto(); self.c.responder('háblame de la lechuza blanca', mem)
        r, _ = self.con('¿Y el huairavo también es nocturno?', 'El huairavo puede ser nocturno, pero su comportamiento general es diurno.', mem)
        self.assertNotIn('diurno', r.texto)

    def test_alias_inventado_en_lista(self):
        r, _ = self.con('¿Cómo se reproduce el pato rana?', 'El pato rana, también conocido como pico ancho o pato andino, '
                        'pasa gran parte del tiempo en el agua y los machos inflan el cuello en el cortejo.')
        self.assertNotIn('andino', r.texto)

    def test_conservacion_debe_decir_el_estado(self):
        r, _ = self.con('¿Está en peligro el cisne de cuello negro?', '¡No! Aunque puede defender su nido con siseos, no es agresivo.')
        self.assertIn('Preocupación Menor', r.texto)

    def test_sin_elogio_de_relleno(self):
        r, _ = self.con('¿Qué come la becacina?', '¡Qué buena pregunta! La becacina come lombrices, insectos y larvas que '
                        'extrae sondeando el barro blando.')
        self.assertTrue(r.texto.startswith('La becacina'))

    def test_sin_conector_colgando_tras_podar(self):
        from generacion.validacion import podar, _raices
        nombres = set().union(*(_raices(self.c.fichas.nombre(i)) for i in self.c.fichas.especies))
        f = 'La lechuza blanca es depredadora natural de roedores y presta un servicio ecológico.'
        t = ('La lechuza blanca ataca a las personas que se acercan a los campanarios por la noche. Sin embargo, '
             'es depredadora natural de roedores y presta un servicio ecológico.')
        self.assertTrue(podar(t, f, '¿es peligrosa?', nombres).startswith('Es depredadora'))

    def test_abreviaturas_de_chat(self):
        from nlu.normalizar import normalizar
        self.assertEqual(normalizar('el flamengo xq es rosado'), 'el flamengo por que es rosado')
        self.assertEqual(normalizar('q come el sisne'), 'que come el sisne')
