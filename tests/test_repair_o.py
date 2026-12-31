import unittest
from unittest.mock import patch
import work_repair


STEM=('升序排列:1、3、5、7(1)极差与中位数;(2)从这4个数据中任选2个,求恰有1个数据在4以上的概率;'
      '(3)回归方程为y=-0.5x+b,年份x的平均数为2000,预测2002年,精确到0.01。')


class WorkRepair(unittest.TestCase):
    def test_recompute_and_keep_other_subparts(self):
        original='（1）极差=6；中位数=4；(2)概率=1/3。(3)成绩=3。'
        q=dict(type='work',text=STEM,answer=original,initialAnswer='prior')
        work_repair.apply(q)
        self.assertEqual(q['repair']['parts'],[2])
        self.assertEqual(q['beforeRepair'],original)
        self.assertEqual(q['initialAnswer'],'prior')
        self.assertIn('（1）极差=6；中位数=4；',q['answer'])
        self.assertTrue(q['answer'].endswith('(3)成绩=3。'))
        self.assertEqual(q['repair']['before']['status'],'conflict')
        self.assertEqual(q['workCheck']['coverage']['matches'],4)
        previous=q['answer']
        work_repair.apply(q)
        self.assertEqual(q['answer'],previous)

    def test_simultaneous_energy_and_time(self):
        stem=('水平光滑直道每间隔l=3m宽度为L2=2.4m的防滑带，静止有质量为m=2kg的物块P，'
              '另一质量为m2=4kg的物块Q，以v0=7m/s向右运动并正碰。P的速度大小为v=7m/s，'
              '动摩擦因数μ=0.5，重力加速度g=10m/s2。'
              '(1)求碰撞损失的机械能；(2)求P从运动到静止的时间。')
        q=dict(type='work',text=stem,answer='(1) 14 J\n(2)1.2s')
        work_repair.apply(q)
        self.assertEqual(q['repair']['parts'],[1,2])
        self.assertEqual(q['workCheck']['coverage']['matches'],2)

    def test_recheck_failure_blocks_rewrite(self):
        q=dict(type='work',text=STEM,answer='(1)极差=6；中位数=4；(2)概率=1/3。(3)成绩=3。')
        answer=q['answer']
        report=work_repair.work_checks.check(q)
        report['items'][2]['sectionDraft']='P=1/100。'
        with patch.object(work_repair.work_checks,'check',side_effect=[report,None]):
            work_repair.apply(q)
        self.assertEqual(q['answer'],answer)
        self.assertNotIn('repair',q)

    def test_hold_unlabeled_duplicate_untouched(self):
        for q in [
            dict(type='work',text=STEM,answer='(1) 极差=1。',hold='held'),
            dict(type='work',text=STEM,answer='概率=1/3'),
            dict(type='work',text=STEM,answer='(2)P=1/3。(2)P=1/2。'),
        ]:
            original=q['answer']
            work_repair.apply(q)
            self.assertEqual(q['answer'],original)
            self.assertNotIn('repair',q)

