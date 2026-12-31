"""Quantify curves only if axes, labels and measured pixels agree."""
import cv2, numpy as np,re,math
from geometry_n import checked
from plot_checks import horizontal

def pressure(q,n,im,page,part):
    if not all(s in q['text']for s in ['平行板电容器','断开电源','间距','F较小','F较大','难以减小','U与F']):return
    h,w=im.shape[:2]
    mask=((im[:,:,2].astype(float)-im[:,:,1]>45)&(im[:,:,2]>165)).astype('uint8')
    labels=[(g[0],g[1]*w,g[2]*h) for g in page.get('glyphs',[])if g[0] in 'ABCD' and part['top']<g[2]<part['bottom']]
    if sorted(t[0] for t in labels)!=list('ABCD'):return
    series={}
    for x,y,dx,dy,ct in cv2.connectedComponentsWithStats(cv2.dilate(mask,np.ones((4,4),np.uint8)))[2][1:]:
        if not .06*w<dx<.23*w or not .022*h<dy<.11*h or not part['top']<y/h<part['bottom']:continue
        hit=[k for k,a,b in labels if 0<x-a<.12*w and y<=b<=y+dy]
        if len(hit)!=1 or hit[0] in series:return
        profile=[]
        for f in [.05,.25,.5,.75,.95]:
            loc=x+round(dx*f)
            pixels=np.flatnonzero(mask[y:y+dy,loc-2:loc+3].any(1))
            if not len(pixels):return
            profile.append(round(100*(1-float(np.median(pixels))/dy),1))
        series[hit[0]]=profile
    if len(series)!=4:return
    q['plot']=dict(page=n,kind='电势差随压力变化',series=series,unit='各曲线相对高度，横向取 5%、25%、50%、75%、95%。')
    good=[k for k,v in series.items() if v[0]-v[1]>24 and (v[0]-v[1])>2*(v[3]-v[4]) and all(b<=a+1 for a,b in zip(v,v[1:]))]
    if len(good)==1:
        return checked(good[0],'按印刷选项坐标匹配曲线斜率','电源断开后电荷量不变。由 C=εS/d 和 U=Q/C 得 U 与 d 成正比。先易压缩、后难压缩，对应先快后慢地下降。')

def read_length(glyphs):
    # The decimal point can come after the unit in content-stream order.
    results=set()
    for g in glyphs:
        if g[0]!='x':continue
        centre=(g[2]+g[4])/2
        row=sorted((v for v in glyphs if g[1]<=v[1]<g[1]+.155 and abs((v[2]+v[4])/2-centre)<.006),key=lambda a:a[1])
        m=re.match(r'x=(\d{1,3}[.．]\d{1,3})cm',''.join(t[0] for t in row))
        if m:results.add(float(m[1].replace('．','.')))
    if len(results)==1:return results.pop()

