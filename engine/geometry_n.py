"""Use printed positions, not the reference or a proposed answer, to check a calculation."""
from fractions import Fraction as F
from math import comb,factorial,isqrt
import re, itertools, math
import cv2, numpy as np


def underlines(gray,part,glyphs,rows=()):
    """Thin rules not stored as underscore characters, with an adjacent text baseline."""
    h,w=gray.shape
    top=max(0,round(h*part['top']))
    stop=min(h,round(h*part['bottom']))
    if stop<=top:return []
    band=(gray[top:stop]<155).astype('uint8')
    bars=cv2.morphologyEx(band,cv2.MORPH_OPEN,np.ones((1,max(14,round(.036*w))),np.uint8))
    result=[]
    for x,y,width,height,_ in cv2.connectedComponentsWithStats(bars)[2][1:]:
        if width>.21*w or height>max(3,.002*h) or y<.009*h:continue
        a,b=(x+2)/w,(x+width-2)/w
        base=(top+y)/h
        # A real underline is preceded by text, not the edge of a graph or a fraction.
        adjacent=any(a-.022<g[3]<a+.003 and base-.014<(g[2]+g[4])/2<base-.0005
                   and re.search('[一-龥=）)]',g[0]) for g in glyphs)
        # Scans often have no glyph layer. Require both a terminal prompt and
        # an OCR baseline adjacent to one end of the printed rule.
        if not adjacent:
            adjacent=any(base-.015<row['y']<base-.002 and
                         re.search(r'(?:共有|值是|值为|等于|[=＝])$',item['text'].strip()) and
                         abs(item['x1']-x/w)<.007 and any(
                            abs(other['x0']-(x+width)/w)<.01 and
                            re.match(r'(?:种|个|[。．O])',other['text'].strip()) for other in row.get('items',[]))
                         for row in rows for item in row.get('items',[]))
        if not adjacent and not any(base-.014<row['y']<base-.003 and
                re.search(r'(?:为|等于|[=＝])[_＿\s。]*$',row['text']) and
                (abs(row['x1']-x/w)<.009 or ('_' in row['text'] and abs(row['x1']-(x+width)/w)<.009))
                for row in rows):continue
        t=max(0,base-.018)
        crop=band[max(0,y-round(.017*h)):y-2,x+3:x+width-3]
        if not crop.size or (crop>0).mean()>.002:continue
        result.append(list(map(float,[a,t,b,base-.001])))
    return result


def checked(value,method,detail):
    return dict(value=str(value),choice=str(value),method=method,detail=detail,
                scope='依据印刷条件独立计算，仍需核对原图转录。')


def mid(g):return (g[2]+g[4])/2


def stacked(gray,glyphs):
    # Confirm both centres, their vertical order and a dark separating rule.
    h,w=gray.shape; out=[]
    for g in glyphs:
        if not re.fullmatch('[0-9π]',g[0]):continue
        for d in glyphs:
            if not re.fullmatch('[1-9ab]',d[0]) or abs(g[1]+g[3]-d[1]-d[3])>.005:continue
            if not .002<d[2]-g[4]<.014:continue
            left=round(w*min(g[1],d[1]));right=round(w*max(g[3],d[3]))
            gap=gray[round(h*g[4]):round(h*d[2]),left:right]
            if gap.size and (gap<160).mean(1).max()>.85:
                out.append((g[1],mid(g),g[0],d[0]))
    return sorted(out,key=lambda v:(round(v[1],2),v[0]))


def series(t):
    m=re.fullmatch(r'已知等差数列.{0,6}的首项a_?1=(-?\d{1,5}),公差d=(-?\d{1,4}),则该数列的前(\d{1,4})项和为',t)
    if not m:return
    a,d,n=map(int,m.groups())
    if not n:return
    value=n*(2*a+(n-1)*d)//2
    if sum(a+i*d for i in range(n))==value:
        return checked(value,'等差求和与逐项累加',f'首项 {a}，末项 {a+(n-1)*d}。首末两项之和乘 {n} 再除以 2。')


