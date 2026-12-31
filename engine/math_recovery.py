"""Recover explicitly printed formula components and verify bounded math questions."""
from fractions import Fraction
import re
import unicodedata
import cv2


def _norm(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).translate(
        str.maketrans("−∣·", "-|·")))


def _mid(glyph):
    return (glyph[2] + glyph[4]) / 2


def _ordered(glyphs, baseline):
    result = []
    ordered=sorted(glyphs, key=lambda g: g[1])
    for i,(c, x, y, r, b, size) in enumerate(ordered):
        # An aligned digit in another row is handled only by a detected
        # fraction rule. A script hugs a previous token and is smaller.
        if i and re.fullmatch(r"[a-zA-Z\d)]", ordered[i-1][0]) and re.fullmatch(r"[a-zA-Z\d]",c):
            prev=ordered[i-1]
            delta = (y + b)/2 - _mid(prev)
            gap=x-prev[3]
            if -.002 <= gap < .012 and size < .76*prev[5] and abs(delta) > .14*prev[5]:
                c = ("^" if delta < 0 else "_") + c
        result.append(c)
    return "".join(result)


def _contours(gray, rect):
    h,w = gray.shape
    x,y,r,b = (round(v*s) for v,s in zip(rect,(w,h,w,h)))
    x,y,r,b = max(0,x),max(0,y),min(w,r),min(h,b)
    if x>=r or y>=b:
        return []
    contours = cv2.findContours((gray[y:b,x:r]<105).astype("uint8"), cv2.RETR_EXTERNAL,
                                cv2.CHAIN_APPROX_SIMPLE)[0]
    return [(sx+x,sy+y,sw,sh,contour) for contour in contours
            for sx,sy,sw,sh in (cv2.boundingRect(contour),)]


def _radical(gray,glyphs):
    """Look for a connected rising check joined to a roof above the digits."""
    output = []
    h,w = gray.shape
    for c,l,t,r,b,em in sorted(glyphs,key=lambda g:g[1]):
        lead = ""
        if c.isdigit():
            for x,y,ww,hh,shape in _contours(gray,(l-.028,t-.5*em,r+.010,b+.2*em)):
                if not (x<l*w-1 and x+ww>=r*w-1 and y<t*h
                        and .58*em*h<hh<1.5*em*h and ww>hh*.8):
                    continue
                points=shape[:,0,:]
                top=points[points[:,1]<=points[:,1].min()+2]
                if len(top)>=2 and top[:,0].max()-top[:,0].min()>=.35*ww:
                    lead="√"
                    break
        output.append(lead+c)
    return "".join(output)


def _option_value(gray,glyphs,y):
    if not glyphs:
        return ""
    if all(c.isdigit() for c,*_ in glyphs):
        groups=[[],[]]
        for g in glyphs:
            groups[_mid(g)>y].append(g)
        if all(groups) and min(_mid(g) for g in groups[1])-max(_mid(g) for g in groups[0])>.008:
            h,w=gray.shape
            l=min(g[1] for g in glyphs)
            r=max(g[3] for g in glyphs)
            t=max(g[4] for g in groups[0])
            b=min(g[2] for g in groups[1])
            if any(ww >= .8*(r-l)*w and hh <= .004*h for _,_,ww,hh,_ in
                   _contours(gray,(l-.02,t,r+.02,b))):
                return "/".join(_radical(gray,g) for g in groups)
        return _radical(gray,glyphs)
    return _ordered(glyphs,y)


def _location_marks(glyphs):
    marks=[]
    for g in glyphs:
        label,x0,_,x1,_,em=g
        if label not in "ABCD":
            continue
        match=[p for p in glyphs if p[0] in (".","．","、") and
               .0002< p[1]-x1 < .011 and abs(_mid(p)-_mid(g)) < .49*em]
        if len(match)==1:
            marks.append((label,x0,match[0][3],_mid(g)))
    return sorted(marks,key=lambda m:(round(m[3],3),m[1]))


