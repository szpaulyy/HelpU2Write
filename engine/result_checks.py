"""Independent numerical sub-results. A match never certifies the full proof."""
import re,itertools,math
from fractions import Fraction as F
from decimal import Decimal,ROUND_HALF_UP
from statistics import median


def number(x,decimals=2):
    return str((Decimal(x.numerator)/Decimal(x.denominator)).quantize(Decimal(10)**-decimals,rounding=ROUND_HALF_UP))


def record(part,target,observed,explain,answered):
    return dict(part=part,expected=str(target),claimed=observed,
        status=('conflict' if any(v!=str(target) for v in observed) else 'match' if observed else 'unreadable' if answered else 'missing'),
        evidence=explain)


def with_drafts(items, drafts):
    for item in items:
        if draft := drafts.get(item['part'][0]):
            item['sectionDraft'] = draft
    return items


def exact_decimal(value):
    """Use an exact terminating decimal where unit-bearing answers require one."""
    for places in range(13):
        text = number(value, places)
        if F(text) == value:
            return text
    return None


def stat(stem,answer,parts):
    from work_checks import comparison,claims
    if not all(v in stem for v in ('升序排列','极差与中位数','回归方程','任选','预测','精确到0.01')):return
    data=re.search(r'升序排列[:：](\d+(?:\.\d+)?(?:、\d+(?:\.\d+)?){2,30})',stem)
    event=re.search(r'这(\d+)个数据中任选(\d+)个,求恰有(\d+)个数据在(\d+(?:\.\d+)?)以上',stem)
    reg=re.search(r'回归方程为y=([+-]?\d+(?:\.\d+)?)x\+b.{0,4},年份x的平均数为(\d{4}),预测(\d{4})年',stem)
    if not (data and event and reg):return
    series=list(map(F,data[1].split('、')))
    n,r,k=map(int,event.groups()[:3]);limit=F(event[4])
    if n!=len(series) or series!=sorted(series) or not 0<=k<=r<=n or limit in series or math.comb(n,r)>60000:return
    count=sum(t>limit for t in series)
    p=F(math.comb(count,k)*math.comb(n-count,r-k),math.comb(n,r))
    verify=sum(sum(z>limit for z in combo)==k for combo in itertools.combinations(series,r))
    if verify!=p*math.comb(n,r):return
    slope=F(reg[1]);year=int(reg[2]);pred=int(reg[3])
    avg=sum(series)/n
    estimate=avg+slope*(pred-year)
    intercept=avg-slope*year
    if estimate!=slope*pred+intercept:return
    first=parts.get(1,'')
    p2=parts.get(2,'')
    last=parts.get(3,'').split('预测')[-1]
    def finals(t,label):
        t=re.sub(r'([CA])\((\d+),(\d+)\)',r'\1(\2:\3)',t)
        results=claims(t,label)
        for m in re.finditer('(?:'+label+r')\s*[=为][^。;，,、\n]{0,130}?=\s*(\d+(?:\.\d+)?(?:/\d+)?)\s*(?:[秒。;，,、\n]|$)',t):
            results.append(m[1])
        return list(dict.fromkeys(reversed(results)))[::-1]
    drafts = {
        '2':f'满足条件的组数为 {verify}，总组数为 {math.comb(n,r)}，故 P={p}。',
        '3':f'回归直线过均值点，代入两年份之差，成绩={number(estimate)} 秒。',
    }
    if all(exact_decimal(x) is not None for x in (series[-1],series[0],median(series),series[-1]-series[0])):
        drafts['1'] = (f'取两端差和序列中点，极差={exact_decimal(series[-1]-series[0])} 秒，'
                       f'中位数={exact_decimal(median(series))} 秒。')
    return '顺序统计、组合枚举和回归直线过均值点',with_drafts([
        comparison(answer,'1a',series[-1]-series[0],finals(first,'极差'),f'用最大值 {float(series[-1])} 减最小值 {float(series[0])}。'),
        comparison(answer,'1b',median(series),finals(first,'中位数'),'按顺序取中间值，偶数项取两项平均。'),
        comparison(answer,'2',p,finals(p2,r'概率|P'),f'共有 {count} 个数超过 {limit}。枚举 {math.comb(n,r)} 组，符合条件的有 {verify} 组。'),
        comparison(answer,'3',number(estimate),finals(last,'y|预测值|成绩')[-1:],f'以样本均值 {float(avg):g} 为基准，叠加 {pred-year} 年的斜率变化，按百分位四舍五入。')],drafts)


