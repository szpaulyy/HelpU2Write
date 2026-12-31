"""Small, bounded verifiers for algebra, probability and geometry."""
import re, math
from fractions import Fraction as F
from itertools import permutations
from geometry_n import checked
from math_r import normal,select

def all_options(q,predicate,method,detail):
    found={}
    for label,text in q.get('options',[]):
        v=predicate(normal(text))
        if v is None:return
        found[label]=v
    if set(found)!=set('ABCD') or len(q['options'])!=4:return
    key=''.join(k for k in 'ABCD' if found[k])
    if key and (q.get('multiple') or len(key)==1):return checked(key,method,detail)

def algebra(q,t):
    m=re.fullmatch(r'已知(?:1\|)?向量a=\((-?\d{1,4}),(-?\d{1,4})\),b=\((-?\d{1,4}),x\),若b⊥\(b-(\d{1,4})a\),则x=',t)
    if m:
        u,v,h,k=map(int,m.groups())
        def test(opt):
            if re.fullmatch(r'-?\d{1,6}',opt):
                x=int(opt);return h*(h-k*u)+x*(x-k*v)==0
        return all_options(q,test,'向量点积回代',f'把各选项代入 {h}×({h}−{k}×{u})+x(x−{k}×{v})，检验点积是否为零。')
    m=re.fullmatch(r'已[知l]cos\(α\+β\)=m,tan[αa]tanβ=(-?\d{1,3}),则cos\(α-β\)=',t)
    if m and int(m[1])!=1:
        k=int(m[1]);ratio=F(1+k,1-k)
        if ratio.denominator==1 and abs(ratio)>1:
            return select(q,lambda x:x==str(ratio)+'m','和差角消元',f'两式除以 cosα cosβ，得系数分别为 1−({k}) 与 1+({k})，两式之比为 {ratio}。')
    m=re.fullmatch(r'已知函数f\(x\)的定义域为R,f\(x\)>f\(x-1\)\+f\(x-2\),且当x<3时,f\(x\)=x,则下列结论中一定正确的是',t)
    if m:
        def test(opt):
            claim=re.fullmatch(r'f\((\d{1,3})\)([<>])(\d{1,12})',opt)
            if not claim or int(claim[1])<3:return
            a,b=1,2
            for i in range(3,int(claim[1])+1):a,b=b,a+b
            return claim[2]=='>' and b>=int(claim[3])
        return all_options(q,test,'递推下界与反例','从 1、2 逐项相加得到严格下界。每次可加任意小的正量逼近下界，也可加任意大的量排除上界。')
    m=re.fullmatch(r'已知圆柱和圆锥的底面半径相等,侧面积相等,且它们的高均为√(\d{1,4}),则圆锥的体积为',t)
    if m:
        d=int(m[1])
        if d:
            def test(opt):
                v=re.fullmatch(r'(\d{1,5})√(\d{1,5})π[}$]*',opt)
                return v and int(v[1])**2*int(v[2])==d**3
            return select(q,test,'侧面积等式与勾股定理',f'圆锥母线为高的两倍，故底半径平方为 {3*d}。体积为 {d}√{d}π。')

def cards(t):
    if not all(x in t for x in ('各有四张卡片','四轮比赛','随机','数字大的人得1分','数字小的人得0分','弃置','不能使用')):return
    groups=re.findall(r'分别标有数字(\d{1,3}(?:,\d{1,3}){3})',t)
    end=re.search(r'甲的总得分(不小于|大于|等于|小于|不大于)(\d)的概率',t)
    if len(groups)!=2 or not end:return
    a,b=([int(v) for v in group.split(',')] for group in groups)
    if set(a)&set(b):return
    import operator
    compare={'不小于':operator.ge,'大于':operator.gt,'等于':operator.eq,'小于':operator.lt,'不大于':operator.le}[end[1]]
    hits=sum(compare(sum(x>y for x,y in zip(a,seq)),int(end[2])) for seq in permutations(b))
    return checked(str(F(hits,math.factorial(len(b)))),'无放回排列计数',f'固定甲的顺序，枚举乙的 24 种等可能排列，逐轮计分，其中 {hits} 种满足要求。')

