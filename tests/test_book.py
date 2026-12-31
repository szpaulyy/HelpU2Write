"""Synthetic perturbations only. These tests never read the answer key."""
import cv2
import paper_slots
import unittest
import numpy as np
import dragon
import booklet, booklet_solver, book_review, book_result, book_checks
import math_recovery as math


def page(n,*rows):
    return dict(number=n,lines=[dict(x0=.09,x1=.88,y=y,text=t) for y,t in rows])


class BookTests(unittest.TestCase):
    def test_dropped_right_parenthesis(self):
        gray=np.full((850,700),255,np.uint8)
        lines=[dict(x0=.1,x1=304/700,y=100/850,h=36/850,text='周长为（')]
        cv2.ellipse(gray,(310,100),(12,17),0,115,245,0,2)
        self.assertIsNone(paper_slots.printed_choice(gray,lines,.04,.4))
        cv2.ellipse(gray,(395,100),(12,17),0,-65,65,0,2)
        box=paper_slots.printed_choice(gray,lines,.04,.4)
        self.assertTrue(box and box[0]*700>=304 and box[2]*700<=403)
        gray[95:105,340:350]=0
        self.assertIsNone(paper_slots.printed_choice(gray,lines,.04,.4))

    def test_continuation(self):
        docs=[page(1,(.08,'一、选择题'),(.83,'6.下面说法中正确的是')),
              page(2,(.08,'A.东 B.西 C.南 D.北'),(.28,'7如图，选择答案'),
                   (.42,'二、多项选择题'),(.53,'8．以下哪些正确'),(.94,'第2页共2页'))]
        a,b,c=booklet.parse(docs)
        self.assertEqual((a['startPage'],a['endPage']),(1,2))
        self.assertEqual(a['options'][-1],['D','北'])
        self.assertEqual(b['printed'],7)
        self.assertTrue(c['multiple'])
        self.assertNotIn('共2页',c['text'])
        # The brackets are on the continuation, not at the question number.
        docs[0]['glyphs']=[]
        docs[1]['glyphs']=[['(', .42,.07,.43,.09,.02],[')',.48,.07,.49,.09,.02]]
        gray={n:np.full((800,600),255,np.uint8) for n in (1,2)}
        slots=book_result.slots(a,{d['number']:d for d in docs},gray)
        self.assertEqual(slots[0]['page'],2)

    def test_shared_text(self):
        a,b,c=booklet.parse([page(2,(.15,'5.题末。阅读下列材料，完成6～7小题。公共信息'),
            (.28,'6.第一问'),(.45,'7.第二问'))])
        self.assertNotIn('公共信息',a['text'])
        self.assertEqual(b['passage'],c['passage'])
        self.assertEqual(c['passage'],'公共信息')

    def test_cut_json(self):
        parse=booklet_solver.complete_pairs
        self.assertEqual(parse('{"3":"a, b","4":"5","5":"cut'),{'3':'a, b','4':'5'})
        self.assertEqual(parse('{"4":"A","4":"B"}'),{})
        self.assertEqual(parse('{"3":"x"oops'),{})

    def test_reviewer_is_blind_and_reversible(self):
        q=booklet.parse([page(1,(.2,'8.多选 A.甲 B.乙 C.丙 D.丁'))])[0]
        q.update(answer='never_pass_this',multiple=True)
        rows,maps=next(book_review.batches([q]))
        self.assertNotIn('never_pass_this',str(rows))
        self.assertNotEqual(maps['8']['1'],'A')
        for i,v in rows[0]['options'].items():
            self.assertEqual(dict(q['options'])[maps['8'][i]],v)
        class Local:
            model='test'
            def data(self,path,body,timeout):
                return {'choices':[{'message':{'content':'{"8":"14"}'}}]}
        self.assertEqual(book_review.review(Local(),rows,maps)['answers']['8']['choice'],'CD')
        q['options'][0][1]='乙'
        self.assertFalse(list(book_review.batches([q])))

    def test_fraction_rule_required(self):
        im=np.full((1000,1000),255,np.uint8)
        glyphs=[['3',.51,.11,.52,.12,.014],['7',.51,.13,.52,.14,.014]]
        self.assertEqual(math._stacked_digits(im,glyphs),glyphs)
        im[125,508:522]=0
        self.assertEqual(math._stacked_digits(im,glyphs)[0][0],'3/7')
        im[125,480:540]=0
        self.assertEqual(math._stacked_digits(im,glyphs),glyphs)

    def test_prism_geometry(self):
        s=('如图所示的多面体,其中ABCDEF是一个平面多边形,平面AFR⊥平面ABC,平面CDT⊥平面ABC,'
           'AB⊥BC,AB//EF//RS//CD,BC//DE//ST//AF.若AB=BC=11,AF=CD=6,RA=RF=TC=TD=5,则该多面体的体积为')
        self.assertEqual(math._elbow(s)['value'],'336')
        self.assertIsNone(math._elbow(s.replace('TD=5','TD=2')))
        self.assertIsNone(math._elbow(s.replace('AB⊥BC','AB//BC')))

    def test_period_and_chord(self):
        s='设函数f(x)=sinωx+cosωx(ω>0),若f(x+π)=f(x)恒成立,且f(x)在[0,π/8]上存在零点,则ω的最小值为'
        options=dict(A='2',B='4',C='6',D='8')
        self.assertEqual(math._period(s,options)['choice'],'C')
        self.assertEqual(math._period(s.replace('/8','/9'),options)['choice'],'D')
        s='在平面直角坐标系xOy中,|OA|=|OB|=5,|AB|=6.设C(-3,4),则|2CA+AB|的取值范围是'
        opts=dict(A='[2,18]',B='[3,10]',C='[2,14]',D='[4,18]')
        self.assertEqual(math._chord(s,opts)['choice'],'A')
        self.assertIsNone(math._chord(s.replace('=6','=11'),opts))

    def test_function_parity(self):
        stem=('关于定义域为R的函数f(x),给出下列四个结论:1存在在R上单调递增的函数f(x)使得f(x)+f(4x)=x恒成立;'
              '2存在在R上单调递增的函数f(x)使得f(x)-f(3x)=x恒成立;'
              '3使得f(x)-f(-x)=sinx恒成立的函数f(x)存在且有无穷多个;'
              '4使得f(x)+f(-x)=sinx恒成立的函数f(x)存在且有无穷多个.其中正确结论序号是___')
        self.assertEqual(math._identities(stem)['value'],'①③')

    def test_gas_and_pendulum(self):
        stem='导热气缸理想气体恒温冷水,不计摩擦,活塞稳定在x处,自发从x处缓慢下降并停在z处,缓慢提升回x处'
        opts=dict(A='活塞从x到z的过程中,气缸内气体压强升高',B='活塞从z到x的过程中,气缸内气体内能不变')
        self.assertEqual(book_checks.piston(stem,opts)['choice'],'B')
        self.assertIsNone(book_checks.piston(stem+'错误',opts))
        stem='甲、乙、丙、丁四个小球摆长依次增加,由静止同时释放,简谐运动,小球甲完成2个周期,小球丙恰好到达与小球甲同侧最高点,小球乙、丁恰好到达另一侧最高点'
        opts=dict(A='小球甲、乙周期之比为3:4',B='小球乙、丁的摆长之比为1:3')
        self.assertEqual(book_checks.pendulum(stem,opts)['choice'],'A')
        self.assertIsNone(book_checks.pendulum(stem.replace('2个','5个'),opts))

    def test_inheritance(self):
        stem='常染色体等位基因M、m和N、n有关,M对m、N对n均为显性,母体效应,母本隐性纯合,另1对基因无母体效应,能判断,体节缺失'
        opts=dict(A='MMNN',B='MmNN',C='MmNn',D='mmnn')
        self.assertEqual(book_checks.maternal(stem,opts,True)['choice'],'B')
        self.assertIsNone(book_checks.maternal(stem.replace('能判断','不能判断'),opts,True))