def queue(t):
    m=re.fullmatch(r'(\d{1,2})个家长和(\d{1,2})个儿童去.{1,8}[.。](\d{1,2})个人需要排成一条队列,要求队列的头和尾均是家长,则不同的排列个数有种',t)
    if not m:return
    a,b,n=map(int,m.groups())
    if a<2 or not b or a+b!=n or n>24:return
    value=a*(a-1)*factorial(n-2)
    if value==comb(n-2,b)*factorial(a)*factorial(b):
        return checked(value,'首尾排列与儿童位置组合',f'首尾依次有 {a} 和 {a-1} 种选择，其余 {n-2} 人任排。也可先在中间选 {b} 个儿童位置。')


def distribution(t,glyphs):
    if not re.fullmatch(r'已知随机变量([A-Z])的分布为.{4,100},则期望E\[\1\]=',t):return
    marks=[g for g in glyphs if g[0] in ('\uf0cb','(',')','[',']')]
    if len(marks)<2:return
    l,r=marks[:2]
    vals=[g for g in glyphs if l[1]<g[1]<r[1] and g[0] in '0123456789.-']
    if not vals:return
    axis=(min(map(mid,vals))+max(map(mid,vals)))/2
    cols=[]
    for g in sorted(vals,key=lambda g:g[1]):
        if not cols or g[1]-cols[-1][0]>.029:cols.append([g[1],'',''])
        cols[-1][1 if mid(g)<axis else 2]+=g[0]
    if not 2<=len(cols)<=12 or not all(re.fullmatch('-?[0-9]{1,2}',a) and re.fullmatch(r'0\.\d{1,3}',b) for _,a,b in cols):return
    v=[(int(x),F(prob)) for _,x,prob in cols]
    if sum(b for _,b in v)!=1:return
    mean=sum(a*b for a,b in v)
    if sum((a-mean)*b for a,b in v)!=0:return
    return checked(f'{float(mean):g}','分布列与中心化期望复算','按列配对并确认概率和为 1。'+' + '.join(f'{a}×{float(b)}' for a,b in v)+f' = {float(mean):g}')


def expo(t,glyphs):
    m=re.fullmatch(r'在二项式\((\d{1,2})x([+-]\d{1,2})\)(\d{1,2})的展开式中,x(\d{1,2})的系数为',t)
    if not m:return
    a,b,n,k=map(int,m.groups())
    if not 0<k<=n<=20:return
    supers=[g[0] for g,f in zip(glyphs[1:],glyphs) if f[0] in (')','x') and g[0].isdigit() and mid(g)<mid(f)-.001 and g[5]<f[5]*.9]
    if supers!=[str(n),str(k)]:return
    val=comb(n,k)*a**k*b**(n-k)
    poly=[1]
    for _ in range(n):
        poly=[b*i+a*j for i,j in zip(poly+[0],[0]+poly)]
    if poly[k]==val:
        return checked(val,'二项式通项与多项式乘法',f'从 {n} 个因子中取 {k} 个一次项。组合数 {comb(n,k)}，逐项展开也得到 {val}。')


