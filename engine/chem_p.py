"""Conservative offline chemistry checks for Dragonpaper's frozen questions."""
import re
import unicodedata
from collections import Counter
from fractions import Fraction

import cv2
import numpy as np
from geometry_n import checked


_PDF = str.maketrans({
    "\uf02b": "+", "\uf02d": "-", "\uf03d": "=", "\uf028": "(",
    "\uf029": ")", "\uf0e9": "[", "\uf0af": "↓", "\uf0be": "",
    "\uf0ae": "→", "−": "-", "—": "-", "–": "-",
})
_NUM = r"(\d+(?:\.\d+)?)"


def clean(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text.translate(_PDF)))


def question_rows(q, pages, part):
    page = pages.get(part["page"], {}) if hasattr(pages, "get") else pages[part["page"]]
    return [row for row in page.get("lines", ())
            if part["top"] < row["y"] < part["bottom"]]


def choice(q, results, method):
    """For an explicitly single-answer item, require one proved target."""
    if q.get("multiple") or q.get("type", q.get("kind", "choice")) != "choice":
        return
    prompt = clean(q.get("stem", ""))
    wanted = re.findall(r"下列[^。]*?(错误|正确|不正确|不合理|合理)的是", prompt)
    if len(wanted) != 1:
        return
    goal = wanted[0] in {"正确", "合理"}
    matches = [(label, detail) for label, verdict, detail in results if verdict == goal]
    if len(matches) == 1:
        return checked(matches[0][0], method, matches[0][1])


def options(q):
    opts = q.get("options", ())
    if len(opts) == 4 and len({label for label, _ in opts}) == 4:
        return [(label, clean(value)) for label, value in opts]
    return []


def formula(value):
    """Expand plain formulae, including parenthesized coordination groups."""
    if not re.fullmatch(r"[A-Za-z0-9()\[\]]+", value):
        return None
    tokens = iter(re.findall(r"[A-Z][a-z]?|\d+|[()\[\]]|.", value))
    stack = [Counter()]
    ends = []
    count_target = None
    for token in tokens:
        if token.isdecimal():
            if not count_target or int(token) < 1:
                return None
            for atom, count in count_target.items():
                stack[-1][atom] += (int(token) - 1) * count
            count_target = None
        elif token in "([":
            stack.append(Counter())
            ends.append(")" if token == "(" else "]")
            count_target = None
        elif token in ")]":
            if not ends or token != ends.pop() or not stack[-1]:
                return None
            count_target = stack.pop()
            stack[-1].update(count_target)
        elif re.fullmatch(r"[A-Z][a-z]?", token):
            count_target = {token: 1}
            stack[-1].update(count_target)
        else:
            return None
    return stack[0] if len(stack) == 1 and stack[0] else None


def charge_trend(q):
    stem = clean(q.get("stem", ""))
    # A variable binary-metal oxide. PDF extraction can move subscripts to
    # the first capitals of the formula, so recognize both layout orders.
    m = re.search(r"(Li|Na|K)x([A-Z][a-z]?)O(\d+)晶体", stem)
    if not m:
        broken = re.search(r"([LNK])x(\d+)([ia]?)([A-Z][a-z]?)O晶体", stem)
        if not broken:
            return
        donor, oxygen, metal = broken[1] + broken[3], broken[2], broken[4]
        if donor not in {"Li", "Na", "K"}:
            return
    else:
        donor, metal, oxygen = m.groups()
    if "空位" not in stem or metal not in {"W", "Mo", "V", "Ti", "Mn", "Cr", "Fe", "Co", "Ni"}:
        return
    results = []
    pattern = rf"x(增大|减小)时[,，]?{metal}的平均(?:化合)?价(?:态)?(升高|降低|不变)"
    for label, claim in options(q):
        match = re.fullmatch(pattern, claim)
        if match:
            rises = match[1] == "减小"
            agrees = match[2] == ("升高" if rises else "降低")
            results.append((label, agrees, f"按 {donor} 为 +1、O 为 −2 和晶体电中性，"
                            f"{metal} 的平均氧化数为 {2*int(oxygen)}−x，随 x 增大而降低。"))
    return choice(q, results, "氧化物电中性")


