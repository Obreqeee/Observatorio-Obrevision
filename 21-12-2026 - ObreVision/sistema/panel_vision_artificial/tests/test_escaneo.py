import unittest
from services.escaneo_aves import EscanerAves
CAJA=(300,190,450,350)

def tic(es,seg,seq=None,caja=CAJA,code='cisne_cuello_negro',other=(),epoch=0,loc=None):
    visual=[(code,.89,caja),*other] if caja else list(other)
    ev=(seq,seg,tuple(visual)) if seq is not None else None
    return es.actualizar(seg,800,540,visual,ev,loc,epoch)

def serie(e, inicio, fin, paso=.1,seq_inicio=1,**kwargs):
    ultimo=None
    for n in range(round(inicio/paso),round(fin/paso)+1):
        ultimo=tic(e,round(n*paso,4),n+seq_inicio,**kwargs)
    return ultimo

class EscaneoTests(unittest.TestCase):
    def test_no_confirma_antes_de_1_5(self):
        e=EscanerAves()
        r=serie(e,0,1.4)
        self.assertEqual(r.descubrimientos,[])
        self.assertEqual(len(serie(e,1.5,1.5).descubrimientos),1)

    def test_no_confirma_con_una_sola_inferencia(self):
        e=EscanerAves()
        serie(e,0,1.6,seq_inicio=1) # esto genera múltiples inferencias, se testea por separado
        z=EscanerAves()
        for n in range(21):
            r=tic(z,n*.1,1)
        self.assertEqual(r.descubrimientos,[])
        self.assertEqual(len(tic(z,2.1,2).descubrimientos),1)

    def test_cooldown_60_segundos(self):
        e=EscanerAves()
        total=0;tiempos=[]
        for n in range(660):
            r=tic(e,n*.1,n+1)
            total+=len(r.descubrimientos)
            if r.descubrimientos:tiempos.append(round(n*.1,1))
        self.assertEqual(total,2)
        self.assertGreaterEqual(tiempos[1]-tiempos[0],60)

    def test_recuadro_30s(self):
        e=EscanerAves()
        for n in range(20):r=tic(e,n*.1,n+1)
        self.assertTrue(r.confirmados)
        # La caja sigue la misma ave incluso desplazándose fuera de la mira.
        for n in range(20,295):
            r=tic(e,n*.1,n+1,caja=(360,215,510,375))
        self.assertTrue(r.confirmados)
        r=tic(e,32,321,caja=(365,215,515,375))
        self.assertFalse(r.confirmados)

    def test_centro_prioritario(self):
        e=EscanerAves()
        cerca=('pato_jergon',.9,(390,220,450,290))
        lejos=('huala',.96,(20,20,150,140))
        r=e.actualizar(0,800,540,[lejos,cerca],(1,0,(lejos,cerca)),None,0)
        self.assertTrue(any(p['codigo']=='pato_jergon' and p['prioritario'] for p in r.pendientes))

    def test_dos_especies_en_foco(self):
        e=EscanerAves()
        dos=('huala',.92,(440,210,520,300))
        r=serie(e,0,1.5,other=(dos,))
        self.assertEqual({v['codigo'] for v in r.descubrimientos},{'cisne_cuello_negro','huala'})

    def test_mira_sigue_video(self):
        e=EscanerAves(modo_local=True)
        r=tic(e,0,1,caja=None,loc=(690,350))
        self.assertGreater((r.foco[0]+r.foco[2])/2,400)
        self.assertLess((r.foco[0]+r.foco[2])/2,690)

    def test_mira_fija_camara(self):
        e=EscanerAves(modo_local=False)
        r=tic(e,0,1,caja=None,loc=(750,500))
        self.assertAlmostEqual((r.foco[0]+r.foco[2])/2,400,delta=1)

    def test_cambio_de_video_reinicia_progreso(self):
        e=EscanerAves()
        serie(e,0,1)
        r=tic(e,1.1,12,epoch=1)
        self.assertFalse(r.descubrimientos)

    def test_deteccion_aislada_sin_ave_no_emite(self):
        e=EscanerAves()
        tic(e,0,1)
        for n in range(1,20):r=tic(e,n*.1,None,caja=None)
        self.assertFalse(r.descubrimientos)

if __name__=='__main__':unittest.main()
