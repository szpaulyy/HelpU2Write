"""Conservative result-level checks for supported written-response problems."""
import ast
from fractions import Fraction
import re
import unicodedata


_SUPERSCRIPT = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁻', '0123456789-')
_SYMBOLS = 'qEmdBlvrsgS'
_ONE = {(): Fraction(1)}


def polynomial_sum(left, right, sign=1):
    result = left.copy()
    for term, coefficient in right.items():
        result[term] = result.get(term, 0) + sign*coefficient
    return {term: coefficient for term,coefficient in result.items() if coefficient}


def polynomial_product(left, right):
    if len(left)*len(right) > 256:
        raise ValueError('Too many terms')
    result = {}
    for a,x in left.items():
        for b,y in right.items():
            term = tuple(sorted(a+b))
            coefficient = result.get(term,0)+x*y
            if len(term)>120 or coefficient.numerator.bit_length()+coefficient.denominator.bit_length()>2048:
                raise ValueError('Expression exceeds arithmetic bounds')
            result[term] = coefficient
    return {term: coefficient for term,coefficient in result.items() if coefficient}


class Formula:
    """Small rational functions, optionally the positive square root of one."""
    def __init__(self, numerator, denominator=_ONE, radical=False):
        if not denominator:
            raise ValueError('Zero denominator')
        self.numerator = numerator
        self.denominator = denominator
        self.radical = radical

    @classmethod
    def constant(cls, value):
        return cls({():Fraction(value)} if value else {})

    def square(self):
        if self.radical:
            return Formula(self.numerator,self.denominator)
        return self.product(self)

    def root(self):
        if self.radical or any(v<0 for v in (*self.numerator.values(),*self.denominator.values())):
            raise ValueError('Radical sign is unknown')
        return Formula(self.numerator,self.denominator,True)

    def product(self, other, divide=False):
        if self.radical or other.radical:
            for term in (self,other):
                if not term.radical and any(v<0 for v in (*term.numerator.values(),*term.denominator.values())):
                    raise ValueError('Cannot discard a negative sign by squaring')
            return self.square().product(other.square(),divide).root()
        u,v = (other.denominator,other.numerator) if divide else (other.numerator,other.denominator)
        return Formula(polynomial_product(self.numerator,u),polynomial_product(self.denominator,v))

    def sum(self, other, subtract=False):
        if self.radical or other.radical:
            raise ValueError('Radical sum unsupported')
        a = polynomial_product(self.numerator,other.denominator)
        b = polynomial_product(other.numerator,self.denominator)
        return Formula(polynomial_sum(a,b,-1 if subtract else 1),polynomial_product(self.denominator,other.denominator))

    def constant_value(self):
        if self.radical or any(term for term in (*self.numerator,*self.denominator)):
            return None
        return self.numerator.get((),0)/self.denominator[()]

    def equals(self, other):
        if self.radical != other.radical:
            plain = other if self.radical else self
            if any(v<0 for v in (*plain.numerator.values(),*plain.denominator.values())):
                raise ValueError('Sign ambiguous')
            return self.square().equals(other.square())
        return (polynomial_product(self.numerator,other.denominator)
                == polynomial_product(other.numerator,self.denominator))


def normalized(value):
    value = re.sub(r'[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+', lambda m: '^' + m[0].translate(_SUPERSCRIPT), value)
    return unicodedata.normalize('NFKC', value).translate(str.maketrans('−×·÷', '-**/'))


