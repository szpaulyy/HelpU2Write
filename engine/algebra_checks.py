"""Exact arithmetic on complete, bounded transcripts. No evaluation of OCR as code."""
from fractions import Fraction
from formula_read import compact
import re


def number_set(text):
    if text=='∅':return set()
    if re.fullmatch(r'\{-?\d{1,5}(?:,-?\d{1,5}){0,40}\}',text):
        return set(map(int,text[1:-1].split(',')))


def complex_pair(text):
    m=re.fullmatch(r'(-?\d{1,4})([+-])(\d{0,4})i',text)
    if m:return int(m[1]),int(m[3] or '1')*(1 if m[2]=='+' else -1)


def solve(q):
    if q['type']!='choice':return
    opts={k:compact(v) for k,v in q.get('options',[])}
    if len(q.get('options',[]))!=4 or set(opts)!=set('ABCD'):return
    stem=compact(q['stem'])
    m=re.fullmatch(r'已知集合A=\{x\|(-?\d{1,5})<x\^([1-9])<(-?\d{1,5})\},B=(\{[-,\d]+\}),则A∩B=\(\)',stem)
    if m:
        lo,n,hi=map(int,m.groups()[:3])
        base=number_set(m[4])
        values={k:number_set(v) for k,v in opts.items()}
        if not base or lo>=hi or None in values.values():return
        answer={x for x in base if lo<x**n<hi}
        winners=[k for k,v in values.items() if v==answer]
        # Independent check: enumerate the integer preimage of the interval
        # using repeated multiplication, then intersect with the finite set.
        bound=max(abs(lo),abs(hi))
        if bound>5000:return
        allowed=set()
        for x in range(-bound,bound+1):
            value=1
            for _ in range(n):value*=x
            if lo<value<hi:allowed.add(x)
        verified=allowed.intersection(base)
        if answer!=verified:return
        method='有限集逐项代入与整数区间枚举'
        detail=f'将 B 中元素代入 {lo}<x^{n}<{hi}，再独立枚举区间内的整数原像，与 B 取交集，得到 '+('{'+','.join(map(str,sorted(answer)))+'}' if answer else '∅')+'。'
    else:
        m=re.fullmatch(r'若([a-z])/\(\1([+-]\d{1,4})\)=(-?\d{1,4}[+-]\d{0,4}i),则\1=\(\)',stem)
        if not m or m[1]=='i':return
        c=int(m[2])
        a,b=complex_pair(m[3])
        pairs={k:complex_pair(v) for k,v in opts.items()}
        if not c or not b or None in pairs.values():return
        # z = c(a+bi)/(1-a-bi). Check all candidates in the original
        # equation by cross-multiplication, explicitly excluding the pole.
        norm=(1-a)**2+b*b
        exact=Fraction(c*(a*(1-a)-b*b),norm),Fraction(c*b,norm)
        winners=[k for k,v in pairs.items() if v==exact]
        verified=[k for k,(u,v) in pairs.items() if (u+c,v)!=(0,0)
                  and a*(u+c)-b*v==u and a*v+b*(u+c)==v]
        if winners!=verified:return
        method='共轭有理化与四项回代'
        detail=f'移项并用共轭复数化简，得实部 {exact[0]}、虚部 {exact[1]}。逐项检查分母非零并回代原等式。'
    if len(winners)!=1:return
    return dict(value=winners[0],choice=winners[0],method=method,detail=detail,
                scope='只验证转录后的题设与选项，请对照原图确认符号。')
