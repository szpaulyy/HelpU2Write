"""Coverage for repeatable symbol motion and preserved formula structure."""
import unittest

import cv2
import numpy as np

import book_ink
import ink_s


def tile(expression, flow, seed=37):
    token = ink_s.settings.set({"mathFlow": flow, "order": 100})
    try:
        return book_ink.tile(expression, 58, seed)
    finally:
        ink_s.settings.reset(token)


class FormulaXTests(unittest.TestCase):
    def test_math_flow_changes_symbols_repeatably(self):
        expression = r'\int_0^{\pi/2}\sin^2 x\,dx=\frac{\pi}{4}'
        steady = tile(expression, 0)
        free = tile(expression, 100)
        self.assertNotEqual(steady.tobytes(), free.tobytes())
        self.assertEqual(free.tobytes(), tile(expression, 100).tobytes())
        self.assertLess(abs(steady.width-free.width), steady.width*.12)

    def test_fraction_and_radical_continuity_at_both_extremes(self):
        for expression in (r'\frac{x_1+x^2}{y^2+1}', r'\sqrt[3]{1+\frac{x^2}{1+\sqrt{y+1}}}'):
            for flow in (0, 65, 100):
                with self.subTest(expression=expression, flow=flow):
                    result = tile(expression, flow)
                    _, _, stats, _ = cv2.connectedComponentsWithStats(
                        (np.asarray(result.getchannel('A')) > 110).astype(np.uint8))
                    self.assertTrue(any(w > result.width*.50 and area > 10
                                        for _, _, w, _, area in stats[1:]))

    def test_script_and_arrow_minimum_sizes(self):
        for expression in (r'\vec{x}_{n+1}\to\vec{x}_n', r'\ce{Fe^3+ + e- -> Fe^2+}',
                           r'\angle ABC=30^\circ', r'\overrightarrow{AB}\perp\overrightarrow{BC}'):
            with self.subTest(expression=expression):
                self.assertTrue(tile(expression, 100).getbbox())
