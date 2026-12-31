"""Extract plotted coordinates from scan pixels. No model output or key is read."""
import re,math
import cv2
import numpy as np
from fractions import Fraction as F


def evidence(key,method,detail,scope):
    return dict(value=key,choice=key,method=method,detail=detail,scope=scope)


def area(q,images,docs):
    for part in q['parts']:
        n=part['page']
        rows=[r for r in docs[n]['lines'] if part['top']<=r['y']<part['bottom']]
        yield n,part,images[n],rows


def energy_curves(gray,rows):
    """Pair square and triangle markers by abscissa within a single reaction graph."""
    labels={}
    for row in rows:
        m=re.search('催化剂([a-z])',row['text'])
        if m and re.search(r'[—△□◇]',row['text'][:m.start()]):labels[m[1]]=row['y']
    if len(labels)!=2:return
    h,w=gray.shape
    dark=(gray<135).astype('uint8')
    vertical=cv2.morphologyEx(dark,cv2.MORPH_OPEN,np.ones((round(.15*h),1),np.uint8))
    bars=[tuple(map(int,s[:4])) for s in cv2.connectedComponentsWithStats(vertical)[2][1:] if
          s[1]/h<min(labels.values())<max(labels.values())<(s[1]+s[3])/h]
    if len(bars)!=2:return
    (left,top,_,height),(right,t2,_,h2)=sorted(bars)
    if abs(top-t2)>.012*h or abs(height-h2)>.012*h or right-left<.32*w:return
    cavities=cv2.connectedComponentsWithStats(1-dark[top:top+height,left:right])[2][1:]
    points=[(float(left+x+dx*.5),float(top+y+dy*.5),float(count/(dx*dy)),int(dx)) for x,y,dx,dy,count in cavities
            if .004*w<=dx<=.014*w and .75<=dx/dy<=1.25]
    lines={}
    for label,frac in labels.items():
        samples=[t for t in points if abs(t[1]-frac*h)<.005*h and t[0]<left+.45*(right-left)]
        if len(samples)!=1:return
        x0,y0,fill,size=samples[0]
        if .68<fill<.85:return
        # Parse the symbol next to each legend first. Do not assume a fixed order.
        line=[(x,y) for x,y,c,d in points if y>max(labels.values())*h+size*1.5
             and abs(fill-c)<.145 and abs(d-size)<=2]
        if len(line)<5:return
        lines[label]=sorted(line)
    a,b=sorted(lines)
    first,second=lines[a],lines[b]
    if len(first)!=7 or len(second)!=7:return
    if any(abs(u[0]-v[0])>.008*w for u,v in zip(first[1:-1],second[1:-1])):return
    if any(abs(first[i][1]-second[i][1])>.006*h for i in (0,-1)):return
    if not all(all(line[i][1]>line[i-1][1] and line[i][1]>line[i+1][1] for i in (1,3,5)) for line in (first,second)):return
    return lines


def reaction(q,images,docs):
    t=q['text']
    if not all(s in t for s in ('催化剂','反应进程','相对能量','丙烷','下列说法正确的是')):return
    for n,part,gray,rows in area(q,images,docs):
        lines=energy_curves(gray,rows)
        if not lines:continue
        height,width=gray.shape
        profiles={k:[round(line[0][1]-point[1],1) for point in line] for k,line in lines.items()}
        q['plot']=dict(page=n,kind='相对能量',series=profiles,unit='图上像素，初态为零，向上为正',
                       points={k:[[round(x/width,5),round(y/height,5)] for x,y in line] for k,line in lines.items()})
        valid=[]
        for key,v in q['options']:
            if v in ('总反应是放热反应','总反应是吸热反应'):
                if min(abs(s[-1]) for s in profiles.values())<.01*height:return
                ok=all((s[-1]<0)==('放热' in v) for s in profiles.values())
            elif re.fullmatch('两种不同催化剂作用下总反应的化学平衡常数(不同|相同)',v):
                ok=v.endswith('相同')
            elif (m:=re.fullmatch('和催化剂([a-z])相比,丙烷被催化剂([a-z])吸附得到的吸附态更稳定',v)):
                if set(m.groups())!=set(profiles):return
                d=profiles[m[1]][1]-profiles[m[2]][1]
                if abs(d)<.004*height:return
                ok=d>0
            elif '决速步骤' in v and '1转化为2' in v and '→' in v and v.count('CH')>=6 and 'CHCHCHH' in v:
                # First dehydrogenation was proposed. Both profiles must agree.
                delta=[(s[4]-s[3])-(s[2]-s[1]) for s in profiles.values()]
                if not all(z>.006*height for z in delta) and not all(z<-.006*height for z in delta):return
                ok=delta[0]<0
            else:return
            if ok:valid.append(key)
        if len(valid)==1:
            info='。'.join(f'{k} 吸附态相对初态 {s[1]} 像素，两段能垒依次为 {s[2]-s[1]:g}、{s[4]-s[3]:g} 像素' for k,s in profiles.items())
            return evidence(valid[0],'图例形状与能量平台逐点比较',info+'。催化剂不改变同温平衡常数。','核对图例和决速步骤中反应物的转录。能量差只比较方向和大小，不将像素当作物理单位。')


