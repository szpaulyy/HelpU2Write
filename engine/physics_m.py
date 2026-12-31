"""Independently check selected physics questions against their visible conditions."""
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from math import ceil, floor

import cv2
import numpy as np


# Dimension exponents in the order L, M, T.
DIMENSIONS = {
    '长度': (1, 0, 0),
    '位移': (1, 0, 0),
    '质量': (0, 1, 0),
    '时间': (0, 0, 1),
    '动量': (1, 1, -1),
    '速度': (1, 0, -1),
    '加速度': (1, 0, -2),
    '力': (1, 1, -2),
    '能量': (2, 1, -2),
    '功': (2, 1, -2),
    '功率': (2, 1, -3),
    '压强': (-1, 1, -2),
    '密度': (-3, 1, 0),
    '体积': (3, 0, 0),
}
TERM = '|'.join(sorted(DIMENSIONS,key=len,reverse=True))
SCOPE = '按本页题干和印刷公式复算，请对照原卷。'


def normalize(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC',s)).replace('−','-')


def dimension_prompt(stem):
    text = normalize(stem).removesuffix('()').removesuffix('?')
    match = re.fullmatch(
        rf'(?:若|已知)?((?:{TERM})(?:(?:、|和|与)(?:{TERM})){{1,4}})分别用'
        rf'([a-z](?:(?:、|和|与)[a-z]){{1,4}})表示[,。]?(?:则)?下列(?:各式|表达式)(?:中)?(?:可能)?表示({TERM})(?:的是|为)',
        text,
    )
    if not match:
        return
    names = re.split('[、和与]',match[1])
    vars_ = re.split('[、和与]',match[2])
    if len(names)!=len(vars_) or len(set(vars_))!=len(vars_):
        return
    return dict(zip(vars_,(DIMENSIONS[name] for name in names))), DIMENSIONS[match[3]]


def glyph_size(glyph):
    return glyph[4]-glyph[2]


def horizontal_rule(gray, left, right, top, bottom, min_width, max_height):
    h,w=gray.shape
    x0,x1=max(0,floor(left*w)),min(w,ceil(right*w))
    y0,y1=max(0,floor(top*h)),min(h,ceil(bottom*h))
    if x1<=x0 or y1<=y0:
        return
    mask=(gray[y0:y1,x0:x1]<150).astype('uint8')
    _,_,stats,_=cv2.connectedComponentsWithStats(mask)
    lines=[]
    for x,y,bw,bh,area in stats[1:]:
        if bw>=min_width and bh<=max_height and area>=.62*bw*bh:
            lines.append(((y0+y+.5*bh)/h,(x0+x)/w,(x0+x+bw)/w))
    if len(lines)==1:
        return lines[0]


def parse_product(glyphs, variables, scale):
    factors=[]
    for ch,l,t,r,b,*_ in sorted(glyphs,key=lambda p:p[1]):
        if ch in variables and b-t>=.55*scale:
            factors.append([ch,1,r,b])
        elif re.fullmatch(r'[2-9]',ch) and factors:
            latest=factors[-1]
            # PDF text boxes place an exponent near the upper right of
            # its base character. Do not accept a same-line digit.
            if not (-.002<=l-latest[2]<=.019 and .002<latest[3]-b<=1.5*scale
                    and b-t<.93*scale and latest[1]==1):
                return
            latest[1]=int(ch)
        else:
            return
    if factors:
        return tuple((ch,power) for ch,power,_,_ in factors)


def printed_fractions(q, gray, glyphs, variables):
    if gray is None or gray.ndim!=2 or gray.size==0 or not glyphs:
        return
    parts=q.get('parts') or []
    if len(parts)!=1 or q.get('startPage')!=q.get('endPage'):
        return
    top,bottom=parts[0]['top'],parts[0]['bottom']
    dots=[g for g in glyphs if top<g[2]<bottom and g[0] in '.．、']
    labels=[]
    for g in glyphs:
        if top<g[2]<bottom and g[0] in 'ABCD' and len(g[0])==1:
            if any(0<d[1]-g[3]<.009 and abs(d[4]-g[4])<.005 for d in dots):
                labels.append(g)
    labels.sort(key=lambda g:g[1])
    if [g[0] for g in labels]!=list('ABCD') or max(g[4] for g in labels)-min(g[4] for g in labels)>.012:
        return
    scale=float(np.median([glyph_size(g) for g in labels]))
    if not .004<=scale<=.032:
        return
    h,w=gray.shape
    rows={}
    for label,left,t,right,b,*_ in labels:
        idx='ABCD'.index(label)
        next_left=labels[idx+1][1] if idx<3 else min(.97,left+.22)
        bar=horizontal_rule(gray,right+.006,next_left-.008,b-.95*scale,b+.5*scale,
                            min_width=max(12,.63*scale*h),max_height=max(2,.2*scale*h))
        if not bar:
            return
        line,l,r=bar
        # Every glyph under or over the rule in the printed expression must
        # be accounted for. Use extra side clearance for right superscripts.
        span=[g for g in glyphs if l-.006<=g[1] and g[3]<=r+.008 and
              line-2.1*scale<=g[2] and g[4]<=line+2.1*scale]
        num=[g for g in span if g[4]<=line-.0006]
        den=[g for g in span if g[2]>=line+.0006]
        if len(num)+len(den)!=len(span):
            return
        n,d=(parse_product(bits,variables,scale) for bits in (num,den))
        if not n or not d:
            return
        rows[label]=(n,d)
    return rows


def linear_dimensions(factors, dimensions):
    return tuple(sum(dimensions[ch][axis]*power for ch,power in factors) for axis in range(3))


def dimension_check(q, gray, glyphs):
    if q.get('type')!='choice':
        return
    inferred=dimension_prompt(q.get('stem',''))
    if not inferred:
        return
    dimensions,target=inferred
    options=printed_fractions(q,gray,glyphs,dimensions)
    if not options:
        return
    matched=[]
    records={}
    for label,(num,den) in options.items():
        powers=tuple(a-b for a,b in zip(linear_dimensions(num,dimensions),linear_dimensions(den,dimensions)))
        if powers==target:
            matched.append(label)
        product=lambda pairs: ''.join(ch+(f'^{p}' if p!=1 else '') for ch,p in pairs)
        records[label]={'formula':product(num)+'/'+product(den),'dimension':powers}
    if not matched or (len(matched)!=1 and not q.get('multiple')):
        return
    detail='；'.join(f"{k} {v['formula']} → {v['dimension']}" for k,v in records.items())
    detail+=f'。目标量纲为 {target}，指数依次对应长度、质量、时间。'
    return dict(value=''.join(matched),method='分数线与上标定位、量纲指数比较',
                detail=detail,scope=SCOPE,options=records)


def significant(value,digits):
    dec=Decimal(value.numerator)/Decimal(value.denominator)
    quantum=Decimal(1).scaleb(dec.adjusted()-digits+1)
    return f'{dec.quantize(quantum,rounding=ROUND_HALF_UP):f}'


def spring_check(q):
    text=normalize(q.get('stem',''))
    if q.get('type') not in ('work','fill') or not all(word in text for word in ('弹簧','体积','伸长','劲度系数','小桶质量')):
        return
    density=re.search(r'水的密度为(\d+(?:\.\d+)?)(?:[×x]10\^?(\d{1,2}))?kg/m\^?3',text)
    gravity=re.search(r'重力加速度(?:为|取)(\d+(?:\.\d+)?)m/s\^?2',text)
    slope=re.search(r'斜率为(\d+(?:\.\d+)?)m\^?-2',text)
    intercept=re.search(r'截距为(\d+(?:\.\d+)?)m',text)
    variables=re.search(r'体积[a-zA-Z]?为横坐标.*?伸长量[a-zA-Z]?为纵坐标',text)
    if not all((density,gravity,slope,intercept,variables)):
        return
    rho=Fraction(density[1])*10**int(density[2] or 0)
    g,a,b=map(lambda m:Fraction(m[1]),(gravity,slope,intercept))
    if min(rho,g,a,b)<=0:
        return
    k=rho*g/a
    mass=k*b/g
    # Recover both measured intercept and slope from the two unknowns.
    if mass*g/k!=b or rho*g/k!=a:
        return
    digits=[int(x) for x in re.findall(r'保留([1-4])位有效数字',text)]
    if len(digits)!=2:
        return
    stiff,bucket=significant(k,digits[0]),significant(mass,digits[1])
    return dict(value=f'{stiff} N/m，{bucket} kg',partial=True,
                parts={'劲度系数':stiff,'小桶质量':bucket},
                method='胡克定律与拟合截距回代',
                detail=f'kx=(m+ρV)g，k=ρg/斜率={k} N/m，m=k×截距/g={mass} kg。回代斜率和截距均一致。',
                scope='仅复算劲度系数及小桶质量。弹簧原长需要独立读取刻度尺。')


def micrometer(q):
    text=normalize(q.get('stem',''))
    if not ('螺旋测微器' in text and '横截面直径' in text):return
    found=re.search(r'读数分别为(\d+\.\d{1,5})mm、(\d+\.\d{1,5})mm和(\d+\.\d{1,5})mm,则该样品横截面直径的平均值为_{2,}mm',text)
    if not found:return
    scale={len(v.partition('.')[2]) for v in found.groups()}
    if len(scale)!=1:return
    readings=list(map(Fraction,found.groups()))
    avg=sum(readings)/3
    if min(readings)<=0 or sum(r-avg for r in readings)!=0:return
    value=f'{float(avg):.{scale.pop()}f}'
    return dict(value=value+' mm',parts={'直径':value},partial=True,method='三次读数取平均及偏差和回代',
                detail='三次读数求和后除以 3，三个读数相对于平均值的偏差和为零。',
                scope='仅复算横截面直径，接线及其他空仍待核对。')

def solve(q, gray=None, glyphs=None):
    """Return verified quantities or choice labels only for complete evidence."""
    return spring_check(q) or micrometer(q) or dimension_check(q, gray, glyphs)

