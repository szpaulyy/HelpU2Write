"""Written-answer checks on held conditions and numerically perturbed inputs."""
import unittest

import work_checks as checks


def check(stem, answer, **edit):
    return checks.check(dict(type='work',text=stem,answer=answer,**edit))


SURVEY = (
    '随机抽查了甲、乙两校高一年级各120名学生该题的答题数据，其中甲校学生选择正确的人数为90，'
    '乙校学生选择正确的人数为60。学生之间答题相互独立，用频率估计概率。'
    '(1)求甲的频率。(2)各随机抽取1名，求X=1的概率及X的数学期望；'
    '(3)若不懂，从三个选项中随机选择一个。若懂，甲校学生选择正确的概率为100%，'
    '乙校学生选择正确的概率为80%。判断p1与p2的大小。'
)
PLATES = (
    '平行金属板，板间距为d，匀强电场大小恒为E。质量为m，电荷量为q(q>0)的金属小球，'
    '从中央O点由静止释放。碰撞前后瞬间机械能不变，碰撞后电性与极板相同，'
    '所带电荷量的绝对值不变。不计微粒重力。'
    '(1)第一次到达下极板所需时间；(2)第一次从上极板回到O点时的动量大小。'
)
RAIL = (
    '长度均为s的导轨，两者平行且相距l，导轨单位长度的电阻均为r，M、P连线连接一阻值为3sr的电阻。'
    '电阻不计的金属杆，与导轨始终垂直，在垂直于桌面的磁场内，磁感应强度大小为B，'
    '速度大小为v，零时刻金属杆位于M、P连线处。'
    '(1)金属杆在导轨上运动时，回路的感应电动势；'
    '(2)与M、P连线相距d时，回路的热功率；(3)求最大路程。'
)
SLOPE = (
    '倾角为θ的斜面固定有半圆挡板与直挡板，a为直挡板下端点，bd为半圆挡板直径且沿水平方向，'
    '两挡板相切于b点。不计一切摩擦，重力加速度大小为g。'
    '(1)求小球甲从a点沿直线运动到b点过程中的加速度大小；(2)求达到最高点的速率。'
)
HESS = (
    '方程为HCOOH(g)===CO(g)+H2O(g)ΔH1=+28.5kJ/mol，'
    'HCOOH(g)===CO2(g)+H2(g)ΔH2=-13.7kJ/mol；'
    '(1)反应CO(g)+H2O(g)===CO2(g)+H2(g)的ΔH=多少；(2)求平衡常数。'
)
MASS = (
    '(1)说明原理；(2)晶体可能同时含有NaHCO3和Na2CO3·10H2O。称取0.84g晾干后的白色晶体，'
    '加热至恒重，将产生的气体依次通过足量的无水CaCl2和NaOH溶液，'
    'NaOH溶液增重0.11g，则白色晶体中NaHCO3的质量分数为。'
)


class WrittenAnswerChecks(unittest.TestCase):
    def test_survey_rederives_bernoulli_and_all_probability(self):
        source='(1)75%；(2)P(X=1)=0.50，E(X)=1.25；(3)p2<p1。'
        result=check(SURVEY,source)
        self.assertEqual(result['status'],'complete-result-match')
        self.assertTrue(result['partial'])
        self.assertEqual(result['coverage']['matches'],4)
        wrong=check(SURVEY.replace('人数为90','人数为84'),source)
        self.assertEqual(wrong['status'],'conflict')
        self.assertIsNone(check(SURVEY.replace('答题相互独立','答题可能有关联'),source))

    def test_plate_three_legs_and_equivalent_radical(self):
        success=check(PLATES,r'(1)t=\sqrt{\frac{md}{qE}}；(2)p=√(4dEmq)')
        self.assertEqual(success['status'],'complete-result-match')
        result=check(PLATES,'(1)t=√(d*m/(E*q))；(2)p=√(4dEmq)')
        self.assertEqual(result['status'],'complete-result-match')
        wrong=check(PLATES,'(1)t=√(d/(E*q*m))；(2)p=√(dEmq)')
        self.assertEqual([row['status'] for row in wrong['items']],['conflict','conflict'])
        self.assertIsNone(check(PLATES.replace('机械能不变','机械能减半'),''))

    def test_rail_override_resistance_and_uncovered_long_answer(self):
        answer='E=Blv；P=(B*l*v)^2/(r*(3s+2d))；未解第三问'
        result=check(RAIL,answer)
        self.assertEqual(result['status'],'incomplete')
        self.assertEqual(result['coverage']['matches'],2)
        self.assertFalse(result['coverage']['allResults'])
        wrong=check(RAIL.replace('3sr','4sr'),answer)
        self.assertEqual(wrong['items'][1]['status'],'conflict')

    def test_tangent_direction_requires_horizontal_diameter(self):
        self.assertEqual(check(SLOPE,'a=g sin(θ)')['items'][0]['status'],'match')
        self.assertIsNone(check(SLOPE.replace('沿水平方向','沿坡度方向'),''))

    def test_hess_subtracts_and_handles_swapped_direction(self):
        correct=check(HESS,'(1)ΔH=-42.2 kJ/mol；(2)没算出')
        self.assertEqual(correct['items'][0]['status'],'match')
        swapped=HESS.replace('反应CO(g)+H2O(g)===CO2(g)+H2(g)','反应CO2(g)+H2(g)===CO(g)+H2O(g)')
        self.assertEqual(check(swapped,'(1)-42.2；(2)略')['items'][0]['status'],'conflict')
        self.assertEqual(check(swapped,'(1)42.2；(2)略')['items'][0]['status'],'match')

    def test_mass_uses_complete_sample_and_capture_chain(self):
        self.assertEqual(check(MASS,'(1)略；(2)50%')['items'][0]['status'],'match')
        self.assertEqual(check(MASS,'(1)略；(2)质量分数=5e-1')['items'][0]['status'],'match')
        self.assertIsNone(check(MASS.replace('0.11g','0.99g'),''))
        self.assertIsNone(check(MASS.replace('通过足量','通过少量'),''))

    def test_withheld_and_unsafe_expression(self):
        self.assertIsNone(check(PLATES,'',hold='仅保留题号'))
        self.assertIsNone(check('其他未支持的题目','E=Blv'))
        self.assertIsNone(checks.expression("__import__('os').system('exit')"))
        self.assertIsNone(checks.expression('(2^8)^9'))
        self.assertIsNone(checks.expression('sqrt(-1)'))
        self.assertEqual(check(PLATES,'')['items'][0]['status'],'missing')


if __name__=='__main__':
    unittest.main()

