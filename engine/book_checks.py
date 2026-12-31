"""Independent, bounded checks on the printed conditions, blind to both answer passes."""
from fractions import Fraction as F
import re, itertools, math

def result(choices,method,detail,multiple=False):
    if not choices or (not multiple and len(choices)!=1):return
    value=''.join(sorted(choices))
    return dict(choice=value,value=value,method=method,detail=detail,
                scope='基于题面转录和明确的物理或遗传模型，需核对图示、否定词及下标。')

def pendulum(stem,opts):
    if not all(x in stem for x in ['摆长依次增加','由静止同时释放','简谐运动','同侧最高点','另一侧最高点']):return
    if not re.search('甲、乙、丙、丁四个小球',stem) or '错误' in stem or '不正确' in stem:return
    m=re.search(r'小球([甲乙丙丁])完成([1-8])个周期.*?小球([甲乙丙丁])恰好到达与小球\1同侧最高点.*?小球([甲乙丙丁])、([甲乙丙丁])恰好到达另一侧最高点',stem)
    if not m or set(m[1]+m[3]+m[4]+m[5])!=set('甲乙丙丁') or m[1]!='甲':return
    # Half-period counts must decrease with length. Same side means even.
    same={m[1],m[3]}
    candidates=[]
    for tails in itertools.combinations(range(2*int(m[2])-1,0,-1),3):
        n=dict(zip('甲乙丙丁',[2*int(m[2]),*tails]))
        if all((n[k]%2==0)==(k in same) for k in n):candidates.append(n)
    if len(candidates)!=1:return
    n=candidates[0]
    hits=[]
    for key,v in opts.items():
        a=re.fullmatch(r'小球([甲乙丙丁])、([甲乙丙丁])的?(?:振动)?(周期|摆长)之比为(\d{1,3})[:∶](\d{1,3})',v)
        b=re.fullmatch(r'小球([甲乙丙丁])第一次回到(释放位置|平衡位置)时,小球([甲乙丙丁])(加速度|动能)为零',v)
        if a and int(a[5]):
            power=1 if a[3]=='周期' else 2
            x,y=n[a[1]],n[a[2]]
            good=F(y,x)**power==F(int(a[4]),int(a[5]))
            if good!=(y**power*int(a[5])==x**power*int(a[4])):return
        elif b:
            turns=F(n[b[3]],n[b[1]])*(1 if b[2]=='释放位置' else F(1,4))
            good= turns%F(1,2)==(F(1,4) if b[4]=='加速度' else 0)
            trig=math.cos if b[4]=='加速度' else math.sin
            if good!=(abs(trig(2*math.pi*turns))<1e-8):return
        else:return
        if good:hits.append(key)
    return result(hits,'半周期枚举与简谐运动相位核验',
        '摆长递增，经过的半周期数严格递减。同侧为偶数，另一侧为奇数。依次得到 '+'、'.join(str(v) for v in n.values())+'。周期与计数成反比，摆长与周期平方成正比。')

def piston(stem,opts):
    if not all(x in stem for x in ['理想气体','导热气缸','恒温冷水','活塞稳定在','自发','缓慢下降','缓慢提升','不计','摩擦']):return
    if re.search(r'错误|不正确|倒置|漏气|弹簧|绝热|加热|升温|变压',stem):return
    m=re.search(r'活塞稳定在([a-z])处.*?从\1处缓慢下降并停在([a-z])处.*?缓慢提升回\1处',stem)
    if not m or m[1]==m[2]:return
    # Equilibrium P = (p_atm*A + mg - F)/A. With no external lifting force
    # the first leg is isobaric. The return is slow in the same thermal bath.
    signs={(m[1],m[2]):{'压强':0,'内能':-1,'温度':-1,'体积':-1},
           (m[2],m[1]):{'压强':-1,'内能':0,'温度':0,'体积':1}}
    hits=[]
    for key,v in opts.items():
        a=re.fullmatch(r'活塞从([a-z])到([a-z])的过程中,气缸内气体(压强|内能|温度|体积)(升高|降低|增大|减小|不变)',v)
        if not a or (a[1],a[2]) not in signs:return
        d=signs[a[1],a[2]]
        if d['压强']+d['体积']!=d['温度'] or d['内能']!=d['温度']:return
        wanted=0 if a[4]=='不变' else 1 if a[4] in ('升高','增大') else -1
        if d[a[3]]==wanted:hits.append(key)
    return result(hits,'活塞受力平衡与理想气体状态方程',
        '缓慢下降时外压和活塞重力恒定，等压降温。回程与恒温水浴缓慢换热，等温膨胀，压强降低。一定量理想气体的内能只取决于温度。')

def maternal(stem,opts,multiple):
    if not all(s in stem for s in ['常染色体','母体效应','母本','隐性纯合','另1对基因无母体效应','能判断','体节缺失']):return
    if '不能判断' in stem or '不缺失' in stem:return
    m=re.search(r'等位基因([A-Z])、([a-z])和([A-Z])、([a-z])有关,\1对\2、\3对\4均为显性',stem)
    if not m or m[1]==m[3] or (m[1]+m[3]).lower()!=m[2]+m[4]:return
    symbols=[m[1]+m[2],m[3]+m[4]]
    hits=[]
    for k,v in opts.items():
        loci=[v[:2],v[2:]]
        if len(v)!=4 or not all(set(s)<=set(a) for a,s in zip(symbols,loci)):return
        possible=[]
        for i in range(2):
            # Can a recessive mother supply an allele of this offspring?
            can_inherit=any(sorted([symbols[i][1],p])==sorted(loci[i]) for p in symbols[i])
            own=loci[1-i]==symbols[1-i][1]*2
            if own or can_inherit:possible.append(i)
        feasible=sum(symbols[i][1] in loci[i] or loci[1-i].islower() for i in range(2))
        if len(possible)!=feasible:return
        if len(possible)==1:hits.append(k)
    return result(hits,'母源等位基因传递枚举与隐性表型约束',
        '逐一假设哪一对基因有母体效应。表型缺失需满足母本隐性纯合并能传给子代相应等位基因，或另一基因在子代隐性纯合。只保留恰有一个可行假设的基因型。',multiple)

def solve(q):
    if q.get('type')!='choice':return
    norm=lambda v:re.sub(r'\s','',v).translate(str.maketrans('，：',' ,:'.strip()))
    stem=norm(q['stem'])
    opts={k:norm(v) for k,v in q.get('options',[])}
    if sorted(opts)!=list('ABCD') or len(q['options'])!=4:return
    if q.get('multiple'):return maternal(stem,opts,True)
    return pendulum(stem,opts) or piston(stem,opts)

