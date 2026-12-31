"""Check the actual style contract and prohibit silent glyph substitution."""
import base64
import io
import json
import subprocess
import sys
import unittest

from PIL import Image

import book_ink
import ink_s


class EditableHandwritingTests(unittest.TestCase):
    def request(self, answer, **fields):
        payload = dict(printed=7, answer=answer, slots=[], **fields)
        process = subprocess.run(
            [sys.executable, '-B', '-X', 'utf8', book_ink.__file__],
            input=json.dumps(payload).encode(), capture_output=True, check=True,
            timeout=25,
        )
        return json.loads(process.stdout)

    def test_all_faces_support_scientific_layout(self):
        examples = (
            r'解 $\sqrt[3]{1+\frac{x^{2}}{2\alpha}}$，可得 $x=1$。',
            r'\begin{cases}x+2y=4\\ \sqrt{x^2+y^2}=2\end{cases}',
            r'\ce{Fe^{3+} + e- -> Fe^{2+}}',
            '①②⑭ ✓✗',
            'a=9.8 m/s²',
        )
        for answer in examples:
            with self.subTest(answer=answer):
                tiles = [book_ink.tile(answer, 42, 11, style) for style in ink_s.STYLES]
                self.assertTrue(all(tile.getchannel('A').getbbox() for tile in tiles))
                self.assertEqual(len(set(tile.tobytes() for tile in tiles)), len(ink_s.STYLES))

    def test_repeatable_but_distinct_hand(self):
        def sample(seed):
            return book_ink.tile('正确的说法',42,seed,'compact').tobytes()
        self.assertEqual(sample(31),sample(31))
        self.assertNotEqual(sample(31),sample(62))

    def test_answer_slots_remain_editable(self):
        slots = [dict(page=1, kind='line', box=[.1,.2,.36,.24]),
                 dict(page=2, kind='line', box=[.42,.67,.7,.71])]
        marks = book_ink.ink('Fe³⁺;✓',7,slots,'loose')
        self.assertEqual([mark['page'] for mark in marks],[1,2])
        self.assertEqual([mark['value'] for mark in marks],['Fe³⁺','✓'])
        for mark, slot in zip(marks, slots):
            left,top,right,bottom = mark['box']
            a,b,c,d = slot['box']
            self.assertTrue(a < left < right < c and b < top < bottom < d)

    def test_unsupported_input_stays_unwritten(self):
        for text in ('答案🧩', r'\notARealCommand{x}', r'\href{https://example.com}{x}'):
            with self.subTest(text=text):
                with self.assertRaises(ink_s.MathError):
                    book_ink.ink(text, 1, [], 'personal')
        response = self.request('答案🧩', style='compact')
        self.assertEqual(response['ink'], [])
        self.assertIn('手写字形',response['inkError'])

    def test_new_request_contract_preserves_old_format(self):
        answer = r'$\sqrt{x^2+1}$'
        old = self.request(answer)
        new = self.request(answer, style='loose')
        self.assertIsInstance(old,list)
        self.assertEqual(new['style'],'loose')
        self.assertNotIn('inkError',new)
        self.assertEqual(new['ink'][0]['value'],answer)
        self.assertNotEqual(old[0]['image'],new['ink'][0]['image'])
        raw = base64.b64decode(new['ink'][0]['image'].split(',')[1])
        with Image.open(io.BytesIO(raw)) as image:
            self.assertEqual(image.mode,'RGBA')
            self.assertTrue(image.getchannel('A').getbbox())


if __name__ == '__main__':
    unittest.main()
