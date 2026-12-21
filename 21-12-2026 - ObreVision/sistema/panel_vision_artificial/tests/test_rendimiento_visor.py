"""Pruebas de la cola JPEG y el protocolo de fotogramas sin abrir una ventana GUI."""
import json
import sys
import time
import unittest
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from services.codificador_video import CodificadorVideo
from services.visor_html import VisorHTMLLocal


class VideoOptimizadoTests(unittest.TestCase):
    def test_http_no_envia_el_mismo_frame_dos_veces(self):
        visor=VisorHTMLLocal(ROOT/'web')
        try:
            url=visor.iniciar()
            visor.actualizar_fotograma(b'\xff\xd8\xff\xd9')
            with urllib.request.urlopen(url+'api/frame?since=0') as r:
                self.assertEqual(r.status,200)
                self.assertEqual(r.headers.get('X-Frame-Seq'),'1')
                self.assertEqual(r.read(),b'\xff\xd8\xff\xd9')
            with urllib.request.urlopen(url+'api/frame?since=1') as r:
                self.assertEqual(r.status,204)
                self.assertEqual(r.read(),b'')
            visor.actualizar_estado({'modo':'cursor'})
            with urllib.request.urlopen(url+'api/state') as r:
                estado=json.load(r)
                self.assertEqual(estado['frame_seq'],1)
        finally:
            visor.cerrar()

    def test_codificador_no_bloquea_y_publica_jpeg(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest('numpy no disponible')
        visor=VisorHTMLLocal(ROOT/'web')
        worker=CodificadorVideo(visor)
        try:
            frame=np.zeros((360,640,3),dtype=np.uint8)
            inicio=time.perf_counter()
            worker.enviar(frame)
            self.assertLess(time.perf_counter()-inicio,.05)
            deadline=time.monotonic()+2.0
            while visor.frame_seq==0 and time.monotonic()<deadline:
                time.sleep(.01)
            self.assertEqual(visor.frame[:2],b'\xff\xd8')
            self.assertEqual(visor.frame[-2:],b'\xff\xd9')
            self.assertEqual(visor.frame_seq,1)
        finally:
            worker.cerrar()


if __name__=='__main__':unittest.main()