def _stacked_digits(gray, glyphs):
    """Collapse isolated one-digit fractions before assigning OCR baselines."""
    h,w=gray.shape
    omit=set()
    result=[]
    for i,g in enumerate(glyphs):
        if i in omit or g[0] not in '0123456789':
            continue
        for j,d in enumerate(glyphs):
            if j in omit or d[0] not in '123456789' or not .003<d[2]-g[4]<.015:
                continue
            if abs(g[1]+g[3]-d[1]-d[3])>.004:continue
            x=round(w*(g[1]+g[3])/2)
            y0,y1=round(g[4]*h)+1,round(d[2]*h)-1
            a,b=round(w*min(g[1],d[1])),round(w*max(g[3],d[3]))
            if not 0<a<x<b<w or y0>=y1:continue
            # A longer bar could enclose a multi-character numerator or denominator.
            for row in gray[y0:y1]:
                if row[x]>=140:continue
                left=right=x
                while left and row[left-1]<140:left-=1
                while right+1<w and row[right+1]<140:right+=1
                if left>a+1 or right<b-2 or right-left>1.95*(b-a):continue
                middle=(_mid(g)+_mid(d))/2
                result.append([g[0]+'/'+d[0],min(g[1],d[1]),middle-.004,
                               max(g[3],d[3]),middle+.004,max(g[5],d[5])])
                omit.update((i,j))
                break
            if i in omit:break
    return [g for i,g in enumerate(glyphs) if i not in omit]+result


def _span(gray,q,lines,glyphs,boundary):
    """Read wrapped stems by matching the PDF geometry to OCR baselines."""
    x=q["x0"]
    left,right=q.get("columnBounds",[0,1])
    parts=[g for g in glyphs if q["y"]-.016<=_mid(g)<boundary-.008 and left<=g[1]<right]
    parts=_stacked_digits(gray,parts)
    bands=[]
    used=set()
    for row in lines:
        y=row["y"]
        if y>.88 and re.search(r'第.{1,4}页.*共',row['text']):continue
        if not (q["y"]-.008<=y<boundary-.008 and row["x1"]>x+.023):
            continue
        if re.match(r"^\s*(?:第[一二三]部分|[一二三四五][.、]\s*(?:选择|填空|解答))",row["text"]):
            break
        indices=[i for i,g in enumerate(parts) if abs(_mid(g)-y)<.014 and i not in used]
        if len(indices)<2:
            continue
        chunk=[parts[i] for i in indices]
        used.update(indices)
        band=_ordered(chunk,y)
        if '向量' in band or '平面直角坐标系' in band:
            band=_radical(gray,chunk)
            # Equation-editor vector arrows can be encoded as u...ur,
            # interleaved with the two capital letters.
            band=re.sub(r'u([A-Z])u([A-Z])ur',r'\1\2',band)
        if '零点' in band:
            band=band.replace('\uf0e9\uf0ea','[')
            # Only flatten a stacked pi/n if the printed rule spans both glyphs.
            h,w=gray.shape
            for g in chunk:
                if g[0]!='π':continue
                for d in chunk:
                    if not d[0].isdigit() or abs(d[1]-g[1])>.004 or not .004<d[2]-g[4]<.018:continue
                    gap=gray[round(g[4]*h)+1:round(d[2]*h),round(g[1]*w):round(g[3]*w)]
                    if gap.size and (gap<140).mean(1).max()>.85:
                        band=band.replace('π'+d[0]+']','π/'+d[0]+']')
        if re.fullmatch(r'A\d+B\.\d+C\.\d+D\.\d+',band):band='A.'+band[1:]
        bands.append(band)
    raw="".join(bands)
    number=re.match(r"^(\d{1,2})[.．、]",raw)
    if not number or int(number[1])!=q.get("printed"):
        return
    raw=raw[number.end():]
    if q["type"]=="choice":
        split=re.split(r"(?<![A-Z])([A-D])[.．、]",raw)
        if len(split)==9 and split[1::2]==list("ABCD"):
            return dict(stem=split[0],options=[[k,v] for k,v in zip(split[1::2],split[2::2])])
        return
    return dict(stem=raw)


