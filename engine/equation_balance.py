"""Count atoms in explicit, neutral chemical equations. No reaction prediction."""
from collections import Counter
from fractions import Fraction
import re


def formula(s):
    s=s.strip().translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉','0123456789'))
    if not s or len(s)>120:return
    number=re.match(r'[1-9]\d{0,2}(?:/[1-9]\d{0,2})?',s)
    factor=Fraction(number[0]) if number and '/' in number[0] else int(number[0]) if number else 1
    if number:s=s[number.end():]
    groups=[Counter()]
    closers=[]
    pos=0
    for m in re.finditer(r'([A-Z][a-z]?|[()[\]])([1-9]\d{0,2})?',s):
        if pos!=m.start():return
        pos=m.end()
        ch=m[1];n=int(m[2] or '1')
        if ch in '([':
            if m[2] or len(groups)>5:return
            groups.append(Counter())
            closers.append(')' if ch=='(' else ']')
        elif ch in ')]':
            if len(groups)<2 or not groups[-1] or ch!=closers.pop():return
            sub=groups.pop()
            for k,v in sub.items():groups[-1][k]+=n*v
        else:groups[-1][ch]+=n
    if len(groups)!=1 or pos!=len(s) or not groups[0]:return
    return {k:v*factor for k,v in groups[0].items()}


def atoms(side):
    total=Counter()
    for term in side.split('+'):
        values=formula(term.strip('↑↓'))
        if not values:return
        total.update(values)
    return total


def verify(text):
    text=re.sub(r'\s','',text).translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉','0123456789'))
    text=re.sub(r'(?<=[A-Za-z0-9)])\((?:aq|g|l|s)\)(?=\+|=|→|⇌|->|$)','',text)
    sides=re.split(r'={1,4}|->|→|⇌',text)
    if len(sides)!=2 or '+' not in text:return
    a,b=map(atoms,sides)
    if not a or not b or len(a.keys()|b.keys())<2:return
    return {k:[a[k],b[k]] for k in sorted(a.keys()|b.keys()) if a[k]!=b[k]}


def check(stem,answer,parts):
    if '化学方程式' not in stem or not parts:return
    items=[]
    for index,body in parts.items():
        for token in re.split(r'[，,;；。:\n、]',body):
            token=token.split('ΔH')[0].strip()
            if not re.search(r'=[A-Z0-9]|→|->|⇌',token.replace(' ','')):continue
            delta=verify(token)
            if delta is None:continue
            detail='，'.join(f'{k} 左 {a} 右 {b}' for k,(a,b) in delta.items()) or '该式左右各元素计数相等，未核对反应条件或产物。'
            items.append(dict(part=str(index)+'式'+str(len(items)+1),expected='元素守恒',
                              claimed=[token.strip()],status='conflict' if delta else 'match',evidence=detail))
    if items:return '化学方程式原子计数',items
