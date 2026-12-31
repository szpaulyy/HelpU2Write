"""Small independent solvers for structured inputs. Never depend on answer letters."""
from fractions import Fraction as F
import math,re,itertools
from geometry_n import checked

def normalize(t):
    return re.sub(r'(?<=[(.2,])一(?=[r0-9])','-',re.sub(r'\s','',t)).replace('−','-').replace('∥/','∥').replace('//','∥')

def match_unique(opts,conditions,method,detail):
    if set(opts)!=set('ABCD') or len(set(opts.values()))!=4 or not set(opts.values())<=set(conditions):return
    accepted=[k for k,v in opts.items() if conditions[v]]
    if len(accepted)==1:return checked(accepted[0],method,detail)

def optics(t,opts):
    m=re.search(r'([甲乙])的折射率比([甲乙])的([大小])',t)
    if not m or m[1]==m[2] or '全反射' not in t or '气体' not in t or '激光' not in t:return
    less=m[2] if m[3]=='大' else m[1]
    truth={f'激光在{k}中的频率大':False for k in '甲乙'}
    truth.update({f'用{k}时全反射临界角大':k==less for k in '甲乙'})
    return match_unique(opts,truth,'折射率与临界角单调性',f'同一光源跨介质频率不变。由 sin C=n外/n内，内侧折射率较小的{less}对应较大的临界角。')

def ideal(t,opts):
    if not all(v in t for v in ['气密性良好','拧紧瓶盖','寒冷','温暖','一段时间后','刚进入']):return
    if not t.index('寒冷')<t.index('温暖') or '漏气' in t:return
    truth={v+k:a==(k=='变大') for v,a in [('内能',True),('压强',True)] for k in ('变大','变小')}
    truth.update({'分子的数密度变大':False,'每个分子动能都变大':False,'分子的数密度变小':False,'分子的平均动能变小':False})
    return match_unique(opts,truth,'等容升温的状态方程','按密闭刚性容器处理，气体量不变，数密度不变。定容压强与绝对温度成正比，平均动能增大不代表每个粒子都加速。')

def strings(t,opts):
    if not all(v in t for v in ('两长度相等','同一水平面','相向运动','竖直方向匀速下落','相同速率')):return
    return match_unique(opts,{'一直增大':True,'一直减小':False,'先减小后增大':False,'先增大后减小':False},
        '不可伸长的绳长约束','记半间距 x，悬垂高度 h，x²+h²=L²，故 |dx/dt|=(h/x)dh/dt。高度增、半间距减，手速持续增加。')

def decay(t,opts):
    if not all(v in t for v in ('双β衰变','原子核','先后辐射能量分别为','下列说法正确的是')):return
    m=re.search(r'(\d{2,3})(\d\d)Mo原子核',t)
    v=re.search(r'(\d+(?:\.\d+)?)MeV和(\d+(?:\.\d+)?)MeV',t)
    if not m or not v or '44Ru' not in t or int(m[2])!=42:return
    e1,e2=map(F,v.groups());y=44-int(m[2])
    if not e1*e2 or e1==e2:return
    hits=[]
    for k,opt in opts.items():
        opt=opt.replace('\uf067','γ')
        if (a:=re.fullmatch(r'(A|y)=(\d+)',opt)):ok=int(a[2])==(int(m[1]) if a[1]=='A' else y)
        elif (a:=re.fullmatch('([12])γ的(频率|波长)比([12])γ的大',opt)):
            if a[1]==a[3]:return
            ok=((e1>e2)==(a[1]=='1'))==(a[2]=='频率')
        else:return
        if ok:hits.append(k)
    if hits:return checked(''.join(sorted(hits)),'电荷数、质量数和光子能量逐项比较',
        f'质量数不变。由电荷守恒可知电子数为 {y}。E=hν=hc/λ，两光子能量之比 {e1/e2}，频率同向，波长反向。')

