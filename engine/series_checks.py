"""Read axes and markers for population and grouped observational plots."""
import cv2,numpy as np,re
from geometry_n import checked

def bands(y):
    if not len(y):return []
    return np.split(y,np.where(np.diff(y)>1)[0]+1)

def lines(gray,part):
    h,w=gray.shape
    top=int(part['top']*h)
    area=(gray[top:int(part['bottom']*h)]<140).astype('uint8')
    vertical=cv2.morphologyEx(area,cv2.MORPH_OPEN,np.ones((round(.049*h),1),np.uint8))
    return sorted((int(x),int(y+top),int(length)) for x,y,d,length,count in cv2.connectedComponentsWithStats(vertical)[2][1:] if d<.006*w)

def population(q,n,part,gray,rows):
    t=q['stem']
    cap=re.search(r'自然条件下猕猴种群的环境容纳量约为(\d{2,5})只',t)
    if not cap or not all(v in t for v in ('游客的投喂','固定投食','致使猕猴种群数量快速增长','下列叙述正确')):return
    capacity=int(cap[1])
    axes=lines(gray,part)
    if len(axes)!=2:return
    (x,y,length),(r,t2,height)=axes
    h,w=gray.shape
    if abs(y-t2)+abs(length-height)>.008*h or not .13*w<r-x<.6*w:return
    b=y+length-1
    # Derive both pitch and scale, rejecting axes whose coordinates disagree.
    items=[v for row in rows for v in row.get('items',[row])]
    labels=[(v['y']*h,float(v['text'])) for v in items if re.fullmatch(r'\d{2,5}',v['text']) and x-.05*w<v['x0']*w<x and y-5<v['y']*h<b]
    if len(labels)<4:return
    pts=np.array(labels)
    slope,intercept=np.polyfit(pts[:,0],pts[:,1],1)
    if slope>=0 or max(abs(pts[:,1]-pts[:,0]*slope-intercept))>10 or abs(slope*b+intercept)>20:return
    years=[int(v) for row in rows if b<h*row['y']<b+.025*h for v in re.findall(r'(?:19|20)\d\d',row['text'])]
    if len(years)<5 or len(set(np.diff(years)))!=1 or years[0]>=years[-1]:return
    for offset in range(round(.0036*h),round(.0015*h),-1):
        ticks=[x+np.mean(seg) for seg in bands(np.flatnonzero(gray[b-offset,x:r]<150))]
        if len(ticks)==len(years) and np.std(np.diff(ticks))<.003*w:break
    else:return
    step=(ticks[-1]-ticks[0])/(years[-1]-years[0])
    if step<4:return
    # Take the last isolated point beyond the end of the second polyline.
    end=years[-1]+2
    col=round(ticks[-1]+2*step)
    if not col<r-.004*w:return
    last=bands(np.flatnonzero(gray[y:b-round(.006*h),col]<150))
    if len(last)!=1 or len(last[0])<.002*h:return
    value=round((y+np.mean(last[0]))*slope+intercept)
    if value<=capacity*1.1:return
    # Reject a graph with no earlier separation between the two curves.
    earlier=round(ticks[-1]-3*step)
    clusters=bands(np.flatnonzero(gray[y:b-round(.006*h),earlier]<150))
    if len(clusters)<2:return
    q['plot']=dict(page=n,kind='双纵轴图',series={'左轴自然容纳量':[capacity],f'{end} 年末端估读':[value]},unit='只，估读值取整。右轴为事件数，不能当作种群数量。')
    hits=[]
    for k,v in q['options']:
        if re.fullmatch('调查期间猕猴种群的λ>1,若现有条件不变,种群数量会持续增长',v):ok=False
        elif re.fullmatch(r'\d{4}年人猴冲突事件减少,是因为猕猴种群数量接近自然条件下的环境容纳量',v):ok=False
        elif (m:=re.fullmatch(r'(\d{4})年后,猕猴种群数量超过自然条件下环境容纳量的主要原因是人为投食',v)):
            if int(m[1])!=years[-1]:return
            ok=True
        elif v=='为保护猕猴和减少人猴冲突,应适时迁出部分猕猴族群达到人与动物和谐相处':ok=True
        else:return
        if ok:hits.append(k)
    if hits:
        result=checked(''.join(sorted(hits)),'双纵轴刻度拟合与环境容纳量比较',f'按左轴估读，末端约 {value} 只，超过自然容纳量 {capacity} 只。题干明确投食促进增长。不能由短期增长外推永续增长，也不能由同期变化认定冲突的成因。')
        result['scope']='末端按种群曲线读取，适度迁出的选项属于生态管理判断，仍需核对图例及题意。'
        return result

def paired(q,n,part,gray,rows):
    if not all(v in q['stem'] for v in ('亲和力','耗竭程度','肿瘤生长','正相关')):return
    axes=lines(gray,part)
    if len(axes)!=2:return
    (x,y,length),(r,t2,height)=axes
    h,w=gray.shape
    if abs(y-t2)+abs(length-height)>.006*h:return
    items=[v for row in rows for v in row.get('items',[row])]
    labels=sorted((v['text'],round(w*(v['x0']+v['x1'])/2)) for v in items if v['text'] in ('低亲和力','高亲和力') and v['x0']*w>r)
    if len(labels)!=2 or not any(v['text']=='100' and abs(v['y']*h-t2)<.006*h for v in items):return
    series={}
    for name,col in labels:
        crop=gray[t2+5:t2+height-10,col-round(.012*w):col+round(.012*w)]
        points=bands(np.flatnonzero((crop<140).sum(1)>=2))
        if not 2<=len(points)<=8:return
        series[name]=[round(100*(1-(5+np.mean(a))/height),1) for a in points]
    if not min(series['高亲和力'])>max(series['低亲和力']):return
    q['plot']=dict(page=n,kind='分组散点图',series=series,unit='%，相邻点可能粘连，仅核对组间方向。体积曲线不能单独确认整体免疫状态。')

