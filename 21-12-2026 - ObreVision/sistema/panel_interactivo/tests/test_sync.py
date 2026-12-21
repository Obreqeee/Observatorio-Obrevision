import hashlib,io,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from app import rutas_recursos as rr
from app.sincronizacion import Receiver
from app.repository import Repository

def png(color):
    b=io.BytesIO();Image.new('RGB',(8,8),color).save(b,format='PNG');return b.getvalue()

class FakeRepo:
    def __init__(self):self.sent=[];self.payload=None;self.meta=None
    def query(self,sql,args=()):
        if 'SELECT contenido FROM' in sql:return [{'contenido':self.payload}] if self.payload else []
        if 'FROM imagenes_especies WHERE' in sql or 'FROM avistamientos_recientes WHERE' in sql:return [dict(self.meta)] if self.meta else []
        if 'estado_transferencia' in sql:return [{'estado_transferencia':'en_proceso','estado':'recibido'}]
        raise AssertionError(sql)
    def execute(self,sql,args=()):self.sent.append((sql,args))

class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.data=self.base/'A';self.root=self.data/'contenido'
        self.p=patch.multiple(rr,DATA=self.data,ROOT=self.root);self.p.start();self.addCleanup(self.p.stop)
        self.repo=FakeRepo();self.r=Receiver(self.repo)
        self.claim=patch.object(self.r,'claim',return_value=True);self.claim.start();self.addCleanup(self.claim.stop)
    def transfer(self,version,blob,op='reemplazar',ident=1):
        return dict(id_transferencia=version,tipo_recurso='imagen_especie',id_recurso=ident,operacion=op,version_objetivo=version,ruta_relativa=f'especies/1/iconos/icono_v{version}.png',tipo_mime='image/png',sha256=hashlib.sha256(blob).hexdigest(),tamano_bytes=len(blob))
    def setmeta(self,version,route=None,sha=None,activo=1):
        self.repo.meta=dict(version=version,ruta_relativa=route,sha256=sha,activo=activo,id_especie=1,tipo_imagen='icono')
    def test_two_phase_and_replace_delete(self):
        old=png('blue');a=self.transfer(1,old,'agregar');self.setmeta(1,activo=0);self.repo.payload=old
        self.r.receive(a,4);self.assertTrue(rr.resolve(a['ruta_relativa']).is_file());self.assertEqual(self.repo.sent[-1][1][0],'recibido')
        before=len(self.repo.sent);self.r.apply(a,4);self.assertEqual(len(self.repo.sent),before)
        self.setmeta(1,a['ruta_relativa'],a['sha256']);self.r.apply(a,4);self.assertIn("estado='aplicado'",self.repo.sent[-1][0])
        new=png('red');b=self.transfer(2,new);self.repo.payload=new;self.r.receive(b,4)
        self.assertTrue(rr.resolve(a['ruta_relativa']).exists());self.r.apply(b,4);self.assertTrue(rr.resolve(a['ruta_relativa']).exists())
        self.setmeta(2,b['ruta_relativa'],b['sha256']);self.r.apply(b,4);self.assertTrue(rr.resolve(a['ruta_relativa']).exists());self.assertTrue(rr.resolve(b['ruta_relativa']).exists())
        d=self.transfer(3,b'','eliminar');d['ruta_relativa']=b['ruta_relativa'];d['sha256']=None;self.r.receive(d,4);self.assertTrue(rr.resolve(b['ruta_relativa']).exists())
        self.setmeta(3,b['ruta_relativa'],None,activo=0);self.r.apply(d,4);self.assertTrue(rr.resolve(b['ruta_relativa']).exists())
    def test_legacy_icon_restore_and_wrong_species(self):
        t=self.transfer(2,png('red'));self.setmeta(1,activo=0);self.repo.meta['sexo']='no_especificado'
        t['ruta_relativa']='imagenes/especies/1/no_especificado/1-v2.png';self.repo.payload=png('red')
        self.r.receive(t,4);self.assertEqual(self.repo.sent[-1][1][0],'recibido')
        t['ruta_relativa']='imagenes/especies/2/no_especificado/1-v2.png'
        self.r.receive(t,4);self.assertEqual(self.repo.sent[-1][1][0],'error')
    def test_resource_scope(self):
        for typ,rel,legacy in [('fondo_categoria','categorias/2/fondos/a.png','fondos/categorias/2/a.png'),('audio_especie','especies/1/audios/a.mp3','audios/especies/1/canto/a.mp3'),('icono_categoria','categorias/2/iconos/a.png','iconos/categorias/2/a.png')]:
            for p in (rel,legacy):self.r.check_scope({'tipo_recurso':'recurso_interactivo','ruta_relativa':p},{'tipo':typ,'id_especie':1,'id_categoria':2})
        with self.assertRaises(ValueError):self.r.check_scope({'tipo_recurso':'recurso_interactivo','ruta_relativa':'fondos/categorias/3/a.png'},{'tipo':'fondo_categoria','id_categoria':2})
    def test_bad_hash_no_write(self):
        t=self.transfer(1,png('blue'));self.setmeta(1);self.repo.payload=png('red');self.r.receive(t,4)
        self.assertEqual(self.repo.sent[-1][1][0],'error');self.assertFalse(rr.resolve(t['ruta_relativa']).exists())
    def test_reject_wrong_species(self):
        t=self.transfer(1,png('blue'));t['ruta_relativa']='especies/2/iconos/x.png';self.setmeta(1);self.repo.payload=png('blue');self.r.receive(t,4)
        self.assertEqual(self.repo.sent[-1][1][0],'error');self.assertFalse(rr.resolve(t['ruta_relativa']).exists())
    def test_paths_different_roots_and_stable_uuid(self):
        uid=rr.installation_uuid();self.assertEqual(uid,rr.installation_uuid());rel='especies/1/iconos/a.png';first=rr.resolve(rel)
        with patch.multiple(rr,DATA=self.base/'B',ROOT=self.base/'B'/'contenido'):
            self.assertNotEqual(uid,rr.installation_uuid());self.assertNotEqual(first,rr.resolve(rel))
        for bad in ['../secret.png','C:/x.png','especies/../x.png','especies/1/CON.png','especies\\1\\x.png','especies/1/a.png:stream','especies/1//x.png']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):rr.resolve(bad)
    def test_ia_capture_received_applied_and_expired(self):
        out=io.BytesIO();Image.new('RGB',(32,18),'green').save(out,format='JPEG');blob=out.getvalue()
        sha=hashlib.sha256(blob).hexdigest();rel=f'capturas/42/42-v1-{sha[:16]}.jpg'
        t=dict(id_transferencia=200,tipo_recurso='captura_ia',id_recurso=42,operacion='agregar',version_objetivo=1,ruta_relativa=rel,tipo_mime='image/jpeg',sha256=sha,tamano_bytes=len(blob))
        self.repo.meta=dict(version=1,ruta_relativa=rel,sha256=sha,expiry=time.time()+3600)
        self.repo.payload=blob;self.r.receive(t,4)
        self.assertEqual(self.repo.sent[-1][1][0],'recibido')
        self.assertEqual(rr.read(rel,'image/jpeg',sha),blob)
        self.r.apply(t,4);self.assertIn("estado='aplicado'",self.repo.sent[-1][0])
        self.r.local['captura_ia:42']['expiry']=time.time()-1
        self.r.cleanup();self.assertFalse(rr.resolve(rel).exists())

    def test_expired_capture_cleaned_offline(self):
        rel='capturas/1/a.png';rr.atomic(rr.resolve(rel),png('red'));self.r.local={'captura_ia:1':{'active':rel,'expiry':time.time()-1,'staged':{}}};self.r.cleanup()
        self.assertFalse(rr.resolve(rel).exists())
    def test_local_media_avoids_blob_query(self):
        b=png('red');rel='especies/1/iconos/a.png';rr.atomic(rr.resolve(rel),b);repo=Repository()
        with patch.object(repo,'query',return_value=[dict(ruta_relativa=rel,tipo_mime='image/png',sha256=hashlib.sha256(b).hexdigest())]) as q:
            self.assertEqual(repo.image_blob(1)['imagen_blob'],b);self.assertEqual(q.call_count,1)
    def test_no_stale_blob_when_published_file_missing(self):
        repo=Repository()
        with patch.object(repo,'query',return_value=[dict(ruta_relativa='especies/1/iconos/missing.png',tipo_mime='image/png',sha256='0'*64)]) as q:
            self.assertIsNone(repo.image_blob(1));self.assertEqual(q.call_count,1)
    def test_legacy_blob_fallback(self):
        b=png('blue');repo=Repository()
        with patch.object(repo,'query',side_effect=[[dict(ruta_relativa=None,tipo_mime='image/png',sha256=None)],[dict(id_imagen=1,id_especie=1,tipo_imagen='icono',sexo='no_especificado',version_recurso=1,ruta_relativa=None,tipo_mime='image/png',sha256=None,sha_blob=hashlib.sha256(b).hexdigest())],[dict(contenido=b)]]) as q:
            self.assertEqual(repo.image_blob(1)['imagen_blob'],b);self.assertEqual(q.call_count,3)
            self.assertEqual(next(rr.ROOT.rglob('*.png')).read_bytes(),b)

if __name__=='__main__':unittest.main()
