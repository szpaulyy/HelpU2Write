"""Extract bar profiles and matched control tables. Never infer an answer from the option order."""
import re,math,unicodedata
from fractions import Fraction
from itertools import product
from collections import Counter
import cv2,numpy as np
from geometry_n import checked

def compact(text):
    return re.sub(r'\s','',unicodedata.normalize('NFKC',text))

def panels(q,pages,files):
    for part in q['parts']:
        n=part['page'];page=pages[n]
        g=cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),0)
        if g is None:continue
        h,w=g.shape
        a,b=round(part['top']*h),round(part['bottom']*h)
        if not 0<=a<b<=h:continue
        data=[]
        for row in page.get('lines',[]):
            if not a<row['y']*h<b:continue
            data.extend((compact(t['text']),(t['x0']+t['x1'])*w/2,t['y']*h-a)for t in row.get('items',[]))
        yield n,(g[a:b]<165).astype('uint8'),data

def ticks(data,x,y,width,height):
    raw=[(b,float(a)) for a,u,b in data if 0<x-u<width*.14 and y-.065*height<b<y+1.06*height and re.fullmatch(r'\d{1,4}(?:\.\d{1,2})?',a)]
    raw.sort()
    if len(raw)<4 or raw[-1][1]!=0:return
    if any(a[1]<=b[1]for a,b in zip(raw,raw[1:])):return
    v,w=zip(*raw)
    slope,offset=np.polyfit(v,w,1)
    if max(abs(t-(r*slope+offset))for r,t in raw)>.025*max(w):return
    if abs((y+height)*slope+offset)>.045*max(w):return
    return float(slope),float(offset),float(max(w))

def bar_candidates(b,data):
    h,w=b.shape
    for x,y,u,v,area in cv2.connectedComponentsWithStats(b)[2][1:]:
        if not .18*w<u<.72*w or not .19*u<v<.91*u:continue
        roi=b[y:y+v,x:x+u]
        if roi[-6:].any(0).mean()<.86 or roi[:,:6].any(1).mean()<.85:continue
        cal=ticks(data,x,y,u,v)
        if cal:yield (int(x),int(y),int(u),int(v)),cal

def daily(q,n,b,data):
    outputs=[]
    for (x,y,w,h),(slope,offset,top) in bar_candidates(b,data):
        if top!=100:continue
        labels=sorted((u,s)for s,u,v in data if x<u<x+w and y+h<v<y+h*1.16 and 2<=len(s)<=6)
        if len(labels)<3:continue
        count=len(labels);pitch=w/count
        if any(abs(u-x-(i+.5)*pitch)>.09*pitch for i,(u,s) in enumerate(labels)):continue
        series=[]
        for i in range(count):
            heights=[]
            for k in (-1,0,1):
                cx=x+round((i+.5+k*.205)*pitch);rx=round(.073*pitch)
                col=b[y:y+h-round(.03*h),cx-rx:cx+rx+1]
                rows=np.flatnonzero(col.mean(1)>.52)
                if not len(rows):heights.append(0);continue
                # The filled bar must be continuously dark, unlike the outlined bar.
                body=col[rows[0]+4:]
                if body.size and len(body)>h*.15 and ((k==0 and body.mean()<.65) or (k==-1 and body.mean()>.22)):
                    heights=[];break
                val=float((y+rows[0])*slope+offset)
                if not -2<val<103:heights=[];break
                heights.append(min(100,max(0,round(val))))
            if len(heights)!=3 or abs(sum(heights)-100)>9:break
            total=sum(heights)
            series.append([round(100*v/total)for v in heights])
        if len(series)==count:outputs.append(series)
    if len(outputs)!=1:return
    a=outputs[0]
    series={f'从左第 {i+1} 组':v for i,v in enumerate(a)}
    q['plot']=dict(page=n,kind='昼夜活动分组柱图',series=series,unit='单位为 %，按白柱、黑柱、纹理柱顺序记录并按组归一。只比较活动时间，不能由重叠直接确定因果。')
    if len(a)!=4 or not all(abs(v[0]-v[1])>55 for v in a[-2:]):return
    if (a[-1][0]-a[-1][1])*(a[-2][0]-a[-2][1])>=0:return
    evidence={}
    for label,option in q.get('options',[]):
        if re.search(r'两种鼠类的活动节律显示.*生态位分化',compact(option)) and not re.search('不|未|无',option):
            evidence[label]=dict(verdict='真',reason='后两组的活动高峰分别落在不同时间段，支持时间生态位分化。')
    if evidence:q['optionEvidence']=evidence