def solve(q,gray,page):
    if q.get('hold') or q.get('multiple') or q['type'] not in ('choice','fill'):return
    t=re.sub(r'数学试题第\d+页共\d+页','',re.sub(r'\s+','',q['text'])).rstrip('.。_')
    s=q['parts'][0]
    glyphs=[g for g in page.get('glyphs',[]) if s['top']<=mid(g)<s['bottom']]
    if q['type']=='choice':
        result=triangle_sequence(q,t,glyphs) or compare_powers(q,t,glyphs)
        if result:return result
        if '相互独立' in t and re.fullmatch(r'已知事件A、B相互独立,事件A发生的概率为P\(A\)=\d\d,事件B发生的概率为P\(B\)=\d\d,则事件A∩B发生的概率P\(A∩B\)为\(\)A\.\d\d\.?B\.\d\d\.?C\.\d\d\.?D\.0',t):
            pairs=stacked(gray,glyphs)
            if len(pairs)!=5:return
            a,b,*opts=[F(int(x),int(y)) for _,_,x,y in pairs]
            if not 0<a<1 or not 0<b<1:return
            outcomes=[a*b,a*(1-b),b*(1-a),(1-a)*(1-b)]
            if sum(outcomes)==1 and opts.count(a*b)==1:
                return checked('ABC'[opts.index(a*b)],'按分数线恢复概率并构造联合分布',f'独立时两事件同时发生的概率是 {a} × {b} = {a*b}。四个互斥结果的概率和为 1。')
        return
    result=series(t) or queue(t) or distribution(t,glyphs) or expo(t,glyphs) or geometry(t,gray,glyphs)
    if result:return result
    m=re.fullmatch(r'已知全集U=\{x\|(-?\d+)≤x≤(-?\d+),x∈R\},集合A=\{x\|\1≤x<(-?\d+),x∈R\},则A\uf0dc=',t)
    if m:
        a,b,c=map(int,m.groups())
        if not a<c<b:return
        test=[a,F(a+c,2),c,F(b+c,2),b,b+1]
        if all(((a<=x<=b) and not a<=x<c)==(c<=x<=b) for x in test):
            return checked(f'[{c},{b}]','全集内取补并检验边界',f'移去左闭右开的 [{a},{c})，保留端点 {c} 和 {b}。')
    m=re.fullmatch(r'不等式x-(\d)x-(\d)<0的解集为',t)
    if m:
        a,b=map(int,m.groups())
        xrows=[g for g in glyphs if g[0]=='x']
        if len(xrows)!=2 or abs(xrows[0][1]-xrows[1][1])>.005 or mid(xrows[0])+.008>=mid(xrows[1]):return
        h,w=gray.shape;xx=round(xrows[0][1]*w)
        rule=gray[round(xrows[0][4]*h):round(xrows[1][2]*h),xx:xx+round(w*.032)]
        if not rule.size or (rule<140).mean(1).max()<.9 or a==b:return
        l,r=sorted([a,b])
        if all((F(x-a,x-b)<0)==(l<x<r) for x in (l-1,F(l+r,2),r+1)):
            return checked(f'({l},{r})','分式不等式符号表与区间代入',f'分子分母异号，零点 {a} 与无定义点 {b} 均排除。')
    if re.fullmatch(r'设a,b>0,a\+1b=1,则b\+1a的最小值为',t):
        if [(a,b) for _,_,a,b in stacked(gray,glyphs)]==[('1','b'),('1','a')]:
            return checked(4,'代入消元与等号检验','b=1/(1−a)，所求为 1/[a(1−a)]。当 a=1/2，b=2 时取到最小值。')


def compare_powers(q,t,glyphs):
    if not t.startswith('设a>0,s∈R.下列各项中,能推出as>a的一项是()'):return
    if not any(a[0]=='a' and b[0]=='s' and mid(a)-mid(b)>.002 for a,b in zip(glyphs,glyphs[1:])):return
    valid=[]
    for k,term in q['options']:
        m=re.fullmatch(r'(a>1|0<a<1),且s([<>])(-?\d)',term.rstrip('.。'))
        if not m:return
        # For positive a the sign of (s-1)log(a) is decisive.
        direction=1 if m[1]=='a>1' else -1
        if ((direction>0 and m[2]=='>' and int(m[3])>=1) or
            (direction<0 and m[2]=='<' and int(m[3])<=1)):valid.append(k)
    if len(q['options'])==4 and len(valid)==1:
        return checked(valid[0],'单调性与对数符号检验','等价条件是 (s−1)ln(a)>0。检查每个条件能否保证两个因子同号。')


