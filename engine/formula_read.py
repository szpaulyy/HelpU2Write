"""Recover displaced terms from original pixels, using the existing local OCR."""
import re
import cv2
import numpy as np


def compact(s):
    return re.sub(r'\s+','',s).replace('−','-').replace('，',',').replace('（','(').replace('）',')')


def raised_power(gray,part):
    """Require a raised, short component between two inequality signs."""
    formula=compact(part['text'])
    match=re.fullmatch(r'A=\{x\|(-?\d+)<x([1-9])<(-?\d+)\},B=\{-?\d+(?:,-?\d+)*\}',formula)
    if not match:return
    h,w=gray.shape
    x0,x1=(round(part[k]*w) for k in ('x0','x1'))
    y0=max(0,round((part['y']-.65*part['h'])*h))
    y1=round((part['y']+.75*part['h'])*h)
    cs=cv2.findContours((gray[y0:y1,x0:x1]<150).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    boxes=sorted(cv2.boundingRect(c) for c in cs if cv2.boundingRect(c)[3]>.22*h*part['h'])
    raised=[]
    for a,b,c,d in zip(boxes,boxes[1:],boxes[2:],boxes[3:]):
        if not (.19*(x1-x0)<b[0]<.6*(x1-x0)):continue
        if (abs(a[1]-d[1])<=.3*a[3] and abs(a[3]-d[3])<=.3*a[3]
                and .6*a[3]<=b[3]<=1.3*a[3] and .4*a[3]<c[3]<.95*a[3]
                and c[1]+c[3]<b[1]+.32*b[3] and 0<=c[0]-b[0]-b[2]<b[3]*.8):
            raised.append(c)
    if len(raised)==1:
        return formula[:match.start(2)]+'^'+formula[match.start(2):]


def read_fraction(gray,left,right):
    """Isolate numerator and denominator on either side of a measured rule."""
    from src.p0_personal_v03.paddle import PaddleOCR
    h,w=gray.shape
    em=round(left['h']*h)
    mid=round(left['y']*h)
    x0=round(left['x1']*w)
    x1=round(right['x0']*w)
    if not (12<=em and 1.1*em<=x1-x0<=5*em and 1.4*em<mid<h-1.4*em):return
    top=mid-em//2
    band=(gray[top:mid+em//2,x0:x1]<150).astype('uint8')
    rules=[cv2.boundingRect(c) for c in cv2.findContours(band,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
           if cv2.boundingRect(c)[2]>.75*(x1-x0) and cv2.boundingRect(c)[3]<=.12*em]
    if len(rules)!=1:return
    x,y,length,thickness=rules[0]
    y+=top
    lo=max(0,x0+x-round(.13*em))
    hi=min(w,x0+x+length+round(.13*em))
    depth=round(1.2*em)
    crops=[gray[y-depth:y-2,lo:hi],gray[y+thickness+2:y+depth+1,lo:hi]]
    reads=PaddleOCR().recognize([cv2.cvtColor(im,cv2.COLOR_GRAY2RGB) for im in crops])
    if len(reads)!=2 or min(v['score'] for v in reads)<.65:return
    num,den=[compact(v['text']) for v in reads]
    if re.fullmatch('[a-z]',num) and re.fullmatch(num+r'[+-]\d{1,3}',den):
        return num+'/('+den+')'


def refine(gray,questions,ocr_lines,parse):
    """A second pass is triggered by missing definitions or a missing left operand."""
    if not any(re.match(r'^(已知集合,?则|若=)',compact(q['stem'])) for q in questions):return
    lines=ocr_lines(gray) or []
    changes=[]
    for i,line in enumerate(lines):
        if len(line['items'])!=2:continue
        left,right=line['items']
        start=compact(left['text'])
        end=compact(right['text'])
        if re.fullmatch(r'\d+[.、]已知集合',start) and end.startswith(',则') and i:
            source=lines[i-1]
            if len(source['items'])!=1:continue
            p=source['items'][0]
            if not (0<line['y']-p['y']<p['h'] and left['x1']-.01<=p['x0']<p['x1']<=right['x0']+.01):continue
            expr=raised_power(gray,p)
            remove=[i-1]
        elif re.fullmatch(r'\d+[.、]若',start) and end.startswith('=') and i and i+1<len(lines):
            expr=read_fraction(gray,left,right)
            remove=[i-1,i+1]
            if not expr:continue
            if any(lines[j]['x0']<left['x1']-.018 or lines[j]['x1']>right['x0']+.018
                   or abs(lines[j]['y']-line['y'])>left['h'] for j in remove):continue
            if compact(lines[i+1]['text'])!=expr.split('(')[1][:-1]:continue
        else:continue
        if expr:changes.append((i,remove,start+expr+end))
    if not changes:return
    revised=list(lines)
    for i,remove,s in changes:
        revised[i]=dict(lines[i],text=s)
        for j in remove:revised[j]=None
    try:reparsed=parse([line for line in revised if line])
    except ValueError:return
    if [q['q'] for q in reparsed]!=[q['q'] for q in questions]:return
    for original,new in zip(questions,reparsed):
        if not any(abs(lines[i]['y']-original['y'])<.012 for i,_,_ in changes):continue
        if not re.match(r'^(已知集合,?则|若=)',compact(original['stem'])):continue
        if [k for k,_ in new['options']]!=list('ABCD'):continue
        original.update(stem=new['stem'],options=new['options'],initialStem=original['stem'],
                        reread='原灰度二次识别，按印刷上标或分数线还原。请核对原图。')
