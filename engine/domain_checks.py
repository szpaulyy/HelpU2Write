"""Independent checks on fully specified OCR transcripts, never official keys."""
from itertools import product, combinations_with_replacement
from collections import Counter
from fractions import Fraction as F
from math import radians,sin,cos,isclose,sqrt
import re

def verify(q):
    if q['type']!='choice' or [x[0] for x in q.get('options',[])]!=list('ABCD'):return
    norm=lambda s:re.sub(r'\s+','',s).translate(str.maketrans('，。；：（）×','...:()x'))
    stem=re.sub(r'^(?:\(\d+分\))?', '',norm(q['stem'])).removesuffix('()')
    opts={k:norm(v) for k,v in q['options']}
    try:
        return incline(stem,opts) or epistasis(stem,opts) or pyramid(stem,opts)
    except (ValueError,ZeroDivisionError,OverflowError):
        return

def unique(options,method,detail):
    matches=[k for k,ok in options.items() if ok]
    if len(matches)==1:return dict(choice=matches[0],method=method,detail=detail,scope='按识别到的完整题设和选项复算，原图转录待复核')

def radical(text):
    m=re.fullmatch(r'(\d{0,5})(?:[√Vv](\d{1,3}))?',text.replace('(√','√').replace('(V','V').replace(')',''))
    if not m or not any(m.groups()):raise ValueError
    return int(m[1] or 1)*sqrt(int(m[2] or 1))

def pyramid(s,opts):
    m=re.fullmatch(r'已[知如]A[,、]B[,、]C是半径为(\d{1,3})的球O的球面上的三个点[,\.]?且AC⊥BC[,\.]?AC=BC=(\d{1,3})[,\.]?则三棱锥O-ABC的体积为',s)
    if not m:return
    radius,leg=map(int,m.groups())
    if min(leg,radius)<=0 or 2*radius**2<=leg**2:return
    height2=F(radius**2)-F(leg**2,2)
    volume2=height2*F(leg**4,36)
    # Gram determinant of the three independent radius vectors.
    m=radius**2
    b=m-leg**2
    c=m-F(leg**2,2)
    if (m**3+2*b*c*c-m*(b*b+2*c*c))/36!=volume2:return
    hits={}
    for k,v in opts.items():
        a,b=v.split('/')
        if not b.isdigit() or not re.fullmatch(r'\(?[Vv√]\d+\)?',a):return
        hits[k]=isclose(radical(a)/int(b),sqrt(volume2))
    return unique(hits,'外接圆与向量行列式',f'底面积 {F(leg**2,2)}，高的平方 {height2}，体积平方 {volume2}。V 形根号按 √ 解释。')

def incline(s,opts):
    m=re.fullmatch(r'物块在轻绳的拉动下沿倾角为(\d{1,2})°的固定斜面向上匀速运动[.,]?轻绳与斜面平行[.,]?已知物块与斜面之间的动摩擦因数为([√vV0-9/.()]+)[.,]重力加速度取(\d{1,2}(?:\.\d+)?)m/s(?:²|\^?2)[.,]若轻绳能承受的最大张力为(\d{1,6})N[.,]则物块的质量最大为',s)
    if not m:return
    theta=radians(int(m[1]))
    if not 0<int(m[1])<90:return
    u=m[2]
    if '/' in u:
        a,b=u.split('/')
        if not b.isdigit():return
        mu=radical(a)/int(b)
    else:mu=float(u)
    g,t=float(m[3]),float(m[4])
    if min(g,t)<=0 or not 0<=mu<3:return
    maxm=t/(g*(sin(theta)+mu*cos(theta)))
    hits={}
    for key,o in opts.items():
        if not o.endswith('kg'):return
        mass=radical(o[:-2])
        # Work balance after raising the load through one vertical metre.
        work=t/sin(theta)-mass*g-mu*mass*g*cos(theta)/sin(theta)
        hits[key]=isclose(mass,maxm) and abs(work)<1e-6
    return unique(hits,'受力平衡与功的核对',f'由拉力上限求得 {maxm:.6g} kg；按上升一米复算总功为零。根号按 √ 解释。')

def epistasis(s,opts):
    # A→B pigment pathway with dominant suppression of A by D.
    check=re.fullmatch(r'若某哺乳动物毛色由3对位于常染色体上的[,、]?独立分配的等位基因决定[,\.]其中[,\.]A基因编码的酶可使黄色素转化为褐色素[:.;]B基因编码的酶可使该褐色素转化为黑色素[:.;]D基因的表达产物能完全抑制A基因的表达[:.;]相应的隐性等位基因a、b、d的表达产物没有上述功能[.,]若用两个纯合黄色品种的动物作为亲本进行杂交,F1均为黄色,F2中毛色表现型出现了黄:褐:黑=(\d{1,4}):(\d{1,4}):(\d{1,4})的数量比,则杂交亲本的组合是',s)
    if not check:return
    ratio=list(map(int,check.groups()))
    if min(ratio)<1:return
    target=[F(v,sum(ratio)) for v in ratio]
    def color(a,b,d):return 0 if d or not a else 2 if b else 1
    def genes(seq):
        if not re.fullmatch(r'(?:AA|aa)(?:BB|bb)(?:DD|dd)',seq):raise ValueError
        return tuple(x.isupper() for x in seq[::2])
    yellow=[a for a in product([True,False],repeat=3) if color(*a)==0]
    possible=set()
    for a,b in combinations_with_replacement(yellow,2):
        if color(*(x or y for x,y in zip(a,b)))!=0:continue
        gametes=list(product(*zip(a,b)))
        counts=Counter(color(*(x or y for x,y in zip(g,h))) for g,h in product(gametes,repeat=2))
        prob=[F(counts[i],64) for i in range(3)]
        pa,pb,pd=[1-F((2-x-y)**2,4) for x,y in zip(a,b)]
        active=pa*(1-pd)
        if prob!=[1-active,active*(1-pb),active*pb]:return
        if prob==target:possible.add(frozenset([a,b]))
    hits={}
    for key,value in opts.items():
        combos=[]
        for string in re.split(r',?或',value):
            a,b=string.split('x')
            combos.append(frozenset([genes(a),genes(b)]))
        hits[key]=set(combos)==possible and len(combos)==len(possible)
    return unique(hits,'纯合亲本枚举与显性概率分解',f'逐一排除非黄色亲本和子一代，枚举各组合 64 种等权配子配对，再按各基因座概率复算；共有 {len(possible)} 组符合。')
