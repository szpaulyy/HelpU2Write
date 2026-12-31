import unittest
import cv2
import numpy as np
import book_ink
import ink_s

class FormulaWTests(unittest.TestCase):
    def test_fraction_rule_and_radical_stay_connected(self):
        for expr in (r'\frac{x^2+1}{y^2+1}',r'\sqrt{1+\frac{x^2}{1+y}}'):
            with self.subTest(expr=expr):
                im=book_ink.tile(expr,72,42,'personal')
                count,labels,stats,_=cv2.connectedComponentsWithStats(
                    (np.asarray(im.getchannel('A'))>110).astype(np.uint8))
                self.assertTrue(any(w>im.width*.55 and area>10 for _,_,w,_,area in stats[1:]))
    def test_mixed_chemistry_and_math_in_builtin_styles(self):
        for key in ink_s.STYLES:
            with self.subTest(style=key):
                for expr in (r'\sqrt[3]{1+\frac{x^2}{1+\sqrt{1+x^2}}}',r'\ce{Fe^3+ + e- -> Fe^2+}'):
                    self.assertIsNotNone(book_ink.tile(expr,42,71,key).getbbox())

