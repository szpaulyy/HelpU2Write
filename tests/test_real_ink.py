"""Exercise the trajectory importer without access to any installed data."""
from dataclasses import dataclass
from unittest.mock import patch
import unittest
from PIL import Image

from import_ink import digits, normalize
from real_ink import shape, paint


@dataclass(frozen=True)
class Tile:
    ink: Image.Image
    w: int = 26
    h: int = 38
    baseline: int = 36


class TrajectoryTest(unittest.TestCase):
    def test_pen_lifts_are_preserved_and_y_axis_is_inverted(self):
        text = '.SEGMENT DIGIT 0 ? "4"\n.COMMENT 4 3 17\n.PEN_DOWN\n10 0\n10 10\n.PEN_UP\n.PEN_DOWN\n30 0\n30 10\n.PEN_UP\n'
        item = digits(text)['P03']['4'][0]
        self.assertEqual(item, [[[0,1000],[0,0]],[[1000,1000],[1000,0]]])
        mask = paint(item, 40, 50, 3)
        self.assertFalse(mask.crop((10,0,30,50)).getbbox())

    def test_empty_or_degenerate_samples_are_skipped(self):
        self.assertIsNone(normalize([]))
        self.assertIsNone(normalize([[(1,1),(1,1)]]))
        self.assertIsNone(paint([[[0,1],[2,float('nan')]]],30,30,3))

    def test_same_seed_same_ink_and_no_baseline_shift(self):
        box = Tile(Image.new('RGBA',(26,38)))
        pool = [[[[0,0],[500,500],[700,1000]]],[[[0,200],[1000,0],[800,1000]]]]
        with patch('real_ink.bank',return_value={'P02':{'1':pool}}):
            a = shape(box,'1','P02',0,51)
            b = shape(box,'1','P02',0,51)
            self.assertTrue(a.ink.getbbox())
            self.assertEqual(a.ink.tobytes(),b.ink.tobytes())
            self.assertEqual(a.ink.size,box.ink.size)
            self.assertEqual(a.baseline,box.baseline)
            self.assertIs(shape(box,'1','not-installed',0,51),box)

    def test_opt_in_and_invalid_inputs(self):
        box = Tile(Image.new('RGBA',(26,38)))
        with patch('real_ink.bank',return_value={'θ':[[[[0,0],[1000,1000]]]]}):
            self.assertIs(shape(box,'θ','',0,23),box)
            self.assertIsNot(shape(box,'θ','',100,23),box)
            self.assertIs(shape(box,'2',{},0,0),box)