def triangle_sequence(q,t,glyphs):
    m=re.match(r'设λ[=∈]\[0,1\],数列an=(\d{1,3})n-(\d{1,3}),数列bn=([2-9])n\.设cn=λan\+\(1-λ\)bn\.若对任意λ∈\[0,1\],长为an、bn、cn的线段均能构成三角形,则满足条件的n有\(\)',t)
    if not m:return
    if not any(a[0]==m[3] and b[0]=='n' and mid(a)>mid(b)+.001 and b[5]<a[5]*.9 for a,b in zip(glyphs,glyphs[1:])):return
    a,d,b=map(int,m.groups())
    good=[]
    for n in range(1,65):
        x,y=a*n-d,b**n
        if x<=0:continue
        if max(x,y)<2*min(x,y):good.append(n)
        if (abs(x-y)<min(x,y))!=(n in good):return
        if y>=2*x and (b-1)*x>=a:break
    else:return
    hits=[k for k,v in q['options'] if v.rstrip('.。')==str(len(good))+'个']
    if len(q['options'])==4 and len(hits)==1:
        return checked(hits[0],'区间两端三角不等式与指数增长界',
                       f'只需较大边小于较小边的两倍。符合的序号为 {good}。从第 {n} 项起，指数项已至少是线性项的两倍，且倍数不减。')


def geometry(t,gray,glyphs):
    angle=re.fullmatch(r'函数y=cosx在-π([2-9]),π([2-9])[\ue000-\uf8ff]+到?的值域为',t)
    if angle:
        pairs=stacked(gray,glyphs)
        if [(x,y) for _,_,x,y in pairs]!=[('π',angle[1]),('π',angle[2])]:return
        den=min(map(int,angle.groups()))
        low={2:'0',3:'1/2',4:'√2/2',6:'√3/2'}.get(den)
        if low and math.isclose(min(math.cos(math.pi/int(d)) for d in angle.groups()),math.cos(math.pi/den),abs_tol=1e-8):
            return checked(f'[{low},1]','余弦单调区间和端点检验',f'按印刷图中闭区间读取，自变量 x=0 时取得最大值 1。离原点最远的端点余弦值为 {low}。')
    m=re.fullmatch(r'已知复数z满足z2=\(z\uf026\)2,\|z\|≤(\d),则\|z-(\d)-(\d)i\|的最小值是',t)
    if m:
        radius,x,y=map(int,m.groups())
        square=min(max(x-radius,0)**2+y*y,max(y-radius,0)**2+x*x)
        if square!=min((x-i)**2+(y-j)**2 for i,j in itertools.product(range(radius+1),repeat=2) if not i*j):return
        if not square:return
        factor=max(i for i in range(1,isqrt(square)+1) if square%(i*i)==0)
        residual=square//(factor*factor)
        value=str(factor) if residual==1 else (str(factor) if factor>1 else '')+'√'+str(residual)
        return checked(value,'实虚部约束与两线段投影',f'共轭前后平方相等，实部与虚部乘积为零。分别投影到实轴、虚轴的线段，最短距离的平方是 {square}。')
    m=re.fullmatch(r'如图,在正四棱柱ABCD-A1B1C1D1中,BD=(\d)2,DB1=(\d{1,2}),则该正四棱柱的体积为[.。][A-D1]+',t)
    if m:
        a,d=map(int,m.groups())
        # Confirm a printed radical over the second digit; flat "42" is ambiguous.
        h,w=gray.shape
        g=next((g for g in glyphs if g[0]=='2' and abs(mid(g)-mid(glyphs[0]))<.005),None)
        if not g or '√2' not in ''.join(v[0] for v in glyphs) and not _root_roof(gray,g):return
        h2=d*d-2*a*a
        if h2<=0 or isqrt(h2)**2!=h2:return
        return checked(a*a*isqrt(h2),'正方形对角线与空间勾股校验',f'底面对角线读为 {a}√2，底面积 {a*a}。空间对角线平方减去底面对角线平方得到高的平方 {h2}。')


def _root_roof(gray,g):
    h,w=gray.shape
    x,y,r,b=[round(a*z) for a,z in zip(g[1:5],(w,h,w,h))]
    if x<16 or y<12 or r<=x:return False
    crop=gray[y-10:y,x-2:r]
    hook=gray[y-7:b+4,x-16:x]
    return (crop<175).mean(1).max()>.8 and (hook<170).any(1).sum()>=.8*(b-y)