def open_bars(q,n,b,data):
    found=[]
    for (x,y,w,h),(slope,offset,top) in bar_candidates(b,data):
        cells=cv2.connectedComponentsWithStats(1-b[y:y+h,x:x+w])[2][1:]
        bars=sorted((float(u+a/2),round(float((y+v)*slope+offset),2),int(a))for u,v,a,c,z in cells
            if .035*w<a<.11*w and c>.18*h and v+c>.94*h and z>.75*a*c)
        if len(bars)!=4 or max(z[2]for z in bars)>1.3*min(z[2]for z in bars):continue
        if any(abs(u-(i+.5)*w/4)>.045*w for i,(u,v,c)in enumerate(bars)):continue
        found.append([v for u,v,c in bars])
    if len(found)!=1:return
    vals=found[0]
    if min(vals)<=0:return
    info='单位 cm。按原图横轴从左到右实测柱顶，数值只作估读。'
    q['plot']=dict(page=n,kind='中胚轴长度对照',series={'四组长度':vals},unit=info)
    t=compact(q['text'])
    if not re.search(r'1对照2IAA3H.{0,4}O.{0,4}4IAA\+DPI',t):return
    if not all(v in t for v in ('DPI可以抑制','H2O2的生成','错误的是')):return
    base,stim,mediator,block=vals
    if min(stim,mediator)-base<.11*base or block>base+.04*base or abs(stim-mediator)>.05*base:return
    q['plot']['unit']+= ' 第二、三组均高于对照。加入抑制剂后的第四组降低，不能把阻断上游和阻断下游视作等效。'
    local={}
    for key,text in q.get('options',[]):
        opt=compact(text)
        if 'IAA抑制剂+H2O2' in opt and re.search(r'应与4相近',opt) and '不' not in opt:
            local[key]=dict(verdict='假',reason='按单一中介模型，外源下游物质可绕过上游阻断，应更接近第三组。此结论依赖题设的调节模型。')
    if local:q['optionEvidence']=local

def rectangles(b,axis,length):
    k=np.ones((1,length) if axis==0 else(length,1),np.uint8)
    lines=cv2.morphologyEx(b,cv2.MORPH_OPEN,k)
    return sorted((int(y+h/2),int(x),int(x+w)) if axis==0 else (int(x+w/2),int(y),int(y+h))
        for x,y,w,h,z in cv2.connectedComponentsWithStats(lines)[2][1:]if (h if axis==0 else w)<=6)

