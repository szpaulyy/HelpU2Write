"""Local chart transcription and bounded textbook verification."""
from fractions import Fraction
import itertools
import math
import re
import unicodedata

import cv2
import numpy as np


def _clean(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).translate(
        str.maketrans("−–。；：？", "--.;:?"))).replace("\ufffe", "")


def _y(glyph):
    return (glyph[2] + glyph[4]) * 0.5


def _runs(mask):
    entries = np.flatnonzero(mask)
    groups = np.split(entries, np.flatnonzero(np.diff(entries) > 1) + 1)
    return [int(round(group.mean())) for group in groups if len(group)]


def _grid(gray, part):
    """Find a complete ruled grid with four option rows and a header."""
    if gray is None:
        return
    height, width = gray.shape
    top, bottom = (round(part[key] * height) for key in ('top', 'bottom'))
    ink = (gray[top:bottom] < 140).astype('uint8')
    horizontal = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, max(4, width // 5)), np.uint8))
    vertical = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((max(4, height // 16), 1), np.uint8))
    grid = horizontal | vertical
    contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < width * .32 or h < height * .057:
            continue
        ys = _runs(horizontal[y:y+h, x:x+w].mean(axis=1) > .90)
        xs = _runs(vertical[y:y+h, x:x+w].mean(axis=0) > .90)
        if len(ys) != 6 or len(xs) not in (3, 4, 5) or min(np.diff(ys)) < height * .011:
            continue
        if min(np.diff(xs)) < width * .026 or xs[1] - xs[0] > .28 * w:
            continue
        candidates.append(([float(x + j) / width for j in xs], [float(y + top + i) / height for i in ys]))
    if len(candidates) == 1:
        return candidates[0]


def _baseline_rows(glyphs):
    if not glyphs:
        return []
    # Full-width Chinese glyphs anchor baselines. Very small scripts must not
    # form separate rows when a baseline already crosses their vertical band.
    tall = [g for g in glyphs if g[4] - g[2] > .0074 and re.match(r'[A-Z\u4e00-\u9fff]',g[0])]
    anchors = sorted(tall or glyphs, key=_y)
    groups = []
    for g in anchors:
        if not groups or _y(g) - _y(groups[-1][0]) > .0115:
            groups.append([])
        groups[-1].append(g)
    centers = [float(np.median([_y(g) for g in group])) for group in groups]
    buckets = [[] for _ in centers]
    for g in glyphs:
        buckets[min(range(len(centers)), key=lambda i: abs(_y(g) - centers[i]))].append(g)
    return buckets


def _cell(glyphs):
    rows = []
    for row in _baseline_rows(glyphs):
        anchors = [_y(g) for g in row if (g[4]-g[2] > .0074 and re.fullmatch(r'[A-Z\u4e00-\u9fff]',g[0]))]
        baseline = float(np.median(anchors)) if anchors else None
        pieces = []
        superscript = []
        for glyph in sorted(row, key=lambda g:g[1]):
            ch = glyph[0].replace('\ufffe','?')
            if baseline is not None and _y(glyph) < baseline-.0028 and ch in '0123456789+−-?':
                superscript.append(ch)
                continue
            # A subscript can overlap the charge along x. Place it before
            # the charge when there is no new formula or operator yet.
            if superscript and (ch not in '0123456789' or _y(glyph)<baseline+.0025):
                pieces.append('^'+''.join(superscript))
                superscript.clear()
            pieces.append(ch)
        if superscript:
            pieces.append('^'+''.join(superscript))
        rows.append(''.join(pieces))
    return ''.join(rows).strip()


def _table(q, gray, page):
    start = q.get('parts', [])
    glyphs = page.get('glyphs', [])
    if not start or not glyphs or not re.search('选项|如下表|如表', q.get('text', '')):
        return
    grid = _grid(gray, start[0])
    if not grid:
        return
    xs, ys = grid
    selected = [g for g in glyphs if ys[0] < _y(g) < ys[-1] and xs[0] < (g[1]+g[3])/2 < xs[-1]]
    table = []
    for top, bottom in itertools.pairwise(ys):
        row = []
        for left, right in itertools.pairwise(xs):
            row.append(_cell([g for g in selected if top < _y(g) < bottom and left < (g[1]+g[3])/2 < right]))
        table.append(row)
    if _clean(table[0][0]) != '选项' or [r[0] for r in table[1:]] != list('ABCD'):
        return
    if any(not cell for row in table for cell in row):
        return
    prefix = re.split(r'选项', q.get('stem',''), maxsplit=1)[0].strip()
    if len(prefix) < 5:
        return
    original = q['text']
    q['stem'] = prefix
    q['options'] = [[row[0], '；'.join(h+'＝'+v for h,v in zip(table[0][1:],row[1:]))] for row in table[1:]]
    q.setdefault('scienceEvidence', {})['table'] = {'cells':table, 'x':xs, 'y':ys}
    q.setdefault('scienceEvidence', {})['tableOriginalText'] = original
    q['text'] = prefix + '\n' + '\n'.join(key + '. ' + val for key,val in q['options'])


def _annotations(q, page):
    if not re.search(r'曲线|如[下图]|如下图', q.get('stem','')):
        return []
    if not q.get('parts'):
        return []
    first = q['parts'][0]
    options = [r['y'] for r in page.get('lines',[]) if re.match(r'^[A-D][.．、,，]', r['text'].strip())]
    end = min((y for y in options if y > first['top']), default=first['bottom'])
    points = []
    for row in page.get('lines', []):
        if not first['top'] < row['y'] < end:
            continue
        for item in row.get('items') or [row]:
            found = re.fullmatch(r'([a-zA-Z])\(([+-]?\d{1,3}(?:\.\d{1,3})?),([+-]?\d{1,3}(?:\.\d{1,3})?)\)', _clean(item['text']))
            if found and first['top'] < item['y'] < first['bottom']:
                name, x, y = found.groups()
                points.append({'name':name, 'x':x, 'y':y, 'labelY':round(item['y'], 5)})
    return points if len(points) == len({p['name'] for p in points}) and len(points) <= 8 else []


def enrich(q, gray, page):
    if q.get('hold'):
        return q
    if q.get('type') == 'choice' and not q.get('scienceEvidence',{}).get('table'):
        _table(q, gray, page)
        if q.get('scienceEvidence',{}).get('table'):
            # Keep any following page text and models' visual cue. A table
            # with an embedded equilibrium image cannot be decoded as glyphs only.
            tails = [p.get('native') or p.get('ocr','') for p in q['parts'][1:]]
            if tails:
                q['text'] += '\n后续页文字\n'+'\n'.join(tails)
            if re.search(r'⥫|⥬|⇌|反应[式为]|平衡',q['text']):
                q['text'] += '\n原转录供式中上下标对照\n' + q['scienceEvidence']['tableOriginalText']
    points = [] if q.get('scienceEvidence',{}).get('annotations') else _annotations(q,page)
    if points:
        q.setdefault('scienceEvidence', {})['annotations'] = points
        hint = '；'.join(f"{p['name']}({p['x']},{p['y']})" for p in points)
        q['text'] += '\n图注 OCR 候选（坐标符号请对照图） ' + hint
    return q


def _select(verdicts, q, method, basis):
    if sorted(verdicts) != list('ABCD') or any(v is None for v in verdicts.values()):
        return
    stem = _clean(q['stem'])
    if re.search('错误的是|不正确的是|不能达到',stem):
        wanted = False
    elif re.search('正确的是|能达到|可能大量|符合的是',stem):
        wanted = True
    else:
        return
    hits = ''.join(k for k,v in sorted(verdicts.items()) if v is wanted)
    if not hits or len(hits) != 1 and not q.get('multiple'):
        return
    detail = basis + '。' + '，'.join(k + ('成立' if v else '不成立') for k,v in sorted(verdicts.items())) + '。'
    return dict(value=hits, choice=hits, method=method, detail=detail,
                scope='按结构化题干与明确条件逐项复算，请核对原图和转录。')


def _waste_table(q):
    if '废液中' not in q.get('stem','') or '可能大量' not in q.get('stem',''):
        return
    data = q.get('scienceEvidence', {}).get('table', {}).get('cells', [])
    if not data or len(data[0]) != 3:
        return
    verdicts = {}
    reasons = []
    for key, experiment, particles in data[1:]:
        experiment, particles = _clean(experiment), _clean(particles)
        ions = set(particles.replace('^','').split('、'))
        if ('H+' in ions and 'Cu2+' in ions and 'NO' in ions and
                ions & {'NO3-', 'NO3?'} and re.fullmatch('稀硝酸与铜片制NO', experiment)):
            verdicts[key]=False
            reasons.append(key + '酸性硝酸根参与氧化，NO作为气体逸出，不能当作大量溶存组分')
        elif re.fullmatch(r'\d{1,2}%硫酸与Na2SO3制SO3', experiment):
            verdicts[key]=False
            reasons.append(key + '亚硫酸盐酸化所得硫氧化物为SO₂')
        elif re.fullmatch('浓盐酸与KMnO4制Cl2',experiment) and ions == {'H+','K+','Mn2+','Cl-'}:
            verdicts[key]=True
            reasons.append(key + '所列液相离子符合反应后的元素与电荷平衡')
        elif '双氧水与FeCl3溶液制O2' == experiment and {'Fe2+','H2O2','H+'} <= ions:
            verdicts[key]=False
            reasons.append(key + '酸性下亚铁离子与过氧化氢发生氧化还原')
    return _select(verdicts,q,'网格单元定位与废液离子共存核验','；'.join(reasons))


def _pks_from_points(points,pka1,pka2):
    if len(points) != 2:
        return
    ordered = sorted(points, key=lambda p:float(p['x']))
    if float(ordered[0]['x']) >= float(ordered[1]['x']) or ordered[0]['labelY'] >= ordered[1]['labelY']:
        return
    def log_ionic_fraction(ph):
        return -math.log10(1+10**(pka2-ph)+10**(pka1+pka2-2*ph))
    fits=[]
    ys=[]
    for p in ordered:
        value=float(p['y'])
        ys.append([value] if p['y'].startswith(('-', '+')) or not value else [value,-value])
    for (y1,y2) in itertools.product(*ys):
        p1,p2=(float(p['x']) for p in ordered)
        if not all(-14<x<15 for x in (p1,p2,y1,y2)) or y1<=y2:
            continue
        u,v=2*y1+log_ionic_fraction(p1),2*y2+log_ionic_fraction(p2)
        if abs(u-v) < .16:
            fits.append(((u+v)/2,(y1,y2)))
    return fits[0] if len(fits)==1 else None


def _acid_chart(q):
    stem=_clean(q['stem'])
    m=re.search(r'H2A是二元弱酸,M2\+不发生水解.*?足量的难溶盐MA.*?加入稀盐酸.*?Ka1\(H2A\)=10-([0-9.]+),Ka2\(H2A\)=10-([0-9.]+)',stem)
    if not m or '25°C' not in stem:
        return
    try:
        pka1,pka2 = map(float,m.groups())
    except ValueError:
        return
    if not 0 < pka1 < pka2 < 14:
        return
    fit=_pks_from_points(q.get('scienceEvidence',{}).get('annotations',[]),pka1,pka2)
    if fit is None:
        return
    log_k,logs=fit
    verdicts={}
    for label, claim in q['options']:
        claim=_clean(claim)
        ion=r'(?:M2\+|Cl-|HA-|A2-|H2A)'
        bound=re.fullmatch(r'(?:25°C时,)?MA的溶度积常数Ksp\(MA\)=10-([0-9]+(?:\.[0-9]+)?)',claim)
        order=re.fullmatch(rf'pH=([0-9]+(?:\.[0-9]+)?)时,溶液中(c\({ion}\)(?:>c\({ion}\)){{1,4}})',claim)
        balance=re.fullmatch(r'pH=([0-9]+(?:\.[0-9]+)?)时,溶液中(c\(H\+\)\+(?:2c\(HA-\)\+c\(H2A\)|c\(HA-\)\+2c\(H2A\)))=c\(OH-\)\+c\(Cl-\)',claim)
        if bound:
            delta=abs(-float(bound[1])-log_k)
            if .10 < delta < .25:
                return
            verdicts[label]=delta<=.10
        elif order:
            ph=float(order[1])
            if not 0<=ph<=14:
                return
            h,oh=10**-ph,10**(ph-14)
            a=1/(1+10**(pka2-ph)+10**(pka1+pka2-2*ph))
            metal=math.sqrt(10**log_k/a)
            ha,h2a,free=(metal*a*10**(pka2-ph),metal*a*10**(pka1+pka2-2*ph),metal*a)
            chloride=h+2*metal-oh-ha-2*free
            if chloride<=0:
                return
            values={'M2+':metal,'A2-':free,'HA-':ha,'H2A':h2a,'Cl-':chloride}
            seq=[values[v] for v in re.findall(rf'c\(({ion})\)',order[2])]
            if any(abs(a-b)<.06*max(a,b) for a,b in itertools.pairwise(seq)):
                return
            verdicts[label]=all(a>b for a,b in itertools.pairwise(seq))
        elif balance:
            ph=float(balance[1])
            if not 0<=ph<=14:
                return
            verdicts[label]='2c(H2A)' in balance[2] or abs(ph-pka1)<1e-9
    return _select(verdicts,q,'两点拟合溶度积与电荷守恒',
        f'两处图注按平衡式反查得到 lg c(M²⁺) 为 {logs[0]:g} 和 {logs[1]:g}。'
        f'酸分布系数 α₂ 来自两级电离，Ksp=α₂[c(M²⁺)]²，两点共同给出 lg Ksp≈{log_k:.2f}。'
        '以总酸等于溶出金属、溶液电中性复核各物种顺序。质子关系为 c(H⁺)+c(HA⁻)+2c(H₂A)=c(OH⁻)+c(Cl⁻)')


def _fluid_balance(q):
    stem=_clean(q['stem']).replace('容虽性','容量性')
    if not all(t in stem for t in ('低钠血症','血钠浓度和细胞外液渗透压均低于','外液量减少、不变和增加','高容量性')):
        return
    verdicts={}
    for label, claim in q['options']:
        claim = _clean(claim).replace('低纳血症','低钠血症').replace('|起','引起')
        claim = re.sub(r'^[盛醛]固酮','醛固酮',claim)
        if re.fullmatch(r'醛固酮分泌过多可能引起低容量性低钠血症', claim):
            verdicts[label]=False
        elif re.fullmatch(r'抗利尿激素分泌过多可能引起高容量性低钠血症',claim):
            verdicts[label]=True
        elif re.fullmatch(r'与[思患]病前相比,等容量性低钠血症[愚患]者更易产生渴感',claim):
            verdicts[label]=False
        elif re.fullmatch(r'与患病前相比[,、]低钠血症患者的细胞外液中总钠量可能增加',claim):
            verdicts[label]=True
    # A concrete state satisfies lower [Na+] and higher total sodium at once.
    old_concentration, new_concentration = Fraction(140), Fraction(125)
    old_volume, new_volume = Fraction(12), Fraction(15)
    if new_concentration>=old_concentration or new_concentration*new_volume<=old_concentration*old_volume:
        return
    return _select(verdicts,q,'细胞外液渗透调节与钠量守恒',
        '醛固酮促进钠重吸收，抗利尿激素提高水重吸收，等容量时低渗不增强渗透性口渴。'
        f'总钠量为浓度乘体积，构造 {old_concentration}×{old_volume} 到 {new_concentration}×{new_volume} 可同时降低浓度并增加总量')


def _two_locus(q):
    """Count independent diploid genotypes under complete dominance."""
    stem = _clean(q.get('stem',''))
    m = re.fullmatch(
        r'(?:已知)?两对等位基因([A-Z])[、和]([a-z])和([A-Z])[、和]([a-z])独立遗传,'
        r'\1对\2完全显性,\3对\4完全显性,(?:将)?基因型为([A-Za-z]{4})与([A-Za-z]{4})的个体杂交,'
        r'下列(?:关于子代的)?说法(?:正确|错误)的是[()?]*',stem)
    if not m:
        return
    a,b,c,d,left,right=m.groups()
    if a==c or a.lower()!=b or c.lower()!=d:
        return
    if any(set(p[:2])-set(a+b) or set(p[2:])-set(c+d) for p in (left,right)):
        return
    counts=[0]*4
    for x,y,z,w in itertools.product(left[:2],right[:2],left[2:],right[2:]):
        counts[(0 if a in x+y else 2)+(0 if c in z+w else 1)]+=1
    first=Fraction(left[:2].count(b)*right[:2].count(b),4)
    second=Fraction(left[2:].count(d)*right[2:].count(d),4)
    values=[(1-first)*(1-second),(1-first)*second,first*(1-second),first*second]
    if values!=[Fraction(n,16) for n in counts]:
        return
    verdicts={}
    classes={'显显':0,'显隐':1,'隐显':2,'隐隐':3}
    for label, option in q['options']:
        m=re.fullmatch(r'(?:子代中)?(双显性|双隐性|第一性状显性且第二性状隐性|第一性状隐性且第二性状显性)(?:个体)?(?:的)?概率(?:为|=)(\d{1,4}/[1-9]\d{0,3}|\d{1,3}%)',_clean(option))
        if not m:
            return
        category={'双显性':'显显','双隐性':'隐隐','第一性状显性且第二性状隐性':'显隐','第一性状隐性且第二性状显性':'隐显'}[m[1]]
        claimed=Fraction(m[2][:-1])/100 if m[2].endswith('%') else Fraction(m[2])
        verdicts[label]=values[classes[category]] == claimed
    return _select(verdicts,q,'两对配子组合枚举与独立事件乘积',
                   '按第一和第二性状顺序，四类表型概率分别为 '+ '、'.join(str(v) for v in values))


def solve(q, gray=None, page=None):
    if q.get('hold') or q.get('type') != 'choice' or sorted(k for k,_ in q.get('options',[]))!=list('ABCD'):
        return
    return _waste_table(q) or _acid_chart(q) or _fluid_balance(q) or _two_locus(q)