def vectors(t,opts):
    m=re.search(r'设向量a=\(x([+-]\d{1,2}),x\),b=\(x,(\d{1,2})\),则',t)
    if not m:return
    u,v=map(int,m.groups())
    if not v or not u:return
    disc=v*v+4*u*v
    if disc<=0:return
    roots={'⊥':{0,-u-v},'∥':{(v+math.sqrt(disc))/2,(v-math.sqrt(disc))/2}}
    hits=[]
    for k,opt in opts.items():
        z=re.fullmatch(r'x=(-?\d{1,2})([+-]√\d{1,2})?是a(⊥|∥)b的(必要|充分)条件',opt)
        if not z:return
        n=int(z[1])
        if z[2]:n+=(1 if z[2][0]=='+' else -1)*math.sqrt(int(z[2][2:]))
        test=all if z[4]=='必要' else any
        if test(abs(n-r)<1e-8 for r in roots[z[3]]):hits.append(k)
    if len(hits)==1:return checked(hits[0],'点积、行列式与解集包含关系',f'垂直要求 x(x+{u+v})=0，平行要求 x²−{v}x−({u*v})=0。充分条件检验代入，必要条件检查全部根。')

def chord(t,opts):
    if not re.search(r'b是a[.,、]c的等差中项,直线ax\+by\+c=0与圆x2\+y2\+4y-(\d+)=0交于A,B两点,则\|?AB\|?的最小值',t):return
    r2=4+int(re.search(r'4y-(\d+)=0',t)[1])
    key=[]
    for k,v in opts.items():
        m=re.fullmatch(r'(\d*)(?:√(\d+))?',v)
        if not m or not v:return
        if int(m[1] or 1)**2*int(m[2] or 1)==4*(r2-1):key.append(k)
    if len(key)==1:return checked(key[0],'直线束定点和弦心距',f'c=2b−a，直线过 (1,−2)，圆心为 (0,−2)，半径平方为 {r2}。弦心距最大为 1，弦长最小值的平方为 {4*(r2-1)}。')

