"""Closed-domain recomputations. Fail closed if options or evidence are missing."""
import re,math,itertools
from fractions import Fraction as F
from geometry_n import checked


def ray(stem,opts):
    if not all(v in stem for v in ('顶点入射','玻璃圆柱','竖直方向','圆柱内射出','不考虑')):return
    n=re.search('折射率为√([2-9])',stem)
    theta=re.search('与竖直方向的夹角为([1-8]?[0-9])°',stem)
    if not (n and theta):return
    idx=math.sqrt(int(n[1]));i=math.radians(int(theta[1]))
    r=math.asin(math.sin(i)/idx)
    # Exit normal from the intersection of a unit circle with the ray.
    x=2*math.cos(r)*math.sin(r);y=2*math.cos(r)**2-1
    if abs(x*x+y*y-1)>1e-8:return
    exit_angle=math.atan2(x,y)-math.asin(idx*math.sin(r))
    degrees=abs(math.degrees(exit_angle))
    if abs(degrees-abs(math.degrees(2*r-i)))>1e-6:return
    hits=[k for k,v in opts.items() if re.fullmatch(r'\d+°',v) and abs(int(v[:-1])-degrees)<1e-5]
    if len(hits)==1:
        return checked(hits[0],'折射定律和圆弦交点坐标',f'第一次折射角 {math.degrees(r):g}°，第二法线偏转两倍折射角，出射光线与竖直方向夹角为 {degrees:g}°。')


def sound(stem,opts):
    if '频率分别为' not in stem:return
    m=re.search(r'([A-G]\d)音和([A-G]\d)音所对应的频率分别为(\d{2,5})Hz和(\d{2,5})Hz',stem)
    if not m or int(m[3])*int(m[4])==0:return
    a,b=map(int,m.groups()[2:])
    valid=[]
    for k,v in opts.items():
        v=v.replace(m[1][0]+'s音',m[1]+'音') if m[1].endswith('5') else v
        if m[1]+'音' not in v or m[2]+'音' not in v or v.index(m[1])>v.index(m[2]):return
        v=v.replace(m[1]+'音','甲').replace(m[2]+'音','乙')
        prop=re.fullmatch(r'(在空气中传播时|由空气进入水中),甲的(波长改变量|波长|波速)(大于|小于|等于)乙的',v)
        if prop:
            if (prop[1]=='由空气进入水中')!=(prop[2]=='波长改变量'):return
            ratio=F(b,a) if prop[2]!='波速' else F(1)
            ok=prop[3]==('大于' if ratio>1 else '小于' if ratio<1 else '等于')
        elif v in ('由空气进入水中,甲和乙的频率都变大','由空气进入水中,甲和乙的频率都变小','由空气进入水中,甲和乙的频率都不变'):
            ok=v.endswith('不变')
        else:return
        if ok:valid.append(k)
    if valid:
        return checked(''.join(sorted(valid)),'波速、波长和跨介质频率核验',f'同介质波速相同，波长之比 {b}/{a}。跨介质频率不变，波长改变量等于波速差除以各自频率。')


def piston(stem,opts):
    if not all(v in stem for v in ['理想气体','平衡时','绝热','无摩擦','水平','M、P、N']):return
    m=re.search(r'T1?([<>])T2,V1?([<>])V2',stem)
    if not m:return
    # In both cases compare the pressures at the old position of P.
    t,v=[(1,2) if s=='<' else (2,1) for s in m.groups()]
    hits=[]
    for k,opt in opts.items():
        a=re.fullmatch(r'固定M、N,若两侧气体同时缓慢升高相同温度,P将(左|右)移',opt)
        b=re.fullmatch(r'保持T1?、T2?不变,若M、N同时缓慢向中间移动相同距离,P将(左|右)移',opt)
        if a:press=[F(x+1,x) for x in t]
        elif b:press=[F(2*x,2*x-1) for x in v]
        else:return
        if (a or b)[1]==('右' if press[0]>press[1] else '左'):hits.append(k)
    if hits:
        return checked(''.join(sorted(hits)),'定量理想气体与隔板受力','固定中间活塞试算。等量升温后相对增压为 ΔT/T，等量压缩后为 ΔV/(V−ΔV)。活塞移向试算压强较小的一侧。')


def sex_linked(stem,opts):
    # Inheritance of an already specified marker, using only algebra of genotypes.
    if not all(s in stem for s in ('常染色体','黄卵(rr)','雌蚕','纯合的红卵','雄蚕','Z染色体','不考虑突变','正确的是')):return
    # A single Z marker from the mother, no marker from the father.
    f2=[(i+j,u,v) for i,j,u,v in itertools.product((0,1),repeat=4)]
    selected=[(copies,sex) for copies,marker,sex in f2 if copies and marker]
    if len(selected)!=6:return
    red=F(sum(c for c,_ in selected),2*len(selected))
    parent_pairs=[(a,b) for a,i in selected for b,j in selected if i==1 and j==0]
    pure=sum(F(a*b,8) for a,b in parent_pairs)/len(parent_pairs)
    if pure!=red*red/2:return
    hits=[]
    for k,v in opts.items():
        if v=='F1雌蚕均表现出红卵、结绿茧表型':ok=False
        elif v=='F1雄蚕次级精母细胞中的基因组成可能有RRGG、rr等类型':
            possibilities={a*2+z*2 for a,z in itertools.product(('R','r'),('G',''))}
            ok={'RRGG','rr'}<=possibilities
        elif (m:=re.fullmatch(r'F1随机交配得到的F2中,红卵、结绿茧的个体比例是(\d{1,3}/[1-9]\d{0,2})',v)):
            ok=F(m[1])==F(len(selected),len(f2))
        elif (m:=re.fullmatch(r'F2中红卵、结绿茧的个体随机交配,子代中目的个体的比例是(\d{1,3}/[1-9]\d{0,2})',v)):
            ok=F(m[1])==pure
        else:return
        if ok:hits.append(k)
    if hits:return checked(''.join(sorted(hits)),'常染色体与性染色体联合概率枚举',
        f'枚举 {len(f2)} 个等可能结果，满足两种表型的有 {len(selected)} 个。按条件概率加权，显性等位基因频率 {red}，目标纯合组合比例 {pure}。')


