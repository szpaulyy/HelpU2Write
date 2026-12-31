"""Counterexamples, reordered choices, and real held-run OCR regression."""
import unittest
from pathlib import Path
import json
import cv2
import numpy as np
import book_review,choice_review,work_repair,equation_balance,recalculate,readouts
from geometry_n import underlines

ROOT=Path(__file__).resolve().parents[4]/'outputs'/'DragonO'

class Rules(unittest.TestCase):
    def test_labels_and_negative(self):
        q=dict(multiple=True,type='choice',text='哪些错误？\nA.第一项内容\nB.第二项内容\nC.第三项内容\nD.第四项内容',options=[])
        parsed=book_review.recover_options(q)
        self.assertEqual([v[0] for v in parsed['options']],list('ABCD'))
        self.assertEqual(q['options'],[])
        self.assertFalse(book_review.recover_options(dict(q,text=q['text'].replace('B.','8.')))['options'])
        self.assertFalse(book_review.recover_options(dict(q,hold=True))['options'])
        order=dict(zip('1234','CADB'))
        raw=dict(zip('1234','真假假真'))
        record=choice_review.interpret(raw,order,True)
        self.assertEqual(record['choice'],'AD')
        q['answer']='ABC'
        choice_review.apply(q,record)
        self.assertEqual(q['answer'],'ABC')
        self.assertFalse(q['optionReview']['agrees'])
        self.assertEqual(choice_review.interpret(dict(raw,**{'2':'未知'}),order,False)['choice'],'')
        self.assertIsNone(choice_review.interpret({},order,False))

    def test_conservation(self):
        self.assertEqual(equation_balance.verify('H₂S(g)+3/2 O₂(g)=SO₂(g)+H₂O(g)'),{})
        self.assertEqual(equation_balance.verify('H₂S(g)+2O₂(g)=SO₂(g)+H₂O(g)'),{'O':[4,3]})
        self.assertIsNone(equation_balance.verify('Mg+H⁺=Mg²⁺+H₂'))
        self.assertIsNone(equation_balance.verify('H₂+1/0O₂=H₂O'))
        q=dict(type='work',text='写出化学方程式(1)',answer='(1) ①2H₂(g)+O₂(g)=2H₂O(l)')
        self.assertEqual(work_repair.apply(q)['coverage']['matches'],1)

    def test_changed_conditions(self):
        t='甲的折射率比乙的大，同种激光在气体中的全反射'
        ops=dict(zip('BCDA',['激光在甲中的频率大','激光在乙中的频率大','用乙时全反射临界角大','用甲时全反射临界角大']))
        self.assertEqual(recalculate.optics(t,ops)['value'],'D')
        self.assertEqual(recalculate.optics(t.replace('大','小'),ops)['value'],'A')
        self.assertIsNone(recalculate.optics(t,dict(ops,A='无法识别')))

    def test_missing_underline_evidence(self):
        gray=np.full((1000,800),255,np.uint8)
        gray[520,550:640]=0
        s={'top':.4,'bottom':.65}
        self.assertFalse(underlines(gray,s,[],[dict(x1=.68,y=.51,text='图中')]))
        self.assertEqual(len(underlines(gray,s,[],[dict(x1=.68,y=.51,text='概率为')])),1)
        gray[510:515,572:590]=0
        self.assertFalse(underlines(gray,s,[],[dict(x1=.68,y=.51,text='概率为')]))

@unittest.skipUnless((ROOT/'first/A/results.json').is_file(),'public scan not installed')
class NewPaper(unittest.TestCase):
    def data(self,k,n):
        def load(f):return json.loads((ROOT/f).read_text('utf8'))
        q=load('first/'+k+'/results.json')[n-1]
        folder='scan/'+('P23' if k=='P' else k)
        pages={r['number']:r for r in load(folder+'/rows.json')}
        paths={i:ROOT/f'{folder}/page-{i}.png'for i in pages}
        return q,pages,paths

    def test_structural_math(self):
        for n,target in [(1,'A'),(13,'5'),(15,'64'),(16,'7/15')]:
            q,pages,paths=self.data('A',n)
            no=q['startPage'];g=cv2.imdecode(np.fromfile(paths[no],'uint8'),0)
            self.assertEqual(recalculate.solve(q,g,pages[no])['value'],target)
            self.assertIsNone(recalculate.solve(q,np.full_like(g,255),pages[no]))
            self.assertIsNone(recalculate.solve(dict(q,hold=True),g,pages[no]))

    def test_measured_charts(self):
        for k,n,target in [('B',11,'D'),('C',8,'D'),('C',11,'C'),('P',4,'D')]:
            q,pages,files=self.data(k,n)
            self.assertEqual(readouts.scan(q,pages,files)['value'],target)
            self.assertIn('series',q['plot'])
            self.assertIsNone(readouts.scan(dict(q,hold=True),pages,{}))
        q,pages,files=self.data('P',12)
        self.assertIsNone(readouts.scan(q,pages,files))
        self.assertEqual(q['plot']['series']['题设长度 cm'],[11.6])
        self.assertLessEqual(abs(q['plot']['series']['质量估读 g'][0]-107),2)
        work_repair.apply(q)
        self.assertEqual(q['repair']['parts'],[1,3])
        self.assertIn('减小绳',q['answer'])
        self.assertIn('实线网格',q['plot']['unit'])
        self.assertIn('偏大',q['answer'])
        self.assertIn('偏小',q['beforeRepair'])

    def test_subquestion_repair(self):
        for k,n,i,new in [('A',17,1,'4.6875'),('P',13,2,'60°'),('C',18,1,'518.0'),
                          ('A',18,[1,2],'−3'),('A',21,2,'−1/2'),('A',22,1,'2x+1')]:
            q,_,_=self.data(k,n)
            q.pop('workCheck',None)
            old=q['answer']
            work_repair.apply(q)
            self.assertEqual(q['repair']['parts'],i if isinstance(i,list) else [i])
            self.assertEqual(q['beforeRepair'],old)
            self.assertIn(new,q['answer'])
            if k=='C':self.assertEqual(q['workCheck']['status'],'conflict')
            saved=q['answer'];work_repair.apply(q)
            self.assertEqual(q['answer'],saved)

    def test_shifted_series_and_unreadable_parameters(self):
        q=self.data('A',18)[0]
        q['text']=q['text'].replace('4S=3a+4','5S=4a+7')
        work_repair.apply(q)
        self.assertIn('7(−4)',q['answer'])
        self.assertEqual(q['workCheck']['coverage']['matches'],2)
        q=self.data('A',21)[0]
        q['text']=q['text'].replace('1−ax','1+ax')
        self.assertIsNone(work_repair.apply(q))
        q=self.data('A',22)[0]
        work_repair.apply(q)
        self.assertEqual(q['answer'].split('(2)')[1],q['beforeRepair'].split('(2)')[1])
