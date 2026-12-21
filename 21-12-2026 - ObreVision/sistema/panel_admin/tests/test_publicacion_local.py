import io,tempfile,unittest,wave
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from app import media_v3 as media, publicacion_local as local

class Cursor:
    def __init__(self,row): self.row=row;self.result=[];self.calls=[]
    def execute(self,sql,args=()):
        self.calls.append((sql,args));self.result=[]
        if sql.startswith('SELECT * FROM '):self.result=[dict(self.row)]
        elif sql.startswith('UPDATE recursos_interactivos SET activo=1'):
            self.row.update(dict(zip(('revision','ruta_relativa','tipo_mime','sha256','peso_bytes','contenido_blob','nombre_archivo','id_recurso'),args)),activo=1)
        elif sql.startswith('UPDATE imagenes_especies SET activo=1'):
            self.row.update(dict(zip(('version_recurso','ruta_relativa','tipo_mime','sha256','tamano_bytes','imagen_blob','nombre_archivo','id_imagen'),args)),activo=1)
    def fetchone(self):return self.result[0] if self.result else None
    def fetchall(self):return self.result[:]

class DirectPublicationTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name)
        p=patch.object(media,'ROOT',self.root);p.start();self.addCleanup(p.stop)
    def test_audio_no_queue_and_same_version_on_repeat(self):
        b=io.BytesIO()
        with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*1600)
        data=b.getvalue();cur=Cursor(dict(id_recurso=5,id_especie=3,tipo='audio_especie',clave='audio_canto:3',activo=0,revision=1,ruta_relativa=None,contenido_blob=b'',tipo_mime='audio/wav',peso_bytes=0,sha256=None))
        self.assertEqual(local.save_shared(cur,'recurso_interactivo',5,'',data,'audio/wav'),1)
        self.assertIn('/audios/canto/',cur.row['ruta_relativa']);self.assertEqual(media.read_local(cur.row['ruta_relativa'],cur.row['sha256'],len(data)),data)
        self.assertEqual(local.save_shared(cur,'recurso_interactivo',5,'',data,'audio/wav'),1)
        self.assertFalse(any('INSERT INTO transferencias' in q for q,p in cur.calls));self.assertEqual(cur.row['contenido_blob'],b'')
    def test_image_publish_and_read_without_destinations(self):
        b=io.BytesIO();Image.new('RGBA',(12,12),(255,0,0,255)).save(b,'PNG');data=b.getvalue();cur=Cursor(dict(id_imagen=7,id_especie=1,tipo_imagen='icono',activo=0,version_recurso=1,ruta_relativa=None,imagen_blob=b'',tipo_mime='image/png',tamano_bytes=0,sha256=None))
        local.save_shared(cur,'imagen_especie',7,'',data,'image/png')
        self.assertEqual((self.root/cur.row['ruta_relativa']).read_bytes(),data);self.assertFalse(any('INSERT INTO transferencias' in q for q,p in cur.calls));self.assertEqual(cur.row['imagen_blob'],b'')
    def test_invalid_audio_not_published(self):
        cur=Cursor(dict(id_recurso=5,id_especie=3,tipo='audio_especie',clave='audio_voz:3',activo=0,revision=1,ruta_relativa=None,contenido_blob=b'',tipo_mime='audio/wav',peso_bytes=0,sha256=None))
        with self.assertRaises(Exception):local.save_shared(cur,'recurso_interactivo',5,'',b'invalid','audio/wav')
        self.assertFalse(any(q.startswith('UPDATE recursos_interactivos') for q,p in cur.calls))
