"""Exact local checks for complete textbook problem statements."""
from dataclasses import dataclass
from fractions import Fraction
import re
import unicodedata

from math import comb

NUMBER = r"[+-]?\d{1,6}(?:\.\d{1,6}|/[1-9]\d{0,5})?"
SCOPE = "按转录后的完整条件计算并复核，请对照原图确认符号和单位。"


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", "", text.translate(str.maketrans("−。；：？", "-.;:?")))


@dataclass(frozen=True)
class Result:
    value: Fraction
    unit: str
    units: dict
    method: str
    detail: str


def progression(s):
    m = re.fullmatch(
        rf"(?:已知|在)?等差数列\{{?a_?n\}}?(?:中)?,a_?(\d{{1,2}})=({NUMBER}),"
        rf"a_?(\d{{1,2}})=({NUMBER}),(?:则|求)(?:其)?S_?(\d{{1,2}})(?:=|为|的值为)?", s)
    if not m:
        return
    p, q, n = map(int, (m[1], m[3], m[5]))
    if min(p, q, n) < 1 or p == q:
        return
    a, b = Fraction(m[2]), Fraction(m[4])
    d = (b-a)/(q-p)
    first = a-(p-1)*d
    value = n*(2*first+(n-1)*d)/2
    # Linear interpolation of every term from the two given terms.
    check = sum((a*(q-k)+b*(k-p))/(q-p) for k in range(1, n+1))
    if value == check:
        return Result(value, "", {}, "等差求和公式与逐项插值求和",
                      f"首项 {first}，公差 {d}。前 {n} 项用公式及逐项插值分别求和，均得 {value}。")


def projectile(s):
    m = re.fullmatch(
        rf"从(?:距地面|离地面|高度为)({NUMBER})m(?:高处|处),?"
        rf"(?:以({NUMBER})m/s的速度)?水平抛出(?:一个|一)?(?:小球|物体),"
        rf"(?:不计|忽略)空气阻力,(?:重力加速度|g)(?:取|=)({NUMBER})m/s(?:\^?2|/s),"
        rf"(?:则|求)(?:小球|物体)?(?:落地|在空中)的?时间(?:为|=)?", s)
    if not m:
        return
    h, g = Fraction(m[1]), Fraction(m[3])
    if h <= 0 or g <= 0 or (m[2] and Fraction(m[2])<=0):
        return
    from math import isqrt
    t2 = 2*h/g
    u, v = isqrt(t2.numerator), isqrt(t2.denominator)
    if u*u != t2.numerator or v*v != t2.denominator:
        return
    t = Fraction(u,v)
    final_speed = g*t
    if g*h != final_speed**2/2:
        return
    return Result(t,"s",{"s":1,"秒":1,"ms":Fraction(1,1000)},"竖直位移与机械能核对",
                  f"竖直初速为零，由位移方程得 t={t}s。以末速 {final_speed}m/s 核对竖直动能增量等于单位质量的重力功。")


def ohm(s):
    m = re.fullmatch(
        rf"(?:某|一)?电阻(?:阻值)?为({NUMBER})(Ω|kΩ),"
        rf"(?:其)?两端电压为({NUMBER})(V|mV),(?:则|求)(?:通过(?:该|此)?电阻的)?电流(?:大小)?(?:为|=)?", s)
    if not m:
        return
    resistance=Fraction(m[1])*(1000 if m[2]=="kΩ" else 1)
    voltage=Fraction(m[3])/(1000 if m[4]=="mV" else 1)
    if resistance<=0 or voltage<0:
        return
    current=voltage/resistance
    if current*current*resistance != voltage*current:
        return
    return Result(current,"A",{"A":1,"mA":Fraction(1,1000)},"欧姆定律与两种功率公式",
                  f"电压 {voltage}V，电阻 {resistance}Ω，I={current}A。按 UI 与 I²R 各自计算功率，结果一致。")


def molarity(s):
    m = re.fullmatch(
        rf"(?:将|把)({NUMBER})(mol|mmol)的?([A-Z][A-Za-z0-9]{{0,18}})"
        rf"(?:溶于水并|溶解后|用水)?配成({NUMBER})(mL|L)(?:的)?溶液,"
        rf"(?:则|求)(?:该|所得)?溶液(?:中\3)?的?物质的量浓度(?:为|=)?", s)
    if not m:
        return
    amount=Fraction(m[1])/(1000 if m[2]=="mmol" else 1)
    volume=Fraction(m[4])/(1000 if m[5]=="mL" else 1)
    if amount<=0 or volume<=0:
        return
    c=amount/volume
    # Reconstruct the total number of millimoles from a one-millilitre aliquot.
    micromol_per_ml=c*1000
    amount_umol=micromol_per_ml*(volume*1000)
    if amount_umol!=amount*1_000_000:
        return
    return Result(c,"mol/L",{"mol/L":1,"mol·L^-1":1,"mol·L-1":1,"mmol/L":Fraction(1,1000)},"浓度定义与单位体积物质的量回代",
                  f"物质的量为 {amount}mol，溶液体积 {volume}L，浓度为 {c}mol/L。以每毫升 {micromol_per_ml} 微摩尔回算总量。")


