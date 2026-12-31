"""Bounded independent calculations on transcribed, not keyed, choices."""
import re
from fractions import Fraction as F

def decision(matches,method,detail):
    if len(matches)!=1:return
    v=matches[0]
    return dict(value=v,choice=v,method=method,detail=detail,scope='仅核对转录后的题设和选项，须对照印刷单位与符号。')

def velocity(s,opts):
    if not re.search(r'(?:竖直|垂直)方向(?:上)?的平均速度(?:的)?大小(?:约)?为$',s):return
    if re.search('往返|分段|折返|另一|相对|不正确|错误|速率',s):return
    data=re.findall(r'高度(\d{1,7}(?:\.\d+)?)(km|m)',s)
    times=re.findall(r'(?:用时|经过|历时)(?:约)?(\d{1,6}(?:\.\d+)?)(s|秒|min)',s)
    if len(data)!=2 or len(times)!=1:return
    start,end=(F(n)*(1000 if unit=='km' else 1) for n,unit in data)
    t=F(times[0][0])*(60 if times[0][1]=='min' else 1)
    if t<=0 or start==end:return
    actual=abs(start-end)/t
    hits=[]
    for k,v in opts.items():
        m=re.fullmatch(r"(\d{1,6}(?:\.\d+)?)(m/s|m·s-1|m's|km/h)",v)
        if not m:return
        scale=F(5,18) if m[2]=='km/h' else 1
        speed=F(m[1])*scale
        tol=F(1,2*10**len(m[1].partition('.')[2]))*scale if '约' in s[-4:] else 0
        # Compare the candidate's reconstructed end altitude independently.
        recovered=start+(1 if end>start else -1)*t*speed
        if abs(recovered-end)<=tol*t and abs(actual-speed)<=tol:hits.append(k)
    return decision(hits,'位移除以时间与终点高度回代',
                    f'高度差 {abs(start-end)} m，用时 {t} s，平均速度大小 {float(actual):.5g} m/s。按选项精度回代高度。')

def intersection(s,opts):
    m=re.fullmatch(r'(?:已知)?集合([A-Z])=\{x\|([+-]?\d{0,4})x([+-]\d{1,5})([<>≤≥])(-?\d{1,5})\},([A-Z])=\{(-?\d{1,5}(?:,-?\d{1,5})*)\},(?:则|求)\1∩\6=?',s)
    if not m or m[1]==m[6]:return
    a=int(m[2]+'1' if m[2] in ('','-','+') else m[2])
    if not a:return
    b,c=int(m[3]),int(m[5])
    values=set(map(int,m[7].split(',')))
    def fits(v):
        return {'>':v>0,'<':v<0,'≥':v>=0,'≤':v<=0}[m[4]]
    res={x for x in values if fits(a*x+b-c)}
    bound=F(c-b,a)
    if res!={x for x in values if fits((x-bound)*(1 if a>0 else -1))}:return
    hits=[]
    for k,v in opts.items():
        if v in ('∅','Ø','{}','空集'):items=set()
        elif re.fullmatch(r'\{-?\d{1,5}(?:,-?\d{1,5})*\}',v):items=set(map(int,v[1:-1].split(',')))
        else:return
        if items==res:hits.append(k)
    return decision(hits,'一次不等式求界与有限集合逐项代入',
                    f'分界点为 {bound}，逐个代入筛得 {sorted(res) if res else "空集"}。')

def modulus(s,opts):
    m=re.fullmatch(r'(?:已知|知)?复数z满足iz([+-]\d{1,5})=(-?\d{1,5})i,则\|z\|=?',s)
    if not m:return
    b,c=int(m[1]),int(m[2])
    # z=c+bi. Substitution checks both real and imaginary parts.
    z=complex(c,b)
    if 1j*z+b!=complex(0,c):return
    hits=[]
    for k,v in opts.items():
        t=re.fullmatch(r'(\d{0,5})(?:√(\d{1,6}))?',v)
        if not t or not v:return
        if int(t[1] or '1')**2*int(t[2] or '1')==b*b+c*c:hits.append(k)
    return decision(hits,'实虚部分离与模平方比较',f'z={z}，代回原式成立，模平方为 {b*b+c*c}。')

def solve(q):
    if q.get('type')!='choice' or q.get('multiple'):return
    norm=lambda s:re.sub(r'\s+','',s).translate(str.maketrans('，（）−',',()-'))
    s=norm(q.get('stem','')).rstrip('。').removesuffix('()')
    opts={k:norm(v) for k,v in q.get('options',[])}
    if sorted(opts)!=list('ABCD') or len(q['options'])!=4:return
    return velocity(s,opts) or intersection(s,opts) or modulus(s,opts)