def dynamics(stem,answer,parts):
    from work_checks import comparison,claims
    if not all(v in stem for v in ['防滑带','正碰','静止','机械能','动摩擦因数','时间']):return
    values=[]
    for pattern in [r'每间隔.{1,3}=([\d.]+)m',r'宽度为.{1,3}=([\d.]+)m',r'静止有质量为m1?=([\d.]+)kg',
                    r'另一质量为m2=([\d.]+)kg',r'以v.{0,2}=([\d.]+)m/s',r'P的速度大小为v=([\d.]+)m/s',r'μ=([\d.]+)',r'g=([\d.]+)m/s']:
        m=re.search(pattern,stem)
        if not m or not re.fullmatch(r'\d{1,4}(\.\d{1,4})?',m[1]):return
        values.append(F(m[1]))
    gap,width,m1,m2,u,v,mu,g=values
    if min(values)<=0:return
    other=u-m1*v/m2
    loss=(m2*u*u-m1*v*v-m2*other*other)/2
    if other<0 or loss<0 or other>=v:return
    a=mu*g
    speeds=[]
    for i in range(1,21):
        sq=v*v-2*a*width*i
        if sq<=0:break
        speed=F(math.isqrt(sq.numerator),math.isqrt(sq.denominator))
        if speed*speed!=sq:return
        speeds.append(speed)
    else:return
    # Exclude the possibility of a second collision.
    if other*other>2*a*width:return
    duration=v/a+sum(gap/z for z in speeds)
    if v/a!=sum((x-y)/a for x,y in zip([v]+speeds,speeds+[0])):return
    def read(i,unit):
        t=parts.get(i,'')
        found=re.findall(r'(?:=|为|^)\s*(\d+(?:\.\d+)?(?:/\d+)?)\s*'+unit+r'(?=\s|$|[。，,;.])',t)
        return found[-1:]
    return '动量守恒与分段速度回代',with_drafts([
        comparison(answer,'1',loss,read(1,'[J焦]'),f'碰后另一物块速度 {other} m/s，用初末动能之差求损失，单位 J。'),
        comparison(answer,'2',duration,read(2,'[s秒]'),f'防滑带内总时间 {v/a} 秒，间隔内匀速，依次以速率 {list(map(str,speeds))} m/s 通过。单位为秒。')],
        {'1':f'由动量守恒求得另一物块速度 {other} m/s，初末动能之差为 {loss} J。',
         '2':f'带内减速总时间为 {v/a} s，逐段加上光滑间隔内的时间，总时间为 {duration} s。'})


