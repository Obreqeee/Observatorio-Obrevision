import io, tempfile, unittest, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.media_v3 import digest, publish, read_local, safe_path, validate

class MediaV3(unittest.TestCase):
    def setUp(self):
        b=io.BytesIO();Image.new('RGB',(8,8),'red').save(b,format='PNG');self.data=b.getvalue();self.sha=digest(self.data)
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.rel='imagenes/especies/1/macho/1-v1.png'
    def tearDown(self):self.tmp.cleanup()
    def test_two_devices(self):
        a,b=self.root/'A',self.root/'B'
        for root in (a,b):publish(self.rel,self.data,'image/png',self.sha,len(self.data),root)
        self.assertEqual(read_local(self.rel,self.sha,len(self.data),a),read_local(self.rel,self.sha,len(self.data),b))
    def test_invalid_hash_preserves_previous(self):
        p=publish(self.rel,self.data,'image/png',self.sha,len(self.data),self.root)
        with self.assertRaises(ValueError):publish(self.rel,self.data,'image/png','0'*64,len(self.data),self.root)
        self.assertEqual(p.read_bytes(),self.data)
    def test_invalid_size(self):
        with self.assertRaises(ValueError):publish(self.rel,self.data,'image/png',self.sha,1,self.root)
    def test_mime_mismatch(self):
        with self.assertRaises(ValueError):validate(self.data,'image/jpeg')
    def test_reject_unsafe_paths(self):
        for path in ('../outside','C:/a.png','//server/share','imagenes/../x','imagenes/con.png','imagenes/a\\x','static/test','imagenes/x./y'):
            with self.subTest(path=path),self.assertRaises(ValueError):safe_path(path,self.root)
    def test_symlink(self):
        (self.root/'outside').mkdir();(self.root/'imagenes').symlink_to(self.root/'outside',target_is_directory=True)
        with self.assertRaises(ValueError):safe_path(self.rel,self.root)
    def test_versions_and_idempotence(self):
        p=publish(self.rel,self.data,'image/png',self.sha,len(self.data),self.root);stamp=p.stat().st_mtime_ns
        publish(self.rel,self.data,'image/png',self.sha,len(self.data),self.root)
        self.assertEqual(p.stat().st_mtime_ns,stamp)
        publish(self.rel.replace('v1','v2'),self.data,'image/png',self.sha,len(self.data),self.root)
        self.assertTrue(p.exists())
    def test_missing_and_corrupt(self):
        self.assertIsNone(read_local(self.rel,self.sha,len(self.data),self.root))
        p=publish(self.rel,self.data,'image/png',self.sha,len(self.data),self.root);p.write_bytes(b'bad')
        self.assertIsNone(read_local(self.rel,self.sha,len(self.data),self.root))

if __name__=='__main__':unittest.main()
