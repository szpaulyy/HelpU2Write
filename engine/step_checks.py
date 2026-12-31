"""Recompute multi-part results from typed quantities, table totals and reaction enthalpies."""
import re,math
from fractions import Fraction as F

def snow(t,answer,parts):
    from work_checks import comparison
    if not all(x in t for x in ('由静止','离开屋顶','落地','不计空气阻力','动摩擦因数','与水平方向的夹角','速度大小')):return
    angle=re.search(r'倾角.{0,4}?°?(\d{2})°?的屋顶',t)
    if not angle:return
    trig=re.search('sin'+angle[1]+r'[°=]*(0\.\d{1,4})',t)
    nums=[re.search(pattern,t) for pattern in (r'间距离x=([\d.]+)m',r'高度h=([\d.]+)m',r'动摩擦因数.{1,4}?=([\d.]+)',r'重力加速度大小2?g=([\d.]+)m/s')]
    if not trig or not all(nums) or not all(re.fullmatch(r'\d{1,4}(?:\.\d{1,4})?',z[1])for z in nums):return
    z=float(trig[1])
    if not 0<z<1 or abs(math.sin(math.radians(int(angle[1])))-z)>.005:return
    c=math.sqrt(1-z*z)
    length,height,mu,g=[float(m[1]) for m in nums]
    a=g*(z-mu*c)
    if min(a,length,height,g)<=0:return
    v=math.sqrt(2*a*length);speed=math.hypot(v,math.sqrt(2*g*height))
    vx=v*c;vy=math.sqrt((v*z)**2+2*g*height)
    theta=math.degrees(math.atan2(vy,vx))
    if not math.isclose(speed,math.hypot(vx,vy)):return
    if any(abs(round(n)-n)>1e-7 for n in (v,speed,theta)):return
    def observed(i,unit):
        return re.findall(r'(?:[=为夹]|^)\s*([+-]?\d+(?:\.\d+)?)\s*'+unit,parts.get(i,'').strip())[-1:]
    records=[comparison(answer,'1',round(v),observed(1,'m/s(?![²^])'),f'用动能定理，单位质量合力做功 {a*length:g} J/kg。速度单位 m/s。'),
             comparison(answer,'2a',round(speed),observed(2,'m/s(?![²^])'),'落地速度由机械能守恒得到，再用两速度分量合成复核。速度单位 m/s。'),
             comparison(answer,'2b',round(theta),observed(2,'°'),'水平速度不变，水平分量与总速率之比为夹角的余弦。角度单位为度。')]
    records[0]['sectionDraft']=f'沿斜面 a=g(sinθ−μcosθ)={a:g} m/s²，v₀=√(2ax)={v:g} m/s。'
    for rec in records[1:]:rec['sectionDraft']=f'水平速度 vₓ={vx:g} m/s，落地速率 v₁=√(v₀²+2gh)={speed:g} m/s。cosα=vₓ/v₁，故 α={theta:g}°，方向斜向下。'
    return '斜面动能、竖直下落与分量合成',records

def table(t,answer,parts):
    from work_checks import comparison
    if not all(k in t for k in ['优级品','车间','不合格品','列联表','95%','99%','3.841','6.635','1.65','升级改造前']):return
    # Derive column counts by enumerating every valid segmentation consistent with both margins.
    block=re.search(r'甲车间(\d{4,14})乙车间(\d{4,14})总计(\d{4,14})',t)
    count=re.search(r'取(\d{2,5})件进行检验',t)
    rate=re.search(r'优级品率p=(0\.\d{1,4})',t)
    if not block or not count or not rate:return
    import itertools
    def candidates(s):
        for i,j,k in itertools.combinations(range(1,len(s)),3):
            row=[s[:i],s[i:j],s[j:k],s[k:]]
            if not all(len(v)<6 and str(int(v))==v for v in row):continue
            a,b,c,n=map(int,row)
            if a+b+c==n and n<=int(count[1]):yield a,b,c,n
    valid=[(a,b,z)for a,b,z in itertools.product(*(candidates(v)for v in block.groups())) if z[-1]==int(count[1]) and all(x+y==v for x,y,v in zip(a,b,z))]
    if len(valid)!=1:return
    r,s,total=valid[0]
    a=r[0];b=r[3]-a;c=s[0];d=s[3]-c;n=sum([a,b,c,d])
    if min(a,b,c,d)<=0:return
    chi=F(n*(a*d-b*c)**2,(a+b)*(c+d)*(a+c)*(b+d))
    expected=[F(i*j,n)for i in (a+b,c+d) for j in (a+c,b+d)]
    if min(expected)<5 or chi!=sum((x-y)**2/y for x,y in zip([a,b,c,d],expected)):return
    p0=float(rate[1]);observed=(a+c)/n;cut=p0+1.65*math.sqrt(p0*(1-p0)/n)
    if abs(observed-cut)<.005:return
    text=re.sub(r'\s','',parts.get(1,''))
    got=re.findall(r'(?:K\^?2|χ\^?2)[=≈][^。，；;]{0,110}?(?:=|≈)?(\d+\.\d+)(?=[,，。;；]|$)',text)
    item=comparison(answer,'1',f'{float(chi):.4f}',got[-1:],f'由边际合计交叉校验表格。甲 ({a},{b})，乙 ({c},{d})。由各格期望频数再算一次卡方值。')
    for val in got[-1:]:
        if abs(float(val)-float(chi))<.005:item['status']='match'
    item['sectionDraft']=f'列联表按优级、非优级排列，甲 {a}、{b}，乙 {c}、{d}。K²=n(ad−bc)²/[(a+b)(c+d)(a+c)(b+d)]={float(chi):.4f}。95% 水平'+('能' if chi>3.841 else '不能')+'认为有差异，99% 水平'+('能'if chi>6.635 else '不能')+'。'
    second=re.findall(r'(?:样本优级品率|优级品率|p̄|p)[=为](?:\d+/\d+=)?(0\.\d+)',re.sub(r'\s','',parts.get(2,'')))
    two=comparison(answer,'2',F(a+c,n),second[-1:],f'按题给判据，样本率与 {cut:.4f} 比较，仅核对样本率。')
    observed_counts=re.search(r'优级品:(\d+),(\d+);非优级品:(\d+),(\d+)(?=[.。;]|$)',text)
    checks=[item,two]
    if observed_counts:
        actual=tuple(map(int,observed_counts.groups()))
        row=dict(part='1b',expected=str((a,c,b,d)),claimed=[str(actual)],evidence='按优级、非优级两列分别核对甲乙车间合计。',
            status='match' if actual==(a,c,b,d) else 'conflict',sectionDraft=item['sectionDraft'])
        checks.append(row)
    else:
        pair=re.search(r'甲(?:为)?\(?(\d+)[、,](\d+)\)?,乙(?:为)?\(?(\d+)[、,](\d+)\)?',text)
        if pair:
            actual=tuple(map(int,pair.groups()))
            checks.append(dict(part='1b',expected=str((a,c,b,d)),claimed=[str((actual[0],actual[2],actual[1],actual[3]))],
                evidence='按优级、非优级两列分别核对甲乙车间合计。',status='match' if actual==(a,b,c,d) else 'conflict',sectionDraft=item['sectionDraft']))
    return '列联表边际合计与两种卡方计算',checks