def dilution(s):
    m = re.fullmatch(
        rf"(?:将|取)({NUMBER})(mL|L)(?:浓度为|物质的量浓度为)?({NUMBER})mol(?:/L|·L\^?-1)"
        rf"的([A-Z][A-Za-z0-9]{{0,18}})溶液,?(?:用水|加水)稀释(?:至|到)({NUMBER})(mL|L),"
        r"(?:则|求)(?:稀释后|所得)溶液的?物质的量浓度(?:为|=)?", s)
    if not m:
        return
    initial = Fraction(m[1]) / (1000 if m[2]=="mL" else 1)
    concentration = Fraction(m[3])
    final = Fraction(m[5]) / (1000 if m[6]=="mL" else 1)
    if not (0 < initial < final and concentration > 0):
        return
    # A fraction of the final homogeneous solution equivalent to the
    # original volume must contain the same fraction of total solute.
    fraction = initial/final
    derived = fraction*concentration
    if derived*final != concentration*initial:
        return
    return Result(derived,"mol/L",{"mol/L":1,"mol·L^-1":1,"mol·L-1":1,"mmol/L":Fraction(1,1000)},
                  "稀释倍数与物质的量守恒回代",
                  f"原体积 {initial}L，占末体积 {final}L 的 {fraction}，浓度为 {derived}mol/L。将所得浓度乘以末体积，核对稀释前后的溶质总量。")


def probability(s):
    m = re.fullmatch(
        r"(?:一个)?袋中有(\d{1,2})个红球(?:和|、)(\d{1,2})个白球,"
        r"(?:从中)?(?:随机)?(?:一次|不放回地)?(?:抽取|取出)(\d{1,2})个球,"
        r"(?:则|求)(?:其中)?恰有(\d{1,2})个红球的概率(?:为|=)?", s)
    if not m:
        return
    red, white, draws, hits=map(int,m.groups())
    if min(red,white,draws)<1 or draws>red+white or hits>draws:
        return
    value=Fraction(comb(red,hits)*comb(white,draws-hits),comb(red+white,draws))
    # Explicitly propagate ordered conditional draw probabilities.
    distribution={0:Fraction(1)}
    for j in range(draws):
        next_distribution={}
        for r,p in distribution.items():
            for k,left in ((r,white-j+r),(r+1,red-r)):
                if left>0:
                    next_distribution[k]=next_distribution.get(k,0)+p*left/(red+white-j)
        distribution=next_distribution
    if value != distribution.get(hits,0) or sum(distribution.values())!=1:
        return
    return Result(value,"",{"%":Fraction(1,100)},"组合计数与逐次抽取概率",
                  f"用无序组合计数得到 {value}，按不放回抽取逐步更新红球数的概率分布复核。")


def numeric(text, result):
    m=re.fullmatch(rf"({NUMBER})(.*)",normalize(text).rstrip("."))
    if not m:
        return
    units=result.units
    if not m[2]:
        return Fraction(m[1])
    factor=units.get(m[2])
    if factor is not None:
        return Fraction(m[1])*factor


def mendelian(s):
    m = re.fullmatch(
        r"(?:已知)?(?:一对|某对)常染色体上(?:的)?等位基因([A-Z])[、和]([a-z]),"
        r"(?:其中)?\1对\2完全显性,"
        r"(?:将)?基因型为([A-Za-z]{2})与([A-Za-z]{2})的个体杂交,"
        r"(?:则|求)后代(?:中)?(隐性|显性)(?:性状|表现型)的概率(?:为|=)?", s)
    if not m:
        return
    dominant,recessive,left,right,trait=m.groups()
    if dominant.lower()!=recessive or not set(left+right)<=set(dominant+recessive):
        return
    desired_dominance = trait=="显性"
    cells=[(dominant in a+b)==desired_dominance for a in left for b in right]
    value=Fraction(sum(cells),4)
    recessive_product=Fraction(left.count(recessive)*right.count(recessive),4)
    if value!=(1-recessive_product if desired_dominance else recessive_product):
        return
    return Result(value,"",{"%":Fraction(1,100)},"配子组合枚举与事件概率",
                  f"两个亲本各给出两条等位基因，枚举四个等权组合得到 {value}。隐性纯合概率按两个隐性配子概率之积核对。")


def solve(q):
    if q.get("type") not in ("choice","fill"):
        return
    stem=normalize(q.get("stem","")).rstrip(".?").removesuffix("()").rstrip("_")
    original=stem
    stem=re.sub(r'(?<=\d)(k?)Q(?=,其两端电压)',r'\1Ω',stem)
    stem=stem.replace('物质的景浓度','物质的量浓度').replace('moI/L','mol/L')
    result=next((r for rule in (progression,projectile,ohm,molarity,dilution,probability,mendelian)
                 if (r:=rule(stem)) is not None),None)
    if result is None:
        return
    if q["type"]=="choice":
        options=q.get("options",[])
        if sorted(k for k,_ in options)!=list("ABCD"):
            return
        values={key:numeric(value,result) for key,value in options}
        if None in values.values():
            return
        hits=[k for k,value in values.items() if value==result.value]
        if len(hits)!=1:
            return
        value=hits[0]
    else:
        value=f"{result.value}{result.unit}"
    return dict(value=value,choice=value,method=result.method,detail=result.detail,
                scope=SCOPE+(' 已按单位或术语纠正疑似 OCR 错字，请核对。' if original!=stem else ''),
                exact=str(result.value),unit=result.unit,units={k:str(v) for k,v in result.units.items()})


def agrees(answer,result):
    if re.fullmatch("[A-D]",result["value"]):
        return normalize(answer)==result["value"]
    measure=Result(Fraction(result["exact"]),result["unit"],
                   {k:Fraction(v) for k,v in result["units"].items()},"","")
    return numeric(answer,measure)==measure.value
