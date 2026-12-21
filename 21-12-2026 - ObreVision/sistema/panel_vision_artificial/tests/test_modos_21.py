"""Pruebas de los modos del visor 3.0: mira con recuadro, libre y múltiple, enfriamiento 40 s,
cámara con video de contingencia, y el visor HTTP local."""
import json
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.modos_deteccion import EscanerMira, EscanerLibre, zona_mira  # noqa: E402
from services.visor_html import VisorHTMLLocal  # noqa: E402

A = 'cisne_cuello_negro'
B = 'huala'
W, H = 1280, 720
CENTRO = (560, 300, 700, 420)          # dentro del recuadro central
FUERA = (60, 80, 180, 180)             # fuera del recuadro


def paso(e, t, aves, seq):
    det = [(c, conf, box) for c, conf, box in aves]
    return e.actualizar(t, W, H, det, inferencia=(seq, t, det), epoch=0)


class Mira(unittest.TestCase):
    def test_recuadro_centrado(self):
        x1, y1, x2, y2 = zona_mira(W, H)
        self.assertAlmostEqual((x1 + x2) / 2, W / 2, delta=1)
        self.assertAlmostEqual((y1 + y2) / 2, H / 2, delta=1)

    def test_descubre_en_1_2_s_y_marca_toda_la_especie(self):
        e = EscanerMira()
        hallados = []
        for i in range(20):
            t = round(i * .1, 3)
            r = paso(e, t, [(A, .9, CENTRO), (A, .88, FUERA)], i + 1)
            hallados += [(t, d['codigo'], d['cantidad_detectada']) for d in r.descubrimientos]
        self.assertEqual(len(hallados), 1)
        self.assertGreaterEqual(hallados[0][0], 1.2)
        self.assertLess(hallados[0][0], 1.45)
        self.assertEqual(hallados[0][2], 2)
        # la caja abarca también al cisne que está fuera del recuadro
        self.assertEqual(len([c for c in r.confirmados if c['codigo'] == A]), 2)

    def test_capturada_solo_caja_desde_75(self):
        e = EscanerMira()
        for i in range(16):
            r = paso(e, i * .1, [(A, .9, CENTRO), (A, .6, FUERA), (B, .95, (900, 100, 980, 180))], i + 1)
        cajas = [(c['codigo'], c['caja']) for c in r.confirmados]
        self.assertIn((A, CENTRO), cajas)
        self.assertNotIn((A, FUERA), cajas)          # el otro cisne está bajo 75 %
        self.assertFalse([c for c in cajas if c[0] == B])   # la huala no fue capturada

    def test_capturada_no_se_reescanea_en_el_recuadro(self):
        e = EscanerMira()
        for i in range(16):
            paso(e, i * .1, [(A, .9, CENTRO)], i + 1)
        for i in range(16, 60):
            r = paso(e, i * .1, [(A, .9, (590, 320, 680, 400))], i + 1)
            self.assertFalse(r.pendientes)
            self.assertFalse(r.descubrimientos)

    def test_fuera_del_recuadro_no_escanea(self):
        e = EscanerMira()
        for i in range(30):
            r = paso(e, i * .1, [(A, .9, FUERA)], i + 1)
            self.assertFalse(r.descubrimientos)
            self.assertFalse(r.pendientes)

    def test_varias_especies_cada_una_su_reloj(self):
        e = EscanerMira()
        hallados = {}
        for i in range(40):
            t = round(i * .1, 3)
            aves = [(A, .9, CENTRO)] + ([(B, .86, (600, 330, 690, 410))] if t >= 2 else [])
            for d in paso(e, t, aves, i + 1).descubrimientos:
                hallados[d['codigo']] = t
        self.assertIn(A, hallados)
        self.assertIn(B, hallados)
        self.assertGreaterEqual(hallados[B] - 2.0, 1.2 - 1e-6)

    def test_enfriamiento_40_s(self):
        e = EscanerMira()
        tiempos = []
        for i in range(0, 600):
            t = round(i * .1, 3)
            for d in paso(e, t, [(A, .9, CENTRO)], i + 1).descubrimientos:
                tiempos.append(t)
        self.assertEqual(len(tiempos), 2)
        self.assertGreaterEqual(tiempos[1] - tiempos[0], 40.0)

    def test_confianza_baja_no_descubre(self):
        e = EscanerMira()
        for i in range(40):
            self.assertFalse(paso(e, i * .1, [(A, .55, CENTRO)], i + 1).descubrimientos)

    def test_una_sola_prediccion_no_basta(self):
        e = EscanerMira()
        det = [(A, .95, CENTRO)]
        for i in range(30):
            t = i * .1
            r = e.actualizar(t, W, H, det, inferencia=(1, 0.0, det), epoch=0)   # siempre la misma inferencia
            self.assertFalse(r.descubrimientos)


