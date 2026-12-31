"""Independent checks for inorganic charge balance and introductory bonding."""
import re
import unicodedata

from geometry_n import checked

_TRANSLATE = str.maketrans(
    '\uf028\uf029\uf02b\uf02d\uf03d\uf0e9\uf083',
    '()+-=[⇌',
)


def normalize(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text).translate(_TRANSLATE))


def match_one(q, test):
    hits = [label for label, raw in q['options'] if test(normalize(raw))]
    if len(hits) == 1:
        return hits[0]


def urea(q, stem):
    if not re.search(r'^化学家用无机物甲(?:\(\)YW4ZXY|\(YW4ZXY\))成功制备了有机物乙(?:\(2\)2\[YWXZ\]|\[\(YW2\)2XZ\])', stem):
        return
    if not all(s in stem for s in ('开创了有机化学人工合成的新纪元',
                                 'X、Y、Z同周期', '基态X、Z原子均有2个单电子',
                                 '下列说法正确的是')):
        return
    # The historical synthesis identifies ammonium cyanate and urea. In
    # O=C(NH2)2, C has three sigma directions and one pi bond.
    expected = set()
    for label, raw in q['options']:
        option = normalize(raw)
        ratio = re.fullmatch(r'乙中σ键和π键的数目比为([1-9]\d*):([1-9]\d*)', option)
        hybrid = re.fullmatch(r'甲和乙中X杂化方式分别为(sp|[23]sp|sp\^?[23])和(sp|[23]sp|sp\^?[23])', option)
        electronegativity = re.fullmatch(r'第一电离能:([XYZ])>([XYZ])>([XYZ])', option)
        coordinate = re.fullmatch(r'甲中(不?存在)配位键', option)
        if not any((ratio, hybrid, electronegativity, coordinate)):
            return
        true = ((ratio and int(ratio[1]) == 7 * int(ratio[2])) or
                (hybrid and hybrid[1] == 'sp' and hybrid[2] in ('2sp', 'sp2', 'sp^2')) or
                (electronegativity and electronegativity.groups() == ('Y', 'Z', 'X')) or
                (coordinate and coordinate[1] == '存在'))
        if true:
            expected.add(label)
    if len(expected) == 1:
        return checked(expected.pop(), '尿素与氰酸铵结构核验',
                       '历史合成及分子式共同指向氰酸铵和尿素。氰酸根碳为 sp，尿素羰基碳为 sp²。尿素有 4 条 N–H、2 条 C–N 和羰基中的 1 条 σ 键，共 7 条 σ 键和 1 条 π 键。N 的半充满 2p 使第一电离能高于 O。')


def silver_balance(q, stem):
    if not all(s in stem for s in ('室温下,将', 'AgCl置于', '溶液中,保持溶液体积和N元素总物质的量不变',
                                 'pX-pH曲线如图', '平衡常数分别为K1和K2', '下列说法错误的是')):
        return
    # Restricted to silver chloride in an ammonium nitrate solution with
    # the two printed ammine equilibria and no additional ions.
    source = re.fullmatch(
        r'室温下,将\d+(?:\.\d+)?molAgCl置于143(\d+(?:\.\d+)?)molLNHNO-·溶液中,'
        r'保持溶液体积和N元素总物质的量不变,pX-pH曲线如图,'
        r'\(\)A33gNHAgNH\+\+\+\[\]⇌和\(\)332Ag2NHAgNH\+\+\+\[\]⇌'
        r'的平衡常数分别为K1和K2:NH4\+的水解常数\(\)[\d.]+KhNH410\+-=。'
        r'下列说法错误的是\(\)', stem)
    if not source:
        return

    def contradicts(option):
        match = re.fullmatch(r'[A-D]点:c\(NH4\)c\(OH\)(\d+(?:\.\d+)?)c\(H\)\+-\+->-', option)
        return match and float(match[1]) == float(source[1])

    label = match_one(q, contradicts)
    if label:
        return checked(label, '银盐溶解的物料守恒与电荷守恒',
                       '溶出的氯离子等于游离银离子及两个一价银络离子总浓度。电荷守恒两边消去这两项，得到 c(NH₄⁺)−c(OH⁻)=c(NO₃⁻)−c(H⁺)，不能写成严格大于。该判断不依赖对曲线交点的估读。')


def chloride_cell(q, stem, pages):
    if not all(s in stem for s in ('一种基于C2uO的储氯电池装置如图',
                                 '放电过程中a、b极均增重',
                                 '若将b极换成Ag/AgCl电极,b极仍增重',
                                 '下列说法错误的是')):
        return
    raw = []
    for part in q.get('parts', ()):
        rows = pages.get(part['page'], {}).get('lines', ())
        raw.extend(normalize(r['text']) for r in rows if part['top'] < r['y'] < part['bottom'])
    if not any(re.search(r'Cu2O/NaC[lI]溶液NaTi2\(PO4\)3/', r) for r in raw):
        return
    if not any(re.search(r'Cu2\(OH\)3C[lI]Na3Ti2\(PO4\)3', r) for r in raw):
        return
    label = match_one(q, lambda s: s == '若以Ag/AgCl电极代替a极,电池将失去储氯能力')
    if label:
        return checked(label, '半反应、固相增重与氯离子去向',
                       '原装置中钛磷酸盐固相嵌入 Na⁺ 时得电子，故 b 为阴极。a 作为阳极时，Ag 可失电子并与 Cl⁻ 形成 AgCl 固相，仍能固存氯。题设把 b 改成银电极后的极性不能代替原装置的极性。')


def scan(q, pages, files):
    if q.get('hold') or q.get('type') != 'choice' or q.get('multiple'):
        return
    if len(q.get('options', ())) != 4 or {k for k, _ in q['options']} != set('ABCD'):
        return
    stem = normalize(q.get('stem', ''))
    return (urea(q, stem) or silver_balance(q, stem) or chloride_cell(q, stem, pages))

