import unittest

import book_ink
import ink_s


def write(expression, flow):
    token = ink_s.settings.set({'scriptFlow': flow})
    try:
        return book_ink.tile(expression, 45, 87)
    finally:
        ink_s.settings.reset(token)


class ScriptInkTests(unittest.TestCase):
    def test_scripts_adjust_without_changing_plain_numbers(self):
        self.assertEqual(write('1234', 0).tobytes(), write('1234', 100).tobytes())
        for expression in ('v_2^2-v_1^2=2ax', r'2^{3^4}+x_{17}^{2^3}', r'\ce{Cr2O7^2-}'):
            before, after = write(expression, 0), write(expression, 100)
            self.assertTrue(after.getbbox())
            self.assertNotEqual(before.tobytes(), after.tobytes())
            self.assertEqual(after.tobytes(), write(expression, 100).tobytes())
