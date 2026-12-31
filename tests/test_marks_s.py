import unittest

import marks_s


def line(text, y, x0=.1, x1=.85, **extra):
    return dict(text=text, x0=x0, x1=x1, h=.02, y=y, **extra)


def option_row(y, *labels):
    items = [line(text, y, .1+i*.17, .23+i*.17) for i,text in enumerate(labels)]
    return line(' '.join(labels), y, items=items)


class MarkLocationTests(unittest.TestCase):
    def check_trace(self, pages, **question):
        spans = [dict(page=page['number'], top=.1, bottom=.9) for page in pages]
        item = {'type': 'choice', 'parts': spans, **question}
        marks_s.annotate([item], pages)
        return item['trace']

    def test_negative_wins_over_embedded_positive_word(self):
        results = self.check_trace([dict(number=1, lines=[
            line('1.下列说法不正确的是（ ）', .2),
            option_row(.4, 'A.有丝分裂', 'B.分化', 'C.死亡', 'D.衰老')
        ])])
        self.assertEqual(results['polarity'], 'negative')
        self.assertEqual(results['prompt']['page'], 1)
        self.assertLess(results['prompt']['box'][2]-results['prompt']['box'][0], .35)
        self.assertEqual(set(results['options']), set('ABCD'))

    def test_multiple_columns_across_pages(self):
        results = self.check_trace([
            dict(number=1, lines=[line('1.下列正确的是（ ）', .5),
                                  option_row(.6, 'Ａ．一', 'Ｂ．二')]),
            dict(number=2, lines=[option_row(.2, 'C.三', 'D.四', 'E.五')]),
        ], alphabet='ABCDE')
        self.assertEqual(results['polarity'], 'positive')
        self.assertEqual(results['options']['B']['page'], 1)
        self.assertEqual(results['options']['E']['page'], 2)
        self.assertGreater(results['options']['E']['box'][0], results['options']['C']['box'][0])

    def test_table_labels_use_native_glyph_locations(self):
        glyphs = [[label, x, .29, x+.012, .31, .2] for label, x in
                  zip('ABCDE', [.27,.4,.53,.66,.79])]
        page = dict(number=1, glyphs=glyphs, lines=[
            line('1.从表格找出符合条件的对象', .2),
            option_row(.3, '选项', 'V', 'J', 'U', '月', '3')
        ])
        page['lines'][1]['items'] = [line('选项', .3, .1, .15)] + [
            line('误', .3, x-.012, x+.023) for _,x,*_ in glyphs]
        self.assertEqual(self.check_trace([page], alphabet='ABCDE')['options']['C']['box'][0], .53)

    def test_ambiguous_prompt_leaves_no_underline(self):
        result = self.check_trace([dict(number=1, lines=[
            line('1.正确安装夹具后测体积。', .2), line('则测量体积为（ ）', .25),
            option_row(.3, 'A.1', 'B.2', 'C.3', 'D.4'),
        ])])
        self.assertEqual(result['polarity'], 'unknown')
        self.assertIsNone(result['prompt'])


if __name__ == '__main__':
    unittest.main()
