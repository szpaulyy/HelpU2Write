"""Independent verification for propositional logic and parabola geometry."""
import re
import unicodedata
from fractions import Fraction
from geometry_n import checked


def normalize(text):
    text = unicodedata.normalize('NFKC', text)
    return re.sub(r'\s+', '', text).replace('—', '-').replace('−', '-')


def select(q, options, judge, method, detail):
    if sorted(label for label, _ in options) != list('ABCD'):
        return
    outcomes = [(label, judge(option)) for label, option in options]
    if any(value is None for _, value in outcomes):
        return
    answer = ''.join(sorted(label for label, value in outcomes if value))
    if answer and (q.get('multiple') or len(answer) == 1):
        result = checked(answer, method, detail)
        result['optionTruth'] = dict(outcomes)
        return result


def proposition(q, stem):
    match = re.fullmatch(r'已知命题p:∀x∈R,\|x([+-]\d+)\|([<>=≤≥])(\d+)[:,;]命题q:∃x>0,x\^?([2-9])=x,则', stem)
    if not match or q.get('multiple'):
        return
    relation, bound = match[2], int(match[3])
    p_truth = relation == '≥' and bound == 0

    def judge(raw):
        option = re.fullmatch(r'([¬一-]?)p和([¬一-]?)q都是真命题[。.]?', normalize(raw))
        if option:
            return (p_truth != bool(option[1])) and not bool(option[2])

    return select(q, q.get('options', []), judge, '量词、反例与见证',
                  '绝对值在 x='+str(-int(match[1]))+' 时取最小值 0，且没有上界。后一命题可代入 x=1 核实。')


def parabola(q, raw):
    if not q.get('multiple'):
        return
    text = normalize(raw)
    heading = re.fullmatch(
        r'抛物线C:y\^?2=(\d{1,4})x的准线为l,P为C上动点,过P作[⊙]?A:x\^?2\+\(y([+-]\d{1,4})\)\^?2=(\d{1,5})的一条切线,Q为切点。过P作(?:l|C)的垂线,垂足为B,则', text)
    if not heading:
        return
    p = Fraction(int(heading[1]), 4)
    center_y, radius2 = -int(heading[2]), int(heading[3])
    if p <= 0 or radius2 <= 0:
        return
    options = q.get('options') or re.findall(r'(?m)^\s*([A-D])[.．、:]\s*([^\n]+)', unicodedata.normalize('NFKC',raw_source(q)))

    def judge(raw_option):
        option = normalize(raw_option).rstrip('。.')
        if re.fullmatch(r'[l1]与[⊙]?A相切', option):
            return p*p == radius2
        claim = re.fullmatch(r'当P、A、B三点共线时,\|PQ[|I]=√(\d+)', option)
        if claim:
            x = Fraction(center_y**2, 4*p)
            return x*x-radius2 == int(claim[1])
        claim = re.fullmatch(r'当\|PB\|=(\d+)时,PA⊥AB', option)
        if claim:
            x = int(claim[1]) - p
            if x < 0:
                return None
            # Dot product (A-P)·(B-A), with either sign of the ordinate.
            # Both branches satisfy it iff the two exact polynomial identities hold.
            y2 = 4*p*x
            return (x*p == y2+center_y**2) and (not center_y or y2 == 0)
        claim = re.fullmatch(r'满足\|PA(?:\|)?=\|?PB\|的点[AP]有且仅有(\d+)个', option)
        if claim:
            if p*p < radius2:
                return None
            # PB=PF. Squaring PA=PF and substituting x=y²/(4p)
            # yields the quadratic y²/2−2ky+k²−p²=0.
            discriminant = 2*(center_y**2+p*p)
            roots = 2 if discriminant > 0 else 1 if discriminant == 0 else 0
            return roots == int(claim[1])

    return select(q, options, judge, '准线距离、切线长与焦点等距',
                  f'准线为 x=−{p}，焦点为 ({p},0)，圆心为 (0,{center_y})。逐项使用圆心距、切线长平方、向量点积及等距方程的实根数。')


def raw_source(q):
    return q.get('text', '') or q.get('stem', '')


def solve(q, gray, page):
    if q.get('hold') or q.get('type') != 'choice':
        return
    stem = q.get('stem') or raw_source(q)
    prefix = re.split(r'(?m)^\s*A[.．、:]', stem, maxsplit=1)[0]
    return proposition(q, normalize(prefix)) or parabola(q, prefix)
