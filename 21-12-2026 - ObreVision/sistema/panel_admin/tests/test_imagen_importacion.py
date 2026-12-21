import io, tempfile, unittest
from pathlib import Path
from PIL import Image, features
from app.services.imagen_importacion import normalizar, PERFILES
from app.media_v3 import publish, digest, read_local

class Importacion(unittest.TestCase):
    def encoded(self, fmt, size=(80,40), mode='RGBA'):
        out=io.BytesIO(); im=Image.new(mode,size,(50,100,150,0) if mode=='RGBA' else (50,100,150)); im.save(out,fmt);return out.getvalue()
    def test_formatos(self):
        for fmt in ('PNG','JPEG','WEBP','ICO','BMP','TIFF','GIF','AVIF'):
            with self.subTest(fmt=fmt):
                if fmt=='AVIF' and not features.check('avif'): self.skipTest('AVIF no disponible')
                raw=self.encoded(fmt,(32,32) if fmt=='ICO' else (80,40),'RGB' if fmt=='JPEG' else 'RGBA')
                info=normalizar(raw,'icono','entrada.extension_incorrecta')
                self.assertEqual(info['tipo_mime'],'image/webp')
                self.assertEqual(info['nombre_archivo'],'entrada.webp')
                with Image.open(io.BytesIO(info['bytes'])) as im:
                    self.assertEqual(im.format,'WEBP');self.assertEqual(im.size,(32,32) if fmt=='ICO' else (80,40))
    def test_transparencia_y_proporcion(self):
        raw=self.encoded('PNG',(2000,1000)); info=normalizar(raw,'icono')
        with Image.open(io.BytesIO(info['bytes'])) as im:
            self.assertEqual(im.size,(1536,768));self.assertEqual(im.convert('RGBA').getpixel((0,0))[3],0)
    def test_perfiles(self):
        raw=self.encoded('PNG',(4000,2000),'RGB')
        for profile,(max_side,_,_) in PERFILES.items():
            with self.subTest(profile=profile):
                out=normalizar(raw,profile);self.assertEqual(out['ancho_px'],max_side);self.assertEqual(out['alto_px'],max_side//2)
    def test_exif(self):
        out=io.BytesIO();im=Image.new('RGB',(80,40));exif=im.getexif();exif[274]=6;im.save(out,'JPEG',exif=exif)
        info=normalizar(out.getvalue(),'ficha');self.assertEqual((info['ancho_px'],info['alto_px']),(40,80))
    def test_gif_primer_frame(self):
        b=io.BytesIO();Image.new('RGB',(32,32),'red').save(b,'GIF',save_all=True,append_images=[Image.new('RGB',(32,32),'blue')],duration=100)
        info=normalizar(b.getvalue(),'icono'); im=Image.open(io.BytesIO(info['bytes'])); self.assertEqual(im.n_frames,1);self.assertGreater(im.getpixel((16,16))[0],200)
    def test_invalido(self):
        for raw in (b'',b'no es imagen',b'X'*6_000_001,self.encoded('PNG')[:30]):
            with self.subTest(length=len(raw)),self.assertRaises(ValueError):normalizar(raw,'icono')
    def test_svg_seguro(self):
        try:import cairosvg
        except (ImportError,OSError):self.skipTest('CairoSVG no disponible')
        raw=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20"><circle cx="10" cy="10" r="5" fill="red"/></svg>'
        info=normalizar(raw,'icono');self.assertEqual((info['ancho_px'],info['alto_px']),(40,20))
        for s in (b'<image href="https://example.org/a.png"/>',b'<script/>',b'<rect fill="url(https://example.org/a)"/>'):
            with self.assertRaises(ValueError):normalizar(raw.replace(b'</svg>',s+b'</svg>'),'icono')
    def test_publicacion(self):
        info=normalizar(self.encoded('PNG'),'ficha');data=info['bytes'];sha=digest(data)
        with tempfile.TemporaryDirectory() as folder:
            rel=f'especies/1/fichas/1-v2-{sha[:16]}.webp'
            publish(rel,data,info['tipo_mime'],sha,len(data),Path(folder));self.assertEqual(read_local(rel,sha,len(data),Path(folder)),data)

if __name__=='__main__': unittest.main()
