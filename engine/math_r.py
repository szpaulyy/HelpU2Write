"""Independent exact arithmetic for selected high-school mathematics forms."""
import math
import re
import unicodedata
from fractions import Fraction
from geometry_n import checked

def normal(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).replace("−", "-")

def select(q, predicate, method, detail):
    options = q.get("options", [])
    if sorted(k for k, _ in options) != list("ABCD"):
        return
    hits = [k for k, value in options if predicate(normal(value))]
    if len(hits) == 1:
        return checked(hits[0], method, detail)

def solve(q, gray, page):
    if q.get("hold"):
        return
    s = normal(q.get("stem", "")).rstrip(".。")
    if q.get("type") == "choice" and not q.get("multiple"):
        if re.fullmatch(r"[“\"]x=0[”\"]是[“\"]sin[1-9]\d*x=0[”\"]的\(\)", s):
            return select(q, lambda v: v in {"充分不必要条件","允分不必要条件"},
                "蕴含检验与反例", "代入0成立。若正整数频率为k，另有非零解π/k。")
        match = re.fullmatch(r"集合U=\{([\d,]+)\},?A=\{([\d,]+)\},?B=\{([\d,]+)\},?则C_?U\(A([∪∩])B\)=\(\)", s)
        if match:
            u,a,b = [set(v.split(",")) for v in match.groups()[:3]]
            if a <= u and b <= u:
                target = u - (a | b if match[4] == "∪" else a & b)
                return select(q, lambda v: bool(re.fullmatch(r"\{[\d,.]+\}|∅",v)) and
                              (set(re.split("[,.]",v[1:-1])) if v != "∅" else set()) == target,
                              "集合运算", "先按并或交得到子集，再从全集删除该子集。")
        if re.fullmatch(r"下列说法错误的是\(\)", s):
            def strict_at_center(v):
                return bool(re.fullmatch(r"X∼N(-?\d+),[1-9]\d*2\W*,Y∼N(-?\d+),[1-9]\d*2\W*,则P\(X<\1\)[<>]P\(Y<\2\)",v.replace("\uf0ee",")")))
            # Use the separately identified means. These distributions are continuous.
            def wrong(v):
                m = re.fullmatch(r"X∼N(-?\d+),\d+\uf0ee\uf0ee,Y∼N(-?\d+),\d+\uf0ee\uf0ee,则P\(X<(-?\d+)\)[<>]P\(Y<(-?\d+)\)",v)
                return bool(m and m[1]==m[3] and m[2]==m[4])
            return select(q, wrong, "正态分布对称性", "连续正态分布小于各自均值的概率均为1/2，严格不等式不成立。")
    if q.get("type") != "fill":
        return
    m = re.fullmatch(r"在\(x([+-]\d+)\)\^?(\d{1,2})的展开式中,x\^?(\d{1,2})项的系数为",s)
    if m and int(m[3]) <= int(m[2]):
        c,n,k = map(int,m.groups())
        return checked(math.comb(n,k)*c**(n-k), "二项式定理", f"选{k}个x，其余{n-k}个因子取常数{c}。")
    m = re.fullmatch(r"l1:x-y([+-]\d+)=0与x轴交于点A,与y轴交于点B,与圆\(x([+-]\d+)\)\^?2\+\(y([+-]\d+)\)\^?2=r\^?2交于C,D两点,\|AB\|=(\d+)\|CD\|,则r=",s)
    if m:
        c,h,k,multiplier=map(int,m.groups())
        if c == 0 or multiplier == 0:
            return
        square = Fraction((-h+k+c)**2,2)+Fraction(c*c,2*multiplier**2)
        if square.denominator == 1:
            root=math.isqrt(square.numerator)
            value=str(root) if root*root==square else f"√{square}"
            return checked(value,"圆心到直线距离与半弦","半径平方等于圆心到该直线距离平方与半弦平方之和。")
    m = re.fullmatch(r"若a,b∈R,对∀x∈\[(-?\d+),(-?\d+)\],均有\(2a\+b\)x\^?2\+bx-a([+-]\d+)≤0恒成立,则2a\+b的最小值为",s)
    if m:
        left,right,constant=map(int,m.groups())
        if left <= -.5 <= right and constant < 0:
            return checked(4*constant,"特殊点给界与构造","取x=-1/2消去独立系数，得目标不小于常数项的四倍。取a=0、b为该下界，左边化为非正的完全平方，取到下界。")