def cone(t):
    if not all(v in t for v in ['圆台甲、乙','上底面半径均为','下底面半径均为','体积之比']):return
    m=re.search(r'母线长分别为(\d{1,2})\(r2-r1?\)[,、]?(\d{1,2})\(r2-r1?\)',t)
    if not m:return
    a,b=map(int,m.groups())
    if min(a,b)<2:return
    ratio=F(a*a-1,b*b-1)
    s=ratio.numerator*ratio.denominator
    k=max(i for i in range(1,math.isqrt(s)+1)if s%(i*i)==0)
    f=F(k,ratio.denominator)
    value=(str(f.numerator)if f.numerator>1 or s==k*k else '')+('√'+str(s//(k*k))if s!=k*k else '')+('/'+str(f.denominator)if f.denominator!=1 else '')
    return checked(value,'圆台轴截面与体积比',f'两圆台的底面半径对应相等，体积比等于高之比，以母线和半径差作直角三角形，高的平方之比为 {ratio}。')

def focus(t,opts):
    m=re.search(r'双曲线的两个焦点分别为\(0[.,](\d{1,2})\)[.,、]\(0[.,]-(\d{1,2})\),点\((-?\d{1,2})[.,](-?\d{1,2})\)在该双曲线上,则该双曲线的离心率为',t)
    if not m or m[1]!=m[2]:return
    c,_,x,y=map(int,m.groups())
    a=abs(math.hypot(x,y-c)-math.hypot(x,y+c))/2
    if not 0<a<c or abs(y*y/a**2-x*x/(c*c-a*a)-1)>1e-8:return
    hits=[k for k,v in opts.items() if v.isdigit() and abs(int(v)-c/a)<1e-8]
    if len(hits)==1:return checked(hits[0],'双曲线定义与标准方程回代',f'已知点到两焦点的距离差为 {2*a:g}，所以 a={a:g}，c={c}，e={c/a:g}。OCR 将点内分隔符读成小数点时需核原图。')

def sampling(t,gray,page):
    if gray is None or not page:return
    if not all(v in t for v in ('前两次取出的球上数字的平均值','三个球上数字的平均值','之差的绝对值不大于','的概率为')):return
    m=re.search(r'有(\d{1,2})个相同的球,分别标有数字([\d.,、]{5,60}),从中无放[回同]地随机取3次,每次取1个球',t)
    if not m or not 3<=int(m[1])<=18:return
    digits=re.split('[.,、]',m[2])
    if len(digits)!=int(m[1]) or any(not d.isdigit() or len(d)>2 for d in digits):return
    seq=list(map(int,digits))
    if len(set(seq))!=len(seq):return
    from graph_o import after_label
    bound=after_label(gray,page['lines'],'不大于')
    if not bound:return
    # Counting ordered draws and splitting off the third draw must agree.
    wins=sum(abs(a+b-2*c)<=6*bound for a,b,c in itertools.permutations(seq,3))
    count=math.perm(len(seq),3)
    alt=sum(abs(F(a+b,2)-F(a+b+c,3))<=bound for c in seq
        for a,b in itertools.combinations([k for k in seq if k!=c],2))
    if 2*alt==wins:
        return checked(str(F(wins,count)),'分式图像识别与两次不放回计数',f'原图界限为 {bound}。化简得到 |a+b−2c|≤{6*bound}，共 {count} 个有序样本，其中 {wins} 个符合。换用固定第三球、前两球不计次序的方法得到 {alt} 组。')

def conjugate(t,opts,gray,centre):
    if gray is None:return
    m=re.fullmatch(r'若z=(-?\d{1,3})[+-](?:\d{1,3})?i,则i\(z\+z\)=',t)
    if not m or int(m[1])==0:return
    import cv2,numpy as np
    h,w=gray.shape
    top=round((centre-.012)*h)
    if top<0:return
    band=gray[top:round((centre+.012)*h)]
    rows=cv2.connectedComponentsWithStats((band<160).astype('uint8'))[2][1:]
    # Identify an overbar on exactly one of two repeated glyphs on either side of '+'.
    pluses=[(x,y,dx,dy)for x,y,dx,dy,z in rows if .007*w<dx<.015*w and .006*h<dy<.012*h
        and .17<z/(dx*dy)<.5 and (band[y+dy//2,x:x+dx]<180).mean()>.8 and (band[y:y+dy,x+dx//2]<180).mean()>.8]
    valid=[]
    for x,y,dx,dy in pluses:
        center=x+dx/2
        if not any(abs(a-center-2.8*dx)<.5*dx and d<.002*h and .7*dx<c<1.5*dx for a,b,c,d,z in rows):continue
        boxes=[band[y+dy//5:y+dy+2,round(center+s*1.2*dx-.39*dx):round(center+s*1.2*dx+.39*dx)] for s in [-1,1]]
        if min(z.size for z in boxes)<12 or boxes[0].shape!=boxes[1].shape:continue
        if any((z<180).mean()<.15 for z in boxes) or np.mean(np.abs(boxes[0].astype(float)-boxes[1]))>58:continue
        bars=[a for a,b,c,d,z in rows if .42*dx<c<.88*dx and d<=.19*dy and
            abs(b-y)<.28*dy and abs(abs(a+c/2-center)-1.2*dx)<.27*dx]
        if len(bars)==1:valid.append(center)
    if len(valid)==1:
        result=2*int(m[1])
        matched=[k for k,v in opts.items() if v==str(result)+'i']
        if len(matched)==1:return checked(matched[0],'共轭横线和复数实部','原图加号两边的 z 中仅一个带横线。两共轭数相加为实部的两倍，再乘 i 得 '+str(result)+'i。')

def binomial(t,gray,centre):
    if gray is None or not re.search(r'\+x\)的展开式中,各项系数中的最大值为',t):return
    import cv2,numpy as np
    from graph_o import read_digits
    h,w=gray.shape
    if not .025<centre<.975:return
    top=round((centre-.018)*h)
    band=gray[top:round((centre+.018)*h)]
    mask=cv2.morphologyEx((band<190).astype('uint8'),cv2.MORPH_CLOSE,np.ones((1,3),np.uint8))
    rects=cv2.connectedComponentsWithStats(mask)[2][1:]
    candidates=[]
    for x,y,dx,dy,_ in rects:
        if not .009*w<dx<.018*w or dy>.002*h or abs(y+top-centre*h)>.003*h:continue
        if y<1.3*dx or x<dx or x+6*dx>w:continue
        # Closing parenthesis near the baseline with a superscript immediately after it.
        par=[(a,b,c,d)for a,b,c,d,z in rects if 3.15*dx<a-x<4.05*dx and c<.57*dx and 1.2*dx<d<2.1*dx and b<y<b+d]
        if len(par)!=1:continue
        a,b,c,d=par[0]
        if b<.5*dx:continue
        exp=band[b-dx//2:y-dx//3,a+c+1:a+c+dx+1]
        crops=[band[y-round(1.34*dx):y-1,x-3:x+dx+3],band[y+dy+1:y+round(1.5*dx),x-3:x+dx+3],exp]
        if min(m.size for m in crops)==0:continue
        numbers=read_digits(crops)
        if numbers and 1<=numbers[0]<numbers[1]<=99 and 2<=numbers[2]<=60:candidates.append(numbers)
    if len(candidates)!=1:return
    u,v,n=candidates[0];r=F(u,v)
    coeffs=[math.comb(n,k)*r**k for k in range(n+1)]
    if sum(coeffs)!=(1+r)**n:return
    k=coeffs.index(max(coeffs))
    if k and coeffs[k-1]*(n-k+1)*r/k!=coeffs[k]:return
    return checked(str(coeffs[k]),'分数、右上角指数和二项式系数',
        f'分数线隔开的两数字为 {u}、{v}，右上标为 {n}。比较 C({n},k)({r})^k，在 k={k} 时取最大值。令 x=1 检验系数之和。')

def logarithm(t,gray,centre):
    if gray is None or not re.match(r'已知a>1且log[0-9s]a1loga\d1=',t) or not re.search('则a=',t):return
    import cv2,numpy as np
    from graph_o import read_digits
    h,w=gray.shape
    y0=round((centre-.019)*h)
    if y0<0:return
    band=gray[y0:round((centre+.023)*h)]
    rects=cv2.connectedComponentsWithStats((band<193).astype('uint8'))[2][1:]
    bars=sorted((int(x),int(y),int(a)) for x,y,a,b,z in rects if
        .009*w<a<.061*w and b<.0024*h and abs(y+y0-centre*h)<.003*h)
    # Two long bars, subtraction, equals (two strokes), a minus and a fraction.
    if len(bars)==9 and abs(bars[7][0]-bars[8][0])<=2 and bars[7][0]-bars[6][0]>.04*w:
        bars=bars[:7]  # final equals sign in the answer prompt
    if len(bars)!=7:return
    (x,y,d),minus,(u,v,e),eq1,eq2,sign,(b,c,f)=bars
    if abs(e-d)>2 or abs(y-v)>2 or abs(c-y)>2 or abs(eq1[0]-eq2[0])>2:return
    if not .03*w<d<.055*w or not .32*d<f<.6*d or not .03*d<eq2[1]-eq1[1]<.19*d:return
    if not all(.19*d<a<.45*d for _,_,a in (minus,eq1,eq2,sign)):return
    if min(y,v,c)<.4*d or c+.59*d>len(band):return
    def digit(a,b,left,right,top,bottom):
        return band[b+round(top*d):b+round(bottom*d),a+round(left*d):a+round(right*d)]
    values=read_digits([digit(a,j,.29,.71,-.41,-.04)for a,j in [(x,y),(u,v)]]+
        [digit(x,y,.60,.74,.33,.58),digit(u,v,.71,1,.06,.5),
         digit(b+f//2,c,-.16,.16,-.41,-.04),digit(b+f//2,c,-.16,.16,.06,.49)])
    if not values or values[:2]!=[1,1]:return
    _,_,s,r,m,n=values
    if min(s,r,m,n)<1 or s==1 or r==1 or 'loga'+str(r)+'1' not in t:return
    if not re.search('log('+str(s)+('|s' if s==8 else '')+')a',t):return
    # x=ln a>0. The equation x^2−(m/n) ln(r)x−ln(s)ln(r)=0 has one positive root.
    z=m/n*math.log(r)
    ln_a=(z+math.sqrt(z*z+4*math.log(s)*math.log(r)))/2
    if ln_a>20:return
    value=round(math.exp(ln_a))
    if value<=1 or abs(math.log(s,value)-math.log(value,r)+m/n)>1e-10:return
    return checked(str(value),'对数底数和三组分式的像素复读',
        f'从两个长分数线下读得底数 {s} 和 a，另一个真数为 {r}，右侧是 −{m}/{n}。换底后解关于 ln a 的二次方程，保留正根，代回原式。')

def solve(q,gray=None,page=None):
    if q.get('hold'):return
    t=normalize(q.get('stem',''))
    if q.get('type')=='fill':return cone(t) or sampling(t,gray,page) or binomial(t,gray,q.get('y',0)) or logarithm(t,gray,q.get('y',0))
    if q.get('type')!='choice' or re.search('不正确|错误|不符合|不可能',t):return
    opts={k:normalize(v) for k,v in q['options']}
    if set(opts)!=set('ABCD'):return
    if q.get('multiple'):return decay(t,opts)
    z=conjugate(t,opts,gray,q.get('y',0))
    if z:return z
    for fn in (optics,ideal,strings,vectors,chord,focus):
        result=fn(t,opts)
        if result:return result