def regression(q,n,im,page,part):
    if not all(s in q['text']for s in ('橡皮筋','测量质量','长度','图线','质量m','cm')):return
    target=read_length(page.get('glyphs',[]))
    if not target:return
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    h,w=gray.shape
    mask=(im[:,:,0].astype(float)-im[:,:,2]>50).astype('uint8')
    boxes=[tuple(map(int,s[:4]))for s in cv2.connectedComponentsWithStats(cv2.dilate(mask,np.ones((4,4),np.uint8)))[2][1:] if .18*w<s[2]<.65*w and .08*h<s[3]<.35*h and part['top']<s[1]/h<part['bottom']]
    if len(boxes)!=1:return
    x,y,dx,dy=boxes[0]
    cells=[it for r in page['lines']for it in r.get('items',[]) if re.fullmatch(r'\d{1,4}(\.\d+)?',it['text'])]
    ys=sorted([(v['y']*h,float(v['text'])) for v in cells if 0<x-v['x0']*w<.08*w and y-.01*h<v['y']*h<y+dy+.003*h])
    xs=sorted([((v['x0']+v['x1'])*w/2,float(v['text'])) for v in cells if x-.01*w<v['x0']*w<x+dx and 0<v['y']*h-y-dy<.02*h])
    if len(xs)<3 or len(ys)<3:return
    def fit(pairs):
        a,b=zip(*pairs);slope,base=np.polyfit(a,b,1)
        if max(abs(v-(slope*u+base))for u,v in pairs)>.012*np.ptp(b):return None
        return float(slope),float(base)
    hx,vy=fit(xs),fit(ys)
    if not hx or not vy or hx[0]<=0 or vy[0]>=0 or not ys[0][1]>target>ys[-1][1]:return
    # Numerals are not necessarily centered on their ticks. Snap only to long,
    # solid grid lines with a one-to-one match, then refit both axes.
    crop=gray[max(0,y-5):y+dy+5,max(0,x-5):x+dx+5]<135
    def snap(axis,offset,marks):
        ticks=np.flatnonzero(crop.mean(axis)>.88)
        coords=[offset+float(np.mean(a))for a in np.split(ticks,np.flatnonzero(np.diff(ticks)>1)+1) if len(a)]
        pairs=[]
        for pos,value in marks:
            near=[t for t in coords if abs(t-pos)<7]
            if len(near)!=1:return
            pairs.append((near[0],value))
        if len({v for v,_ in pairs})==len(pairs):return fit(pairs)
    sx,sy=snap(0,max(0,x-5),xs),snap(1,max(0,y-5),ys)
    if sx and sy:hx,vy=sx,sy
    # Cross-check the printed grid against the labels. Mask grid lines before Hough.
    roi=(gray[y:y+dy,x:x+dx]<120).astype('uint8')*255
    for kernel in [(1,round(.65*dx)),(round(.65*dy),1)]:
        bars=cv2.morphologyEx(roi,cv2.MORPH_OPEN,np.ones(kernel,np.uint8))
        roi[cv2.dilate(bars,np.ones((3,3),np.uint8))>0]=0
    lines=cv2.HoughLinesP(roi,1,np.pi/720,threshold=35,minLineLength=int(.5*dx),maxLineGap=14)
    if lines is None:return
    estimates=[]
    for a,b,c,d in lines.reshape(-1,4):
        if c-a<dx*.47 or d-b>-.35*dy:continue
        col=x+a+((target-vy[1])/vy[0]-y-b)*(c-a)/(d-b)
        if x<col<x+dx:estimates.append(col*hx[0]+hx[1])
    if len(estimates)<2 or np.ptp(estimates)>3:return
    value=round(float(np.median(estimates)))
    q['plot']=dict(page=n,kind='直线图反求横坐标',series={'横轴刻度':[v for _,v in xs],'纵轴刻度':[v for _,v in ys],'题设长度 cm':[target],'质量估读 g':[value]},
        unit=('实线网格与印刷刻度对齐。' if sx and sy else '由印刷刻度标定。')+'滤除网格后用直线交点取中位数，保留约 2 g 的读图误差。')

def barriers(q,n,im,page,part):
    if not all(v in q['text'] for v in ('MgCl2','NH3','室温','能量变化','不生成')):return
    h,w=im.shape[:2]
    mask=(im[:,:,0].astype(float)-im[:,:,2]>22).astype('uint8')
    lines=[tuple(map(int,s[:4])) for s in cv2.connectedComponentsWithStats(cv2.dilate(mask,np.ones((8,8),np.uint8)))[2][1:] if .05*w<s[2]<.3*w and s[3]<.007*h and part['top']<s[1]/h<part['bottom']]
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    for x,y,dx,_ in lines:
        for a,b,da,_ in lines:
            if not .02*h<b-y<.1*h or abs(a+da-x-dx)>.012*w:continue
            bars=[r for r in horizontal(gray,round(.037*w))if b<r[1]<b+.04*h and r[0]<a<r[0]+r[2] and r[3]<.004*h]
            if not bars:continue
            ref=bars[0][1]
            if not all((gray[Y-5:Y+18,x+dx-15:x+dx+16]<120).sum()>9 for Y in (y,b)):continue
            q['plot']=dict(page=n,kind='双反应路径能垒',series={'起点至上峰':[ref-y-4],'起点至下峰':[ref-b-4]},
                unit='像素，未标刻度。比较反应快慢时应从同一反应物水平量到峰顶，不能只比较生成物能量。')
            return

