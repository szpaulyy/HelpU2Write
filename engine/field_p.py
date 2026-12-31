"""Read solid traces separately from colored guide lines on physics diagrams."""
from fractions import Fraction
import re

import cv2
import numpy as np

from geometry_n import checked


def _items(page, part, width, height):
    return [(r['text'], (r['x0']+r['x1'])*width/2, r['y']*height)
            for row in page['lines'] for r in row.get('items', [])
            if part['top'] < r['y'] < part['bottom']]


def _traces(image, left, top, right, bottom):
    if not 0 <= left < right <= image.shape[1] or not 0 <= top < bottom <= image.shape[0]:
        return []
    region=image[top:bottom, left:right].max(2)
    dark=(region<105).astype('uint8')
    shortest=max(16,round(.13*(right-left)))
    lines=cv2.HoughLinesP(dark,1,np.pi/720,threshold=shortest//2,
                        minLineLength=shortest,maxLineGap=4)
    if lines is None:
        return []
    result=[]
    for a,b,c,d in lines.reshape(-1,4):
        x,y,u,v=map(int,(a+left,b+top,c+left,d+top))
        result.append((x,y,u,v) if x<=u else (u,v,x,y))
    return result


def _unique(values, tolerance):
    return float(np.median(values)) if values and np.ptp(values)<=tolerance else None


def _axis(image, items, title, limit, caption):
    height,width=image.shape[:2]
    TX,TY=title
    left=max(0,round(TX-.04*width))
    edge=round(limit)
    bottom=round(caption-.011*height)
    traces=_traces(image,left,round(TY-.012*height),edge,bottom)
    vertical=[(x+u)/2 for x,y,u,v in traces if abs(x-u)<=2 and abs(y-v)>.05*height
              and TX-.03*width<x<TX+.004*width and min(y,v)<TY+.012*height]
    ox=_unique(vertical, .005*width)
    if ox is None:
        return
    horizontal=[(y+v)/2 for x,y,u,v in traces if abs(y-v)<=2 and u-x>.10*width
                and abs(x-ox)<.012*width]
    oy=_unique(horizontal,.004*height)
    if oy is None:
        return
    times=[(Fraction(t),x,y) for t,x,y in items
           if re.fullmatch(r'[1-9]\d?\.0',t) and ox+.024*width<x<edge
           and 0<y-oy<.017*height]
    zero=[y for t,x,y in items if t=='0' and abs(x-ox)<.021*width and abs(y-oy)<.017*height]
    if len(times)!=2 or len(zero)!=1:
        return
    times.sort()
    ratios=[(x-ox)/float(t) for t,x,_ in times]
    if np.ptp(ratios)>max(ratios)*.07:
        return
    ordinates=[(Fraction(t),y) for t,x,y in items
               if re.fullmatch(r'-?0\.\d{1,3}',t) and 0<ox-x<.035*width
               and TY<y<bottom]
    return ox,oy,times,ordinates,traces


