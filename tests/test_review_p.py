"""Offline contract checks for edited worksheets and option evidence."""
import unittest
import numpy as np
import dragon
import pen_math,book_ink,space_p,answer_quality,bio_p,booklet

class RevisionTests(unittest.TestCase):
    def test_formula(self):
        self.assertEqual(pen_math.tex('b/c=sin B/sin C'),r'\frac{b}{c}=\frac{\sin\, B}{\sin\, C}')
        self.assertEqual(pen_math.tex('a/b/c'),'a/b/c')
        self.assertNotIn(r'\frac',pen_math.tex('9.8 m/s²'))
        self.assertTrue(book_ink.tile('b/c=sin B/sin C',32,7).getbbox())
    def test_hidden_media(self):
        q=dict(type='work',printed=5)
        self.assertEqual(answer_quality.restrict(q,'(1) <img src="https://invalid">\n(2) 42'),'(2) 42')
        self.assertEqual(q['missingParts'],['1'])
    def test_safe_room(self):
        g=np.full((1000,800),255,np.uint8);g[300:305,100:380]=0
        q=dict(type='work',x0=.09,endPage=3,parts=[dict(page=3,top=.2,bottom=.7)])
        room=space_p.region(q,g)
        self.assertGreater(room['box'][1],.305)
        ink=book_ink.ink('x=4',8,[])
        self.assertEqual(space_p.place(ink,room)[0]['kind'],'space')
        self.assertEqual(space_p.place(ink,dict(room,box=[.1,.2,.11,.21])),ink)
        g[690:695,100:380]=0
        self.assertIsNone(space_p.region(q,g))
        self.assertIsNone(space_p.region(dict(q,hold='skip'),g))
    def test_reject_invalid_plot(self):
        self.assertIsNone(book_ink.measured_plot(dict(kind='平衡常数温度表',series={'温度 K':[0,1,2],'平衡常数':[1,2,float('nan')]})))
        self.assertIsNone(book_ink.measured_plot(dict(kind='不认识',series={})))
    def test_alternate_factor(self):
        cols={'光照强度':[1,2,1,2],'CO2浓度':[2,2,4,4],'净光合速率':[4,5,8,9]}
        plot=dict(kind='双因素对照表',series=cols)
        prompt='只能从光照强度加倍或CO2浓度加倍中选择来提高番茄产量，依据是'
        rec=bio_p.evaluate(prompt,'光照强度',{3:'光照强度'},plot)[1][0]
        self.assertEqual(rec['status'],'conflict')
        cols['净光合速率']=[4,8,8,10]
        self.assertIsNone(bio_p.evaluate(prompt,'光照强度',{3:'光照强度'},plot))
    def test_semantics_respect_permutation(self):
        q=dict(stem='不属于保护大熊猫遗传多样性的是',options=list(zip('DCBA',[
            '选繁殖能力强的个体进行人工繁育','建立基因库保存不同种群的遗传材料',
            '建立生态走廊促进种群间基因交流','在隔离的小种群中引入野化放归个体'])))
        self.assertEqual(bio_p.diversity(q)['value'],'D')
        self.assertIsNone(bio_p.diversity(dict(q,options=q['options'][:3])))
        self.assertIsNone(bio_p.diversity(dict(q,stem=q['stem'][1:])))

