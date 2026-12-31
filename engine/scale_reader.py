"""Read horizontal rulers with two visible colored guide lines and decimal subdivisions."""
import numpy as np
import cv2,re

def regions(mask):
    idx=np.flatnonzero(mask)
    if not len(idx):return []
    return np.split(idx,np.where(np.diff(idx)>1)[0]+1)

def read_scale(image,lines,top,bottom):
    h,w=image.shape[:2]
    for row in lines:
        if not top<row['y']<bottom:continue
        labels=[]
        for t in row.get('items',[]):
            m=re.fullmatch(r'(\d{1,3})(?:cm)?',t['text'].replace(' ',''))
            if m:labels.append((int(m[1]),(t['x0']+t['x1'])*w*.5))
        if len(labels)<3 or labels[0][0]!=0:continue
        for (v,x),(u,r) in zip(labels,labels[1:]):
            if u-v!=1 or not .026*w<r-x<.12*w:continue
            unit=r-x
            cy=int(h*row['y'])
            l=max(0,int(x-.11*unit));right=min(w,int(r+.11*unit))
            band=max(0,int(cy-.68*unit))
            gray=cv2.cvtColor(image[band:cy,l:right],cv2.COLOR_BGR2GRAY)
            if gray.size==0:continue
            edge=(gray<145).sum(1)
            if max(edge)<.79*gray.shape[1]:continue
            y=band+int(np.argmax(edge))
            tick=cv2.cvtColor(image[y+2:y+round(.24*unit),l:right],cv2.COLOR_BGR2GRAY)<158
            lengths=tick.sum(0)
            peaks=regions(lengths>.066*unit)
            if len(peaks)<11:continue
            centers=np.array([l+i.mean() for i in peaks])
            start=int(np.argmin(abs(centers-x)))
            values=centers[start:start+11]
            if len(values)!=11 or abs(values[-1]-r)>.075*unit:continue
            if np.max(abs(np.diff(values)-unit/10))>.035*unit:continue
            if min(max(lengths[peaks[start]]),max(lengths[peaks[start+10]]))<.13*unit:continue
            a=image[max(0,y-round(.7*unit)):y].astype('int16')
            cyan=(a[:,:,0]>a[:,:,2]+35)&(a[:,:,1]>a[:,:,2]+15)
            guides=regions(cyan.sum(0)>.07*unit)
            ends=[c.mean() for c in guides if values[0]<c.mean()<values[-1] and len(c)<.08*unit]
            if len(ends)!=1 or not any(abs(c.mean()-labels[0][1])<.06*unit for c in guides):continue
            reading=float(v+(ends[0]-values[0])/(values[-1]-values[0]))
            interp=float(np.interp(ends[0],values,np.arange(11)/10+v))
            if abs(interp-reading)>.018:continue
            return f'{reading:.2f}',dict(guide=round(float(ends[0]),2),left=values[0],right=values[-1],
                                         labels=[v,u],byMinorTicks=round(interp,3))