def sodium_counts(q, rows):
    stem = clean(q.get("stem", ""))
    if "阿伏加德罗常数" not in stem or "电解" not in stem:
        return
    # Identify the pictured transformations in order. The native PDF can emit
    # the subscript digits before the chemical symbols in the diagram.
    if not re.search(r"(?:NaCl|ClaCl)→Na→Na(?:2O2|O)→NaOH→NaClO", stem):
        return
    if "Na→NaO" in stem and not any(re.search(r"Na[,2]O[2、]", clean(row["text"])) for row in rows):
        return
    result = []
    for label, claim in options(q):
        claim = re.sub(r"A(\d+(?:\.\d+)?)N", r"\1NA", claim)
        m = re.fullmatch(rf"反应1生成的气体,每{_NUM}L\(标准状况\)含原子的数目为{_NUM}?N_?A", claim)
        if m:
            volume = Fraction(m[1])
            actual = 2 * volume / Fraction("22.4")
            stated = Fraction(m[2] or 1)
            result.append((label, actual == stated,
                           f"第一步电解氯化钠生成 Cl₂。标准状况下 {volume:g}/22.4×2 = {actual:g}，单位为 Nₐ。"))
            continue
        m = re.fullmatch(rf"反应2中{_NUM}gNa完全反应生成的产物中含非极性键的数目为{_NUM}N_?A", claim)
        if m:
            actual = Fraction(m[1]) / 23 / 2
            result.append((label, actual == Fraction(m[2]),
                           f"每个 Na₂O₂ 化学式单位用 2 个 Na，含 1 个 O—O 键。非极性键数为 {actual:g}Nₐ。"))
            continue
        m = re.fullmatch(rf"反应3中(?:22)?{_NUM}mol(?:Na2O2|NaO)与足量H2O反应转移电子的数目为{_NUM}N_?A", claim)
        if m:
            actual = Fraction(m[1])
            result.append((label, actual == Fraction(m[2]),
                           f"过氧化物 O 的氧化数为 −1，变化到 −2 和 0。每摩尔 Na₂O₂ 转移 1 mol 电子，此处为 {actual:g}Nₐ。"))
            continue
        # The displaced L⁻¹ superscript is emitted before the volume by this PDF extraction.
        if "molLNaClO-·" in claim and claim.startswith("1"):
            claim = claim[1:].replace("molLNaClO-·", "mol·L-1NaClO")
        m = re.fullmatch(rf"{_NUM}mL{_NUM}mol[·/]?L\^?-1NaClO溶液中,ClO-的数目为{_NUM}N_?A", claim)
        if m:
            nominal = Fraction(m[1]) * Fraction(m[2]) / 1000
            if Fraction(m[3]) >= nominal:
                result.append((label, False,
                               f"溶质投料为 {nominal:g} mol。ClO⁻ 水解后游离 ClO⁻ 的物质的量严格小于投料量。"))
    return choice(q, result, "阿伏加德罗常数与反应计量")


