import unittest,base64,io
from PIL import Image
import book_ink,ink_s,writer_u

class WriterProfiles(unittest.TestCase):
    def test_photo_aspect(self):
        for aspect in [.095,1.41,2.2]:
            m=book_ink.ink('D',1,[dict(page=1,kind='bracket',aspect=aspect,box=[.3,.2,.38,.4])])[0]
            l,t,r,b=m['box']
            with Image.open(io.BytesIO(base64.b64decode(m['image'].split(',')[1]))) as im:
                self.assertAlmostEqual((r-l)/(b-t)/aspect,im.width/im.height,places=5)

    def test_catalog_is_local(self):
        for name in ['N../1001','C1001.npz','../writers/C0001','','C0001/','C0001\n']:
            self.assertFalse(writer_u.installed(name))

    def test_profile_coverage(self):
        ids=['C1001','C1002','N0001']
        if not all(writer_u.installed(k) for k in ids):self.skipTest('local writer samples missing')
        self.assertIsNotNone(writer_u.prototype('C1001','解'))
        self.assertIsNotNone(writer_u.prototype('N0001','2'))
        self.assertIsNone(writer_u.prototype('N0001','解'))
        def render(style):
            return book_ink.tile(r'解得 $x=\frac{2a}{3}$',42,31,style).tobytes()
        self.assertNotEqual(render('C1001'),render('C1002'))
        saved=ink_s.settings.set(dict(letters='N0001',digits='N0001',han='C1001'))
        try:
            first=render('personal')
            self.assertEqual(first,render('personal'))
        finally:ink_s.settings.reset(saved)
        self.assertNotEqual(first,render('personal'))
