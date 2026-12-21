import hashlib,io,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from app import rutas_recursos as rr
from app.multimedia import export_rows

class MultimediaTests(unittest.TestCase):
    def test_export_local_and_archive_and_missing(self):
        b=io.BytesIO();Image.new('RGB',(10,10),'red').save(b,'PNG');blob=b.getvalue();sha=hashlib.sha256(blob).hexdigest()
        row=dict(id_imagen=3,id_especie=1,tipo_imagen='icono',sexo='no_especificado',tipo_mime='image/png',imagen_blob=blob,ruta_relativa=None,sha256=None,version_recurso=1)
        capture=dict(id_reciente=8,version_recurso=1,tipo_mime='image/png',imagen_blob=None,ruta_relativa='capturas/8/x.png',sha256=sha,vigente=0)
        missing=dict(row,id_imagen=5,imagen_blob=b'',ruta_relativa='iconos/especies/1/a.png',sha256='0'*64)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'contenido';desktop=base/'desktop'
            with patch.multiple(rr,ROOT=root,DATA=base/'runtime'):
                count,permanent,errors,sql=export_rows([('imagen_especie',row),('captura_ia',capture),('imagen_especie',missing)],[dict(sha256=sha,contenido=blob)],desktop)
                self.assertEqual((count,permanent,len(errors),len(sql)),(2,1,1,1))
                self.assertEqual(next(root.rglob('*.png')).read_bytes(),blob)
                self.assertTrue((desktop/'capturas/8/x.png').exists())
                self.assertFalse((root/'capturas/8/x.png').exists())
                self.assertIn('SHA2(imagen_blob,256)',sql[0]);self.assertIn('ruta_relativa IS NULL',sql[0])
    def test_runtime_paths_inside_panel(self):
        self.assertEqual(rr.ROOT,rr.BASE/'contenido');self.assertEqual(rr.DATA,rr.BASE/'runtime')
