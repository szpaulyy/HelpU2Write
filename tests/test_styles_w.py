import base64, io, unittest
from PIL import Image
import ink_s,book_ink


def render(text, **values):
    token=ink_s.settings.set(values)
    try:
        block,=book_ink.ink(text,3,[])
        return Image.open(io.BytesIO(base64.b64decode(block['image'].split(',')[1])))
    finally:
        ink_s.settings.reset(token)


class CustomPen(unittest.TestCase):
    def test_operator_labels(self):
        for label in (r'$p_{\min}=0.8$',r'$I_{\max}=2$',r'$v_\max=3$'):
            self.assertTrue(render(label).getbbox())

    def test_size_and_width(self):
        text=r'$\sqrt{1+\frac{x^2}{4}}$'
        # Suppress whole-line rotation so the expanded canvas measures the
        # glyph width alone, independent of the sloping baseline.
        small=render(text,glyphWidth=78,order=100)
        wide=render(text,glyphWidth=128,order=100)
        self.assertGreater(wide.width,small.width)
        self.assertEqual(wide.height,small.height)
        self.assertGreater(render(text,fontSize=130).width,render(text,fontSize=75).width)

    def test_gaps(self):
        for text in ('若甲乙两数相等',r'$a+b=c+d$'):
            self.assertGreater(render(text,letterGap=220).width,render(text,letterGap=45).width)
        self.assertGreater(render('a\nb',lineGap=220).height,render('a\nb',lineGap=45).height)

    def test_motion(self):
        for key,low,high in [('slant',-12,16),('wave',0,210),('sizeJitter',0,13)]:
            a=render('ABCxyz=12345',**{key:low})
            b=render('ABCxyz=12345',**{key:high})
            self.assertNotEqual(a.tobytes(),b.tobytes())
            self.assertEqual(b.tobytes(),render('ABCxyz=12345',**{key:high}).tobytes())

    def test_clamp_draft_and_fit(self):
        token=ink_s.settings.set(dict(fontSize=1e5,slant=-1e6,sizeJitter=40,
                                      glyphWidth='unknown',wave=2000,order=-10))
        try:
            slot=dict(page=1,kind='line',box=[.2,.3,.35,.4],aspect=.6)
            for n in range(10):
                l,t,r,b=book_ink.ink('√6',n,[slot])[0]['box']
                self.assertTrue(.2<=l<r<=.35 and .3<=t<b<=.4)
        finally:
            ink_s.settings.reset(token)