def magnetic(q, page_number, image, page, part):
    text=re.sub(r'\s+','',q['text'])
    if not all(term in text for term in ('单匝正方形导体框','ab边中点位于磁场边界',
            'ad边与磁场边界平行','竖直向下','顺时针方向为电流正方向',
            '导体框解除固定','向右的初速度','磁场不再随时间变化')):
        return
    h,w=image.shape[:2]
    items=_items(page,part,w,h)
    titles=[[(x,y) for t,x,y in items if re.fullmatch(pattern,t)]
            for pattern in (r'↑?B/T',r'↑?I/?A')]
    captions=[[(x,y) for t,x,y in items if t==f'图({key})'] for key in 'bc']
    if any(len(v)!=1 for v in titles+captions):
        return
    (tb,), (ti,)=titles
    if ti[0]-tb[0]<.16*w or abs(tb[1]-ti[1])>.018*h:
        return
    b=_axis(image,items,tb,ti[0]-.045*w,captions[0][0][1])
    i=_axis(image,items,ti,ti[0]+.17*w,captions[1][0][1])
    if not b or not i:
        return
    bx,by,bt,levels,bl=b
    ix,iy,it,currents,il=i
    if len(levels)<3 or len(currents)!=1 or currents[0][0]>=0:
        return
    ratios=[(by-y)/float(v) for v,y in levels if v>0 and y<by]
    if len(ratios)!=len(levels) or np.ptp(ratios)>max(ratios)*.06:
        return
    slopes=[(x,y,u,v) for x,y,u,v in bl if abs(x-bx)<.009*w
            and abs(u-bt[0][1])<.008*w and .012*h<v-y<.06*h]
    if not slopes or bt[0][0]!=it[0][0] or bt[1][0]!=it[1][0]:
        return
    def value_at(ordinate):
        values=[v for v,y in levels if abs(y-ordinate)<.004*h]
        return values[0] if len(values)==1 else None
    starts={value_at(y) for x,y,u,v in slopes}
    ends={value_at(v) for x,y,u,v in slopes}
    if len(starts)!=1 or len(ends)!=1 or None in starts|ends:
        return
    plateau,yval=currents[0]
    if yval<=iy or not any(abs(x-it[0][1])<.008*w and abs(u-it[1][1])<.008*w
                           and abs(y-yval)<.004*h and abs(y-v)<=2 for x,y,u,v in il):
        return
    # The first schematic must show its dashed boundary splitting a square in half.
    box_right=round(bx-.047*w)
    box_left=round(bx-.245*w)
    top=round(tb[1]+.02*h); bottom=round(captions[0][0][1]-.01*h)
    color=image[top:bottom,box_left:box_right]
    cyan=(color[:,:,0].astype(int)-color[:,:,2]>50).astype('uint8')
    columns=cyan.sum(0)
    candidates=np.flatnonzero(columns>.24*(bottom-top))
    boundary=_unique(candidates.tolist(), .005*w)
    if boundary is None:
        return
    border=_traces(image,box_left,top,box_right,bottom)
    edge_pairs=[(x,u,y) for x,y,u,v in border if abs(y-v)<=2 and
                .055*w<u-x<.12*w and abs((x+u)/2-box_left-boundary)<.006*w]
    if not any(abs(a-c)<.007*w and abs(b-d)<.007*w and .84<abs(y-z)/(b-a)<1.16
               for a,b,y in edge_pairs for c,d,z in edge_pairs):
        return
    start,end=starts.pop(),ends.pop()
    q['plot']=dict(page=page_number,kind='磁场斜线和电流平台',series={
        '初始磁感应强度 T':[float(start)],'第一段末磁感应强度 T':[float(end)],
        '区段边界 s':[float(v) for v,_,_ in bt],'第二段电流 A':[float(plateau)],
        '线框在场内的面积比例':[.5]},
        unit='单匝线框。实线端点与刻度对齐，彩色虚线只用于定位边界。')


def scan(q,pages,files):
    if q.get('hold'):
        return
    reader=next((fn for keyword,fn in (('单匝正方形导体框',magnetic),('光滑绝缘半圆形轨道',track))
                 if keyword in q.get('text','')),None)
    if reader is None:
        return
    for part in q['parts']:
        n=part['page']
        img=cv2.imdecode(np.fromfile(files[n],dtype='uint8'),1)
        if img is not None:
            result=reader(q,n,img,pages[n],part)
            if result:
                return result
        if q.get('plot'):
            return


def track(q,page_number,image,page,part):
    text=re.sub(r'\s+','',q['text'])
    if not all(term in text for term in ('光滑绝缘水平面AB与竖直面内光滑绝缘半圆形轨道BC在B点相切',
                '轨道半径为r,圆心为O','原长为2r','一端固定于O点','水平向右的匀强电场',
                '所受的电场力与重力大小相等','依次经过A、B、C三点')):
        return
    distance=re.search(r'O、A间距离为([1-9])r',text)
    if not distance or int(distance[1])+1!=2*2:
        return
    options=re.findall(r'([A-D])\.EEEkkk([ABC]{3})<<',text)
    if [k for k,_ in options]!=list('ABCD') or any(set(order)!=set('ABC')for _,order in options):
        return
    h,w=image.shape[:2]
    top=round(part['top']*h); bottom=round(part['bottom']*h)
    im=image[top:bottom]
    guide=((im[:,:,0].astype('int16')-im[:,:,2]>53)&(im[:,:,2]<220)).astype('uint8')
    lines=cv2.HoughLinesP(guide,1,np.pi/720,threshold=10,minLineLength=round(.025*w),
                         maxLineGap=round(.01*w))
    if lines is None:
        return
    diagonal=[(a,b,c,d)for a,b,c,d in lines.reshape(-1,4) if .09*w<c-a<.15*w and -.055*h<d-b<-.017*h]
    if not diagonal:
        return
    ax,ay,ox,oy=[float(x) for x in np.median(diagonal,axis=0)]
    if np.max(np.ptp(diagonal,axis=0))>.012*w:
        return
    r=ay-oy
    if not 2.5<np.hypot(ox-ax,r)/r<3.4:
        return
    x,y=round(ox),round(oy)
    vertical=guide[y:round(ay),x-3:x+4].any(1)
    if not .34<float(vertical.mean())<.91:
        return
    # Both sides of the right semicircle must hit their predicted curve and the
    # baseline must meet its bottom. Images missing these landmarks abstain.
    dark=(im.max(2)<140)
    def probe(cx,cy,tol):
        return bool(dark[round(cy)-tol:round(cy)+tol+1,round(cx)-tol:round(cx)+tol+1].any())
    if not all(probe(ox+r*np.cos(t),oy+r*np.sin(t),8) for t in [-1.45,-.8,-.38,0,.38,.8,1.45]):
        return
    if float(dark[round(ay)-3:round(ay)+4,round(ax):round(ox)].any(0).mean())<.85:
        return
    # Horizontal advance A→B is fixed by a right triangle. B and C have
    # the same horizontal coordinate and spring length.
    advance=np.sqrt(int(distance[1])**2-1)
    if not advance>2:
        return
    changes={'A':0,'B':advance,'C':advance-2}
    order=''.join(sorted(changes,key=changes.get))
    good=[key for key,printed_order in options if printed_order==order]
    if len(good)!=1:
        return
    q['plot']=dict(page=page_number,kind='半圆轨道与两条辅助线',series={
        '图中斜线长度与竖线长度之比':[round(float(np.hypot(ox-ax,r)/r),2)],
        '按题设计算 A 到 B 的水平位移与半径之比':[round(float(advance),3)]},
        unit='虚线、水平段和半圆轮廓同时确认拓扑。计算采用印刷尺寸，像素比仅用来验证图形。')
    return checked(good[0],'半圆几何与机械能变化',
        'A 到 B 弹簧长度由 3r 变为 r，两端弹性势能相同。电场做正功 mg·√8r。B 到 C 弹性势能不变且无电场净功，重力做功 −2mgr。由 √8>2 得 EₖA<EₖC<EₖB。')


