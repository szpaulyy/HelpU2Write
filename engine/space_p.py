"""Place a completed long answer under its own question when there is enough clear paper."""
import base64,io
import cv2
import numpy as np
from PIL import Image

def region(q,gray):
    if q.get('hold') or q.get('slots') or q.get('type')!='work' or not q.get('parts'):return
    s=q['parts'][-1]
    if s['page']!=q.get('endPage'):return
    h,w=gray.shape
    l=round(max(.055,min(.2,q.get('x0',.09)+.018))*w)
    r=round(w*.935)
    a,b=round(s['top']*h),min(round(s['bottom']*h),round(.96*h))
    if not 0<=a<b<=h or not 0<l<r<w:return
    roi=gray[a:b,l:r]
    # Preserve thin letters and diagrams as well as the text layer.
    dark=(roi<184).astype('uint8')
    lines=np.flatnonzero(dark.sum(1)>=3)
    if not len(lines):return
    top=a+int(lines[-1])+1+max(8,round(.005*h))
    bottom=b-max(6,round(.003*h))
    if bottom-top<.024*h:return
    window=gray[top:bottom,l:r]
    if (window<142).any() or (window<205).mean()>.001:return
    return dict(page=s['page'],box=[round(l/w,7),round(top/h,7),round(r/w,7),round(bottom/h,7)],size=[w,h])

def place(ink,room):
    if not room or len(ink)!=1 or ink[0].get('kind')!='note':return ink
    if not isinstance(room,dict) or type(room.get('page'))!=int or not 1<=room['page']<=99:return ink
    size=room.get('size');box=room.get('box')
    if not isinstance(size,list) or len(size)!=2 or not all(type(i)==int and 80<=i<=12000 for i in size):return ink
    if not isinstance(box,list) or len(box)!=4 or not all(type(x)in (int,float) and 0<=x<=1 for x in box):return ink
    l,t,r,b=box
    if l>=r or t>=b:return ink
    w,h=size
    tile=Image.open(io.BytesIO(base64.b64decode(ink[0]['image'].split(',')[1])))
    u,v=tile.size
    factor=min(1.10,((r-l)*w-4)/u,((b-t)*h-4)/v)
    if factor<.79:return ink
    box=[l+2/w,t+2/h,l+(u*factor+2)/w,t+(v*factor+2)/h]
    return [dict(ink[0],kind='space',page=room['page'],box=box)]
