import unittest
import dragon
import quantity_checks as q

class QuantityTests(unittest.TestCase):
    def examine(self,stem,values,key):
        for i in range(4):
            row=dict(type='choice',stem=stem,options=list(zip('ABCD',values)))
            self.assertEqual(q.solve(row)['choice'],'ABCD'[(key-i)%4])
            row['options'].pop()
            self.assertIsNone(q.solve(row))
            values=values[1:]+values[:1]
    def test_altitude(self):
        self.examine('从高度1.4km下降到高度800m,用时2min,竖直方向上的平均速度大小为()',
                     ['2m/s','3m/s','18km/h','12m/s'],2)
    def test_modulus(self):
        self.examine('已知复数z满足iz-4=3i,则|z|=()',['√7','4','5','25'],2)
    def test_intersection(self):
        self.examine('已知集合M={x|-2x+2≥0},N={1,2,3},则M∩N=()',
                     ['{1,2}','{1}','{3}','∅'],1)
    def test_bad_choices(self):
        stem='已知复数z满足iz-4=3i,则|z|=()'
        for values in [['5','√25','7','9'],['5','?','6','8']]:
            self.assertIsNone(q.solve(dict(type='choice',stem=stem,options=list(zip('ABCD',values)))))
    def test_header(self):
        lines=['注意事项：','1.填写姓名','2.请勿用铅笔','、选择题：本题共5小题',
               '1，等位基因B、b的组合','A.一个 B两个 C.三个 D.四个',
               '2，另一道题','A.一 B.二 C.三 D.四']
        rows=dragon.questions([dict(y=i*.06,x0=.1,text=t) for i,t in enumerate(lines)])
        self.assertEqual([r['q'] for r in rows],[1,2])
        self.assertEqual([k for k,v in rows[0]['options']],list('ABCD'))
        self.assertIn('b的组合',rows[0]['stem'])

