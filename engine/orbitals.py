"""Resolve orbital-count puzzles from constraints and spatially ordered symbols."""
from itertools import combinations
import re
from geometry_n import checked

def state(z):
    rest=z
    s=p=single=0
    for capacity in (2,2,6,2,6):
        n=min(rest,capacity)
        if capacity==2:s+=n
        else:p+=n
        single+=min(n,capacity-n)
        rest-=n
    return s-p,single,z if z<=2 else z-2 if z<=10 else z-10

def possibilities(diff,mult,singles):
    return [(q,w,x,y,z) for q,w,x,y,z in combinations(range(1,19),5)
            if state(x)[0]==diff and state(x)[2]==q and state(y)[1]==state(z)[1]==singles and y+z==mult*q]

def solve(question,documents):
    t=re.sub(r'\s','',question.get('text',''))
    if not all(x in t for x in ('原子序数依次增大','五种短周期元素','QWXY','和Z','所在族的族序数等于Q的质子数','基态Y和Z','下列说法正确的是')):return
    m=re.search('X原子的s轨道中电子总数比p轨道中电子数多([1-9])',t)
    n=re.search('均只有([1-3])个未成对电子,且二者核电荷数之和为Q的([1-9])倍',t)
    if not m or not n:return
    viable=possibilities(int(m[1]),int(n[2]),int(n[1]))
    if len(viable)!=1:return
    elements=' H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar'.split()
    q,w,x,y,z=[elements[i-1] for i in viable[0]]
    polar={'BF3':False,'NF3':True,'NH3':True}
    solids={'NaF':'离子','NaCl':'离子','LiF':'离子'}
    radii={'C':77,'Na':186,'F':71,'N':75,'Li':152}
    bonds={'N':2,'O':1,'F':0,'Cl':0}
    if q+y+'3' not in polar or z+y not in solids or x not in bonds or w not in radii or z not in radii:return
    part=question['parts'][-1]
    glyphs=[g for g in documents[part['page']].get('glyphs',[]) if part['top']<g[2]<part['bottom']]
    opts={}
    for letter in 'ABCD':
        marks=[g for g in glyphs if g[0]==letter]
        if len(marks)!=1:return
        a=marks[0]
        stop=min([g[1] for g in glyphs if g[0] in 'ABCD' and g[1]>a[1] and abs(a[2]-g[2])<.009]+[1])
        region=sorted([g for g in glyphs if a[1]<g[1]<stop and abs(a[2]-g[2])<.009],key=lambda v:v[1])
        opts[letter]=''.join(g[0] for g in region).strip('. ').replace('：',':').replace('\uf070','π')
    hits=[]
    for k,v in opts.items():
        if v in ('QY3为极性分子','QY3为非极性分子'):ok=polar[q+y+'3']==('非' not in v)
        elif re.fullmatch('ZY为(共价|离子)晶体',v):ok=solids[z+y] in v
        elif v in ('原子半径:W>Z','原子半径:W<Z'):ok=(radii[w]>radii[z])==('>' in v)
        elif (b:=re.fullmatch(r'1个X2分子中有(\d)个π键',v)):ok=bonds[x]==int(b[1])
        else:return
        if ok:hits.append(k)
    if len(hits)==1:
        question['options']=list(opts.items())
        return checked(hits[0],'基态电子排布枚举与选项空间重排',
            f'按亚层容量、未成对电子个数和核电荷约束，唯一组合为 {q}、{w}、{x}、{y}、{z}。{x}₂ 的 π 键数为 {bonds[x]}。')
