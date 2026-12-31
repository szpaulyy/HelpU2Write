"""Read separate velocity plateaux, distribution guide lines and v²-h graphs."""
import re,math,itertools
import cv2,numpy as np
from geometry_n import checked


def horizontal(im,minimum):
    mask=cv2.morphologyEx((im<155).astype('uint8'),cv2.MORPH_OPEN,np.ones((1,minimum),np.uint8))
    return [tuple(map(int,row[:4])) for row in cv2.connectedComponentsWithStats(mask)[2][1:]]


def collision(q,im):
    if not all(t in q['stem'] for t in ['P、Q','小车N','碰撞','速度','时间极短']):return
    h,w=im.shape
    s=q['parts'][0]
    strokes=[(x,y,width) for x,y,width,t in horizontal(im,round(.045*w)) if s['top']<y/h<s['bottom'] and t<.006*h]
    # Two time axes with the same vertical position and four plateaux above each.
    axes=[v for v in strokes if v[2]>.17*w]
    if len(axes)!=2 or abs(axes[0][1]-axes[1][1])>.01*h:return
    ratios={};series={}
    for name,(x,y,b) in zip('PQ',sorted(axes)):
        seg=[(a,c,d) for a,c,d in strokes if y-.15*h<c<y and x-4<=a and a+d<=x+b+4 and d<.65*b]
        if len(seg)!=4:return
        left=sorted(c for a,c,d in seg if a<x+.25*b)
        right=sorted(c for a,c,d in seg if a>x+.4*b)
        if len(left)!=2 or len(right)!=2:return
        # Faster incident cart gives momentum to the slower one. The separating
        # speeds reverse order. Change in speed is measured in the same pixels.
        loss=right[1]-left[0];gain=left[1]-right[0]
        if min(gain,loss)<=8 or abs(gain-loss)<.007*h:return
        ratios[name]=gain/loss
        series[name]=[y-left[0],y-right[1]]
        series['N 与 '+name]=[y-left[1],y-right[0]]
    ratios['N']=1.
    order=sorted(ratios,key=ratios.get,reverse=True)
    hits=[];orders=[]
    for key,t in q['options']:
        terms=re.sub(r'\s','',t.upper()).split('>')
        if len(terms)!=3 or any(u not in ('MP','MN','MQ','M') for u in terms):return
        present=[u[1] for u in terms if len(u)==2]
        if len(set(present))!=len(present) or len(present)<2:return
        missing=set('PNQ')-set(present)
        labels=[u[1] if len(u)==2 else next(iter(missing)) for u in terms]
        orders.append(''.join(labels))
        if labels==order:hits.append(key)
    if len(set(orders))!=4 or len(hits)!=1:return
    q['plot']=dict(page=s['page'],kind='碰撞前后速度平台',series=series,unit='纵轴像素，同一子图内作差')
    return checked(hits[0],'速度平台差值与碰撞动量守恒',
        f"各图中两物体的动量变化量大小相同。测得 P/N 质量比约 {ratios['P']:.2f}，Q/N 约 {ratios['Q']:.2f}。缺失的选项下标按三个不同物体补全，需对照原图。")