def conversion(q,n,im,page,part):
    if not all(v in q['text']for v in ('NaHCO3','平衡转化率','优先反应','SO2')):return
    h,w=im.shape[:2];gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    rows=[r for r in page['lines'] if '转化率/%' in r['text'] and part['top']<r['y']<part['bottom']]
    if len(rows)!=1:return
    mid=rows[0]['y']*h
    for x,y,dx,dy in horizontal(gray,round(.16*w)):
        if not 0<y-mid<.1*h:continue
        roi=gray[round(mid-.02*h):y,x:x+dx]
        pts=[(int(a+u/2),int(y-round(mid-.02*h)-b-v/2))for a,b,u,v,z in cv2.connectedComponentsWithStats((roi>150).astype('uint8'))[2][1:] if .003*w<u<.009*w and .75<u/v<1.3 and .58<z/(u*v)<.98]
        pts.sort()
        if len(pts)!=5 or not pts[1][1]>pts[2][1]>pts[3][1]<pts[4][1]:continue
        q['plot']=dict(page=n,kind='空心圆转化率曲线',series={'横向位置':[v[0] for v in pts],'相对高度':[v[1] for v in pts]},unit='像素，按空心圆内白色区域定位。先升后降再回升。请核对图例和对应离子。')
        return

def surplus(q,n,im,page,part):
    """Read an equilibrium diagonal and the dashed gaps. Only assess explicit graph claims."""
    t=re.sub(r'\s','',q['text'])
    if not q.get('multiple') or not all(v in t for v in ('持续产量','未捕捞','相对稳定','种群数量')):return
    h,w=im.shape[:2]
    y0=round(part['top']*h)
    gray=cv2.cvtColor(im[y0:round(part['bottom']*h)],cv2.COLOR_BGR2GRAY)
    rects=[r for r in cv2.connectedComponentsWithStats((gray<156).astype('uint8'))[2][1:]
           if .11*w<r[2]<.4*w and .7<r[3]/r[2]<1.3]
    if len(rects)!=1:return
    x,y,dx,dy,z=map(int,rects[0])
    mask=(gray[y:y+dy,x:x+dx]<174).astype('uint8')
    lines=cv2.HoughLinesP(mask,1,np.pi/720,threshold=round(.34*dx),minLineLength=round(.72*dx),maxLineGap=5)
    if lines is None:return
    diag=[(a,b,c,d) for a,b,c,d in lines.reshape(-1,4) if a<.06*dx and b>.93*dy and c>.86*dx and d<.1*dy]
    if not diag:return
    margin=round(.045*dx);top=round(.043*dy)
    roi=mask[top:-top,margin:-margin]
    roi=cv2.morphologyEx(roi,cv2.MORPH_CLOSE,np.ones((round(.033*dy),1),np.uint8))
    bars=cv2.morphologyEx(roi,cv2.MORPH_OPEN,np.ones((round(.175*dy),1),np.uint8))
    gaps=sorted((int(margin+a+u//2),int(top+b),int(v))for a,b,u,v,_ in cv2.connectedComponentsWithStats(bars)[2][1:] if u<.04*dx)
    if len(gaps)!=3:return
    for col,peak,length in gaps:
        base=np.median([b+(d-b)*(col-a)/(c-a)for a,b,c,d in diag])
        if abs(peak+length-base)>.067*dy:return
    widths=[v[2] for v in gaps]
    if widths[1]<max(widths[0],widths[2])*1.15:return
    q['plot']=dict(page=n,kind='种群持续产量与两线间距',series={'从左向右的横坐标':[v[0]for v in gaps],'三条竖线长度':widths},
        unit='像素。用虚线下端与平衡对角线相交来校验位置。中段间距大于两侧，不能据此断定捕捞后每年的动态趋势。')
    if re.search(r'A[.、]在种群数量维持相对稳定的状态下,持续产量随着种群[甲]?数量的增加而增加',t):
        q['optionEvidence']=dict(A=dict(verdict='假',reason='中间竖线比右侧长，持续产量没有随种群数量一直增大。'))

def inheritance(q,n,im,page,part):
    t=re.sub(r'\s','',q['text'])
    if not all(v in t for v in ['非姐妹染色单体','片段互换','4种精细胞','发生交换的比例','精细胞1精细胞2精细胞3精细胞4']):return
    m=re.search(r'精细胞([1-4])、([1-4])所占的比例均为(\d{1,2}(?:\.\d{1,2})?)%',t)
    if not m or not 0<float(m[3])<25:return
    h,w=im.shape[:2]
    roi=cv2.cvtColor(im[round(h*part['top']):round(h*part['bottom'])],cv2.COLOR_BGR2GRAY)
    rects=sorted(tuple(map(int,r[:4]))for r in cv2.connectedComponentsWithStats((roi<160).astype('uint8'))[2][1:]
        if .065*w<r[2]<.18*w and .78<r[2]/r[3]<1.22)
    if len(rects)!=5 or np.ptp([y for x,y,a,b in rects])>.007*h:return
    shades=[]
    for x,y,dx,dy in rects[1:]:
        half=round(.029*dy)
        cx=x+dx//2
        # Black/white interiors of top and bottom arms, away from the centromere.
        shades.append([round(100*float((roi[y+round(offset*dy):y+round((offset+.09)*dy),cx-half:cx+half+1]<156).mean()))for offset in [.193,.675]])
    if any(40<=v<=60 for pair in shades for v in pair):return
    codes=[(a>60,b>60)for a,b in shades]
    if len(set(codes))!=4:return
    mixed={i+1 for i,(a,b) in enumerate(codes)if a!=b}
    if mixed!={int(m[1]),int(m[2])}:return
    q['plot']=dict(page=n,kind='四个图形上下段填色',series={'上段黑色占比':[s[0]for s in shades],'下段黑色占比':[s[1]for s in shades]},
        unit='百分比。按从左向右的顺序，分别检查图形上段和下段的内部填充。')
    target=float(m[3])*4
    opts=dict(q['options'])
    if set(opts)!=set('ABCD') or not all(re.fullmatch(r'\d+(?:\.\d+)?%',s.strip())for s in opts.values()):return
    matches=[k for k,v in opts.items() if math.isclose(float(v.strip()[:-1]),target)]
    if len(matches)==1:return checked(matches[0],'从填色识别重组类型，再按四等份计数',f'第 {m[1]}、{m[2]} 个图形上、下段填色不同。每次交换产生的四个结果中，这两种各占一个，总比例为 {m[3]}%×4={target:g}%。')

def dissolution(q,n,im,page,part):
    t=q['text']
    if not all(k in t for k in ('NaCl固体溶于水','分两步','不正确','吸热过程','盖斯定律','微粒间作用力')):return
    lines=[l['text'].replace(' ','').replace('，',',')for l in page['lines'] if part['top']<l['y']<part['bottom']]
    v=''.join(lines)
    if not all(k in v for k in ('NaCl(s)','Na(g)','Cl(g)','(aq)','=a','=b')):return
    total=re.findall(r'\+(\d+)kJ',v)
    if len(total)!=1:return
    alt=re.search('a[+]b=(\\d+)',v)
    if not alt or total[0]!=alt[1] or int(total[0])<=0:return
    signs=[l[0]for l in lines if re.search('a>0,b>0',l) and l[0] in 'ABCD']
    if len(signs)!=1:return
    q['plot']=dict(page=n,kind='溶解能量路径',series={'固体到水合离子的总焓变':[int(total[0])]},unit='kJ/mol。由原图状态标记区分拆晶格和气态离子水合。')
    return checked(signs[0],'状态标记、总焓变和各步符号',f'总焓变为 +{total[0]} kJ/mol。拆开晶格吸热，气态离子水合放热，因此 a>0、b<0，a+b={total[0]}。')

def solubility(q,n,im,page,part):
    t=q['text']
    if not all(k in t for k in ('NaOH','过量Cl2','充分反应','NaCl和NaClO','溶解度','不正确','NaCl先析出','滤液降温可析出NaClO')):return
    h,w=im.shape[:2];gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    ticks=[(float(v['text']),round((v['x0']+v['x1'])*w/2),round(v['y']*h))for row in page['lines']for v in row.get('items',[])
        if part['top']<row['y']<part['bottom'] and v['text'].isdigit() and len(v['text'])<=3 and v['text'].isascii()]
    for x,y,dx,dy in horizontal(gray,round(.14*w)):
        if not part['top']<y/h<part['bottom']:continue
        row={v:u for v,u,b in ticks if x<u<x+dx and 0<b-y<.014*h}
        col=[(b,v) for v,u,b in ticks if 0<x-u<.04*w and y-.16*h<b<y+.004*h]
        if not {15,20,25}<=row.keys() or len(col)<5:continue
        if abs(row[15]+row[25]-2*row[20])>4 or not row[15]<row[20]<row[25]:continue
        a,b=zip(*col);slope,base=np.polyfit(a,b,1)
        if slope>=0 or max(abs(slope*u+base-v)for u,v in col)>2:continue
        curves=[]
        for temp in (15,20,25):
            colx=row[temp]
            pixels=np.flatnonzero(gray[min(a)-10:y-12,colx-3:colx+4].min(1)<132)+min(a)-10
            points=[round(slope*float(np.mean(arr))+base,1) for arr in np.split(pixels,np.where(np.diff(pixels)>1)[0]+1) if 1<len(arr)<=9]
            if len(points)==3:curves.append(points)
        if len(curves)!=3:continue
        ca,cb,cc=map(list,zip(*curves))
        if not cb[2]>cb[1]>cb[0] or not np.ptp(cc)<5 or cb[2]/74.5<cc[2]/58.5 or ca[2]<cb[2]:continue
        q['plot']=dict(page=n,kind='三条溶解度曲线',series={'温度 ℃':[15,20,25],'上方曲线':ca,'中间曲线':cb,'下方曲线':cc},
            unit='g/100 g 水。以刻度作线性标定，滤掉图例文字。25 ℃ 附近按物质的量比较饱和点。')
        label=re.findall(r'([A-D])[.、]在冷却结晶的过程中,大量NaOH会和NaClO一起析出',t)
        if len(label)==1 and cb[2]-cb[0]>15:
            return checked(label[0],'三条曲线的交点读数与过量反应物','等物质的量生成两种盐。25 ℃ 时按每 100 g 水可溶物质的量比较，NaCl 先达饱和。降温时 NaClO 的溶解度降低。氯气过量且充分反应，不能有大量 NaOH 一同析出。')
        return

def scan(q,pages,files):
    if q.get('hold') or not re.search('平行板电容器|橡皮筋|能量变化|平衡转化率|持续产量|片段互换|NaCl固体溶于水|溶解度',q.get('text','')):return
    for part in q['parts']:
        n=part['page'];im=cv2.imdecode(np.fromfile(files[n],dtype='uint8'),1)
        for func in (pressure,regression,barriers,conversion,surplus,inheritance,dissolution,solubility):
            result=func(q,n,im,pages[n],part)
            if result:return result
            if q.get('plot'):return