def lewis(q):
    stem = clean(q.get("stem", ""))
    reaction = re.search(r"(Cl2O|C22lO)\+(H2O|HO)=2HClO", stem)
    if not reaction:
        return
    # Ordinary neutral Lewis structures under the octet/duet model.
    structures = {"Cl2O": ("Cl", "O", "Cl"), "H2O": ("H", "O", "H"),
                  "HClO": ("H", "O", "Cl")}
    valence = {"Cl": 7, "O": 6, "H": 1}
    radii = {"Cl": 102, "H": 31, "O": 66}  # Approximate single-bond covalent radii, pm.
    result = []
    for label, claim in options(q):
        if "各分子的VSEPR模型均为" in claim:
            shape = claim.split("均为", 1)[1]
            domains = [2 + (valence[atoms[1]] - 2) // 2 for atoms in structures.values()]
            mapping = {"直线形": 2, "平面三角形": 3, "四面体形": 4}
            if shape in mapping:
                result.append((label, all(n == mapping[shape] for n in domains),
                               "Cl—O—Cl、H—O—H、H—O—Cl 的中心 O 均有两个成键区和两个孤电子对，电子域为四面体。"))
        elif re.search(r"各分子的σ键均为p-pσ键", claim):
            result.append((label, False, "水和次氯酸含 O—H 键，H 以 1s 轨道成键。"))
        else:
            m = re.fullmatch(r"HClO分子中(Cl|O|H)的价电子层有(\d+)个孤电子对", claim)
            if m:
                atoms = structures["HClO"]
                degree = 2 if m[1] == atoms[1] else 1
                lone = (valence[m[1]] - degree) // 2
                result.append((label, lone == int(m[2]), f"H—O—Cl 中 {m[1]} 有 {degree} 个单键和 {lone} 个孤电子对。"))
            m = re.fullmatch(r"(Cl|H)-O键长(小于|大于)(Cl|H)-O键长", claim)
            if m and m[1] != m[3]:
                agrees = (radii[m[1]] < radii[m[3]]) == (m[2] == "小于")
                result.append((label, agrees, "Cl 的单键共价半径大于 H，Cl—O 键较长。"))
    return choice(q, result, "路易斯结构与电子域计数")


def read_copper_table(q, rows, part, image):
    opts = options(q)
    if sorted(value for _, value in opts) != list("ABCD"):
        return
    header = [r for r in rows if "颜色变化" in clean(r["text"]) and "解释" in r["text"]
              and len(r.get("items", ())) == 2]
    if len(header) != 1:
        return
    height, width = image.shape
    top = round(part["top"] * height)
    bottom = round(part["bottom"] * height)
    mask = (image[top:bottom] < 145).astype("uint8")
    edges = horizontal_rules(mask, width // 2)
    if len(edges) < 6:
        return
    header_y = round(header[0]["y"] * height) - top
    starts = [i for i in range(len(edges) - 5) if edges[i] < header_y < edges[i + 1]]
    if len(starts) != 1:
        return
    start = starts[0] + 1
    result = []
    for index, (low, high) in enumerate(zip(edges[start:start + 4], edges[start + 1:start + 5])):
        band = [r for r in rows if low < r["y"] * height - top < high]
        combined = "".join(clean(r["text"]) for r in band)
        if not all(word in combined for word in ("铜丝", "黑色", "紫红色")):
            continue
        divider_right = header[0]["items"][1]["x0"]
        cells = [clean(item["text"]) for r in band for item in r.get("items", ())
                 if item["x0"] >= divider_right - .015 and "=" in item["text"]]
        if len(cells) != 1:
            continue
        equation = cells[0]
        # For a formula with a flattened subscript, comma may be the missing
        # digit. Resolve by elemental conservation, only when unique.
        variants = expand_flat_subscript(equation)
        balanced = [(a, b) for a, b in variants if formula_side(a) == formula_side(b)
                    and formula_side(a)]
        if len(balanced) != 1:
            continue
        a, b = balanced[0]
        reactants = {term.lstrip("0123456789") for term in a.split("+")}
        products = {term.lstrip("0123456789") for term in b.split("+")}
        if "CuO" not in reactants or not any(formula(term).get("Cu", 0) for term in products):
            continue
        row_label = chr(ord("A") + index)
        option = next(label for label, value in opts if value == row_label)
        q["plot"] = dict(page=part["page"], kind="颜色解释表格",
                         series={"表格行":[row_label], "守恒复原方程式":[f"{a}={b}"]},
                         unit="按打印横线归属行，原子守恒约束下标复原。")
        if "Cu" not in products:
            result.append((option, False, f"图中复原方程式 {a}={b}。产物中的铜仍结合在化合物中，"
                           "该方程式不能解释铜丝恢复光亮紫红色的金属铜表面。"))
    return choice(q, result, "表格行定位与元素守恒")


def horizontal_rules(mask, length):
    bars = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
    ys = np.flatnonzero(bars.any(axis=1))
    return [float(np.mean(group)) for group in np.split(ys, np.where(np.diff(ys) > 1)[0] + 1) if len(group)]


def formula_side(side):
    total = Counter()
    for term in side.split("+"):
        m = re.fullmatch(r"(\d+)?([A-Z].*)", term)
        if not m:
            return
        atoms = formula(m[2])
        if not atoms:
            return
        for atom, number in atoms.items():
            total[atom] += int(m[1] or 1) * number
    return total


def expand_flat_subscript(equation):
    if equation.count("=") != 1 or equation.count(",") > 5:
        return []
    # Standard condensed formulae of these oxidation products, not an item
    # fingerprint. Unrecognized OCR forms remain unresolved.
    known = ("C2H5OH", "C3H7OH", "CH3CHO", "CH3CH2CHO", "Cu2O", "H2O")
    terms = re.split(r"([+=])", equation)
    variants = [""]
    for term in terms:
        candidates = [term]
        match = re.fullmatch(r"(\d*)([A-Za-z,]+)", term)
        if match and "," in match[2]:
            shape = re.escape(match[2]).replace(",", r"\d+")
            shape = shape.replace("HOH", r"H\d*OH")
            candidates = [match[1] + f for f in known if re.fullmatch(shape, f)]
        variants = [prefix + tail for prefix in variants for tail in candidates]
    return [tuple(eq.split("=")) for eq in variants]


def cod(q, rows):
    stem = clean(q.get("stem", ""))
    if not all(k in stem for k in ("COD", "水样消耗氧化剂", "流程")):
        return
    # Require the printed flow to document an initial excess, an iodide
    # stage, and a thiosulfate titration in that order within the question.
    flow = "".join(clean(row["text"]) for row in rows)
    m = re.search(r"KI溶液.{0,180}?(?:过量|酸性).{0,140}?Na2S2O3溶液.{0,150}?滴定", flow)
    if not m or flow.count("过量") < 2 or not re.search(r"MnO[4₄]?", m[0]):
        return
    results = []
    for label, claim in options(q):
        claim = claim.replace("N223aSO", "Na2S2O3")
        slope = re.search(r"消耗的Na2S2O3越多[,，]水样的COD值越(高|低)", claim)
        if slope:
            results.append((label, slope[1] == "低", "硫代硫酸钠滴定碘的用量正比于残余氧化当量。"
                            "投加氧化剂固定时，残余氧化当量越多，水样消耗量和 COD 越低。"))
    return choice(q, results, "回滴法电子当量守恒")


def read_temperature_table(q, rows, part, image):
    stem = clean(q.get("stem", ""))
    if not all(s in stem for s in ("平衡常数", "温度", "ΔH")):
        return
    temperature_rows = [r for r in rows if clean(r["text"]).startswith("温度")
                        and len(re.findall(_NUM + "K", clean(r["text"]))) >= 2]
    constant_rows = [r for r in rows if clean(r["text"]).startswith("平衡常数")]
    if len(temperature_rows) != 1 or len(constant_rows) != 1:
        return
    tr, kr = temperature_rows[0], constant_rows[0]
    temps = [float(n) for n in re.findall(_NUM + "K", clean(tr["text"]))]
    values = [clean(item["text"]) for item in kr.get("items", ()) if clean(item["text"]) != "平衡常数"]
    if len(values) != len(temps) or len(values) < 3 or temps != sorted(set(temps)):
        return
    # Recover moved superscripts by matching the independently read table
    # cells against the PDF token stream in left-to-right column order.
    native = clean(part.get("native", ""))
    prefix = "温度" + "".join(f"{t:g}K" for t in temps)
    pos = native.find(prefix)
    if pos < 0:
        return
    body = native[pos + len(prefix):]
    if not body.startswith("平衡常数"):
        return
    body = body[len("平衡常数"):].split("(1)", 1)[0]
    pattern = ""
    for cell in values:
        if re.fullmatch(_NUM, cell):
            pattern += re.escape(cell)
        elif re.fullmatch(_NUM + r"×10", cell):
            mantissa = re.escape(cell[:-3])
            pattern += rf"(?:(?P<lead{len(pattern)}>\d+){mantissa}×10|(?:(?P<moved{len(pattern)}>\d+){mantissa}10|{mantissa}10(?P<tail{len(pattern)}>\d+))(?P<sign{len(pattern)}>[-+]?)×)"
        else:
            return
    match = re.fullmatch(pattern, body)
    if not match:
        return
    h,w = image.shape
    start = round((tr["y"] - .03) * h)
    bottom = round((kr["y"] + .03) * h)
    if start < 0 or bottom > h:
        return
    rules = horizontal_rules((image[start:bottom] < 145).astype("uint8"), w // 5)
    local_y = [tr["y"] * h - start, kr["y"] * h - start]
    if len(rules) < 3 or not all(any(a < y < b for a,b in zip(rules,rules[1:])) for y in local_y):
        return
    exponents = []
    for key, value in match.groupdict().items():
        if key.startswith("lead") and value is not None:
            exponents.append(int(value))
        if key.startswith(("tail", "moved")) and value is not None:
            sign = match["sign" + re.search(r"\d+$", key)[0]]
            exponents.append(int((sign or "+") + value))
    constants = []
    for cell in values:
        if "×" in cell:
            exponent = exponents.pop(0)
            if abs(exponent) > 100:
                return
            constants.append(float(cell.split("×")[0]) * 10 ** exponent)
        else:
            constants.append(float(cell))
    if min(constants) <= 0:
        return
    trend = [b - a for a,b in zip(constants, constants[1:])]
    if any(x == 0 for x in trend) or not all(x * trend[0] > 0 for x in trend):
        return
    q["plot"] = dict(page=part["page"], kind="平衡常数温度表",
                     series={"温度 K": temps, "平衡常数": constants,
                             "ΔH 符号": ["<" if trend[0] < 0 else ">"]},
                     unit="OCR 读列值，PDF 脱位指数与各列匹配，印刷横线确认表格。由 van ’t Hoff 关系判定焓变符号。")




def read_conversion_annotations(q, rows, part, image):
    """Read printed guide annotations after locating the graph and its dashed rules."""
    stem = clean(q.get("stem", ""))
    if not all(word in stem for word in ("转化率", "选择性", "随温度的变化曲线")):
        return
    if not any("温度/K" in clean(row["text"]) for row in rows):
        return
    h, w = image.shape
    top, end = (round(part[key] * h) for key in ("top", "bottom"))
    mask = (image[top:end] < 130).astype("uint8")
    stats = cv2.connectedComponentsWithStats(mask)[2]
    rectangles = [(int(x), int(y), int(dx), int(dy)) for x,y,dx,dy,_ in stats[1:]
                  if .20*w < dx < .7*w and .07*h < dy < .35*h
                  and all(np.mean(side) > .72 for side in (
                      mask[y:y+5, x:x+dx].any(axis=0),
                      mask[y+dy-5:y+dy, x:x+dx].any(axis=0),
                      mask[y:y+dy, x:x+5].any(axis=1),
                      mask[y:y+dy, x+dx-5:x+dx].any(axis=1)))]
    if len(rectangles) != 1:
        return
    x, y, dx, dy = rectangles[0]
    ticks = []
    marks = []
    vertical_ticks = []
    for row in rows:
        for item in row.get("items", ()):
            value = clean(item["text"])
            col = (item["x0"] + item["x1"]) * w / 2
            line = item["y"] * h - top
            if y + dy < line < y + dy + .08*dy and x - .04*dx < col < x + 1.04*dx:
                if value.isascii() and value.isdigit() and int(value) >= 100:
                    ticks.append((int(value), col))
            if x - .08*dx < col < x and y < line < y + dy:
                if value.isascii() and value.isdigit() and int(value) <= 100:
                    vertical_ticks.append((int(value), line))
            if x < col < x + dx and y < line < y + dy:
                match = re.fullmatch(r"[A-Z]?\(" + _NUM + "," + _NUM + r"\)", value)
                if match and 0 <= float(match[2]) <= 100:
                    marks.append((float(match[1]), float(match[2])))
    if len(ticks) < 3 or len(marks) < 2 or len({t for t,_ in ticks}) != len(ticks):
        return
    ts, xs = zip(*ticks)
    slope, intercept = np.polyfit(ts, xs, 1)
    if slope <= 0 or max(abs(slope*t + intercept - col) for t,col in ticks) > .015*dx:
        return
    if len(vertical_ticks) < 4 or len({p for p,_ in vertical_ticks}) != len(vertical_ticks):
        return
    ps, ys = zip(*vertical_ticks)
    vert_slope, vert_intercept = np.polyfit(ps, ys, 1)
    if vert_slope >= 0 or max(abs(vert_slope*p + vert_intercept - line)
                              for p,line in vertical_ticks) > .015*dy:
        return
    good = []
    for t, percent in marks:
        col = round(slope*t + intercept)
        if not x + 6 < col < x + dx - 6:
            continue
        line = round(vert_slope*percent + vert_intercept)
        if not y + 9 < line < y + dy - 9:
            continue
        # A dashed guide alone would cross every y. Require the plotted
        # marker or curve to extend horizontally on both sides of it.
        neighborhood = mask[line-9:line+10, col-9:col+10]
        if min(neighborhood[:, :7].any(axis=0).sum(),
               neighborhood[:, -7:].any(axis=0).sum()) < 3:
            continue
        for near in range(col - 6, col + 7):
            dots = np.flatnonzero(mask[y+8:y+dy-6, near])
            starts = dots[np.r_[True, np.diff(dots) > 1]] if len(dots) else []
            if len(starts) < 9:
                continue
            spacing = np.diff(starts)
            if (abs(spacing - np.median(spacing)) < 2.5).sum() < 8:
                continue
            good.append((t, percent))
            break
    if len(good) < 2 or len({t for t, _ in good}) < 2:
        return
    values = {"印刷标注温度 K": [t for t,_ in good], "印刷标注百分值": [v for _,v in good]}
    note = "横轴 OCR 刻度线性标定，图框和竖向虚线与印刷坐标互相校验。"
    if q.get("plot", {}).get("kind") == "平衡常数温度表":
        q["plot"]["series"].update(values)
        q["plot"]["graphPage"] = part["page"]
        q["plot"]["unit"] += " " + note
    else:
        q["plot"] = dict(page=part["page"], kind="转化率选择性图标注", series=values, unit=note)


def scan(q, pages, files):
    """Attach observed plot/table evidence and optionally return a checked choice."""
    if q.get("hold"):
        return
    parts = q.get("parts", ())
    rows_by_part = [question_rows(q, pages, part) for part in parts]
    all_rows = [row for rows in rows_by_part for row in rows]
    for check in (charge_trend, lewis):
        result = check(q)
        if result:
            return result
    for check in (sodium_counts, cod):
        result = check(q, all_rows)
        if result:
            return result
    stem = clean(q.get("stem", ""))
    for part, rows in zip(parts, rows_by_part):
        looks_like_table = any("颜色变化" in r["text"] and "解释" in r["text"] for r in rows)
        looks_like_equilibrium = "平衡常数" in stem and any("平衡常数" in r["text"] for r in rows)
        looks_like_conversion = "选择性" in stem and any("温度/K" in clean(r["text"]) for r in rows)
        if not (looks_like_table or looks_like_equilibrium or looks_like_conversion):
            continue
        located = files.get(part["page"]) if hasattr(files, "get") else files[part["page"]]
        if not located:
            continue
        try:
            image = cv2.imdecode(np.fromfile(located, dtype="uint8"), cv2.IMREAD_GRAYSCALE)
        except (OSError, cv2.error):
            continue
        if image is None:
            continue
        if looks_like_table:
            result = read_copper_table(q, rows, part, image)
            if result:
                return result
        if looks_like_equilibrium:
            read_temperature_table(q, rows, part, image)




        if looks_like_conversion:
            read_conversion_annotations(q, rows, part, image)



