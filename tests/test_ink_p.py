import base64
import io
import unittest

from PIL import Image

import book_ink
import pen_math


class ProductFractionTests(unittest.TestCase):
    def test_real_long_answer_formula(self):
        self.assertEqual(
            pen_math.tex('K²=150(26×30−24×70)²/(50×100×96×54)=4.6875'),
            r'K^{2}=\frac{150(26×30-24×70)^{2}}{50×100×96×54}=4.6875',
        )
        self.assertEqual(pen_math.tex('v₁=2qBy₀/m'), r'v_{1}=\frac{2qBy_{0}}{m}')
        self.assertEqual(pen_math.tex('2πBy₀³/(√3 kq)'), r'\frac{2πBy_{0}^{3}}{\sqrt{3} kq}')
        self.assertIsNotNone(pen_math.render('故 v₁=2qBy₀/m。',32,book_ink.INK))

    def test_no_invented_precedence_or_unit_fraction(self):
        self.assertEqual(pen_math.tex('a/bc+a/b/c'), 'a/bc+a/b/c')
        self.assertEqual(pen_math.tex('9.8 m/s²'), r'9.8\,\mathrm{m}/\mathrm{s}^{2}')
        self.assertEqual(pen_math.tex('1/x²'), r'\frac{1}{x^{2}}')
        self.assertEqual(pen_math.tex(r'\frac{a+b}{c}'), r'\frac{a+b}{c}')
        malformed = '5' * 180 + '/?'
        self.assertEqual(pen_math.tex(malformed), malformed)

    def test_note_does_not_include_wide_empty_tail(self):
        mark, = book_ink.ink('故 v₁=2qBy₀/m。\n取正方向。',7,[])
        im = Image.open(io.BytesIO(base64.b64decode(mark['image'].split(',')[1])))
        self.assertEqual(mark['kind'], 'note')
        self.assertLess(im.width, 400)
        self.assertLessEqual(im.width - im.getbbox()[2], 18)
        self.assertEqual(mark['value'], '故 v₁=2qBy₀/m。\n取正方向。')