class Libre(unittest.TestCase):
    def test_cajas_para_todas_las_especies(self):
        e = EscanerLibre()
        for i in range(10):
            r = paso(e, i * .1, [(A, .9, FUERA), (B, .8, CENTRO), ('tagua_comun', .7, (900, 100, 980, 180))], i + 1)
        self.assertEqual(sorted({c['codigo'] for c in r.confirmados}), [A, B])

    def test_anuncio_una_vez_por_especie_cada_40_s(self):
        e = EscanerLibre()
        n = 0
        for i in range(0, 300):
            n += len(paso(e, i * .1, [(A, .9, FUERA)], i + 1).descubrimientos)
        self.assertEqual(n, 1)
        for i in range(300, 460):
            n += len(paso(e, i * .1, [(A, .9, FUERA)], i + 1).descubrimientos)
        self.assertEqual(n, 2)


class Contingencia(unittest.TestCase):
    def test_respaldo_y_vuelta_de_la_camara(self):
        import numpy as np
        import cv2
        import services.motor_monitoreo_ia as M
        import services.fuente_continua as F
        F.REINTENTO_SEGUNDOS = 1.0
        M.REINTENTO_SEGUNDOS = 1.0
        estado = {'viva': False}

        class Cam:
            def __init__(self): self.ok = estado['viva']
            def isOpened(self): return self.ok
            def set(self, *a): return True
            def read(self):
                time.sleep(1 / 30)
                return (True, np.full((240, 320, 3), 200, np.uint8)) if estado['viva'] else (False, None)
            def release(self): pass

        def inferir(self):
            self.modelo_listo.set()
            while not self.detener_evento.wait(.1):
                self.primera_inferencia.set()

        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / 'respaldo.mp4'
            w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*'mp4v'), 25, (320, 240))
            for _ in range(30):
                w.write(np.full((240, 320, 3), 40, np.uint8))
            w.release()
            motor = M.MotorMonitoreoIA(M.FuenteVideo('camara', 0, 'camara_directa_0', 'camara'), Path('x'),
                                       videos_contingencia=[ruta])
            motor._inferir = inferir.__get__(motor)
            motor._abrir_captura = lambda: Cam()
            motor.iniciar()
            try:
                self.assertTrue(motor.arranque_listo.wait(5))
                self.assertEqual(motor.estado_fuente, 'contingencia')
                self.assertTrue(motor.contingencia)
                estado['viva'] = True
                limite = time.monotonic() + 6
                while time.monotonic() < limite and motor.estado_fuente != 'camara':
                    time.sleep(.05)
                self.assertEqual(motor.estado_fuente, 'camara')
                time.sleep(1.5)                      # termina el fundido
                self.assertFalse(motor.contingencia)
            finally:
                motor.detener('prueba')


class VisorWeb(unittest.TestCase):
    def test_web_servidor_local_y_control(self):
        v = VisorHTMLLocal(ROOT / 'web')
        try:
            url = v.iniciar()
            self.assertTrue(url.startswith('http://127.0.0.1:'))
            with urllib.request.urlopen(url) as resp:
                pagina = resp.read().decode('utf8')
            self.assertIn('OBREVISION', pagina)
            v.actualizar(b'\xff\xd8\xff\xd9', {'modo': 'libre', 'ancho': 100, 'alto': 100, 'pendientes': [], 'confirmados': []})
            with urllib.request.urlopen(url + 'api/state') as resp:
                data = json.load(resp)
            self.assertEqual(data['frame_seq'], 1)
        finally:
            v.cerrar()


if __name__ == '__main__':
    unittest.main()
