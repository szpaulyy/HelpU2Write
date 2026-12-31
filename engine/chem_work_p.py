"""Independent checks for combustion balances, NMR peak areas and measured plots."""
from fractions import Fraction
import math
import re

from result_checks import record
from work_checks import comparison, expression, sections


def numeric(text):
    m = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*%?\s*(?:。.*)?', text.strip())
    return [m[1]] if m else []


def nmr(stem, answer, parts):
    if not all(word in stem for word in ('核磁共振氢谱', '无羧基H的吸收峰', '对甲基苯甲醛转化率')):
        return []
    for part, fragment in sections(stem).items():
        m = re.search(r'峰面积比a:b:c:d[=\uf03d]1:2:2:3,a:a[′\'\uf0a2][=\uf03d](\d{1,3}):(\d{1,3})。反应\d+h时,对甲基苯甲醛转化率约为_+%', fragment)
        if not m:
            continue
        start, end = map(int, m.groups())
        if not 0 <= end <= start:
            continue
        value = 100 * (1 - Fraction(end, start))
        rec = comparison(answer, str(part), value, numeric(parts.get(part, '')),
            f'醛氢的单质子峰在初始谱和反应谱的面积分别为 {start} 和 {end}，按同一质子数校正后，转化率为 1−{end}/{start}。')
        rec['sectionDraft'] = f'{float(value):g}%。比较初始和反应时的醛氢峰面积，剩余比例为 {end}/{start}。'
        return [rec]
    return []


def syngas(stem, answer, parts, plot):
    if not all(word in stem for word in ('合成乙二醇', '不同温度下平衡常数', '燃烧热')):
        return []
    out = []
    for part, fragment in sections(stem).items():
        response = parts.get(part, '').strip()
        series = (plot or {}).get('series', {})
        if re.match(r'该反应的ΔH_+0', fragment):
            temp = series.get('温度 K', [])
            const = series.get('平衡常数', [])
            if not (isinstance(temp,list) and isinstance(const,list) and len(temp)==len(const)>=3
                    and all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in temp+const)
                    and all(v<w for v,w in zip(temp,temp[1:]))):
                continue
            sign = '<' if all(v>w for v,w in zip(const,const[1:])) else '>' if all(v<w for v,w in zip(const,const[1:])) else None
            if sign:
                m = re.fullmatch(r'(?:ΔH\s*)?([<>])(?:\s*0)?(?:[。；;].*)?', response)
                out.append(record(str(part),sign,[m[1]] if m else [],
                    f'升温时原表平衡常数严格{"降低" if sign=="<" else "升高"}，根据 van ’t Hoff 关系判断焓变符号。',bool(response)))
        if '上述合成反应的ΔH' in fragment:
            equation = re.search(r'([1-9])COg[+\uf02b]([1-9])Hg[^,，]{1,30}HOCHCHOHg催化剂',stem)
            if not equation or not re.search(r'CO.*Hg、HOCHCHOHg的燃烧热.{0,32}akJmol.*bkJmol.*ckJmol',fragment):
                continue
            co, hydrogen = map(int,equation.groups())
            # Ethylene glycol is C2H6O2. Check the printed coefficients against atom counts.
            if (co, 2 * hydrogen, co)!=(2,6,2):
                continue
            value = f'c-{co}a-{hydrogen}b'
            m = re.fullmatch(r'(?:ΔH\s*=\s*)?([a-c0-9+\-*() ]+)(?:\s*kJ.*|[。；;].*)?',response)
            names = str.maketrans('abc','qEm')
            parsed = expression(m[1].translate(names)) if m else None
            target = expression(value.translate(names))
            observed = [value if parsed.equals(target) else m[1].strip()] if parsed is not None else []
            rec = record(str(part),value,observed,
                f'{co} mol CO 与 {hydrogen} mol H₂ 分别燃烧的总焓变，减去 1 mol 乙二醇的燃烧焓变。', bool(response))
            rec['sectionDraft'] = f'{value}。按盖斯定律，将反应物的燃烧焓加总，再减去产物的燃烧焓。'
            out.append(rec)
    return out


def isotope(stem, answer, parts):
    if not all(word in stem for word in ('对甲基苯甲酸', '同位素示踪结果', '羧基O来源于醛基和')):
        return []
    # Unlabelled methylbenzoic acid C8H8O2 has nominal mass 136.
    baseline = 8*12 + 8 + 2*16
    pair = re.search(r'相对分子质量太阳光,18O2,室温,CH3COCH3,\d+h(\d{3})太阳光,空气,室温,18CH3COCH3,\d+h(\d{3})', stem)
    if not pair:
        return []
    shifts = [int(v)-baseline for v in pair.groups()]
    if sorted(shifts)!=[0,2]:
        return []
    expected = ('氧气','丙酮')[shifts.index(2)]
    for part, fragment in sections(stem).items():
        if '羧基O来源于醛基和' not in fragment:
            continue
        response = parts.get(part, '').strip()
        tail = re.split('[;；]', response)[-1].strip().rstrip('。')
        claimed = []
        m = re.fullmatch(r'(?:羧基O来源于醛基和)?(氧气|丙酮|18O2|O2|空气中的氧气)',tail)
        if m:
            claimed = ['丙酮' if m[1]=='丙酮' else '氧气']
        item=record(f'{part}b',expected,claimed,
            f'未标记产物的名义质量为 {baseline}。只标记氧气和只标记丙酮时，质量分别增加 {shifts[0]} 和 {shifts[1]}，增加 2 对应引入一个 ¹⁸O。',bool(response))
        if len(claimed)==1 and tail==claimed[0] and len(re.split('[;；]',response))==2:
            item['lastField']=[tail,expected]
        return [item]
    return []


def evaluate(stem, answer, parts, plot=None):
    items = (nmr(stem, answer, parts) + isotope(stem, answer, parts)) or syngas(stem, answer, parts, plot)
    if items:
        return '按题设峰面积、平衡常数或盖斯定律复算', items