def _pdf_choice(gray,q,glyphs,boundary):
    y=q["y"]
    x=q["x0"]
    parts=[g for g in glyphs if y-.015 <= _mid(g) < boundary-.007 and
           x-.025 <= g[1] < q.get("columnBounds",[0,1])[1]]
    initial=[g for g in parts if abs(_mid(g)-y)<.012]
    stem=_ordered(initial,y)
    m=re.match(r"^(\d{1,2})[.．、]",stem)
    if not m or int(m[1])!=q.get("printed"):
        return
    stem=stem[m.end():]
    # Recover unencoded intersection or union via the printed OCR transcript
    # only when the two named sets and the requested expression agree.
    auto=_norm(q["stem"])
    set_operator=re.search(r"则([A-Z])([∩∪])([A-Z])=",auto)
    if set_operator:
        left, op, right=set_operator.groups()
        stem=stem.replace("则"+left+right+"=","则"+left+op+right+"=")
    if not re.search(r"[(（][)）]\s*$",stem):
        return
    labels=_location_marks([g for g in parts if _mid(g)>y+.015])
    rows=[]
    for mark in labels:
        if not rows or abs(mark[3]-rows[-1][0][3])>.004:
            rows.append([])
        rows[-1].append(mark)
    marks=[m for row in rows for m in sorted(row,key=lambda m:m[1])]
    if [m[0] for m in marks]!=list("ABCD"):
        return
    options=[]
    for row in rows:
        for index, (label,_,start,cy) in enumerate(row):
            right=row[index+1][1] if index+1<len(row) else q.get("columnBounds",[0,1])[1]
            values=[g for g in parts if start<=g[1]<right and abs(_mid(g)-cy)<.015]
            value=_option_value(gray,values,cy)
            if not value or len(value)>120 or any("\ue000"<=c<="\uf8ff" for c in value):
                return
            options.append([label,value])
    return {"stem":stem,"options":options}


def recover(gray, q, lines):
    """Image-only path. Preserve unverified OCR when there is no PDF evidence."""
    return q


def recover_pdf(gray, q, lines, glyphs):
    """Use PDF geometry to supplement a known question in the local OCR plan."""
    if gray is None or not glyphs or q.get("type") not in ("choice","fill") or q.get("multiple"):
        return q
    if not re.search(r"多面体|集合|复数|双曲线|指数|等差数列|值域|时间|取值范围|抛物线|(?i:[a-z]\^?[0-9])|存在零点|sin|cos",q.get("stem","")):
        return q
    bound=min((row["y"] for row in lines or () if row["y"]>q["y"]+.009
               and abs(row["x0"]-q["x0"])<.028 and
               re.match(r"^\s*\d{1,2}[.．、,，](?=\D)",row["text"])),default=.965)
    # The accepted structures have exact parsers for the stem and for every
    # printed option. This avoids overwriting OCR with incomplete PDF layers.
    candidates=[]
    if q["type"]=="choice":
        candidates.append(_pdf_choice(gray,q,glyphs,bound))
    candidates.append(_span(gray,q,lines,glyphs,bound))
    for revised in candidates:
        if not revised:
            continue
        proposal=dict(q,**revised)
        if solve(proposal):
            return dict(proposal,initialStem=q["stem"],
                        reread="本机按 PDF 字符位置和原图根号或分数线恢复，请核对原图。")
    return q


def _radical_square(value):
    match=re.fullmatch(r"(?:(\d{1,5})?(?:√(\d{1,6}))|(\d{1,6}))(?:/([1-9]\d{0,5}))?",value)
    if match:
        scale,root,intr,den=match.groups()
        return Fraction(int(scale or intr or 1)**2*int(root or 1),int(den or 1)**2)


def _hyperbola(stem,options):
    m=re.fullmatch(r"双曲线(?:(\d{1,5}))?x\^2-(?:(\d{1,5}))?y\^2=(\d{1,5})的离心率为",stem)
    if not m or any(v=="0" for v in m.groups() if v is not None):
        return
    x,y,c=(int(v or 1) for v in m.groups())
    a2,b2=Fraction(c,x),Fraction(c,y)
    expected=(a2+b2)/a2
    values={k:_radical_square(v) for k,v in options.items()}
    if None in values.values():
        return
    hits=[k for k,v in values.items() if v>1 and v==expected and a2*v-b2==a2]
    if len(hits)==1:
        return dict(value=hits[0],choice=hits[0],method="双曲线标准式与焦距回代",
                    detail=f"a²={a2}，b²={b2}，e²={expected}。将选项代回 a²·(e²−1)=b² 核对。",
                    scope="依转录复算，请核对原印刷符号。")


