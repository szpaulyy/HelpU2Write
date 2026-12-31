"""Exercise position-based table recovery and exact option verification."""
import copy
import unittest

import cv2
import numpy as np
import science_n


class ScienceNTests(unittest.TestCase):
    def test_grid_anchors_options_and_columns(self):
        gray = np.full((1000,1000), 255, np.uint8)
        ys = [200,240,320,365,435,490]
        xs = [110,220,540,870]
        for y in ys:
            cv2.line(gray,(xs[0],y),(xs[-1],y),0,2)
        for x in xs:
            cv2.line(gray,(x,ys[0]),(x,ys[-1]),0,2)
        glyphs=[]
        def add(text,x,y):
            for i,ch in enumerate(text):
                left=(x+10*i)/1000
                glyphs.append([ch,left,y/1000,left+.008,y/1000+.012,.012])
        rows=[
            ['选项','实验操作','实验目的'],
            ['A','第一行换行','目标甲'],
            ['B','一种操作','目标乙'],
            ['C','另一种操作','目标丙'],
            ['D','终项操作','目标丁'],
        ]
        for i,(a,b,c) in enumerate(rows):
            y=(ys[i]+ys[i+1])//2-7
            add(a,155,y)
            add(b,245,y if i!=1 else 253)
            add(c,585,y)
        add('下行',245,293)
        q=dict(type='choice',text='下列实验操作能达到实验目的的是选项',stem='下列实验操作能达到实验目的的是选项',
               parts=[dict(top=.17,bottom=.52)],options=[])
        restored=science_n.enrich(copy.deepcopy(q),gray,dict(glyphs=glyphs))
        self.assertEqual(restored['scienceEvidence']['table']['cells'][1],['A','第一行换行下行','目标甲'])
        self.assertTrue(restored['options'][2][1].endswith('实验目的＝目标丙'))
        gray[318:323,:]=255
        self.assertEqual(science_n.enrich(q,gray,dict(glyphs=glyphs))['options'],[])

    def test_plot_labels_require_self_consistency(self):
        # Construct a different diprotic acid and points satisfying the same equilibrium.
        points=[dict(x='2',y='1.35',labelY=.3),dict(x='6',y='3.35',labelY=.4)]
        value, signs=science_n._pks_from_points(points,2,6)
        self.assertEqual(signs,(-1.35,-3.35))
        self.assertAlmostEqual(value,-7,places=2)
        points[1]['y']='4.31'
        self.assertIsNone(science_n._pks_from_points(points,2,6))

    def test_all_options_and_polarity(self):
        stem='两对等位基因G、g和H、h独立遗传,G对g完全显性,H对h完全显性,基因型为GgHh与Gghh的个体杂交,下列说法正确的是'
        q=dict(type='choice',multiple=True,stem=stem,options=[
            ['A','子代中双显性个体的概率为3/8'],
            ['B','子代中双隐性个体的概率为1/4'],
            ['C','第一性状隐性且第二性状显性概率为1/8'],
            ['D','子代中第一性状显性且第二性状隐性概率为25%'],
        ])
        self.assertEqual(science_n.solve(q)['value'],'AC')
        q['options'].reverse()
        self.assertEqual(science_n.solve(q)['value'],'AC')
        q['stem']=stem.replace('正确','错误')
        self.assertEqual(science_n.solve(q)['value'],'BD')
        q['options'][0][1]='题意不足'
        self.assertIsNone(science_n.solve(q))

    def test_chart_ocr_is_only_a_candidate(self):
        q=dict(type='choice', text='曲线如图',stem='曲线如图',parts=[dict(top=.2,bottom=.5)],options=[])
        page=dict(lines=[dict(y=.3,text='a(1.1,0.6)'),dict(y=.4,text='b(3.2,-1.3)'),dict(y=.45,text='A.选项'),dict(y=.47,text='p(2,3)')])
        science_n.enrich(q,None,page)
        self.assertEqual(len(q['scienceEvidence']['annotations']),2)
        self.assertIn('符号请对照图',q['text'])
        self.assertIsNone(science_n.solve(q))


if __name__ == '__main__':
    unittest.main()

