"""Regresión de límites visuales, preparación asíncrona y flujo óptico agrupado."""
import time
import unittest
from unittest.mock import patch
import cv2
import numpy as np
from services.escaneo_aves import EstadoEscaneo
from services.render_video import mejores_visibles, preparar, RenderVideo
from services.seguimiento_optico import SeguimientoOptico
from services.descubrimientos_db import TrabajoCapturaPendiente, ColaDescubrimientos
from services.alertas_descubrimiento import documento_alerta

A='cisne_cuello_negro';B='huala'

def aves(codigo,n,offset=0):
    return [{'id':offset+i,'codigo':codigo,'caja':(10+i*50,10,40+i*50,40),
             'confianza':.60+i*.04,'restante':30} for i in range(n)]

class FluidezV3(unittest.TestCase):
    def test_cuatro_por_especie_y_confianza(self):
        datos=aves(A,8)+aves(B,6,100)
        visibles=mejores_visibles(datos,(0,0,600,100))
        self.assertEqual([r['id'] for r in visibles if r['codigo']==A],[7,6,5,4])
        self.assertEqual([r['id'] for r in visibles if r['codigo']==B],[105,104,103,102])
        self.assertEqual(len(datos),14)
    def test_zoom_elige_dentro_del_area(self):
        datos=aves(A,8)+aves(B,2,100)
        resultado=mejores_visibles(datos,(0,0,190,100))
        self.assertEqual([r['id'] for r in resultado if r['codigo']==A],[3,2,1,0])
        self.assertEqual(len(resultado),6)
    def test_render_ppm_y_transformacion_sin_mutar_fuente(self):
        f=np.zeros((720,1280,3),dtype=np.uint8);f[:]=[0,0,255]
        estado=EstadoEscaneo((0,0,1280,720),confirmados=aves(A,6))
        ppm,g=preparar(f,estado,(0,0,1280,720,1,1),(640,480),'multiple',False,False)
        self.assertEqual(g,(0,60,640,360,1280,720))
        self.assertTrue(ppm.startswith(b'P6\n640 360\n255\n'))
        self.assertEqual(tuple(f[10,10]),(0,0,255))
    def test_buzon_ultimo_frame(self):
        r=RenderVideo()
        f=np.zeros((120,160,3),np.uint8);estado=EstadoEscaneo((0,0,160,120))
        try:
            for seq in range(20):r.enviar(seq,f,estado,(0,0,160,120,1,1),(160,120),'multiple',False,False)
            limite=time.monotonic()+2;ultimo=None
            while time.monotonic()<limite:
                res=r.recibir()
                if res is not None:ultimo=res
                if ultimo and ultimo[0]==19:break
                time.sleep(.005)
            self.assertEqual(ultimo[0],19);self.assertIsNone(ultimo[2])
        finally:r.cerrar()
    def test_flujo_lote_una_llamada(self):
        rng=np.random.default_rng(4);im=rng.integers(0,256,(240,320),dtype=np.uint8)
        nueva=cv2.warpAffine(im,np.float32([[1,0,2],[0,1,1]]),(320,240))
        grupos=[np.array([[[x,y]],[[x+9,y]],[[x,y+9]],[[x+9,y+9]]],np.float32) for x,y in [(40,40),(100,100),(180,140)]]
        original=cv2.calcOpticalFlowPyrLK
        with patch('services.seguimiento_optico.cv2.calcOpticalFlowPyrLK', wraps=original) as llamada:
            res=SeguimientoOptico._desplazar_lote(im,nueva,grupos)
            self.assertEqual(llamada.call_count,1)
        for r in res:
            self.assertIsNotNone(r);self.assertAlmostEqual(r[0],2,delta=.5);self.assertAlmostEqual(r[1],1,delta=.5)
    def test_captura_codificada_fuera_del_hilo_ui(self):
        import threading
        creador=threading.get_ident();procesado=[]
        f=np.zeros((1080,1920,3),np.uint8)
        def guardar(trabajo):
            procesado.append((threading.get_ident(),trabajo))
            return {'ok':True,'registrado':True}
        cola=ColaDescubrimientos(guardar)
        try:
            t=TrabajoCapturaPendiente(A,.9,.85,7,(10,10,90,90),f,(), 'video_pregrabado','prueba')
            self.assertTrue(cola.enviar(t));cola.pendientes.join()
            self.assertNotEqual(procesado[0][0],creador)
            jpg=procesado[0][1];self.assertEqual(jpg.cantidad,7);self.assertEqual(jpg.ancho_px,900)
            self.assertTrue(jpg.imagen_jpg.startswith(b'\xff\xd8'))
        finally:cola.cerrar()
    def test_html_local_escapa_nombre(self):
        doc=documento_alerta('<script>mal</script>','body{color:white}')
        self.assertIn('&lt;script&gt;',doc);self.assertNotIn('<script>',doc)
        self.assertIn('body{color:white}',doc)

if __name__=='__main__':unittest.main()