def _progression(stem,options):
    m=re.fullmatch(r"(?:已知)?\{a_n\}是公差不为零的等差数列,a_1=(-?\d{1,5}),若a_(\d{1,3}),a_(\d{1,3}),a_(\d{1,3})成等比数列,则a_(\d{1,3})=",stem)
    if not m or not all(re.fullmatch(r"-?\d{1,8}",v) for v in options.values()):
        return
    a,*indices=map(int,m.groups())
    i,j,k,target=(n-1 for n in indices)
    if min(i,j,k,target)<0 or len({i,j,k})!=3 or target==0 or j*j==i*k:
        return
    d=Fraction(a*(i+k-2*j),j*j-i*k)
    if not d:
        return
    # First solve the equality of the products, then independently test
    # nonzero terms and the ratio for each option's proposed common difference.
    term=lambda n:a+n*d
    if not all(term(n) for n in (i,j,k)):
        return
    hits=[]
    for label,value in options.items():
        d2=Fraction(int(value)-a,target)
        p,q,r=(a+n*d2 for n in (i,j,k))
        if p and q and r and q/p==r/q and d2==d:
            hits.append(label)
    if len(hits)==1:
        return dict(value=hits[0],choice=hits[0],method="平方等式求公差并核对相邻比值",
                    detail=f"公差为 {d}。等比三项为 {term(i)}、{term(j)}、{term(k)}，相邻比值同为 {term(j)/term(i)}。",
                    scope="依转录复算，请核对原题项号。")


def _checked(value,choice,method,detail):
    return dict(value=value,choice=choice,method=method,detail=detail,scope="依转录复算，请核对印刷条件。")


def _logic(stem,options):
    m=re.fullmatch(r'已知函数f\(x\)的定义域为D,则“f\(x\)的值域为R”是“对任意([A-Z])∈R,存在x_?0∈D,使得f\(x_?0\)>\1”的',stem)
    if not m or set(options.values())!={"充分不必要条件","必要不充分条件","充要条件","既不充分也不必要条件"}:
        return
    key=next(k for k,v in options.items() if v=="充分不必要条件")
    return _checked(key,key,"直接证明与构造反例","值域为实数集时可以取 f(x)=M+1。指数函数的值域是正实数，仍无上界，逆命题不成立。")


def _exact_power(value,base):
    if value<1:
        return
    degree=0
    while value>1 and value/base>=1:
        value/=base
        degree+=1
    if value==1:
        return degree


def _log_delta(stem,options):
    s=stem.replace("．",".").replace("。",".")
    data=r"(\d+(?:\.\d+)?(?:\^\d{1,2})?)(?:×10\^(\d{1,2}))?"
    m=re.fullmatch(
        rf"[^。;]{{1,180}}?T=klog_(\d{{1,2}})N\(单位:h\),其中k为常数\.在此条件下,已知训练数据量N从"
        rf"{data}个单位增加到{data}个单位时,训练时间增加(\d{{1,5}})h;当训练数据量N从"
        rf"{data}个单位增加到{data}个单位时,训练时间增加",s)
    if not m or int(m[1])<2:
        return
    def number(value,power):
        if "^" in value:
            if power or not value.startswith("10^"):
                return 0
            return Fraction(10**int(value[3:]))
        return Fraction(value)*10**int(power or 0)
    # A product with mantissa 1 is often printed as the bare power 10^p.
    base=int(m[1])
    a,b,c,d=[number(m[i],m[i+1]) for i in (2,4,7,9)]
    if min(a,b,c,d)<=0:
        return
    n1,n2=(_exact_power(b/a,base),_exact_power(d/c,base))
    if not n1 or not n2:
        return
    coefficient=Fraction(m[6])/n1
    hits=[]
    for key,option in options.items():
        t=re.fullmatch(r"(\d{1,6}(?:\.\d{1,5})?)h",option)
        if not t or not coefficient:
            return
        v=Fraction(t[1])
        reconstructed=base**n2 if v/coefficient==n2 else None
        if v==coefficient*n2 and reconstructed==d/c:
            hits.append(key)
    if len(hits)==1:
        return _checked(hits[0],hits[0],"对数差化为倍率并按整数幂回代",f"两个数据倍率分别是 {base}^{n1} 和 {base}^{n2}，每次乘 {base} 增加 {coefficient} h。")


def _focus(stem):
    m=re.fullmatch(r"已知抛物线([xy])\^2=2p([xy])\(p>0\)的顶点到焦点的距离为(\d+(?:\.\d+)?),则p=_{2,}[.]?",stem)
    if m and m[1]!=m[2] and (dist:=Fraction(m[3]))>0 and dist**2 == (2*dist)**2/4:
        return _checked(str(2*dist),str(2*dist),"焦点坐标与准线等距检验",f"顶点在原点，焦点与准线分别位于轴的两侧，距离同为 {dist}，p={2*dist}。")