def conversion(stem,answer,parts):
    from work_checks import comparison
    if not all(x in stem for x in ['CaCO3','CH4重整','反应III','平衡常数','原位CO2利用率','其他副反应可忽略','保留小数点后一位']):return
    m=re.search(r'加入([\d.]+)molCaCO3和([\d.]+)molCH4.*?CaCO3转化率为(\d+)%[,，]CH4转化率为(\d+)%[,，]CO物质的量为([\d.]+)mol',stem)
    if not m or any(not re.fullmatch(r'\d{1,3}(\.\d{1,3})?',v) for v in m.groups()):return
    a,b,u,v,co=map(F,m.groups())
    if not (0<u<=100 and 0<v<=100 and a*b):return
    xi=a*u/100; eta=b*v/100; z=co-2*eta
    h2=2*eta-z;co2=xi-eta-z
    if min(co2,z,h2)<=0 or xi+eta!=co+co2 or h2+z!=2*eta:return
    constant=co*z/(h2*co2)
    utilization=(xi-co2)/a
    final=parts.get(6,'')
    vals=re.findall(r'K_?p\s*=\s*(\d+(?:\.\d+)?)(?![\d.%])',final,re.I)
    if not vals:
        vals=re.findall(r'(?:=|为|^|[，,;、])\s*(\d+(?:\.\d+)?)(?![\d.%])',final)
    per=re.findall(r'(\d+(?:\.\d+)?)%',final)
    percent = exact_decimal(100*utilization)
    drafts = {}
    if percent and re.search(r'\(6\).*平衡常数.*原位CO2利用率',stem):
        drafts['6']=(f'由 CaCO₃、CH₄ 的转化量及 CO 的物质的量求得水为 {z} mol，'
                     f'H₂ 为 {h2} mol，CO₂ 为 {co2} mol。代入分压比，Kp={number(constant,1)}；'
                     f'以消耗的 CO₂ 除以初始 CaCO₃，利用率为 {percent}%。')
    return '反应进度、碳氢守恒和分压比',with_drafts([
        comparison(answer,'6a',number(constant,1),vals[:1],f'按题给三步反应，第三步进度为 {z} mol。气体总计量数不变，平衡常数为 n(CO)n(水)/[n(H₂)n(CO₂)]。'),
        comparison(answer,'6b',utilization,[v+'%' for v in per[-1:]],f'原位利用的二氧化碳为 {xi-co2} mol，除以最初碳酸钙的量。')],drafts)


def ecological(stem,answer,parts):
    if not all(x in stem for x in ['平均数量','个体占比','优势科','使用后','使用前']):return
    raw=re.findall(r'([一-龥]{1,5}科)(\d+\.\d)(\d+\.\d)%(\d+\.\d)(\d+\.\d)%',stem)
    new=re.search(r'([一-龥]{1,5}科)00(\d+\.\d)(\d+\.\d)%',stem)
    if not new or len(raw)<2:return
    raw.append((new[1],'0','0',new[2],new[3]))
    before=sum(F(r[1]) for r in raw);after=sum(F(r[3]) for r in raw)
    if not before or not after or before==after:return
    if any(abs(100*F(r[n])/den-F(r[n+1]))>F(1,5) for r in raw for n,den in [(1,before),(3,after)]):return
    ranked=sorted(raw,key=lambda v:F(v[3]),reverse=True)
    if ranked[0][3]==ranked[1][3]:return
    best=ranked[0][0]
    observed=parts.get(4,'')
    labels=[r[0] for r in ranked if r[0] in observed and not any(r[0] in k[0] and k[0] in observed and k!=r for k in ranked)]
    trend='下降' if before>after else '上升'
    found={'下降' if x in ('减少','降低','下降') else '上升' for x in re.findall(r'减少|降低|下降|增加|上升|增多',observed)}
    return '表格列合计、占比回代及排序',[
        record('4a',trend,sorted(found),f'使用前后各科平均数量之和分别为 {float(before):g} 和 {float(after):g}。',answer),
        record('4b',best,labels,f'使用后该科占比 {ranked[0][4]}%，为最高值。',answer)]