def thermal(q,images,docs):
    t=q['text']
    if not ('热重曲线' in t and '相对分子质量' in t and '整数' in t and '正确的是' in t):return
    m=re.search(r'M(\d{3,4})(\d\d)xr?=\+',t)
    if not m:return
    mass,unit=map(int,m.groups())
    if not mass or unit!=32:return
    for n,part,g,rows in area(q,images,docs):
        if not any('质量保留分数' in row['text'] for row in rows):continue
        if not re.search('CH[,3]?OH',''.join(r['text'] for r in rows)):continue
        ticks=[v for row in rows for v in row.get('items',[row]) if re.fullmatch(r'\d{2}(\.\d+)?-?|100',v['text'])]
        start=[x for x in ticks if x['text']=='100']
        labels=[v for v in ticks if re.fullmatch(r'[6-9]\d\.\d',v['text'])]
        if len(labels)!=1 or not start:continue
        r=labels[0];y=r['y'];target=float(r['text'])
        if not any(v['y']<y and abs(v['x1']-r['x1'])<.012 for v in start):continue
        h,w=g.shape
        x=round(r['x1']*w)
        stripe=g[max(0,round(y*h)-8):round(y*h)+9,x+10:x+round(w*.25)]
        if not stripe.size:continue
        line=cv2.morphologyEx((stripe<160).astype('uint8'),cv2.MORPH_OPEN,np.ones((1,round(.024*w)),np.uint8))
        if not line.any():continue
        q['plot']=dict(page=n,kind='热重平台',series={'质量保留率':[100,target]},unit='%')
        candidates=[i for i in range(1,101) if abs(100*mass/(mass+i*unit)-target)<.050001]
        if len(candidates)!=1:continue
        hits=[k for k,v in q['options'] if v=='x='+str(candidates[0])]
        if len(hits)==1 and len(q['options'])==4:
            return evidence(hits[0],'平台读数与整数质量配比回代',f'平台标注 {target}%。按首段脱去结晶甲醇，保留质量 {mass}，原质量 {mass}+{unit}x。整数解 x={candidates[0]}，回代为 {100*mass/(mass+candidates[0]*unit):.2f}%。','前提是第一段仅失去甲醇，请核对结构图和平台归属。')


def trisomy(q):
    t=q['stem']
    if not all(v in t for v in ('三体','配子','两种','自交','四体','无法存活','三体变异株的比例','卵子不受影响')):return
    m=re.search('n\\+1”型的花粉只有约(\\d{1,2})%的受精率',t)
    if not m or '不等' in t or '致死率' in t:return
    r=F(int(m[1]),100)
    live=[(i+j,r if i else F(1)) for i in (0,1) for j in (0,1) if i+j<2]
    ratio=sum(v for c,v in live if c==1)/sum(v for _,v in live)
    if ratio!=(1+r)/(2+r):return
    matches=[k for k,value in q['options'] if value==str(ratio)]
    if len(matches)==1:
        return evidence(matches[0],'配子加权枚举与条件概率','将普通花粉权重设为 1，额外染色体花粉权重为 '+str(r)+'。扣除不可存活的一组，存活子代中三体比例为 '+str(ratio)+'。','假定两类配子产生概率相等。')


def respiration(q,images,docs):
    if not q.get('multiple') or not all(x in q['stem'] for x in ('植物细胞呼吸','NADH','下列叙述正确')):return
    for n,part,gray,rows in area(q,images,docs):
        diagram=''.join(r['text'] for r in rows if r['y']<next((x['y'] for x in rows if x['text'].startswith('A.')),0))
        if not re.search('①.*②.*CO2.*NADH.*③.*H[₂2]O',diagram):continue
        q['plot']=dict(page=n,kind='呼吸阶段图',series={'反应阶段':['糖酵解','丙酮酸氧化与三羧酸循环','呼吸链']},unit='依图中产物顺序推断')
        valid=[]
        where={'1':'细胞质基质','2':'线粒体','3':'线粒体'}
        oxygen_free={'1'}
        for key,opt in q['options']:
            if (m:=re.fullmatch(r'([123])发生在(细胞质基质|线粒体),([123])和([123])发生在(细胞质基质|线粒体)',opt)):
                ok=where[m[1]]==m[2] and where[m[3]]==where[m[4]]==m[5]
            elif (m:=re.fullmatch('([123])中NADH通过一系列的化学反应参与了水的形成',opt)):
                ok=m[1]=='3'
            elif (m:=re.fullmatch('无氧条件下,([123])不能进行,([123])和([123])能正常进行',opt)):
                ok=m[1] not in oxygen_free and {m[2],m[3]}<=oxygen_free
            elif re.fullmatch('无氧条件下,1产生的NADH中的部分能量转移到ATP中',opt):ok=False
            else:return
            if ok:valid.append(key)
        if valid:
            return evidence(''.join(sorted(valid)),'呼吸流程图、细胞区室和能量去向','图中的二氧化碳与水分别定位第二、三阶段。糖酵解在细胞质基质完成，后两阶段在线粒体完成。无氧时呼吸链停止，发酵再生的氧化型辅酶不额外生成 ATP。','依赖图中阶段顺序。')


def solve(q,images,docs):
    import plot_checks
    if q.get('type')=='work':
        plot_checks.measure_work(q,images)
        return
    if q.get('hold') or q['type']!='choice' or len(q['options'])!=4:return
    if q.get('multiple'):
        import series_checks
        for n,part,gray,rows in area(q,images,docs):
            series_checks.paired(q,n,part,gray,rows)
            result=series_checks.population(q,n,part,gray,rows)
            if result:return result
        return respiration(q,images,docs)
    for n,part,gray,rows in area(q,images,docs):
        extra=plot_checks.collision(q,gray) or plot_checks.guides(q,gray,rows,n)
        if extra:return extra
    return thermal(q,images,docs) or reaction(q,images,docs) or trisomy(q)
