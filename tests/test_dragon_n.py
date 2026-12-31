import unittest,tempfile
from pathlib import Path
import numpy as np,cv2
import orbitals,answer_quality as quality,equation_balance as eq,derived_checks as rules
import chart_reader,work_checks,result_checks as numeric,spreads,series_checks

class TestRecompute(unittest.TestCase):
    def test_order(self):
        self.assertEqual(orbitals.possibilities(1,4,1),[(5,6,7,9,11)])
        self.assertNotEqual(orbitals.possibilities(1,3,1),[(5,6,7,9,11)])
        self.assertEqual(orbitals.state(8), (0,2,6))
    def test_refraction_permutation(self):
        t='顶点入射玻璃圆柱，折射率为√2，与竖直方向的夹角为45°，圆柱内射出，不考虑反射'
        for i in range(4):
            v=['0°','30°','60°'];v.insert(i,'15°')
            self.assertEqual(rules.ray(t,dict(zip('ABCD',v)))['value'],'ABCD'[i])
        self.assertIsNone(rules.ray(t.replace('45','35'),dict(zip('ABCD',v))))
    def test_piston_reverse(self):
        t='M、P、N水平理想气体平衡时绝热无摩擦T1<T2,V1>V2'
        vals=['固定M、N,若两侧气体同时缓慢升高相同温度,P将','保持T1、T2不变,若M、N同时缓慢向中间移动相同距离,P将']
        opts=dict(zip('ABCD',[s+d+'移' for s in vals for d in '左右']))
        self.assertEqual(rules.piston(t,opts)['value'],'BC')
        self.assertEqual(rules.piston(t.replace('<','>'),opts)['value'],'AC')
        opts['A']='不可辨认'
        self.assertIsNone(rules.piston(t,opts))
    def test_ratio(self):
        q=dict(stem='三体配子两种自交四体无法存活三体变异株的比例卵子不受影响n+1”型的花粉只有约50%的受精率',
               options=[['A','2/3'],['B','3/5'],['C','5/9'],['D','1/4']])
        self.assertEqual(chart_reader.trisomy(q)['value'],'B')
        q['stem']=q['stem'].replace('50%','25%')
        self.assertEqual(chart_reader.trisomy(q)['value'],'C')
        self.assertIsNone(chart_reader.energy_curves(np.zeros((200,300),np.uint8),[]))
    def test_graph_absent(self):
        self.assertEqual(series_checks.lines(np.full((500,500),255,np.uint8),dict(top=.1,bottom=.8)),[])
    def test_neutral(self):
        self.assertEqual(eq.verify('2H₂+O₂→2H₂O'),{})
        self.assertEqual(eq.verify('H2+O2→H2O'),{'O':[2,1]})
        self.assertEqual(eq.formula('2Ca(OH)2'),dict(Ca=2,H=4,O=4))
        for bad in ('Ca(OH]2','Na+','0H','[H2','3()','5H00'):
            self.assertIsNone(eq.formula(bad))
    def test_neg_root(self):
        self.assertIsNone(work_checks.expression('-2*√3'))
    def test_function_argument(self):
        self.assertEqual(work_checks.sections('(1) f(1)=0。(2) f(2)=3'),{1:' f(1)=0。',2:' f(2)=3'})
    def test_cone(self):
        t='圆锥的顶点底面圆心AB是底面直径AB=4.(1)直线PA与底面所成角为π/3,求圆锥的侧面积'
        self.assertEqual(work_checks.check(dict(type='work',text=t,answer='(1)侧面积为8π。'))['coverage']['matches'],1)
    def test_units(self):
        for value in (r'y=5.0 \times 10^{-3} \text{m}', 'x=5mm', '偏移为0.5 cm'):
            self.assertEqual(numeric.distances(value),['1/200'])
        for invalid in ('a=100m/s²','v=0.3 m/s','t=5s','x=1*10^99 m'):
            self.assertEqual(numeric.distances(invalid),[])
    def test_stat(self):
        t='升序排列:1、3、5、7(1)极差与中位数(2)从这4个数据中任选2个,求恰有1个数据在4以上(3)回归方程为y=-0.5x+b,年份x的平均数为2000,预测2002年,精确到0.01'
        q=dict(type='work',text=t,answer='(1)极差=6秒，中位数=4秒。(2)P=2/3。(3)成绩=3秒。')
        self.assertEqual(work_checks.check(q)['coverage']['matches'],4)
        q['answer']=q['answer'].replace('极差=6','极差=5')
        self.assertEqual(work_checks.check(q)['status'],'conflict')
        q['hold']='skip'
        self.assertIsNone(work_checks.check(q))
    def test_quality(self):
        q=dict(type='work',text='问题材料'*30+'(1)求速度(2)验证',printed=7)
        self.assertEqual(quality.issue(q,q['text']),'copied-stem')
        self.assertEqual(quality.restrict(q,'(1)结果\n8：(1)下一题'),'(1)结果')
        self.assertEqual(quality.split_prompts(q),{'1':'求速度','2':'验证'})
        self.assertIsNone(quality.issue(dict(q,hold='skip'),''))
    def test_spreads(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            side=np.full((600,900),255,np.uint8)
            side[20:580,450]=0
            side[70:550:15,50:350]=0
            side[70:550:17,530:800]=0
            files={}
            for n in [1,2,3]:
                files[n]=folder/(str(n)+'.png')
                if n==3:side[110:155,100:280]=0
                cv2.imencode('.png',side)[1].tofile(files[n])
            out=spreads.split_pages(files,folder)
            self.assertEqual([item[1]['pdfPage'] for item in out],[1,1,3,3])
            self.assertIsNone(spreads.split_pages({1:files[1]},folder))