def fall(stem,answer,parts):
    from work_checks import comparison
    if not all(x in stem for x in ['机械能守恒','连续打出的五个点','打点计时器','B点','3位有效数字']):return
    hz=re.search(r'频率(\d{1,3})Hz',stem)
    coords=re.search(r'(\d{1,3}\.\d{2})(\d{1,3}\.\d{2})(\d{1,3}\.\d{2})(\d{1,3}\.\d{2})(\d{1,3}\.\d{2})单位:cm',stem)
    if not hz or not coords or not int(hz[1]):return
    x=list(map(F,coords.groups()))
    diffs=[b-a for a,b in zip(x,x[1:])]
    if not all(0<a<b for a,b in zip(diffs,diffs[1:])):return
    speed=(x[2]-x[0])*int(hz[1])/200
    if speed!=sum(diffs[:2])*int(hz[1])/200 or not 1<=speed<10:return
    actual=re.findall(r'(\d+(?:\.\d+)?)\s*m/s',parts.get(2,''))
    if not actual and (plain:=re.fullmatch(r'\s*(\d+\.\d+)\s*[;。.]?\s*',parts.get(2,''))):
        actual=[plain[1]]
    drafts = {}
    if re.search(r'\(2\).*?B点.*?速度大小为m/s\(保留3位有效数字\)',stem):
        drafts['2']=(f'用 A 到 C 的距离差 {float(x[2]-x[0]):g} cm 除以两个打点周期，'
                     f'得 B 点的瞬时速度约为 {number(speed)} m/s。')
    return '纸带坐标与中心差分',with_drafts([comparison(answer,'2',number(speed),actual[-1:],
        f'A 与 C 点跨两个 {1/int(hz[1]):g} 秒周期，位移为 {float(x[2]-x[0]):.2f} cm。结果按三位有效数字取值，单位 m/s。')],drafts)


def field_motion(stem,answer,parts):
    from work_checks import comparison
    if not all(x in stem for x in ('电极板间','电场均匀','不计重力','偏转的距离','正、负电荷','收集管的间距')):return
    def value(label,unit):
        m=re.search(label+r'(.{0,6}?)=(\d{1,4}(?:\.\d{1,4})?)(?:\*10\^?(-?\d{1,2}))?'+unit,stem)
        if m and -20<=int(m[3] or 0)<=12:return F(m[2])*F(10)**int(m[3] or 0)
    m=value('质量均为','kg');charge=value('电荷量均为','C');v=value('随后,液滴以','m/s')
    length=value('长度为','m');field=value('电场强度大小为','N/C');h=value('极板下方','m')
    if not all([m,charge,v,length,field,h]):return
    t=length/v;acc=charge*field/m;x=acc*t*t/2
    spacing=2*(x+acc*t*h/v)
    if spacing!=charge*field*length*(length+2*h)/(m*v*v):return
    dx = exact_decimal(x)
    separation = exact_decimal(spacing)
    return '匀强电场偏移与对称距离回代',with_drafts([
        comparison(answer,'1',x,distances(parts.get(1,'')),f'停留时间为 {float(t):g} 秒，横向加速度为 {float(acc):g} m/s²。按位移公式计算，单位 m。'),
        comparison(answer,'2',spacing,distances(parts.get(2,'')),'横向出射速度乘后续飞行时间，加上场内偏移后乘二。统一换算为 m。')],
        {'1':f'以板长除以纵向速度得 t={t} s，横向加速度为 {acc} m/s²。由匀加速位移公式，偏移为 {dx} m。' if dx else None,
         '2':f'加上场外匀速段的横向位移，利用正负液滴的对称性，两收集管间距为 {separation} m。' if separation else None})


def distances(text):
    text=re.sub(r'\\(?:text|mathrm)\{(mm|cm|m)\}',r'\1',text).replace(r'\times','*').replace('×','*')
    text=re.sub(r'10\^\{([+-]?\d{1,2})\}',r'10^\1',text)
    values=re.findall(r'(?:^|=|≈|为)\s*([+-]?\d{1,12}(?:\.\d{1,12})?)(?:\s*\*\s*10\^([+-]?\d{1,2}))?\s*(cm|mm|m)(?![A-Za-z/^²])',text)
    return [str(F(n)*F(10)**int(exp or 0)/{'cm':100,'mm':1000,'m':1}[unit]) for n,exp,unit in values[-1:] if abs(int(exp or 0))<=20]