def chord(t):
    if not (t.startswith('设双曲线C:') and '左右焦点' in t and '平行于y轴' in t and '离心率' in t):return
    m=re.search(r'过F[₂2]?,?作平行于y轴的直.{0,12}线交C于A、B两点,若\|F[₁1]?A\|=(\d{1,4}),\|AB\|=(\d{1,4}),则C的离心率为',t)
    if not m:return
    far=int(m[1]);half=F(int(m[2]),2)
    if not 0<half<far:return
    a=(far-half)/2
    c2=(far**2-half**2)/4
    if c2!=a*a+a*half:return
    e2=c2/(a*a)
    num,den=math.isqrt(e2.numerator),math.isqrt(e2.denominator)
    if num*num==e2.numerator and den*den==e2.denominator:
        return checked(str(F(num,den)),'焦点弦与距离差',f'半弦长 {half}，另一焦距为 {far}，由距离差求 a={a}，由直角三角形得 c²={c2}，并检验半弦长等于 b²/a。')

def solve(q,gray,page):
    if q.get('hold'):return
    t=normal(q.get('stem',''))
    if q['type']=='choice' and q.get('multiple'):return cubic(q,t)
    if q['type']=='choice':
        if '圆柱和圆锥' in t:
            opts=radical_choices(q,gray,page)
            if opts:q=dict(q,options=opts)
        return algebra(q,t) or power_set(q,t,gray)
    if q['type']=='fill':return cards(t) or chord(t)


def radical_choices(q,gray,page):
    if gray is None or len(q.get('parts',[]))!=1:return
    import cv2
    from recover_p import read_digits
    part=q['parts'][0]
    h,w=gray.shape
    out=[]
    for r in page['lines']:
        if not part['top']<r['y']<part['bottom']:continue
        for item in r.get('items',[]):
            m=re.match(r'([A-D])\.(\d)√.*π',normal(item['text']))
            if not m:continue
            top=int((item['y']-item['h'])*h);bot=int((item['y']+item['h'])*h)
            roi=gray[top:bot,int(item['x0']*w):int(item['x1']*w)]
            if not roi.size:return
            boxes=cv2.connectedComponentsWithStats((roi<150).astype('uint8'))[2][1:]
            roots=[(x,y,u,v)for x,y,u,v,_ in boxes if .72<u/v<1.4 and v>.36*len(roi) and u>.20*roi.shape[1]]
            if len(roots)!=1:return
            a,b,c,d=roots[0]
            digits=[(x,read_digits(roi[y:y+v,x:x+u])) for x,y,u,v,_ in boxes
                    if .48*d<v<.83*d and .18*c<u<.55*c and a-.6*c<x<a+.84*c]
            digits.sort()
            if len(digits)!=2 or not digits[0][0]<a<digits[1][0] or digits[0][1]!=m[2] or not digits[1][1]:return
            out.append([m[1],m[2]+'√'+digits[1][1]+'π'])
    if sorted(k for k,_ in out)==list('ABCD'):return out

def cubic(q,t):
    m=re.fullmatch(r'设函数f\(x\)=\(x-(\d{1,3})\)\^?2\(x-(\d{1,3})\),则',t)
    if not m or not q.get('multiple'):return
    a,b=map(int,m.groups())
    if a>=b:return
    v=F(2*b+a,3)
    def f(x):return (x-a)**2*(x-b)
    def judge(s):
        hit=re.fullmatch(r'x=(\d+)是f\(x\)的极(小|大)值点',s)
        if hit:return int(hit[1])==(v if hit[2]=='小' else a)
        hit=re.fullmatch(r'当(-?\d{1,3})<x<(-?\d{1,3})时,(.*)',s)
        if not hit:return
        l,r=int(hit[1]),int(hit[2])
        if l>=r:return
        mid=F(l+r,2)
        # For strict inequalities use a concrete counterexample or a proof by monotonicity.
        test=re.fullmatch(r'f\(x\)([<>])f\(x\^?2\)',hit[3])
        if test:
            if (f(mid)-f(mid**2))*(1 if test[1]=='>' else -1)<=0:return False
            if 0<=l<r<=min(a,1):return test[1]=='>'
        test=re.fullmatch(r'(-?\d{1,5})<f\((\d{1,3})x-(\d{1,3})\)<(-?\d{1,5})',hit[3])
        if test:
            low,k,c,high=map(int,test.groups())
            if not k:return
            left,right=k*l-c,k*r-c
            if any(not low<f(x)<high for x in (a,v) if left<x<right):return False
            return all(low<=f(x)<=high for x in (left,right))
        test=re.fullmatch(r'f\((\d+)-x\)([<>])f\(x\)',hit[3])
        if test and int(test[1])==2*a:
            # f(2a-x)−f(x) = 2(a-x)^3.
            return r<=a if test[2]=='>' else l>=a
    return all_options(q,judge,'导数与开区间端点','导数的零点为 '+str(a)+' 和 '+str(v)+'。逐项检查内部极值与端点，反射差化为 2(a−x)³。')