def crop_table(q,n,b,data):
    # Retain a numeric matrix only if each OCR token is in its own grid cell.
    h,w=b.shape
    horizontal=rectangles(b,0,round(.36*w))
    if len(horizontal)!=6:return
    yr=[v[0]for v in horizontal]
    if np.ptp(np.diff(yr)[1:])>4 or min(np.diff(yr))<15:return
    vertical=rectangles(b,1,round(.32*(yr[-1]-yr[0])))
    xr=[x for x,y,t in vertical if y<yr[1] and t>yr[-2]]
    if len(xr)!=7 or min(np.diff(xr))<.035*w:return
    if any(abs(a-xr[0])>6 or abs(c-xr[-1])>6 for y,a,c in horizontal):return
    heads=['组别','光照强度','CO2浓度','净光合速率','气孔导度','叶绿素含量']
    def cell(i,j):
        return [s for s,x,y in data if xr[j]<x<xr[j+1] and yr[i]<y<yr[i+1]]
    if not all(head in cell(0,j) for j,head in enumerate(heads)):return
    if cell(1,0)!=['对照']:return
    rows=[]
    for i in range(1,5):
        nums=[]
        for j in range(1,6):
            hit=cell(i,j)
            if len(hit)!=1 or not re.fullmatch(r'\d{1,5}(?:\.\d{1,4})?',hit[0]):return
            nums.append(float(hit[0]))
        if min(nums)<=0:return
        rows.append(nums)
    light,carbon=rows[0][:2]
    expected=set(product((light,2*light),(carbon,2*carbon)))
    if set(tuple(r[:2])for r in rows)!=expected:return
    q['plot']=dict(page=n,kind='双因素对照表',series={head:list(col)for head,col in zip(heads[1:],zip(*rows))},
                   unit='各列按原表从上到下记录。用光照、二氧化碳浓度组成的四格核对分组，比较单因素变化时的净光合速率。')

def transport(q):
    stem=compact(q.get('stem',''))
    if not q.get('multiple') or not all(word in stem for word in
        ('线粒体','细胞骨架为轨道','马达蛋白','衔接蛋白','衰老的神经元','多向细胞体运输','下列说法正确的是')):return
    if '不正确' in stem:return
    facts={}
    for key,raw in q.get('options',[]):
        s=compact(raw).rstrip('。')
        hit=re.fullmatch(r'细胞骨架是细胞内以(纤维素|蛋白质|蛋白质纤维)为主要成分的网架结构',s)
        if hit:
            truth=hit[1]!='纤维素'
            reason='细胞骨架由蛋白质纤维构成。'
        elif re.fullmatch(r'衔接蛋白功能缺失(不?会)改变线粒体在神经元中的分布',s):
            truth='不会' not in s
            reason='根据题干，货物与马达之间需要衔接，失去连接会影响定向运输。'
        elif re.fullmatch(r'细胞骨架不仅为线粒体运输提供机械支撑,还与轴突的构建(有关|无关)',s):
            truth=s.endswith('有关')
            reason='微管等既参与胞内运输，也支撑轴突结构。'
        elif re.fullmatch(r'在衰老的神经元中,线粒体移向细胞体(可能|一定)与细胞自噬加强有关',s):
            truth='可能' in s
            reason='衰老线粒体可经自噬清除，逆行运输与该解释相容。题干不能确认因果。'
        else:continue
        facts[key]=dict(verdict='真' if truth else '假',reason=reason)
    if facts:q['optionEvidence']=facts
    if set(facts)==set('ABCD') and len(q['options'])==4:
        value=''.join(k for k in 'ABCD' if facts[k]['verdict']=='真')
        if value:
            result=checked(value,'结构与运输关系逐项判断','逐项核对连接关系、材料组成和选项的限定词。')
            result['scope']='基于题干和教材概念的规则判断，可能性陈述仍需复核。'
            return result

