"""Exercise the same local KaTeX layout and pen path engine used on papers."""
import unittest
import dragon
import pen_math as pm

class PenTests(unittest.TestCase):
    def test_common_signs_use_pen_paths(self):
        from unittest.mock import patch
        base=pm.engine.glyph
        missing=set()
        def track(char,*args,**kwargs):
            if char not in pm.P and pm.ALIASES.get(char,char) not in pm.prior_paths:
                missing.add(char)
            return base(char,*args,**kwargs)
        pm.master.cache_clear()
        with patch.object(pm.engine,'glyph',track):
            for term in ['n!','∠ABC=45°','p⇒q','a⇔b','N₂+3H₂⇌2NH₃','P=20％']:
                self.assertIsNotNone(pm.render(term,40,(30,31,32),seed=8))
        self.assertEqual(missing,set())

    def test_stable_seeds(self):
        sample=r'\frac{3}{2}-3+\sqrt{5}'
        a=pm.render(sample,48,(20,22,30),seed=1)
        b=pm.render(sample,48,(20,22,30),seed=2)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        pm.master.cache_clear()
        self.assertEqual(a.tobytes(),pm.render(sample,48,(20,22,30),seed=1).tobytes())

    def test_layouts(self):
        for s in (r'x^2-3x=0',r'\sqrt[3]{x_1^2+\frac{3}{4}}',r'\frac{1}{1+\frac{2}{3}}',
                  r'2H_2+O_2\rightarrow 2H_2O',r'\sqrt{a^2+b^2}',r'\sqrt{\sqrt{x}}',
                  r'\frac{1}{\sqrt{3}}',r'v_0=12.5',r'a_{n+1}-a_n=2',r'(-3)^2=9'):
            with self.subTest(s=s):
                im=pm.render(s,32,(20,22,30),seed=5)
                self.assertIsNotNone(im)
                self.assertIsNotNone(im.getbbox())
                self.assertGreater(im.height,10)
                self.assertGreater(im.width,16)

