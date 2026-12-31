"""Regression checks for multi-level pen layout and mixed formula input."""
import unittest
import dragon
import pen_math


class InkLayoutTests(unittest.TestCase):
    def test_fraction_spacing_preserves_nested_roles(self):
        formula=r'\sqrt[3]{1+\frac{\sqrt{x^2+1}}{1+\frac{x}{2}}}'
        _,_,proof=pen_math.engine.render(formula,size=90)
        records=proof['geometry']
        fractions=[r['boxes'] for r in records if r['type']=='fraction']
        self.assertEqual(len(fractions),2)
        for pieces in fractions:
            self.assertLess(pieces['numerator'][3],pieces['rule'][1])
            self.assertLess(pieces['rule'][3],pieces['denominator'][1])

    def test_unit_exponent_binds_to_last_unit(self):
        self.assertEqual(pen_math.tex('a=9.8 m/s²'),r'a=9.8\,\mathrm{m}/\mathrm{s}^{2}')
        self.assertEqual(pen_math.tex('F=3 N'),r'F=3\,\mathrm{N}')
        self.assertEqual(pen_math.tex('x=1/2 m'),r'x=\frac{1}{2}\,\mathrm{m}')
        self.assertIn(r'\frac{x}{y}',pen_math.tex('z=x/y'))

    def test_complex_formula_rendering(self):
        examples=(
            r'\prod_{k=1}^{n}\frac{k+1}{k}',
            r'\begin{pmatrix}1&\frac{1}{2}\\\sqrt{3}&-2\end{pmatrix}',
            r'\begin{cases}x+2y=4\\\sqrt{x^2+y^2}=2\end{cases}',
            r'\vec{AB}\cdot\vec{AC}=|AB||AC|\cos\theta',
            'F=3 N',
            '结果x=(1+√5)/2',
            '平衡式N₂+3H₂⇌2NH₃',
        )
        for formula in examples:
            with self.subTest(formula=formula):
                image=pen_math.render(formula,28,(15,25,60),seed=5)
                self.assertIsNotNone(image)
                self.assertIsNotNone(image.getbbox())

    def test_blank_math_does_not_enter_composition(self):
        self.assertIsNone(pen_math.render(' ',24,(15,25,60)))

