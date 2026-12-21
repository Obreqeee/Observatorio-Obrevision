import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from services.conectividad import fuente_red, fuente_telefono, probar_fuente
from services.motor_monitoreo_ia import FuenteVideo, MotorMonitoreoIA

class CapturaFalsa:
    def __init__(self, ok=True): self.ok=ok;self.lecturas=0;self.liberada=False
    def isOpened(self):return self.ok
    def read(self):self.lecturas+=1;return self.ok, np.zeros((48,64,3),dtype=np.uint8) if self.ok else None
    def get(self,*args):return 25
    def set(self,*args):return True
    def release(self):self.liberada=True

class ConectividadTests(unittest.TestCase):
    def test_dahua(self):
        f=fuente_red('192.168.1.10','554','2','1','usuario','a@b','', 'Dahua / compatible','')
        self.assertEqual(f.ubicacion,'rtsp://usuario:a%40b@192.168.1.10:554/cam/realmonitor?channel=2&subtype=1')
        self.assertEqual(f.alias,'nvr_canal_02');self.assertNotIn('a@b',repr(f))
    def test_hikvision_ipv6(self):
        f=fuente_red('::1','554','3','0','','','','Hikvision','patio')
        self.assertEqual(f.ubicacion,'rtsp://[::1]:554/Streaming/Channels/301')
    def test_no_guarda_url_como_alias(self):
        with self.assertRaises(ValueError):fuente_red('localhost','554','1','0','','','','Dahua / compatible','rtsp://user:pass@host')
    def test_personalizado_requiere_ruta(self):
        with self.assertRaises(ValueError):fuente_red('localhost','554','1','0','','','','Personalizado','')
    def test_telefono(self):
        self.assertEqual(fuente_telefono('Camo / webcam','2','').ubicacion,2)
        self.assertEqual(fuente_telefono('Video por IP','','http://192.168.1.3:8080/video').origen,'camara')
        for url in ['ftp://localhost/video','http://','rtsp://localhost:99999/foo']:
            with self.assertRaises(ValueError):fuente_telefono('Video por IP','0',url)
    def test_prueba_libera_camara(self):
        for ok in [True,False]:
            cap=CapturaFalsa(ok)
            with patch.object(MotorMonitoreoIA,'_abrir_captura',return_value=cap):
                resultado,msg=probar_fuente(fuente_telefono('Camo / webcam','0',''))
            self.assertEqual(resultado,ok);self.assertTrue(cap.liberada)
    def test_espera_primera_inferencia_sin_consumir_video(self):
        import threading
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prueba.mp4';p.touch()
            m=MotorMonitoreoIA(FuenteVideo('local',str(p),'prueba.mp4','video_pregrabado'),p)
            cap=CapturaFalsa()
            with patch.object(m,'_abrir_captura',return_value=cap):
                t=threading.Thread(target=m._capturar);t.start()
                try:
                    self.assertTrue(m.video_listo.wait(2));time.sleep(.12)
                    self.assertEqual(cap.lecturas,1)
                    m.primera_inferencia.set()
                    limite=time.monotonic()+1
                    while cap.lecturas<2 and time.monotonic()<limite:time.sleep(.02)
                    self.assertGreaterEqual(cap.lecturas,2)
                finally:m.detener_evento.set();t.join(2)
            self.assertTrue(cap.liberada)
    def test_invalidar_frame(self):
        m=MotorMonitoreoIA(fuente_telefono('Camo / webcam','0',''),'')
        m._frame=object();m.video_listo.set();m._latest_result=(1,);m._detecciones=(1,)
        m._invalidar_video()
        self.assertFalse(m.video_listo.is_set());self.assertIsNone(m.obtener_estado()[1]);self.assertEqual(m.obtener_estado()[2],())
    def test_error_fatal_es_persistente(self):
        m=MotorMonitoreoIA(fuente_telefono('Camo / webcam','0',''),'')
        m._fatal('Fallo');self.assertEqual(m.error_fatal,'Fallo');self.assertIn(('fatal','Fallo'),m.leer_mensajes())