def power_set(q,t,gray):
    import cv2,numpy as np
    from recover_p import stretch,numeral_templates,read_digits
    m=re.fullmatch(r'已知集合A=\{x\|(-?\d)<x<(\d)\},B=\{([-0-9,.]+)\},则[A1]∩B=',t)
    if not m or gray is None or len(q.get('parts',()))!=1:return
    s=q['parts'][0];h,w=gray.shape
    roi=gray[round(h*s['top']):round(h*s['bottom']),:]
    if not roi.size:return
    hits=[]
    comps=cv2.connectedComponentsWithStats((roi<150).astype('uint8'))[2][1:]
    for x,y,u,v,z in comps:
        if not 9<=v<=22 or not .32<u/v<.84:continue
        def level(a,b,c,d):
            return .94*v<d<1.42*v and .4*v<b+d-y-v<1.35*v
        before=[a for a,b,c,d,_ in comps if level(a,b,c,d) and .05*v<x-a-c<.85*v]
        after=[a for a,b,c,d,_ in comps if level(a,b,c,d) and .18*v<a-x-u<1.5*v]
        if len(before)!=1 or len(after)!=1:continue
        bounds=[(a,b,c,d)for a,b,c,d,_ in comps if 2.65*v<abs(a-x)<5.5*v and 1.4*v<d<2.1*v and .6*v<c<1.17*v and y<b<y+.8*v]
        if len(bounds)!=2:continue
        limits=[read_digits(roi[b:b+d,a:a+c]) for a,b,c,d in sorted(bounds)]
        if limits!=[m[1].lstrip('-'),m[2]]:continue
        estimates=[]
        for threshold in (120,155):
            crop=stretch((roi[y:y+v,x:x+u]<threshold).astype('uint8')*255)
            if crop is None:return
            scores=sorted((float(np.abs(crop-pat).mean()),digit)for digit,_,pat in numeral_templates())
            if scores[0][0]>.35 or min(val for val,k in scores if k!=scores[0][1])-scores[0][0]<.045:return
            estimates.append(int(scores[0][1]))
        if estimates[0]==estimates[1] and estimates[0]>1:hits.append(estimates[0])
    if len(hits)!=1:return
    opts=q.get('options',[])
    if len(opts)!=4 or not all(re.fullmatch(r'\{-?\d+(?:,-?\d+)*\}',normal(v)) for _,v in opts):return
    members={int(x) for _,v in opts for x in normal(v)[1:-1].split(',')}
    if not re.fullmatch(r'-?\d+(?:[,.]-?\d+)*',m[3]):return
    vals=set(map(int,re.split('[,.]',m[3])))
    if not members<=vals:return
    if '.' in m[3] and not all(int(z) in members for z in re.findall(r'(?<=\.)\d+|\d+(?=\.)',m[3])):return
    result={x for x in vals if int(m[1])<x**hits[0]<int(m[2])}
    return select(q,lambda v:set(map(int,v[1:-1].split(',')))==result,'原图上标与逐个代入',f'核对两侧边界及上标位置，两次阈值识别出指数 {hits[0]}，将 B 的每个元素代入不等式核对。')