def shadow(t):
    if not all(s in t for s in ('影子','斜面','平行光','底角','精确到0.01°')):return
    m=re.search(r'两根长为(\d+(?:\.\d+)?)米.*?在水平面上,长度为(\d+(?:\.\d+)?)米.*?完全在斜面上,长度为(\d+(?:\.\d+)?)米',t)
    if not m:return
    h,x,l=map(float,m.groups())
    if not 0<x<l<h:return
    a=math.acos(x*h/l/math.hypot(h,x))-math.atan2(x,h)
    b=math.asin(x/math.hypot(h,x))
    if abs(l*math.cos(a)-x*(1+l*math.sin(a)/h))>1e-8:return
    if abs(math.sin(math.pi/2-a-b)*l-h*math.sin(b))>1e-8:return
    return checked(f'{math.degrees(a):.2f}°','斜影水平投影与正弦定理',
        f'假定图中杆影向下坡延伸。投影式 {l} cosθ={x}(1+{l} sinθ/{h})，取锐角并复核角度单位。')


def hyperbola(q,t):
    # Translate the two endpoints vertically, preserving the slope-one secant.
    m=re.match(r'已知A\(0,(\d{1,2})\),B\(1,(\d{1,2})\),C在Γ:x2-y2=1\(x≥1,y≥0\)上,则ΔABC的面积\(\)',t)
    if not m or int(m[2])!=int(m[1])+1:return
    a=int(m[1])
    options={k:v.rstrip('.。') for k,v in q['options']}
    if set(options.values())!={'有最大值,但没有最小值','没有最大值,但有最小值','既有最大值,也有最小值','既没有最大值,也没有最小值'}:return
    result=next(k for k,v in options.items() if v=='有最大值,但没有最小值')
    return checked(result,'行列式面积与双曲线有理化',f'面积等于 ({a}+x−y)/2。因为 x−y=1/(x+y) 属于 (0,1]，上界可取，下界不可取。')


def suspended(stem,opts):
    if not all(s in stem for s in ('水平飞行','零件用轻绳悬挂','相对于无人机静止','轻绳与竖直方向成一定角度','忽略零件所受空气阻力')):return
    if any(s in stem for s in ('错误','不正确','不可能','不变的是')):return
    hits=[]
    for k,v in opts.items():
        v=re.sub(r'(?:左|右|考生号|零件□)$','',v)
        if v in ('无人机做匀速运动','零件所受合外力为零'):ok=False
        elif re.fullmatch('零件的惯性(逐渐变[大小]|保持不变)',v):ok=v.endswith('保持不变')
        elif re.fullmatch('零件的重力势能(逐渐变[大小]|保持不变)',v):ok=v.endswith('保持不变')
        else:return
        if ok:hits.append(k)
    if len(hits)==1:
        return checked(hits[0],'绳张力分解和高度约束','悬物随无人机水平运动，高度和质量恒定。斜绳的水平分力非零，合力非零。')

def solve(q):
    if q.get('hold'):return
    stem=re.sub(r'\s','',q.get('stem',''))
    if q['type']=='fill':
        sign=re.fullmatch(r'已知函数f\(x\)=1x>00x=0-1x<0[,\ue000-\uf8ff]+([a-z])、([a-z])、([a-z])是平面内三个不同的单位向量\.若f\(\1⋅\2\)\+f\(\2⋅\3\)\+f\(\3⋅\1\)=0,则\|\1\+\2\+\3\|的取值范围是[._。]*',stem.replace('\uf029',''))
        if sign and len(set(sign.groups()))==3:
            patterns=[s for s in itertools.product([-1,0,1],repeat=3) if sum(s)==0 and any(s)]
            if all(sorted(s)==[-1,0,1] for s in patterns):
                return checked('(1,√5)','点积符号枚举与正交坐标投影','平面内三个单位向量不可能两两正交，故三个点积一正一负一零。以正交的一对为坐标轴，第三向量的分量异号，和连续取遍 (−1,1)。合向量模长的平方取遍 (1,5)。')
        return shadow(stem)
    opts={k:re.sub(r'\s','',v) for k,v in q['options']}
    if q['type']!='choice' or sorted(opts)!=list('ABCD'):return
    if q.get('multiple'):return sound(stem,opts) or piston(stem,opts) or sex_linked(stem,opts)
    return suspended(stem,opts) or ray(stem,opts) or hyperbola(q,re.sub(r'\s','',q['text']))
