import unittest
from fractions import Fraction
from unittest.mock import patch

import cv2
import numpy as np

from graph_o import after_label, battery, decay, fraction_crops, nearest, orbit


def item(text, x0, x1, y, h=.012):
    return dict(text=text, x0=x0, x1=x1, y=y, h=h)


class GraphInference(unittest.TestCase):
    def test_fraction_bar_and_ambiguity(self):
        gray = np.full((1000, 1000), 255, np.uint8)
        rows = [dict(items=[item('轨道半径约为日地距离的', .2, .487, .502),
                            item('1', .494, .506, .493), item('14', .490, .510, .510)])]
        gray[500:502, 492:508] = 0
        reader = lambda crops: [1, 14]
        self.assertTrue(fraction_crops(gray, *rows[0]['items'][1:]))
        self.assertEqual(after_label(gray, rows, '轨道半径约为日地距离的', reader), Fraction(1, 14))
        self.assertIsNone(after_label(gray, rows * 2, '轨道半径约为日地距离的', reader))
        gray[:, :] = 255
        self.assertIsNone(after_label(gray, rows, '轨道半径约为日地距离的', reader))

    def test_period_parameter_changes(self):
        q = dict(stem='其运动可视为匀速圆周运动，轨道半径约为日地距离的1/4，质量约为太阳质量的1/2，运动周期约为',
                 options=list(zip('ABCD', ['13天', '27天', '65天', '128天'])))
        with patch('graph_o.after_label', side_effect=[Fraction(1,4),Fraction(1,2)]):
            self.assertEqual(orbit(q, None, [], 1)['choice'], 'C')
        with patch('graph_o.after_label', side_effect=[None,Fraction(1,2)]):
            self.assertIsNone(orbit(q, None, [], 1))

    def test_decay_parameter_changes(self):
        q = dict(stem='Be和Be的半衰期分别约为20天和100万年。总原子个数经过40天后变为原来的1/2。Be和Be的原子个数比约为',
                 options=list(zip('ABCD', ['1:4', '1:2', '2:1', '1:1'])))
        with patch('graph_o.after_label', return_value=Fraction(1,2)):
            self.assertEqual(decay(q, None, [], 1)['choice'], 'C')
        with patch('graph_o.after_label', return_value=Fraction(1,5)):
            self.assertIsNone(decay(q, None, [], 1))

    def test_ambiguous_numeric_options(self):
        self.assertIsNone(nearest(list(zip('ABCD', ['13天', '14天', '65天', '128天'])), 13, '天'))

    def test_reverse_battery(self):
        for short, long in ((9,15), (15,9)):
            image = np.full((1000, 1000), 255, np.uint8)
            for a,b in [((180,450),(472,450)), ((480,450),(760,450)),
                        ((472,450-short),(472,450+short)), ((480,450-long),(480,450+long))]:
                cv2.line(image,a,b,0)
            left,right = battery(image,.4,.6)
            self.assertEqual(left < right, short < long)
            image[434:467, 473:479] = 0
            self.assertIsNone(battery(image,.4,.6))

