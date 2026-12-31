import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from PIL import Image, ImageDraw

import photo_u


def line(text, y, x=.05):
    return dict(text=text, y=y, x0=x, x1=.93, h=.04)


class PhotoTests(unittest.TestCase):
    def test_geometry_variable_not_an_option(self):
        q=photo_u.questions([dict(number=1, lines=[
            line('15. (13分) 已知三角形ABC',.1),
            line('(1)求B:',.25),line('(2)求c.',.38)])])[0]
        self.assertEqual((q['printed'],q['type']),(15,'work'))

    def test_numberless_choice(self):
        questions = photo_u.questions([dict(number=1, lines=[
            line('请选择不正确的一项。', .04),
            line('A.甲 B.乙 C.丙 D.丁', .35),
        ])])
        self.assertEqual(len(questions), 1)
        q = questions[0]
        self.assertEqual(q['kind'], 'choice')
        self.assertEqual(q['options'], [('A','甲'), ('B','乙'), ('C','丙'), ('D','丁')])
        self.assertIn('未识别到题号', q['reviewNote'])

    def test_cropped_number_is_preserved(self):
        questions = photo_u.questions([dict(number=1, lines=[line('18.计算下式', .03)])])
        self.assertEqual(questions[0]['printed'], 18)
        self.assertEqual(questions[0]['type'], 'work')

    def test_original_space_is_used_below_question(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'page.png'
            page = Image.new('RGB', (480,300), '#f5f1e9')
            ImageDraw.Draw(page).line((30,60,380,60), fill='#252525', width=3)
            page.save(path)
            q = dict(type='choice', parts=[dict(top=.1,bottom=.98)], slots=[])
            photo_u.place([q],path)
            slot = q['slots'][0]
            self.assertGreater(slot['box'][1], .2)
            self.assertEqual(slot['aspect'], 300/480)
