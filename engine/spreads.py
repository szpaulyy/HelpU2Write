"""Recognise landscape two-page scans with a binding rule and duplicated leaves."""
import cv2
import numpy as np
from pathlib import Path


def split_pages(originals, folder):
    # Require multiple landscape pages and repeated evidence of a gutter.
    raw=[]
    for n,path in originals.items():
        gray=cv2.imdecode(np.fromfile(path,dtype=np.uint8),0)
        h,w=gray.shape
        if not 1.25<w/h<1.65:return None
        a,b=round(.36*w),round(.64*w)
        band=gray[round(.17*h):round(.85*h),a:b]
        density=(band<180).mean(0)
        x=a+int(np.argmax(density))
        rule=density.max()>.43 and (gray[round(.17*h):round(.85*h),x-12:x+12]<150).mean()<.17
        raw.append((n,path,x if rule else None,cv2.resize(gray,(420,300),interpolation=cv2.INTER_AREA)))
    if sum(t[2] is not None for t in raw)<2:return None
    logical=[]
    for i,(n,path,x,small) in enumerate(raw):
        if i:
            prior=raw[i-1][3]
            # Do not collapse pages merely sharing a header or a few lines.
            if small.std()>5 and prior.std()>5 and np.corrcoef(small.ravel(),prior.ravel())[0,1]>.91 and cv2.absdiff(small,prior).mean()<2:
                continue
        im=cv2.imdecode(np.fromfile(path,dtype=np.uint8),1)
        h,w=im.shape[:2]
        if not x:
            # The other scan of a repeated spread may retain its central line.
            following=raw[i+1] if i+1<len(raw) else None
            if following and following[2] and cv2.absdiff(following[3],small).mean()<3:x=following[2]
            elif (small[:,230:]<220).mean()<.001:x=w//2
            else:return None
        for left,right in [(0,x),(x,w)]:
            crop=im[:,left:right]
            if (crop<190).mean()<.0005:continue
            out=folder/f'leaf-{len(logical)+1}.png'
            cv2.imencode('.png',crop)[1].tofile(out)
            logical.append((out,dict(pdfPage=n,x0=left/w,x1=right/w)))
    return logical if len(logical)>len(raw) else None

def recognize(leaves):
    import agent_runtime as rt,dragon
    rows=[];files={}
    for i,(f,source) in enumerate(leaves,1):
        gray=cv2.imdecode(np.fromfile(f,dtype=np.uint8),0)
        # Thin digit strokes in reduced landscape scans are destroyed by a
        # median filter. Enlarge before recognition, retaining normalised boxes.
        scale=max(1.,2160/gray.shape[0])
        enlarged=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        lines=rt._ocr_lines(enlarged) or []
        for line in lines:
            # Exam seat labels often merge into a line with the question number.
            items=[it for it in line.get('items',[]) if it['x0']>.2]
            if items and line['x0']<.2 and .23<items[0]['x0']<.34 and items[0]['x1']>.6:
                line.update(x0=items[0]['x0'],text=' '.join(t['text'] for t in items),items=items)
        rows.append(dict(number=i,lines=lines,glyphs=[],source=source))
        files[i]=f
        dragon._cache.clear()
    return rows,files
