"""Local geometry for column reading order and answer positions around figures."""
import re
import cv2
import numpy as np


def columns(lines,gray):
    """Only split on a clear gutter with independent numbered stems on both sides."""
    h,w=gray.shape
    if w<h*.94:return
    parts=[item for ln in lines or [] for item in ln['items']]
    starts=[p for p in parts if re.match(r'^\d{1,2}[.．、)](?!\d)',p['text'].strip())]
    left=[p for p in starts if p['x0']<.18]
    right=[p for p in starts if .43<p['x0']<.68]
    if not left or not right:return
    if w<1.5*h and any(np.ptp([p['y'] for p in side])<.07 for side in (left,right)):return
    # Allow a spanning header above the first question but never cut body text.
    top=min(p['y']-.55*p['h'] for p in starts)
    region=gray[max(0,int(h*top)):int(h*.965)]<145
    if not region.size:return
    gap=max(5,round(.006*w))
    used=region.sum(axis=0)
    valid=[]
    for split in range(int(.39*w),int(.61*w)):
        if split+gap>w*min(p['x0'] for p in right):continue
        if used[split-gap:split+gap].max()>h*.003:continue
        if any(p['x0']<split/w<p['x1'] and p['y']>=top for p in parts):continue
        valid.append(split)
    if valid:
        spans=np.split(valid,np.where(np.diff(valid)>1)[0]+1)
        return int(np.median(max(spans,key=len)))


def printed_choice(gray,lines,row,boundary):
    """Follow the OCR stem to the options, including lines below an illustration."""
    h,w=gray.shape
    matches=[]
    for ln in lines:
        if ln['y']<row-.008:continue
        if ln['y']>=boundary-.005 or re.match(r'^\s*(?:[（(]\s*A\s*[）)]|A[.．、，,])',ln['text']):break
        # OCR can drop a detached closing parenthesis on a continuation page.
        # In that case the left arc must coincide with the OCR line end.
        open_end=bool(re.search(r'[（(]\s*$',ln['text']))
        if not open_end and not re.search(r'[（(]\s*[)）]',ln['text']):continue
        # A large diagonal watermark can be merged into the same OCR row.
        # Use the geometry of the actual bracket-bearing text fragment.
        marked=[it for it in ln.get('items',[]) if re.search(r'[（(]\s*[)）]',it['text'])]
        if len(marked)==1:ln=marked[0]
        cy=round(ln['y']*h)
        em=max(12,round(ln['h']*h))
        y0,y1=max(0,cy-em),min(h,cy+em)
        band=(gray[y0:y1]<155).astype('uint8')
        contours=cv2.findContours(band,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
        arcs=[]
        for x,y,a,b in sorted(cv2.boundingRect(c) for c in contours):
            end=ln['x1']+max(.05,6.5*em/w) if open_end else ln['x1']+.05
            if x/w<ln['x0']-.012 or (x+a)/w>end:continue
            # A tall inline expression can inflate OCR height even when the
            # terminal answer parentheses are printed in ordinary body type.
            terminal=(x/w>=ln['x1']-.075 and re.search(r'[（(]\s*[)）]\s*$',ln['text']))
            if not (em*(.40 if terminal else .46)<=b<=em*1.35 and .12*b<=a<=.57*b):continue
            if abs(y0+y+b/2-cy)>.38*em:continue
            # A real parenthesis curves outwards at mid-height.
            patch=band[y:y+b,x:x+a]
            j=max(2,b//4)
            ends=np.vstack((patch[:j],patch[-j:]))
            center=patch[j:-j]
            if not ends.any() or not center.any():continue
            turn=np.where(ends)[1].mean()-np.where(center)[1].mean()
            arcs.append((x,x+a,y0+y+b/2,b,turn))
        for l,r in zip(arcs,arcs[1:]):
            if open_end and abs(l[1]-ln['x1']*w)>.8*em:continue
            if l[4]<.35 or r[4]>-.35:continue
            high=max(l[3],r[3])
            if abs(l[2]-r[2])>.21*high or min(l[3],r[3])<.72*high:continue
            if not .9*high<r[0]-l[1]<6.5*high:continue
            mid=(l[2]+r[2])/2
            empty=gray[max(0,int(mid-.5*high)):int(mid+.5*high),l[1]+1:r[0]-1]
            if not empty.size or (empty<165).mean()>.012:continue
            half=high*.82+2
            matches.append([l[1]/w,max(0,(mid-half)/h),r[0]/w,min(1,(mid+half)/h)])
    if len(matches)==1:return [round(t,4) for t in matches[0]]


def blank_margin(gray,lines,q,boundary):
    """No printed slot: allow an empty strip after a single-line four-option stem."""
    if not q.get('optionTable') and [k for k,_ in q.get('options',())]!=list('ABCD'):return
    rows=[ln for ln in lines if q['y']-.005<=ln['y']<boundary-.005]
    first=next((i for i,ln in enumerate(rows) if re.match(r'^\s*(?:A[.．、，,]|[（(]A[）)])',ln['text'])),None)
    if q.get('optionTable'):
        first=next((i for i,ln in enumerate(rows) if ln['text'].strip().startswith('选项 ')),None)
    if not first:return
    ln=rows[first-1]
    if first>1 and not re.search(r'(?:的是|为|属于|正确的|错误的|[？?。:：])\s*$',ln['text']):return
    h,w=gray.shape
    em=max(12,round(ln['h']*h))
    cy=int(ln['y']*h)
    l=round(ln['x1']*w+.55*em)
    r=l+round(2.2*em)
    t,b=cy-round(.78*em),cy+round(.75*em)
    if r>.96*w or t<0 or b>=h or b+2>h*(rows[first]['y']-rows[first]['h']*.5):return
    if (gray[t:b,l:r]<185).any():return
    return [round(v,4) for v in (l/w,t/h,r/w,b/h)]


def number_margin(gray,lines,q):
    """Use only a physically empty patch directly left of a confirmed stem number."""
    keys={k for k,v in q.get('options',[]) if v.strip()}
    if len(keys)<2 or not q.get('printed'):return
    row=next((ln for ln in lines if abs(ln['y']-q['y'])<.005
              and re.match(r'^\s*'+str(q['printed'])+r'[.．、,，)]',ln['text'])),None)
    if row is None:return
    h,w=gray.shape
    em=min(round(.025*h),max(12,round(row['h']*h)))
    mid=round(row['y']*h)
    right=round(row['x0']*w-.29*em)
    left=max(round(.009*w),right-round(1.6*em))
    top,bottom=mid-round(.64*em),mid+round(.64*em)
    if top<1 or bottom>=h or right-left<max(15,.84*em):return
    if (gray[top-1:bottom+1,left-1:right+2]<182).any():return
    return [round(v,4) for v in (left/w,top/h,right/w,bottom/h)]