def assimilation(q,n,b,data):
    # Anchor to OCR tick labels, then measure both traces away from the shared axes.
    titles=[(u,v) for s,u,v in data if s.startswith('净光合')]
    if len(titles)!=1:return
    x,y=titles[0];h,w=b.shape
    nums=[(u,v,int(s)) for s,u,v in data if re.fullmatch('[0-9]{1,3}',s)
          and x-.14*w<u<x-.045*w and y<v<y+.13*w]
    if len(nums)!=3:return
    nums.sort(key=lambda a:a[1])
    if [a[2] for a in nums]!=[30,20,10]:return
    step=(nums[2][1]-nums[0][1])/2
    if step<18 or abs(nums[1][1]-nums[0][1]-step)>.11*step:return
    l=round(max(u for u,v,z in nums));t=round(nums[0][1]);base=round(nums[2][1]+step)
    if base+12>=h:return
    cols=np.flatnonzero(b[t:base,l:l+round(.035*w)].mean(0)>.88)
    if not len(cols):return
    left=l+round(float(np.median(cols)))
    lines=cv2.morphologyEx(b,cv2.MORPH_OPEN,np.ones((1,round(.10*w)),np.uint8))
    axes=[(a,c,s)for a,c,s,d,z in cv2.connectedComponentsWithStats(lines)[2][1:]
          if abs(a-left)<.02*w and abs(c-base)<step*.1 and .108*w<s<.21*w]
    if len(axes)!=1:return
    start,zero,width=axes[0]
    # Follow the line segments on either side of each marker. Do not use the legend.
    series=[]
    for i in range(4):
        mid=left+round((width-(left-start)-6)*i/3)
        delta=round(.05*width)*(-1 if i==3 else 1)
        strip=b[t:zero-4,mid+delta-3:mid+delta+4]
        rows=np.flatnonzero(strip.mean(1)>.22)
        if series:rows=rows[rows>=(zero-t-(series[-1][0]+.8)*step/10)]
        groups=np.split(rows,np.where(np.diff(rows)>4)[0]+1)
        if len(groups)!=2 or any(len(g)<2 or np.ptp(g)>.20*step for g in groups):return
        series.append([round(float((zero-t-np.mean(g))*10/step),1)for g in groups])
    hi,lo=map(list,zip(*series))
    if any(a<=c for seq in (hi,lo) for a,c in zip(seq,seq[1:])):return
    q['plot']=dict(page=n,kind='净光合速率双曲线读数',series={'上方曲线':hi,'下方曲线':lo},
        unit='以纵轴刻度校准，读各标记附近的线段，近似值只供趋势比较。图例未自动定名。')
    for key,opt in q.get('options',[]):
        if compact(opt).startswith('该实验的自变量为PEG浓度,因变量为'):
            q.setdefault('optionEvidence',{})[key]=dict(verdict='不完整',reason='题中同时比较两个品种和多档浓度，不能只列浓度。')

def diversity(q):
    stem=compact(q.get('stem',''))
    if q.get('multiple') or not re.search(r'不属于保护.{1,10}遗传多样性的是$',stem):return
    rules=[
        (r'选(?:取)?繁殖能力强的个体进行人工繁育',False,'只按繁殖力筛选亲本可能减少代表的谱系。'),
        (r'建立基因库保存不同种群的遗传材料',True,'保留不同来源的遗传变异。'),
        (r'建立生态走廊促进种群间基因交流',True,'连通栖息地有利于种群间的基因流动。'),
        (r'在隔离的小种群中引入野化放归个体',True,'向隔离种群补充个体有机会带来新的等位基因。')]
    facts={}
    for key,raw in q.get('options',[]):
        for pattern,yes,why in rules:
            if re.fullmatch(pattern,compact(raw).rstrip('。')):
                facts[key]=dict(verdict='有助于保护' if yes else '不属于',reason=why)
    if facts:q['optionEvidence']=facts
    negative=[k for k,v in facts.items() if v['verdict']=='不属于']
    if len(negative)==1 and set(facts)==set('ABCD') and len(q['options'])==4:
        return dict(value=negative[0],method='保护目标和措施逐项比对',detail=facts[negative[0]]['reason'],
                    scope='按遗传多样性这一目标判断，不能把繁殖数量与遗传多样性等同。')

def scan(q,pages,files):
    if q.get('hold') or q.get('plot'):return
    t=compact(q.get('text',''))
    method=None
    if '遗传多样性' in t and '不属于保护' in t:return diversity(q)
    if '衔接蛋白' in t:return transport(q)
    if 'PEG浓度' in t and '两个辣椒品种' in t:method=assimilation
    elif '昼夜相对活动频次' in t:method=daily
    elif all(v in t for v in ('中胚轴长度','IAA','H2O2')):method=open_bars
    elif all(v in t for v in ('光照强度','气孔导度','净光合速率','叶绿素含量')):method=crop_table
    if method:
        for n,b,d in panels(q,pages,files):
            method(q,n,b,d)
            if q.get('plot'):return