def sulfur(t,answer,parts):
    from work_checks import comparison
    if not all(x in t for x in ['H2S','SO2','热化学方程式','NaHCO3','平衡转化率','H(g)','S(s)']) and not all(x in t for x in ['H2S','SO2','热化学方程式','NaHCO3','平衡转化率','S(s)','O(g)']):return
    nums=re.findall(r'ΔH=([+-]\d{1,4}\.\d{1,3})kJ',t)
    if len(nums)!=2 or 'H2S' not in t:return
    v=sum(map(F,nums))
    got=re.findall(r'ΔH\s*=\s*([+-]?\d+(?:\.\d+)?)\s*kJ',parts.get(1,''))
    rec=comparison(answer,'1',v,got,'将两步反应相加消去中间体硫。按 1 mol H₂S 检查反应焓，单位 kJ/mol。')
    term=parts.get(1,'').replace(' ','')
    if not term.startswith('2H2S') and 'SO2' in term and 'H2O' in term:
        rec['sectionDraft']=f'两式相加消去 S(s)，H₂S(g)+3/2 O₂(g)=SO₂(g)+H₂O(g)，ΔH={float(v):.1f} kJ/mol。'
    return '盖斯定律与焓变加和',[rec]

def evaluate(stem,answer,parts):
    for f in [snow,table,sulfur]:
        r=f(stem,answer,parts)
        if r:return r

def rubber(stem,answer,parts,plot):
    if not plot or plot.get('kind')!='直线图反求横坐标' or not all(s in stem for s in
        ['夹角均为30°','橡皮筋','不垂直','偏大','偏小','保留到个位','质量范围增大']):return
    series=plot['series']
    target=series['质量估读 g'][0]
    length=series['题设长度 cm'][0]
    raw=parts.get(1,'').strip()
    pair=re.fullmatch(r'(\d{1,4})\s*g?\s*[,;、]\s*(偏大|偏小)[。.]?',raw)
    if not pair:return
    draft=f'{target} g；偏大。'
    checks=[
        dict(part='1a',expected=f'约 {target} g',claimed=[pair[1]],status='match' if abs(int(pair[1])-target)<=2 else 'conflict',
             evidence=f'由图读 x={length:.2f} cm 处的横坐标，估读容差 2 g。',sectionDraft=draft),
        dict(part='1b',expected='偏大',claimed=[pair[2]],status='match' if pair[2]=='偏大' else 'conflict',
             evidence='垂直于绳 1 的分量保持不变，偏离垂直时所需拉力更大，由原图读数偏大。',sectionDraft=draft)]
    if '可以使上述装置测量质量范围增大的措施' in stem and '橡皮筋与绳1垂直' in stem:
        proposal=re.fullmatch(r'(增大|减小)绳1与竖直方向(?:的)?夹角[。.]?',re.sub(r'\s','',parts.get(3,'')))
        if proposal:
            checks.append(dict(part='3',expected='减小夹角',claimed=[proposal[1]+'夹角'],status='match' if proposal[1]=='减小' else 'conflict',
                evidence='保持垂直时，拉力等于总重力乘夹角正弦。弹力上限固定，减小锐角可提高载重上限。',sectionDraft='减小绳1与竖直方向的夹角。'))
    return '印刷坐标插值与绳的平衡条件',checks