def expression(raw):
    """Parse a bounded arithmetic expression. Names are fixed by the problem."""
    source = normalized(raw).strip()
    if len(source) > 96:
        return None
    source = source.replace(r'\theta','θ')
    for _ in range(4):
        previous = source
        source = re.sub(r'\\(?:d?frac|tfrac)\{([^{}]+)\}\{([^{}]+)\}',r'((\1)/(\2))',source)
        source = re.sub(r'\\sqrt\{([^{}]+)\}',r'sqrt(\1)',source)
        if previous==source:
            break
    source = re.sub(r'(?:\\)?sin\s*(?:\(\s*θ\s*\)|θ)', 'S',source)
    source = source.replace(r'\times', '*').replace(r'\cdot', '*').replace('^', '**')
    source = re.sub(r'(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)[eE]([+-]\d{1,2})(?![A-Za-z0-9.])',
                    r'(\1*10**(\2))',source)
    source = re.sub(r'√\s*([0-9]+|[A-Za-z])', r'sqrt(\1)', source)
    source = source.replace('√(', 'sqrt(')
    source = re.sub(r'\s+', '', source)
    percentage = source.endswith('%')
    if percentage:
        source = source[:-1]
    source = re.sub(r'sqrt|[A-Za-z]', lambda m: ' ' + m[0] + (' ' if m[0] != 'sqrt' else ''), source)
    source = re.sub(r'\s+', ' ', source).strip()
    source = re.sub(r'(?<=[0-9A-Za-z)]) (?=[A-Za-z0-9(])', '*', source)
    source = re.sub(r'(?<=[0-9)])(?=[(])|(?<=\))(?=[0-9])', '*', source)
    source = re.sub(r'\b([qEmdBlvrsgS])(?=\()', r'\1*', source)
    if not source or not re.fullmatch(r'[A-Za-z0-9. +*/()-]+', source):
        return None

    def convert(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if not (-1000000 <= node.value <= 1000000):
                raise ValueError()
            return Formula.constant(Fraction(str(node.value)))
        if isinstance(node, ast.Name) and node.id in _SYMBOLS:
            return Formula({(node.id,):Fraction(1)})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'sqrt':
            if len(node.args) == 1 and not node.keywords:
                return convert(node.args[0]).root()
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = convert(node.operand)
            return Formula.constant(0).sum(value,True) if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = convert(node.left), convert(node.right)
            if isinstance(node.op, ast.Add):
                return left.sum(right)
            if isinstance(node.op, ast.Sub):
                return left.sum(right,True)
            if isinstance(node.op, ast.Mult):
                return left.product(right)
            if isinstance(node.op, ast.Div):
                return left.product(right,True)
            if isinstance(node.op, ast.Pow):
                exponent = right.constant_value()
                if exponent is not None and exponent.denominator==1 and abs(exponent)<=8:
                    value = Formula.constant(1)
                    for _ in range(abs(int(exponent))):
                        value = value.product(left,exponent<0)
                    return value
        raise ValueError()

    try:
        tree = ast.parse(source, mode='eval')
        if len(list(ast.walk(tree))) > 96:
            return None
        value = convert(tree.body)
        return value.product(Formula.constant(100),True) if percentage else value
    except (ValueError, SyntaxError, ArithmeticError, RecursionError):
        return None


def sections(answer):
    markers = list(re.finditer(r'(?<![a-zA-Z0-9_])\(([1-9])\)|(?m:^[ \t]*([1-9])[.、]\s*)', answer))
    numbers = [int(m[1] or m[2]) for m in markers]
    if len(numbers)!=len(set(numbers)):
        return {}
    return {int(m[1] or m[2]): answer[m.end():markers[i+1].start() if i+1 < len(markers) else None]
            for i, m in enumerate(markers)}


def claims(text, label):
    # Restrict the extraction to explicit equalities and the final value
    # in each equality chain, including chains with intermediate steps.
    results = []
    for match in re.finditer('(?:'+label+')'+r'\s*=\s*([0-9A-Za-z√θ⁰¹²³⁴⁵⁶⁷⁸⁹⁻\\{}().%+*/^= \t-]+)', text):
        raw = match[1].rstrip('. ').rsplit('=', 1)[-1].strip()
        if expression(raw) is not None:
            results.append(raw)
    return results


def comparison(answer, part, target, raw_values, evidence):
    target_value = expression(str(target))
    tested = []
    for raw in raw_values:
        value = expression(raw)
        if value is None:
            continue
        try:
            tested.append((raw,value.equals(target_value)))
        except ValueError:
            continue
    return dict(part=part, expected=str(target), claimed=[raw for raw, _ in tested],
                status=('conflict' if any(not matches for _,matches in tested)
                        else 'match' if tested else 'unreadable' if answer else 'missing'),
                evidence=evidence)


def simple_answer(text, label):
    return claims(text, label) + ([text.strip().rstrip('。.;')] if expression(text.strip().rstrip('。.;')) is not None else [])


def survey(stem, answer, split):
    pattern = (r'随机抽查了甲、乙两校[^。.;]{0,32}各(\d{1,4})名学生该题的答题数据[,，]其中甲\s*校'
               r'学生选择正确的人数为(\d{1,4})[,，]乙校学生选择正确的人数为(\d{1,4})')
    data = re.search(pattern, stem)
    if not data or not all(s in stem for s in ('答题相互独立', '用频率估计概率', '各随机抽取1名', 'X=1的概率', '数学期望')):
        return
    n,a,b = map(int, data.groups())
    if not n or max(a,b) > n:
        return
    p, r = Fraction(a,n), Fraction(b,n)
    observed = p*(1-r)+(1-p)*r
    # Independent enumeration of the sum of two Bernoulli draws.
    histogram = [(1-p)*(1-r), observed, p*r]
    if sum(histogram) != 1 or observed + 2*histogram[2] != p+r:
        return
    result = [
        comparison(answer,'1',p,simple_answer(split.get(1,answer),r'(?<![A-Za-z0-9])(?:[pP]|概率)'),
                   f'甲校频率为 {a}/{n}。'),
        comparison(answer,'2a',observed,claims(split.get(2,answer),r'(?i:P\s*\(\s*X\s*=\s*1\s*\))'),
                   f'一人正确分为甲对乙错和甲错乙对，两种概率之和为 {observed}。'),
        comparison(answer,'2b',p+r,claims(split.get(2,answer),r'(?i:E\s*\(\s*X\s*\))'),
                   f'按期望线性性相加得 {p+r}，亦可由分布 {histogram} 加权求和。')]
    assumption = re.search(r'甲校学生选择正确的概率为(\d{1,3})%[,，]乙校学生选择正确的概率为(\d{1,3})%',stem)
    ask = re.search(r'判断(?:p1|1p)与(?:p2|2p)的大小',stem)
    count_text = re.search(r'([二三四五2-5])个选项中随机选择一个',stem)
    if assumption and ask and count_text:
        label = count_text[1]
        count = int(label) if label.isdigit() else '一二三四五'.index(label)+1
        guess = Fraction(1,count)
        pa,pb = [Fraction(int(v),100) for v in assumption.groups()]
        if guess < min(pa,pb) <= max(pa,pb) <= 1:
            mastery_a,mastery_b = (p-guess)/(pa-guess), (r-guess)/(pb-guess)
            if 0 <= min(mastery_a,mastery_b) <= max(mastery_a,mastery_b) <= 1:
                expected = '=' if mastery_a==mastery_b else '<' if mastery_a<mastery_b else '>'
                seen = []
                for m in re.finditer(r'p\s*([12])\s*([<>=])\s*p\s*([12])',split.get(3,answer),re.I):
                    if m[1] != m[3]:
                        seen.append(m[2] if m[1]=='1' else m[2].translate(str.maketrans('<>','><')))
                result.append(dict(part='3',expected='p1'+expected+'p2',claimed=seen,
                    status='conflict' if any(c!=expected for c in seen) else 'match' if seen else 'unreadable' if answer else 'missing',
                    evidence=f'按全概率公式反解，两校掌握概率分别是 {mastery_a} 和 {mastery_b}。'))
    return '伯努利分布枚举与全概率公式回代', result


def electric_plates(stem, answer, split):
    conditions = ('平行金属板','板间距为d','匀强电场大小恒为E','质量为m','电荷量为q(q>0)',
                  '中央O点由静止释放','碰撞前后瞬间机械能不变','碰撞后电性与极板相同',
                  '所带电荷量的绝对值不变','不计微粒重力','第一次到达下极板所需时间',
                  '第一次从上极板回到O点时的动量大小')
    if not all(phrase in stem for phrase in conditions) or re.search('磁场|阻力|漏电|反弹后静止',stem):
        return
    time = 'sqrt(md/(qE))'
    momentum = '2sqrt(mqEd)'
    # Sequential energy check across all legs.
    if not expression(momentum).square().equals(expression('m^2*2*(qE/m)*(d/2+d+d/2)')):
        return
    return '分程动能与匀加速运动复算', [
        comparison(answer,'1',time,simple_answer(split.get(1,answer),r'(?<![A-Za-z])t(?:_?[1-9])?'),
                   '首段从中心下行 d/2，匀加速，代入 d/2=(qE/m)t²/2。'),
        comparison(answer,'2',momentum,simple_answer(split.get(2,answer),r'(?<![a-zA-Z])p(?:_?[1-9])?'),
                   '碰撞不损失机械能。电场力随电荷电性反向，在三段中均做正功，累计路长 2d。')]


def rail(stem, answer, split):
    conditions = ('长度均为s','单位长度的电阻均为r','两者平行且相距l','金属杆在导轨上运动时,回路的感应电动势',
                  '与M、P连线相距d时,回路的热功率','导轨始终垂直','电阻不计的金属杆',
                  '金属杆位于M、P连线处','磁感应强度大小为B','速度大小为v','垂直于桌面')
    coefficient = re.search(r'连接一阻值为([1-9]?)sr的电阻',stem)
    if not coefficient or not all(phrase in stem for phrase in conditions) or re.search('并联|变化磁场|垂直于桌面向上的分量',stem):
        return
    resistance = (coefficient[1] or '1')+'sr+2dr'
    voltage = 'Blv'
    power = f'(Blv)^2/({resistance})'
    if not expression(power).equals(expression(f'(Blv/({resistance}))^2*({resistance})')):
        return
    return '磁通变化率与串联回路功率复算', [
        comparison(answer,'1',voltage,simple_answer(split.get(1,answer),r'(?<![A-Za-z])(?:E|ε|ℰ)'), 
                   '面积变化率为 lv，法向磁场恒为 B，电动势为 Blv。'),
        comparison(answer,'2',power,simple_answer(split.get(2,answer),r'(?<![A-Za-z])P'),
                   f'两根导轨各有一段 d 参与，串联总阻为 {resistance}。用电流回代焦耳热功率。')]


def slope_tangent(stem, answer, split):
    stem = stem.replace('\uf071','θ')
    conditions = ('倾角为θ的斜面','半圆挡板','直挡板','a为直挡板下端点','bd为半圆挡板直径且沿水平方向',
                  '两挡板相切于b点','不计一切摩擦','重力加速度大小为g')
    if not all(s in stem for s in conditions) or re.search('阻力|磁场|另有外力',stem):
        return
    question = re.search(r'\(([1-9])\)求小球甲从a点沿直线运动到b点过程中的加速度大小',stem)
    if not question:
        return
    part = int(question[1])
    return '相切几何与重力分解', [
        comparison(answer,str(part),'g sinθ',simple_answer(split.get(part,answer),r'(?<![A-Za-z])a'),
                   '直线挡板垂直于斜面内的水平直径，指向斜面最大坡度方向。法向支持力没有切向分量，沿挡板的重力分量大小为 mg sinθ。')]


def hess(stem, answer, split):
    equation = r'HCOOH\(g\)=+(CO\(g\)\+H2O\(g\)|CO2\(g\)\+H2\(g\))ΔH[12]=([+-]?\d{1,3}(?:\.\d{1,5})?)kJ'
    enthalpy = {product:Fraction(value) for product,value in re.findall(equation,stem)}
    wanted = re.search(r'\(([1-9])\)反应(CO\(g\)\+H2O\(g\)|CO2\(g\)\+H2\(g\))=+'
                       r'(CO\(g\)\+H2O\(g\)|CO2\(g\)\+H2\(g\))的ΔH=',stem)
    if len(enthalpy)!=2 or not wanted or wanted[2]==wanted[3]:
        return
    value = enthalpy[wanted[3]]-enthalpy[wanted[2]]
    if enthalpy[wanted[2]] + value != enthalpy[wanted[3]]:
        return
    part = int(wanted[1])
    response = re.sub(r'(?<=\d)\s*kJ\S*','',split.get(part,answer),flags=re.I)
    return '反应相减与焓变回代', [
        comparison(answer,str(part),value,simple_answer(response,r'ΔH'),
                   f'将第一组物质对应的甲酸分解反向，与另一反应相加，甲酸抵消。'
                   f'合并焓变是 {enthalpy[wanted[3]]}−({enthalpy[wanted[2]]}) kJ/mol。')]


def bicarbonate_mass(stem, answer, split):
    pattern = (r'晶体可能同时含有NaHCO3和Na2CO3\*10H2O。称取(\d{1,3}(?:\.\d{1,5})?)g'
               r'晾干后的白色晶体,加热至恒重,将产生的气体依次通过足量的无水CaCl2和NaOH溶液,'
               r'NaOH溶液增重(\d{1,3}(?:\.\d{1,5})?)g,则白色晶体中NaHCO3的质量分数为')
    m = re.search(pattern,stem)
    if not m:
        return
    markers = list(re.finditer(r'\(([1-9])\)',stem[:m.start()]))
    if not markers:
        return
    part = int(markers[-1][1])
    sample, carbon_dioxide = map(Fraction,m.groups())
    if min(sample,carbon_dioxide)<=0:
        return
    bicarbonate = 2*(23+1+12+3*16)*carbon_dioxide/(12+2*16)
    if bicarbonate>sample:
        return
    value = bicarbonate/sample
    if (value*sample/84)/2*44!=carbon_dioxide:
        return
    response = split.get(part,answer)
    subpart = re.search(r'(?:^|[^A-Za-z])ii[.、]\s*(.+)$',response,re.I|re.S)
    candidate = simple_answer(subpart[1] if subpart else response,r'质量分数|(?<![a-zA-Z])w')
    evidence = [
        comparison(answer,str(part)+'b',value,candidate,
                   f'前级吸水，NaOH 增重对应 CO₂。2 mol NaHCO₃ 释放 1 mol CO₂，'
                   f'反算 NaHCO₃ 为 {bicarbonate} g，再除以样品质量 {sample} g。')]
    return '热分解化学计量与质量回代', evidence


def check(q):
    """Return question-side evidence and the status of comparable final values."""
    if q.get('type')!='work' or q.get('hold'):
        return None
    text = q.get('text') or q.get('stem') or ''
    if not text or len(text)>10000:
        return None
    stem = normalized(text)
    stem = re.sub(r'\s+','',stem)
    raw = q.get('answer') or ''
    if '化学方程式' in stem:
        raw = re.sub('[①-⑨]', '；', raw)
    answer = normalized(raw)
    split = sections(answer)
    from result_checks import evaluate
    import step_checks
    def measured(t,a,parts):
        import field_p,math_p,physics_p,bio_p,chem_work_p
        plot=q.get('plot')
        return (step_checks.rubber(t,a,parts,plot) or field_p.evaluate(t,a,parts,plot)
                or math_p.evaluate(t,a,parts) or physics_p.evaluate(t,a,parts,plot)
                or bio_p.evaluate(t,a,parts,plot) or chem_work_p.evaluate(t,a,parts,plot))
    for rule in (survey,electric_plates,rail,slope_tangent,hess,bicarbonate_mass,measured,evaluate):
        output = rule(stem,answer,split)
        if output:
            break
    else:
        return None
    method, items = output
    parts = set(re.findall(r'\(([1-9])\)', stem))
    covered = {item['part'][0] for item in items}
    all_results = bool(parts) and parts==covered and not any('式' in x['part'] for x in items)
    conflict = any(item['status']=='conflict' for item in items)
    matched = sum(item['status']=='match' for item in items)
    status = ('conflict' if conflict else 'complete-result-match' if all_results and matched==len(items)
              else 'incomplete')
    scope = '逐项比较可识别的最终结果。证明、推导和未列出的子问仍需审核。'
    labels={'conflict':'冲突','match':'相符','unreadable':'未提取到可比较结果','missing':'未作答'}
    details=[]
    for item in items:
        claimed = '、'.join(item['claimed'])
        observed = f'。作答为 {claimed}' if claimed else ''
        details.append(f"第 {item['part']} 项{labels[item['status']]}。预期 {item['expected']}{observed}。{item['evidence']}")
    return dict(method=method,detail='\n'.join(details),
                scope=scope,status=status,partial=True,items=items,
                coverage=dict(parts=len(parts),coveredParts=len(covered),checks=len(items),matches=matched,
                              allResults=all_results))