def light_result(stem,answer,parts,plot):
    if not plot or plot.get('kind')!='双因素对照表':return
    if not all(s in stem for s in ['只能从','光照强度加倍','CO2浓度加倍','提高番茄产量','依据是']):return
    series=plot.get('series',{})
    cols=[series.get(k,[])for k in ('光照强度','CO2浓度','净光合速率')]
    if not all(len(col)==4 and all(type(v)in (int,float)and 0<v<1e6 for v in col)for col in cols):return
    rates={(x,y):r for x,y,r in zip(*cols)}
    l,c=cols[0][0],cols[1][0]
    if set(rates)!=set(product((l,2*l),(c,2*c))):return
    base=rates[l,c];dl=rates[2*l,c]-base;dc=rates[l,2*c]-base
    if max(dc,dl)<=0 or abs(dc-dl)<.02*base:return
    preferred='光照强度' if dl>dc else 'CO2浓度'
    body=compact(parts.get(3,''))
    start=re.split('[。;,、]|因为|依据',body)[0]
    hit=re.search(r'(?:应|选择|选用|提高|增加|增强|加倍|^)(光照(?:强度)?|二氧化碳(?:浓度)?|CO2(?:浓度)?)',start)
    observed=['光照强度' if hit[1].startswith('光照') else 'CO2浓度'] if hit and not re.search('不|而非|不能',start) else []
    from result_checks import record
    method=f'在另一因素不变时，光照加倍的增量为 {dl:g}，CO₂ 浓度加倍的增量为 {dc:g}。只核验选项方向。'
    rec=record('3',preferred,observed,method,answer)
    rec['sectionDraft']=f'选择{preferred}加倍。对照的净光合速率为 {base:g}，只加倍光照时升至 {base+dl:g}，只加倍 CO₂ 浓度时升至 {base+dc:g}，取增幅更大的一组。'
    return '逐格读取对照表与单因素增量',[rec]

def distribution(stem,answer,parts):
    # Count abstract two-locus F2 phenotype classes only. Do not infer an experimental procedure.
    if not all(x in stem for x in ('两对等位基因','紫叶:绿叶=9:7','紫粒:棕粒:白粒=9:3:4','绿叶水稻有','种基因型','独立遗传')):return
    classes=Counter()
    green=set()
    for a,b,c,d in product((0,1),repeat=4):
        x,y=a+b,c+d
        if not(x and y):green.add((x,y))
        classes[('purple' if x and y else 'brown' if y else 'white')]+=1
    if tuple(classes[v] for v in ('purple','brown','white'))!=(9,3,4):return
    if len(green)!=3**2-2**2:return
    src=compact(parts.get(1,''))
    from result_checks import record
    count=re.findall(r'(?:^|有|为|共)([0-9]{1,2})(?=种|[,;。]|$)',src)
    flag=re.findall(r'(?<![不未])(?:不能|能)(?=独立遗传|[,;。]|$)',src)
    checks=[record('1a',str(len(green)),count[:1],'按两位点的显性拷贝数去重。共九格，剔除两位点均有显性拷贝的四格。',answer),
            record('1b','能',flag[-1:],'在题设假定下，枚举十六个等概率组合并按表型合并，得到题给比例。',answer)]
    for v in checks:v['sectionDraft']=f'绿叶共{len(green)}种基因型。两对基因能独立遗传，9∶3∶4 对应 9∶3∶3∶1 中后两类合并。'
    return '表型比例与分类计数',checks

def evaluate(stem,answer,parts,plot=None):
    return light_result(stem,answer,parts,plot) or distribution(stem,answer,parts)