def cone(stem,answer,parts):
    from work_checks import comparison
    if not all(v in stem for v in ('圆锥的顶点','底面圆心','AB是底面直径','直线PA','圆锥的侧面积')):return
    d=re.search(r'AB=(\d{1,3}(?:\.\d{1,3})?)(?:\.)?\(1\)',stem)
    angle=re.search(r'底面的?所成角为π/?([34]),求圆锥的侧面积',stem)
    if not d or not angle or F(d[1])<=0:return
    radius=F(d[1])/2
    factor=2 if angle[1]=='3' else math.sqrt(2)
    slant=float(radius)*factor
    if abs(slant*math.cos(math.pi/int(angle[1]))-float(radius))>1e-7:return
    coeff=str(radius*radius*2) if angle[1]=='3' else str(radius*radius)+'*√2'
    text=parts.get(1,'').replace(' ','')
    hits=re.findall(r'(?:侧面积为|=)([0-9./√*]*)π(?=[。;,.]|$)',text)
    item=comparison(answer,'1',coeff,[s or '1' for s in hits],'以半径除以母线与底面的夹角余弦求母线长，乘半径得到侧面积中 π 的系数。请核对印刷分母。')
    item['expected']='π 的系数 '+coeff
    return '圆锥侧面积与母线投影',[item]


def stationary(stem,answer,parts):
    from work_checks import comparison,claims
    if not re.search(r'已知f\(x\)=x\^?2-\(m\+2\)x\+mlnx,m∈R',stem):return
    if not all(s in stem for s in ('若f(1)=0','存在极大值','(0,+∞)','求m的取值范围')):return
    if not re.search(r'f\(x\)≤x\^?2-1的解集',stem):return
    # f(1)=1-(m+2); x f'(x)=(x-1)(2x-m) on the log domain.
    for x,m in itertools.product((1,2,3),(-1,0,1,2,3)):
        if 2*x*x-(m+2)*x+m!=(x-1)*(2*x-m):return
    records=[comparison(answer,'1a',-1,claims(parts.get(1,''),'m'),'代入 x=1，得到 1−(m+2)=0。')]
    for i,key,letter,target,why in [
        (1,'1b','x','[1,+∞)','代回后需 x+ln x≥1，左侧在正半轴严格递增。'),
        (2,'2','m','(0,2)∪(2,+∞)','在 x>0 时导数符号同 (x−1)(2x−m)。存在极大值要求两个正根不同。')]:
        values=re.findall(letter+r'∈([\[(][-+0-9.,∞e^]+[\])](?:∪[\[(][-+0-9.,∞]+[\])])*)(?=[;。.]|$)',re.sub(r'\s','',parts.get(i,'')))
        # Only compare a closed vocabulary of interval answers.
        values=[s.replace(',∞)',',+∞)') for s in values if s.count(',')==s.count('∪')+1]
        if letter=='m' and values==['(2,+∞)∪(0,2)']:values=[target]
        records.append(record(key,target,values,why,answer))
    return '对数定义域及驻点符号核验',with_drafts(records,{
        '1':'由 f(1)=0 得 m=-1。代回后为 x+ln x≥1，左侧严格递增，故 x∈[1,+∞)。',
        '2':'在正半轴，导数符号由 (x−1)(2x−m) 决定。较小正根两侧由正变负需两正根不同，故 m∈(0,2)∪(2,+∞)。',
    })


def evaluate(stem,answer,parts):
    import equation_balance,step_checks,written_math
    calculated=step_checks.evaluate(stem,answer,parts) or written_math.evaluate(stem,answer,parts)
    if calculated:
        balance=equation_balance.check(stem,answer,parts)
        if balance:return calculated[0]+'、'+balance[0],calculated[1]+balance[1]
        return calculated
    for func in (stat,cone,stationary,dynamics,conversion,ecological,fall,field_motion,equation_balance.check):
        result=func(stem,answer,parts)
        if result:return result
