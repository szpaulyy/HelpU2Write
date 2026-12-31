"""Check explicit mathematical claims against the stem. No key or paper-specific IDs."""
import math,re
from fractions import Fraction as F
from result_checks import record,with_drafts

def short(value):
    return re.sub(r'[\s_{}]','',value).rstrip('。;.')

def sequences(t,answer,parts):
    if not ('前n项和' in t and '通项公式' in t and '求数列{b}' in t):return
    equation=re.search(r'已知(\d{1,2})S_?n?=(\d{1,2})a_?n?\+(\d{1,3})\(1\)',t)
    if not equation or not re.search(r'设b_?n=\(-1\)(?:\^?\{?n|")-1\}?na_?n?,求',t):return
    u,v,c=map(int,equation.groups())
    if not c or not 1<v<=12 or u-v!=1:return
    # S(n)=a(1)+...+a(n). The second difference is verified by substitution below.
    total=weighted=0
    expected=[[],[]]
    for n in range(1,8):
        current=(c-u*total)//(u-v)
        total+=current
        weighted+=(-1)**(n-1)*n*current
        if u*total!=v*current+c or current!=c*(-v)**(n-1):return
        if weighted!=F(c*((n*(v-1)-1)*v**n+1),(v-1)**2):return
        expected[0].append(current);expected[1].append(weighted)
    # Accept only a small, bounded language. Different closed forms can agree at
    # finitely many n, so this is labelled a sample check, never a proof.
    def values(rhs):
        rhs=rhs.replace('^(n-1)','^n-1').replace('^n^-1','^n-1')
        a=re.fullmatch(r'(\d{0,4})\(?(-?\d{1,3})\)?\^n(-1)?',rhs)
        b=re.fullmatch(r'\(-1\)\^n-1n([+-]\d{1,5})',rhs)
        d=re.fullmatch(r'(\d{1,3})\(\((\d{1,2})n-1\)(\d{1,2})\^n\+1\)/(\d{1,4})',rhs)
        if a and '(' not in rhs and a[1]:return
        if d and not int(d[4]):return
        if a:return [int(a[1] or 1)*int(a[2])**(n-bool(a[3])) for n in range(1,8)]
        if b:return [(-1)**(n-1)*n+int(b[1])for n in range(1,8)]
        if d:return [F(int(d[1])*((int(d[2])*n-1)*int(d[3])**n+1),int(d[4])) for n in range(1,8)]
    records=[]
    for i,label in enumerate(('an','Tn')):
        src=short(parts.get(i+1,''))
        rhs=src.rsplit(label+'=',1)[-1] if label+'=' in src else ''
        found=values(rhs)
        series=lambda values:', '.join(map(str,values))
        records.append(record(str(i+1),series(expected[i]),[series(found)] if found else [],
            '按原式逐项反解前七项，再分别与通项和加权和公式比较。有限项检验不替代证明。',answer))
    return '前七项递推与加权前缀和',with_drafts(records,{
        '1':f'令 n=1 得 a_1={c}。相邻两式相减得 a_n=−{v}a_{{n-1}}，故 a_n={c}(−{v})^{{n-1}}。',
        '2':f'有 b_n={c}n·{v}^{{n-1}}。将前 n 项和乘 {v}，与原和错位相减并求等比和，得 T_n={c}(({v-1}n−1){v}^n+1)/{(v-1)**2}。'})

def logarithmic(t,answer,parts):
    if not re.search(r'f\(x\)=\(1-ax\)ln\(1\+x\)-x\(1\)若a=-2,求f\(x\)的极值',t):return
    if not re.search(r'\(2\)当x≥0时,f\(x\)≥0,求a的[取极]值范围',t):return
    for x in (-.75,-.1,.1,1.,5.):
        if x*(2*math.log1p(x)+x/(1+x))<=0:return
        if x>0 and (1+x/2)*math.log1p(x)<x:return
    bound=F(-1,2)
    first=short(parts.get(1,''))
    got=re.findall(r'极小值(?:为)?f\(0\)=(-?\d+(?:\.\d+)?)',first)
    tests=[record('1','0',got,'导数为 2ln(1+x)+x/(1+x)，在零点两侧由负变正。只核对极小值。',answer)]
    ans=short(parts.get(2,''))
    recognized=re.findall(r'a(≤|<|≥|>)([+-]?\d{1,5}(?:/\d{1,5}|\.\d{1,6})?)(?=$|[。;,])',ans)
    vals=[]
    for symbol,raw in recognized:
        try:vals.append(symbol+str(F(raw)))
        except (ValueError,ZeroDivisionError):return
    tests.append(record('2','≤'+str(bound),vals,'用原点右侧的二阶项约束参数，再验算边界处导数的符号。',answer))
    return '对数函数驻点与最优参数界',with_drafts(tests,{
        '2':'当 x→0⁺，f(x)/x²→−a−1/2，故 a≤−1/2。取边界时，2f′(x)=ln(1+x)−x/(1+x)，右边在 0 处为 0，导数 x/(1+x)²≥0。故 f(x)≥f(0)=0。减小 a 只会使 f(x) 不减，故 a≤−1/2。'})

def polar(t,answer,parts):
    m=re.search(r'以坐标原点为极点[.,]x轴正半轴为极轴.*?极坐标方程为ρ=ρcosθ\+([1-9])\.?\(1\)写出C的直角坐标方程',t)
    if not m:return
    c=int(m[1])
    src=short(parts.get(1,''))
    expected=f'y^2={2*c}x+{c*c}'
    claimed=[]
    if expected in src:claimed.append(expected)
    # A circle is bounded, but y is unbounded on this curve.
    elif re.fullmatch(r'x\^2\+\(y[+-]\d+\)\^2=\d+',src):claimed.append(src)
    for y in (-9,0,2,12):
        x=F(y*y-c*c,2*c)
        if x+c<0 or x*x+y*y!=(x+c)**2:return
    item=record('1',expected,claimed,'用 ρ cosθ=x 和 ρ²=x²+y² 消元，检查 x+c 非负。未核第二问的参数直线。',answer)
    return '极坐标消元与符号限制',with_drafts([item],{'1':f'由 ρ=x+{c} 和 ρ²=x²+y² 得 {expected}。此时 x≥−{c}/2，满足 ρ≥0。'})

def evaluate(t,answer,parts):
    for check in (sequences,logarithmic,polar):
        result=check(t,answer,parts)
        if result:return result
