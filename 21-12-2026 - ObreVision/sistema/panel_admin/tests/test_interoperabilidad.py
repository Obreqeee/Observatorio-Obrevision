"""Contrato de productor/receptor real, con MySQL simulado (sin tocar datos reales)."""
import hashlib, importlib.util, io, sys, tempfile, unittest, time
from pathlib import Path
from unittest.mock import patch, MagicMock
from PIL import Image
from app import media_v3 as media, transferencias_v3 as tx
from app.services import inicio_service

INTERACTIVE=Path(__file__).resolve().parents[2]/'panel_interactivo'/'app'

def png(color='green'):
    b=io.BytesIO();Image.new('RGB',(12,12),color).save(b,format='PNG');return b.getvalue()

class FakeSQL:
    def __init__(self):
        self.row={'id_imagen':7,'id_especie':1,'tipo_imagen':'icono','sexo':'no_especificado','activo':0,'ruta_relativa':None,'version_recurso':1,'imagen_blob':b'','tipo_mime':'image/png','tamano_bytes':0,'sha256':None}
        self.transfer=None;self.payload=None;self.state=None;self.result=[];self.lastrowid=0
    def cursor(self,**kw):return self
    def close(self):pass
    def commit(self):pass
    def rollback(self):pass
    def fetchone(self):return self.result[0] if self.result else None
    def fetchall(self):return self.result.copy()
    def executemany(self,sql,params):self.state='pendiente'
    def execute(self,sql,p=()):
        q=' '.join(sql.split());self.result=[]
        if q.startswith('SELECT * FROM imagenes_especies'):self.result=[dict(self.row)]
        elif q.startswith('SELECT id_transferencia,operacion'):pass
        elif q.startswith('SELECT id_dispositivo FROM dispositivos'):self.result=[{'id_dispositivo':8}]
        elif q.startswith('INSERT INTO transferencias_recursos'):
            self.lastrowid=11;self.transfer=dict(zip(('uuid_solicitud','tipo_recurso','id_recurso','id_dispositivo_origen','operacion','version_objetivo','ruta_relativa','tipo_mime','sha256','tamano_bytes'),p));self.transfer.update(id_transferencia=11,estado='pendiente')
        elif q.startswith('INSERT INTO transferencias_contenido'):self.payload=p[1]
        elif q.startswith('SELECT * FROM transferencias_recursos'):
            if self.transfer['estado'] in ('pendiente','en_proceso'):self.result=[dict(self.transfer)]
        elif q.startswith('SELECT estado FROM transferencias_destinos'):self.result=[{'estado':self.state}]
        elif q.startswith('UPDATE imagenes_especies SET activo=1'):
            self.row.update(dict(zip(('version_recurso','ruta_relativa','tipo_mime','sha256','tamano_bytes','imagen_blob','nombre_archivo','id_imagen'),p)),activo=1)
        elif q.startswith('UPDATE imagenes_especies SET ancho_px'):pass
        elif q.startswith("UPDATE transferencias_recursos SET estado='en_proceso'"):self.transfer['estado']='en_proceso'
        elif q.startswith('DELETE FROM transferencias_contenido'):self.payload=None
        elif q.startswith("UPDATE transferencias_recursos SET estado='completado'"):self.transfer['estado']='completado'
        elif q.startswith('SELECT id_imagen,version_recurso') or q.startswith('SELECT id_recurso,revision'):pass # isolate transfer being tested from background resends
        elif q.startswith('SELECT estado') and 'estado_transferencia' in q:self.result=[{'estado_transferencia':'cancelado','estado':'cancelado'}]
        elif q.startswith('UPDATE transferencias_destinos SET estado='):
            if "estado='aplicado'" in q:self.state='aplicado'
            else:self.state=p[0]
        else:raise AssertionError(q)
    def query(self,sql,p=()):
        if 'SELECT contenido FROM' in sql:return [{'contenido':self.payload}] if self.payload else []
        if 'FROM imagenes_especies WHERE' in sql:return [dict(self.row,version=self.row['version_recurso'])]
        if 'estado_transferencia' in sql:return [{'estado_transferencia':'cancelado','estado':'cancelado'}]
        raise AssertionError(sql)

@unittest.skipUnless((INTERACTIVE/'sincronizacion.py').is_file(),'Instala la actualización del interactivo junto a admin para esta prueba')
class Interoperabilidad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec=importlib.util.spec_from_file_location('interactive_test',INTERACTIVE/'__init__.py',submodule_search_locations=[str(INTERACTIVE)])
        pkg=importlib.util.module_from_spec(spec);sys.modules[spec.name]=pkg;spec.loader.exec_module(pkg)
        cls.rr=importlib.import_module('interactive_test.rutas_recursos');cls.receiver=importlib.import_module('interactive_test.sincronizacion').Receiver
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)/'contenido';self.root.mkdir()
        for p in (patch.object(media,'ROOT',self.root),patch.multiple(self.rr,ROOT=self.root,DATA=Path(temp.name)/'runtime'),patch.object(tx,'register',return_value=2)):
            p.start();self.addCleanup(p.stop)
        self.db=FakeSQL();self.r=self.receiver(self.db)
        p=patch.object(self.r,'claim',return_value=True);p.start();self.addCleanup(p.stop)
    def test_enqueue_receive_publish_apply_complete(self):
        data=png();self.assertEqual(tx.enqueue(self.db,'imagen_especie',7,'ignored',data,'image/png'),11)
        t=self.db.transfer;self.assertEqual(self.db.state,'pendiente');self.assertEqual(self.db.row['activo'],0)
        self.assertEqual(self.rr.read(t['ruta_relativa'],'image/png',t['sha256']),data)
        self.r.receive(t,8);self.assertEqual(self.db.state,'recibido')
        self.r.apply(t,8);self.assertEqual(self.db.state,'recibido')
        tx.coordinator_once(self.db);self.assertEqual(t['estado'],'en_proceso');self.assertEqual(self.db.row['activo'],1)
        self.r.apply(t,8);self.assertEqual(self.db.state,'aplicado')
        tx.coordinator_once(self.db);self.assertEqual(t['estado'],'completado');self.assertIsNone(self.db.payload)
        self.assertEqual(media.read_local(t['ruta_relativa'],t['sha256'],len(data)),data)
    def test_cancelled_resend_does_not_remove_shared_source(self):
        data=png();tx.enqueue(self.db,'imagen_especie',7,'ignored',data,'image/png');t=self.db.transfer
        self.r.receive(t,8);self.r.cleanup_cancelled(8)
        self.assertEqual(media.read_local(t['ruta_relativa'],t['sha256'],len(data)),data)
    def test_paths_for_every_resource(self):
        for typ in ('fondo_categoria','fondo_general','icono_categoria','icono_interfaz','audio_especie','audio_ambiente','audio_interfaz','audio_juego','imagen_juego','marca','otro'):
            row={'tipo':typ,'id_especie':1,'id_categoria':2};rel=tx.resource_folder('recurso_interactivo',row)+'/1-v1-abc.png'
            self.assertEqual(media.safe_path(rel),self.rr.resolve(rel));self.r.check_scope({'tipo_recurso':'recurso_interactivo','ruta_relativa':rel},row)
    def test_corruption_rejected_by_both(self):
        rel='especies/1/iconos/1-v1-x.png';data=png()
        with self.assertRaises(ValueError):media.publish(rel,data,'image/png','0'*64,len(data))
        with self.assertRaises(ValueError):self.rr.validate(rel,'image/png',data,'0'*64,len(data))
