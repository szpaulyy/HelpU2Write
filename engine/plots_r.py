"""Use the printed axes, bars and legend marks for optical and sound diagrams."""
import cv2,numpy as np,re
from geometry_n import checked
from recover_p import read_digits,stretch
from PIL import Image,ImageDraw,ImageFont

def parts(mask):return cv2.connectedComponentsWithStats(mask.astype('uint8'))[2][1:]
def letter(tile):
    ranks=[]
    for style in ('times.ttf','timesi.ttf'):
        font=ImageFont.truetype('C:/Windows/Fonts/'+style,48)
        for c in 'ABCD':
            layer=Image.new('L',(80,80));ImageDraw.Draw(layer).text((10,4),c,font=font,fill=255)
            ranks.append((float(np.abs(stretch(np.array(layer))-stretch(tile.astype('uint8')*255)).mean()),c))
    ranks.sort()
    if ranks[0][0]<.28 and min(v for v,k in ranks if k!=ranks[0][1])-ranks[0][0]>.025:return ranks[0][1]

def fringes(q,im,n,lines):
    h,w=im.shape[:2]
    mask=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)<180
    boxes=parts(mask)
    frames=[a for a in boxes if a[2]>.44*w and a[3]>.32*h]
    if len(frames)!=1:return
    x,y,u,v,_=frames[0]
    colors=[s[0]for s in lines if re.fullmatch('[红紫][光兴]',s)]
    if sorted(colors)!=['紫','红']:return
    region=mask[y:y+v,x:x+u]
    edges=np.flatnonzero(region.mean(0)>.88)
    walls=[x+int(np.mean(g))for g in np.split(edges,np.where(np.diff(edges)>1)[0]+1)if len(g)]
    if len(walls)!=5:return
    data={};ok=[]
    for start,end in zip(walls,walls[1:]):
        tag=[(a,b,c,d)for a,b,c,d,_ in boxes if start<a<end and y+v<b and .06*v<d<.2*v]
        if len(tag)!=1:return
        a,b,c,d=tag[0];k=letter(mask[b:b+d,a:a+c])
        if not k or k in data:return
        intervals=[];regular=True
        for i in (0,1):
            bars=sorted((a+c/2,c)for a,b,c,d,z in boxes if start<a<end and y+i*v/2<b<y+(i+1)*v/2
                        and .24*v<d<.44*v and z>.80*c*d)
            if len(bars)<4:return
            centers,widths=zip(*bars);gaps=np.diff(centers)
            if np.ptp(widths)>2 or np.ptp(gaps)>2:regular=False
            intervals.append(round(float(np.mean(gaps)),2))
        data[k]=intervals
        if regular and intervals[colors.index('红')]>1.12*intervals[colors.index('紫')]:ok.append(k)
    if len(ok)!=1:return
    q['plot']=dict(page=n,kind='双缝条纹间距',series=data,unit='每组按上、下两行顺序列出平均间距，单位为像素。')
    return checked(ok[0],'条纹中心距与等间隔判别','双缝间距与屏距固定时，条纹间距正比于波长。排除间隔明显不均匀的图，红光条纹应比紫光更疏。')

def wave(q,im,n):
    b,g,r=cv2.split(im.astype('int16'))
    pink=(r-g>55)&(b-g>10)
    signals=[v for v in parts(pink)if v[2]>.1*im.shape[1]and v[3]>.16*len(im)]
    if len(signals)!=1:return
    x,y,w,h,_=signals[0]
    black=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)<180
    comps=parts(black)
    tags={}
    for l,t,u,v,z in comps:
        if not (x<l<x+w and y-.08*h<t<y+h and .11*h<v<.24*h and abs(u-v)<3):continue
        inner=[(a,b,c,d)for a,b,c,d,_ in comps if l<a<a+c<l+u and t<b<b+d<t+v and d>.45*v]
        if len(inner)!=1:return
        a0,b0,c0,d0=inner[0]
        label=read_digits((~black[b0:b0+d0,a0:a0+c0]).astype('uint8')*255)
        if label not in ('1','2') or label in tags:return
        tags[label]=(int(l+u/2),int(t+v/2))
        black[t:t+v,l:l+u]=False
    if len(tags)!=2:return
    black &= (r-g<24)
    roi=black[y:y+h,x:x+w].copy()
    roi[:,:5]=False
    axis=int(np.argmax(roi.sum(1)))
    if roi[axis].mean()<.9 or abs(axis-h*.5)>.1*h:return
    roi[axis-2:axis+3]=False
    def peaks(mask):
        ys,xs=np.where(mask)
        if len(xs)<w:return
        span=int(np.ptp(ys))
        if span<.25*h:return
        xs=np.unique(xs[ys<ys.min()+span*.07])
        groups=[g for g in np.split(xs,np.where(np.diff(xs)>5)[0]+1) if len(g)>4]
        if len(groups)<2:return
        period=float(np.median(np.diff([np.mean(g)for g in groups])))
        return [span,round(period,1)]
    masks=[pink[y:y+h,x:x+w],roi]
    signals=[peaks(m) for m in masks]
    if not all(signals):return
    order=[]
    for label in '12':
        a,b=tags[label]
        distances=[]
        for mask in masks:
            yy,xx=np.where(mask)
            distances.append(float(np.hypot(xx+x-a,yy+y-b).min()))
        if abs(distances[0]-distances[1])<.025*h:return
        order.append(int(np.argmin(distances)))
    if len(set(order))!=2:return
    s,t=[signals[i]for i in order]
    if any(abs(u-v)<.1*max(u,v)for u,v in zip(s,t)):return
    target=('靠近' if t[1]<s[1] else '远离')+'竖直天线,'+('靠近' if t[0]<s[0] else '远离')+'水平天线'
    hits=[k for k,v in q['options']if v.strip().rstrip('。')==target]
    if len(hits)!=1:return
    q['plot']=dict(page=n,kind='两条声波的峰峰值与周期',series={'图①':s,'图②':t},unit='分别为峰峰值和同向峰距，单位为像素。由圈号与曲线的距离匹配。')
    return checked(hits[0],'波形读数和题设控制关系','周期缩短对应音调变高，振幅减小对应声音变小。由图①到图②应'+target+'。')

def scan(q,pages,files):
    if q.get('hold') or q.get('type')!='choice' or q.get('multiple')or len(q.get('parts',[]))!=1:return
    t=q['stem']
    bands='红光和紫光的双缝干涉图样' in t and '符合' in t and '不符合' not in t
    if not bands and not all(x in t for x in ('靠近竖直天线时,音调变高','靠近水平天线时,声音变小','图像1变成图像2')):return
    s=q['parts'][0];n=s['page']
    if n not in files:return
    im=cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),1)
    if im is None:return
    im=im[round(s['top']*len(im)):round(s['bottom']*len(im))]
    if not im.size:return
    lines=[r['text']for r in pages[n]['lines']if s['top']<r['y']<s['bottom']]
    return fringes(q,im,n,lines) if bands else wave(q,im,n)

