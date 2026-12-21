import io,json,tempfile,unittest,os
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from services.descubrimientos_db import guardar_descubrimiento, TrabajoDescubrimiento, ColaDescubrimientos
from services.cola_local import publicar,sincronizar,pendientes,especie_local

class CursorFalso:
    def __init__(self,especie=True,cooldown=False,fallar=False,duplicado=False):
        self.especie=especie;self.cooldown=cooldown;self.fallar=fallar;self.duplicado=duplicado;self.sentencias=[];self.lastrowid=0;self._last=None
    def execute(self,sql,args=()):
        self.sentencias.append((sql,args));self._last=None
        if 'GET_LOCK' in sql:self._last={'acquired':1}
        elif 'RELEASE_LOCK' in sql:self._last={'released':1}
        elif 'WHERE observacion=' in sql:self._last={'id_avistamiento':101} if self.duplicado else None
        elif 'FROM especies' in sql:self._last={'id_especie':1} if self.especie else None
        elif 'FROM avistamientos WHERE' in sql:self._last={'id_avistamiento':100} if self.cooldown else None
        elif 'INSERT INTO avistamientos_recientes' in sql:
            if self.fallar:raise RuntimeError('Fallo inserción')
            self.lastrowid=102
        elif 'INSERT INTO eventos_interaccion' in sql:self.lastrowid=103
        elif 'INSERT INTO avistamientos' in sql:self.lastrowid=101
    def fetchone(self):return self._last
    def close(self):pass
class ConexionFalsa:
    def __init__(self,**kw):self.cur=CursorFalso(**kw);self.commits=0;self.rollbacks=0
    def cursor(self,dictionary=True):return self.cur
    def commit(self):self.commits+=1
    def rollback(self):self.rollbacks+=1
    def close(self):pass

def trabajo():
    f=io.BytesIO();Image.new('RGB',(64,36),'blue').save(f,format='JPEG')
    return TrabajoDescubrimiento('cisne_cuello_negro',.91,.87,1,(100,110,180,190),f.getvalue(),64,36,'video_pregrabado','Cisne.mp4')
class DBTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);base=Path(self.temp.name)
        self.root=base/'contenido';self.root.mkdir();self.data=base/'runtime'
        for k,v in [('ROOT',self.root),('DATA',self.data)]:
            p=patch('rutas_recursos.'+k,v);p.start();self.addCleanup(p.stop)
        p=patch('services.cola_local.obtener_o_crear_dispositivo',return_value=7);p.start();self.addCleanup(p.stop)
        icon=self.root/'iconos/especies/1.png';icon.parent.mkdir(parents=True);Image.new('RGBA',(5,5)).save(icon)
        (self.root/'catalogo_local.json').write_text(json.dumps({'especies':[{'id_especie':1,'nombre_comun':'Cisne de cuello negro','visible':1}],'imagenes':[{'id_especie':1,'tipo_imagen':'icono','ruta_relativa':'iconos/especies/1.png','tipo_mime':'image/png'}]}))
    def crear(self):
        r=guardar_descubrimiento(trabajo());self.assertTrue(r['registrado']);self.assertTrue(r['local']);self.assertTrue(r['icono']);p=pendientes()[0];return json.loads(p.read_text())
    def test_offline_guardado_persistente(self):
        row=self.crear();self.assertTrue((self.root/row['ruta']).is_file());self.assertEqual(len(pendientes()),1)
        with patch.dict(os.environ,{'OBREVISION_VISION_MODE':'offline'}):
            from database.db_connection import get_connection
            with patch('database.db_connection.mysql_settings',side_effect=AssertionError('No leer credenciales')):self.assertIsNone(get_connection())
    def test_tres_tablas_sin_transferencias_ni_blob(self):
        row=self.crear();conn=ConexionFalsa();n,e=sincronizar(conn)
        self.assertEqual((n,e),(1,''));self.assertEqual(conn.commits,1);self.assertFalse(pendientes())
        sql='\n'.join(s for s,_ in conn.cur.sentencias)
        for tabla in ('avistamientos','avistamientos_recientes','eventos_interaccion'):self.assertIn('INSERT INTO '+tabla,sql)
        self.assertNotIn('transferencias_',sql);self.assertIn("NULL,'image/jpeg'",sql)
        self.assertIn(row['ruta'],str(conn.cur.sentencias));self.assertIn('"id_reciente": 102',str(conn.cur.sentencias))
        self.assertTrue((self.root/row['ruta']).is_file())
    def test_no_inventa_especie(self):
        self.crear();conn=ConexionFalsa(especie=False);n,e=sincronizar(conn);self.assertEqual(n,0);self.assertIn('especie',e);self.assertEqual(conn.commits,0);self.assertTrue(pendientes())
    def test_cooldown(self):
        self.crear();conn=ConexionFalsa(cooldown=True);self.assertEqual(sincronizar(conn)[0],1);self.assertFalse(pendientes());self.assertEqual(conn.commits,0)
    def test_rollback_y_reintento(self):
        self.crear();conn=ConexionFalsa(fallar=True);self.assertEqual(sincronizar(conn)[0],0);self.assertEqual(conn.rollbacks,1);self.assertTrue(pendientes());self.assertEqual(sincronizar(ConexionFalsa())[0],1)
    def test_commit_ambiguo_no_duplica(self):
        self.crear();conn=ConexionFalsa(duplicado=True);self.assertEqual(sincronizar(conn)[0],1);self.assertNotIn('INSERT INTO','\n'.join(s for s,_ in conn.cur.sentencias))
    def test_captura_faltante_no_publica(self):
        row=self.crear();(self.root/row['ruta']).unlink();conn=ConexionFalsa();self.assertEqual(sincronizar(conn)[0],0);self.assertTrue(pendientes());self.assertEqual(conn.commits,0)
    def test_cola_ahorra_bloqueo_ui(self):
        import time
        cola=ColaDescubrimientos(guardar=lambda tr:{'ok':True,'registrado':True,'codigo':tr.codigo});self.assertTrue(cola.enviar(trabajo()));fin=time.monotonic()+2
        while not cola.leer() and time.monotonic()<fin:time.sleep(.01)
        cola.cerrar();self.assertFalse(cola.enviar(trabajo()))
if __name__=='__main__':unittest.main()