def evaluate(stem,answer,parts,plot):
    if not plot or plot.get('kind')!='磁场斜线和电流平台':
        return
    from work_checks import comparison
    if not all(t in stem for t in ('顺时针方向为电流正方向','单匝正方形导体框','ab边中点',
                                  '始终竖直向下','之后导体框解除固定')):
        return
    def number(pattern):
        m=re.search(pattern,stem)
        return Fraction(m[1]) if m else None
    mass=number(r'm=(\d+(?:\.\d+)?)kg')
    resistance=number(r'R=(?:Ω|\uf057)?(\d+(?:\.\d+)?)')
    length=number(r'L=(\d+(?:\.\d+)?)m')
    initial_speed=number(r'V0=(\d+(?:\.\d+)?)m/s')
    t_eval=number(r'求t=(\d+(?:\.\d+)?)s')
    if not all((mass,resistance,length,initial_speed,t_eval)):
        return
    data=plot['series']
    start,end=(Fraction(str(data[k][0])) for k in ('初始磁感应强度 T','第一段末磁感应强度 T'))
    t1,t2=map(lambda v:Fraction(str(v)),data['区段边界 s'])
    current=Fraction(str(data['第二段电流 A'][0]))
    if not 0<t_eval<t1<t2 or min(start,end)<=0:
        return
    area=length**2/2
    B_eval=start+(end-start)*t_eval/t1
    ampere=B_eval*abs(start-end)/t1*area/resistance*length
    B_final=end-current*resistance/area*(t2-t1)
    speed=initial_speed-B_final**2*length**3/(2*mass*resistance)
    if B_final<=0 or speed<=0:
        return
    def observed(index,unit):
        return re.findall(r'(?:=|为|^)[ ]*(\d+(?:\.\d+)?)\s*'+unit,parts.get(index,'').strip())[-1:]
    plateau=re.search(r'水平直线[^\n]*?B\s*=\s*(\d+(?:\.\d+)?)',parts.get(2,''))
    claim=[plateau[1]] if plateau else re.findall(r'B\(([\d.]+)\)\s*=\s*(\d+(?:\.\d+)?)\s*T',parts.get(2,''))
    if claim and not plateau:
        claim=[v for t,v in claim if re.fullmatch(r'\d+(?:\.\d+)?',t) and Fraction(t)==t2]
    fmt=lambda x:f'{float(x):.10g}'
    items=[
        comparison(answer,'1',ampere,observed(1,'N'),f'半个线框的磁通率求电流，时刻 {fmt(t_eval)} s 的磁场为 {fmt(B_eval)} T。'),
        comparison(answer,'2',B_final,claim,f'顺时针为正。向下的磁通增大时电流为负，电阻和面积给出斜率 {fmt(-current*resistance/area)} T/s。'),
        comparison(answer,'3',speed,observed(3,r'm/s(?![²^])'),'磁制动力正比于速度。以位移为变量积分，速度随位移等量递减。')]
    for item,draft in zip(items,(
            f'线框一半在磁场内，感应电流大小为 S|dB/dt|/R。ad 边受力 F=BIL={fmt(ampere)} N。',
            f'作一条上升线段，连接 ({fmt(t1)} s, {fmt(end)} T) 和 ({fmt(t2)} s, {fmt(B_final)} T)，B({fmt(t2)})={fmt(B_final)} T。',
            f'场强固定 B={fmt(B_final)} T。m·dv/dx=−B²L²/R，ad 边离场前线框走过 L/2，故 v₁={fmt(speed)} m/s。')):
        item['sectionDraft']=draft
    return '磁通量变化率与磁制动积分',items