def guides(q,im,rows,n):
    if not all(t in q['text'] for t in ['分布系数','配离子','AgY','pH','下列说法错误']):return
    h,w=im.shape
    lines=[(x,y,width) for x,y,width,t in horizontal(im,round(.23*w)) if t<=.005*h and .23*w<width<.42*w]
    if len(lines)<4:return
    axes=sorted(lines[:2])
    if abs(axes[1][1]-axes[0][1])>.008*h or axes[1][0]-axes[0][0]<.25*w:return
    low=next((y for a,y,b in lines[2:] if abs(b-axes[1][2])<.05*w and y>axes[1][1]+h*.08),None)
    if not low:return
    x,top,size=axes[1]
    # Find the vertical dashed projections independent of the text layer.
    dark=(im[top+3:low-3,x+6:x+size-6]<135).astype('uint8')
    proj=cv2.morphologyEx(dark,cv2.MORPH_OPEN,np.ones((max(4,round(h*.003)),1),np.uint8)).sum(0)
    peaks=[]
    for i in sorted(range(len(proj)),key=lambda i:-int(proj[i])):
        if proj[i]<.22*dark.shape[0]:break
        if all(abs(i-v)>.025*size for v in peaks):peaks.append(i)
    if len(peaks)!=3:return
    left,middle,right=[v+x+6 for v in sorted(peaks)]
    if abs(2*middle-left-right)>.015*size:return
    items=[item for row in rows if top/h<row['y']<(low+.018*h)/h for item in row.get('items',[row])]
    ticks=sorted([((v['x0']+v['x1'])*w/2,int(v['text'])) for v in items if v['y']>low/h and
                  re.fullmatch(r'[1-9]|1[0-4]',v['text']) and v['x0']*w>x])
    if len(ticks)<3:return
    # Reject isolated OCR errors in axis labels using the consensus of
    # evenly spaced ticks. Require at least three distinct supporting points.
    support=[]
    for (x0,a),(x1,b) in itertools.combinations(ticks,2):
        if x1-x0<5 or b<=a:continue
        good=[(pt,num) for pt,num in ticks if abs(a+(pt-x0)*(b-a)/(x1-x0)-num)<.17]
        if len(good)>len(support):support=good
        elif len(good)==len(support) and len(good)>=3 and good!=support:return
    if len(support)<3:return
    ticks=support
    slope,offset=np.polyfit([pt for pt,num in ticks],[num for pt,num in ticks],1)
    if slope<=0 or max(abs(slope*pt+offset-num) for pt,num in ticks)>.18:return
    labels=[]
    for g in (left,right):
        target=slope*g+offset
        extracted=[]
        for it in items:
            if not it['x0']*w-5<g<it['x1']*w+5 or abs(low-it['y']*h)>.025*h:continue
            # Dashes or ticks may be read as an extra 1 before/after the label.
            digits=re.sub(r'\D','',it['text'])
            for match in re.findall(r'(?=(\d{3}))',digits):
                if abs(int(match)/100-target)<.17:extracted.append(int(match)/100)
        if len(set(extracted))!=1:return
        labels.append(extracted[0])
    if abs(slope*middle+offset-sum(labels)/2)>.2:return
    q['plot']=dict(page=n,kind='分布系数交点及中间形态峰值',series={'pH':[labels[0],round(sum(labels)/2,2),labels[1]]},
                   unit='横轴标定后复读交点，峰位按两级平衡推得')
    # Bound the concentration of the diprotonated form from above. If even
    # the maximum possible HY cannot make H2Y exceed Y, the option is false.
    initial=re.search(r'初始浓度分别为-(\d)-1(\d\.\d\d)10molL×·和-(\d)-1(\d\.\d\d)10molL',q['stem'])
    if not initial:return
    total=float(initial[4])*10**(-int(initial[3]))
    for k,v in q['options']:
        v=re.sub(r'[\ue000-\uf8ff]','',v)
        m=re.fullmatch(r'\(\)-1-lgc\(Y\)/molL=(\d\.\d\d)\]·?时,\(\)\(\)\+2\+2cHY>cHY>c\(Y\)',v)
        if not m:continue
        # The flattened PDF can interchange the two species. Confirm their
        # order from a separate OCR pass with the subscript still present.
        if not any(re.search('c\\(HY[ +⁺]*\\)>c\\(H[₂2]Y[^)]*\\)>c\\(Y\\)',r['text'].replace(' ','')) for r in rows):continue
        y=10**(-float(m[1]))
        max_ratio=((total-y)/y)**2 * 10**(labels[0]-labels[1])
        if not 0<y<total or max_ratio>=.85:return
        return checked(k,'双曲线交点标定与配体守恒上界',
            f'交点 pH 约为 {labels[0]} 和 {labels[1]}。由两级平衡，二次质子化形态与游离配体之比等于单次质子化形态与游离配体之比的平方乘 10^({labels[0]}−{labels[1]})。由配体总量得该比值至多 {max_ratio:.3f}，小于 1。请核对该项化学式的上、下标。')


def slope_read(im):
    """Estimate slope from the grid after excluding horizontal and vertical lines."""
    h,w=im.shape
    image=np.where(im<160,0,255).astype('uint8')
    lines=[(x,y,b) for x,y,b,t in horizontal(image,round(.045*w)) if .18*w<b<.65*w and t<.008*h]
    if len(lines)<7:return
    a=lines[:7]
    y=np.array([r[1] for r in a])
    if np.std(np.diff(y))>2 or np.ptp([r[0] for r in a])>5:return
    dx=float(np.median([r[2] for r in a[:-1]]));dy=float(y[-1]-y[0])
    if not .95<dx/dy<1.05:return
    left=round(np.median([r[0] for r in a]))
    graph=im[y[0]:y[-1],left:left+round(dx)]
    line=cv2.HoughLinesP((graph<105).astype('uint8')*255,1,np.pi/720,32,minLineLength=.26*dx,maxLineGap=8)
    if line is None:return
    slopes=[(y1-y2)*dx/(x2-x1)/dy*6/.3 for x1,y1,x2,y2 in line.reshape(-1,4) if x2-x1>.21*dx and y1-y2>.17*dy]
    if not slopes or np.ptp(slopes)>1.1:return
    return float(round(float(np.median(slopes)),1))


def measure_work(q,images):
    if q['type']!='work' or not all(t in q['text'] for t in ('机械能守恒','纸带','0.05','0.30','6.0','斜率')):return
    for part in q['parts']:
        k=slope_read(images[part['page']])
        if k and 10<k<30:
            q['plot']=dict(page=part['page'],kind='速度平方与高度的拟合直线',series={'斜率估读':[k]},
                    unit='m/s²，按横轴 0 至 0.30、纵轴 0 至 6 标定，仅供对照')
            return