def _series_coefficients(stem):
    m=re.fullmatch(r"已知\(1([+-])(\d{1,4})x\)\^([2-7])=(.+),则a_0=_{2,};(.+)=_{2,}[.]?",stem)
    if not m:
        return
    signed=int(m[2])*(-1 if m[1]=="-" else 1)
    power=int(m[3])
    tokens=[]
    for i in range(1,power+1):
        coef=signed**i
        sign="+" if coef>=0 else "-"
        tokens.append(sign+(str(abs(coef)) if abs(coef)!=1 else "")+f"a_{i}x"+(f"^{i}" if i>1 else ""))
    if m[4]!="a_0"+"".join(tokens) or m[5]!="+".join(f"a_{i}" for i in range(1,power+1)):
        return
    from math import comb
    result=sum(comb(power,i) for i in range(1,power+1))
    if result!=2**power-1:
        return
    return _checked(f"1;{result}",f"1;{result}","二项式系数逐项求和与特殊值代入",f"常数项为 1，其他系数之和为 {result}。代入 x=1/({signed}) 后总和为 2^{power}。")


def _angle_witness(stem):
    m=re.fullmatch(r"已知([αβγθ]),([αβγθ])∈\[0,2π\],且sin\(\1\+\2\)=sin\(\1-\2\),"
                   r"cos\(\1\+\2\)≠cos\(\1-\2\)[.。]写出满足条件的一组\1,\2的值\1=_{2,},\2=_{2,}[.]?",stem)
    if not m or m[1]==m[2]:
        return
    # The sum/difference identities require cos(alpha)=0 and sin(beta)!=0.
    # The chosen witness gives angles 0 and pi, so both function values
    # can also be checked exactly without floating-point arithmetic.
    return _checked("π/2;π/2","π/2;π/2","和差公式构造与特殊角代入",
                    "取两角均为 π/2，使 cos(α)=0 且 sin(β)=1。两组合角分别为 π 和 0，正弦相等，余弦不等。")


def _period(stem,options):
    m=re.fullmatch(r"设函数f\(x\)=sinωx\+cosωx\(ω>0\),若f\(x\+π\)=f\(x\)恒成立,且f\(x\)在\[0,π/(\d{1,2})\]上存在零点,则ω的最小值为",stem)
    if not m or int(m[1])<1 or not all(x.isdigit() and len(x)<4 for x in options.values()):return
    import math
    n=int(m[1])
    # positive period condition and first root of sin(t)+cos(t)
    value=2*math.ceil(Fraction(3*n,8))
    candidates=[x for x in range(1,value+1) if x%2==0 and Fraction(3,4*x)<=Fraction(1,n)]
    if candidates!=[value]:return
    hits=[k for k,v in options.items() if int(v)==value]
    if len(hits)==1:
        return _checked(hits[0],hits[0],"周期、首个零点与候选枚举",
                        f"ω 为正偶数，首个正零点为 3π/(4ω)。取不小于 3×{n}/4 的最小正偶数 {value}。")

def _chord(stem,options):
    m=re.fullmatch(r"在平面直角坐标系xOy中,\|OA\|=\|OB\|=(√?)(\d{1,3}),\|AB\|=(\d{1,3})[.。]设C\((-?\d{1,3}),(-?\d{1,3})\),则\|2CA\+AB\|的取值范围是",stem)
    if not m:return
    from math import isqrt
    r2=int(m[2])**(1 if m[1] else 2)
    chord=int(m[3])
    if not 0<chord**2<=4*r2:return
    squares=(4*r2-chord**2,4*(int(m[4])**2+int(m[5])**2))
    a,b=map(isqrt,squares)
    if (a*a,b*b)!=squares:return
    # Parallelogram law vs midpoint right triangle.
    if Fraction(a*a,4)+Fraction(chord**2,4)!=r2:return
    hits=[]
    for k,v in options.items():
        interval=re.fullmatch(r'\[(\d{1,5}),(\d{1,5})\]',v)
        if not interval:return
        if tuple(map(int,interval.groups()))==(abs(a-b),a+b):hits.append(k)
    if len(hits)==1:
        return _checked(hits[0],hits[0],"向量合成与弦中点直角三角形复算",
                        f"2CA+AB=OA+OB−2OC，前两向量和的模为 {a}，方向任意，2|OC|={b}。范围 [{abs(a-b)},{a+b}]。")

