"""Geometry regressions for handwritten formula details."""
import unittest

import ink_s
from ink_s import PaperMath


class HandwrittenFormulaGeometry(unittest.TestCase):
    def render(self, source, flow):
        token = ink_s.settings.set({'scriptFlow': flow, 'mathFlow': 100})
        engine = PaperMath('personal')
        engine.beat = 85.0
        engine.flow = 1.0
        try:
            return engine.render(source, size=90)
        finally:
            engine.close()
            ink_s.settings.reset(token)

    def test_dense_charges_and_isotope_scripts_are_separated(self):
        image, _, proof = self.render(r'{}_{26}^{56}\mathrm{Fe}^{3+}+\mathrm{SO}_4^{2-}', 100)
        geometry = [item for item in proof['geometry'] if item['type'] == 'scripts']
        combined = [item['boxes'] for item in geometry if {'sub', 'sup'} <= set(item['boxes'])]
        self.assertGreaterEqual(len(combined), 2)
        for boxes in combined:
            self.assertLessEqual(boxes['sup'][3], boxes['sub'][1]+1)
        self.assertIsNotNone(image.getbbox())

    def test_fraction_rule_is_spaced_from_denominator_radical_roof(self):
        _, _, proof = self.render(r'\frac{x^2+1}{\sqrt[3]{\frac{1+x}{x^2}}}', 78)
        fraction = [item for item in proof['geometry'] if item['type'] == 'fraction'][-1]['boxes']
        radical = next(item['boxes'] for item in proof['geometry'] if item['type'] == 'root')
        self.assertGreaterEqual(radical['cover'][1] - fraction['rule'][3], 10)

    def test_root_degree_uses_script_flow_at_fixed_seed(self):
        expression = r'\sqrt[108]{x+1}'
        normal, _, _ = self.render(expression, 0)
        moved, _, _ = self.render(expression, 100)
        repeated, _, _ = self.render(expression, 100)
        self.assertNotEqual(normal.tobytes(), moved.tobytes())
        self.assertEqual(moved.tobytes(), repeated.tobytes())

