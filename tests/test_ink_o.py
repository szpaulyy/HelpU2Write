import unittest

import pen_math


class MixedMathTests(unittest.TestCase):
    def test_combining_marks_inside_radicals(self):
        self.assertEqual(pen_math.tex('√p̂'),r'\sqrt{\hat{p}}')
        self.assertEqual(pen_math.tex('x̄/ŷ'),r'\frac{\bar{x}}{\hat{y}}')
        self.assertEqual(pen_math.tex('√(p̂(1-p̂))'),r'\sqrt{\hat{p}(1-\hat{p})}')
        self.assertEqual(pen_math.tex('a⃗+b⃗'),r'\vec{a}+\vec{b}')
        text='(2) p̄=0.64>p̂+1.65√p̂(1-p̂)/n,认为优级品率提高了.'
        self.assertIsNotNone(pen_math.render(text,36,(26,43,79),seed=7))

    def test_explicit_formula_boundaries(self):
        text=r'先取 $x=\frac{1}{2}$，得到 \(y=\frac{1}{4}\)。'
        self.assertEqual(list(pen_math._mixed_runs(text)),[
            ('先取 ',False),(r'x=\frac{1}{2}',True),('，得到 ',False),
            (r'y=\frac{1}{4}',True),('。',False),
        ])

    def test_render_text_group_inside_inline_math(self):
        text=r'所以 $x=\frac{1}{2}$ 且 \(a\xrightarrow{\text{冷却}}b\)。'
        image=pen_math.render(text,36,(26,43,79),seed=7)
        self.assertIsNotNone(image)
        self.assertGreater(image.width,120)
        self.assertGreater(image.height,20)