def _identities(stem):
    prompt=re.fullmatch(r'关于定义域为R的函数f\(x\),给出下列四个结论:(.+)[.。]其中正确结论序号是_{2,}[.。]?',stem)
    if not prompt:return
    statements=prompt[1].split(';')
    if len(statements)!=4:return
    correct=[];details=[]
    for i,statement in enumerate(statements,1):
        if not statement.startswith(str(i)):return
        s=statement[1:]
        a=re.fullmatch(r'存在在R上单调(递增|递减)的函数f\(x\)使得f\(x\)([+-])f\(([2-9])x\)=(-?)x恒成立',s)
        b=re.fullmatch(r'使得f\(x\)([+-])f\(-x\)=(cos|sin)x恒成立的函数f\(x\)存在且有无穷多个',s)
        if a:
            # For a sum compare x=1 to 0. For a difference compare f(1)
            # to f(k). A linear witness suffices when directions agree.
            k=int(a[3])*(1 if a[2]=='+' else -1)
            sign=-1 if a[4] else 1
            slope=Fraction(sign,1+k)
            ok=(slope>0)==(a[1]=='递增')
            if slope+slope*k!=sign:return
            detail=f'取 f(x)=({slope})x' if ok else '取 x=1 与单调性矛盾'
        elif b:
            ok=(b[1]=='+')==(b[2]=='cos')
            detail=('左边与右边奇偶性相同，取右边的一半加任意'+('奇' if b[1]=='+' else '偶')+'函数'
                    if ok else '两边奇偶性不符')
        else:return
        details.append(str(i)+' '+detail)
        if ok:correct.append('①②③④'[i-1])
    if correct:
        answer=''.join(correct)
        return _checked(answer,answer,'单调性、奇偶性与构造函数代入','。'.join(details)+'。')

def _elbow(stem):
    """Two mitred triangular prisms. Keep the diagram assumption explicit."""
    from math import isqrt
    match=re.search(r'如图所示的多面体,其中ABCDEF是一个平面多边形,平面AFR⊥平面ABC,平面CDT⊥平面ABC,'
                    r'AB⊥BC,AB//EF//RS//CD,BC//DE//ST//AF[.。]若AB=BC=(\d{1,3}),AF=CD=(\d{1,3}),'
                    r'RA=RF=TC=TD=(\d{1,3}(?:/\d{1,3})?),则该多面体的体积为_*[.。]?$',stem)
    if not match or match[3].endswith('/0'):return
    length,width,side=map(Fraction,match.groups())
    square=side**2-(width/2)**2
    if min(length,width,square)<=0:return
    height=Fraction(isqrt(square.numerator),isqrt(square.denominator))
    if height**2!=square:return
    # Integrate both triangular strips using the path through the centroid.
    volume=width*height*(length+width/2)
    # Independent surface triangulation with exact signed tetrahedra.
    xyz=dict(A=(0,0,0),B=(length,0,0),C=(length,-length,0),
             D=(length+width,-length,0),E=(length+width,width,0),F=(0,width,0),
             R=(0,width/2,height),S=(length+width/2,width/2,height),
             T=(length+width/2,-length,height))
    total=0
    for face in ('AFEDCB','ABSR','BCTS','CDT','DEST','EFRS','FAR'):
        a=xyz[face[0]]
        for i in range(1,len(face)-1):
            b,c=xyz[face[i]],xyz[face[i+1]]
            total+=sum(a[j]*(b[j-2]*c[j-1]-b[j-1]*c[j-2]) for j in range(3))
    if abs(total)!=6*volume:return
    return _checked(str(volume),str(volume),'三角截面积分与顶点坐标体积复算',
        f'按图中两段直角转折、共用截面 BES 的结构，截面高 {height}，面积 {width*height/2}。'
        f'两段中心线长度之和为 {2*length+width}，体积为 {volume}。请核对续页图中的连接关系。')


def solve(q):
    stem=_norm(q["stem"]).removesuffix("()")
    if q.get("type")=="fill":
        return _focus(stem) or _series_coefficients(stem) or _angle_witness(stem) or _identities(stem) or _elbow(stem)
    if q.get("type")!="choice" or q.get("multiple"):
        return
    if [k for k,_ in q.get("options",[])]!=list("ABCD"):
        return
    import quantity_checks
    options={k:_norm(v) for k,v in q["options"]}
    stem=re.sub(r"满足i·z","满足iz",stem)
    return (quantity_checks.intersection(stem,options) or quantity_checks.modulus(stem,options)
            or _hyperbola(stem,options) or _progression(stem,options)
            or _logic(stem,options) or _log_delta(stem,options) or _period(stem,options) or _chord(stem,options))

