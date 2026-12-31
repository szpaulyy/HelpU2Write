"""Independent math checks using only parsed question conditions."""

from fractions import Fraction as F
from itertools import permutations
from math import acos, asin, comb, degrees, isqrt, pi, sin, sqrt
import re
import unicodedata

from geometry_n import checked
from result_checks import record


SIGNED = r"[+-]?\d{1,6}"
RATIONAL = rf"{SIGNED}(?:\.\d{{1,8}}|/[1-9]\d{{0,5}})?"


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", "", text.translate(str.maketrans("−—–", "---")))


def scalar_squared(text):
    """Return the exact square of a single real option."""
    match = re.fullmatch(r"√(\d{1,6})(?:/([1-9]\d{0,5}))?", text)
    if match:
        return F(int(match[1]), int(match[2] or 1) ** 2)
    if re.fullmatch(RATIONAL, text):
        value = F(text)
        return value * abs(value)  # Retain sign for comparison with a norm.


def options_for(q):
    options = q.get("options") or []
    if len(options) != 4 or {label for label, _ in options} != set("ABCD"):
        return []
    return [(label, normalize(value)) for label, value in options]


def complex_modulus(stem, options):
    match = re.fullmatch(rf"已知z=({RATIONAL})([+-])(\d{{0,6}})i,则\|z\|?=", stem)
    if not match or not options:
        return None
    real, sign, coefficient = match.groups()
    a, b = F(real), F(sign + (coefficient or "1"))
    target = a * a + b * b
    # OCR sometimes adds an unmatched math delimiter to a solitary root.
    values = [(label, scalar_squared(value.removesuffix("$") if value.startswith("√") else value))
              for label, value in options]
    if any(value is None for _, value in values):
        return None
    matches = [label for label, value in values if value == target]
    if len(matches) == 1:
        return checked(matches[0], "复数模平方与选项复算", f"实部 {a}，虚部 {b}，模平方为 {target}。")


def vector_norm(stem, options):
    match = re.fullmatch(
        rf"已知向量a、b满足:\|a\|=({RATIONAL}),\|a\+({RATIONAL})b\|=({RATIONAL}),"
        rf"且\(b-({RATIONAL})a\)⊥b,则\|b\|=", stem,
    )
    if not match or not options:
        return None
    a, k, norm, h = map(F, match.groups())
    multiplier = k * k + 2 * k / h if h else 0
    if not multiplier or min(a, norm) < 0:
        return None
    b_squared = (norm * norm - a * a) / multiplier
    dot = b_squared / h
    if b_squared < 0 or dot * dot > a * a * b_squared:
        return None
    values = [(label, scalar_squared(value)) for label, value in options]
    if any(value is None for _, value in values):
        return None
    matches = [label for label, value in values if value == b_squared]
    if len(matches) == 1:
        return checked(matches[0], "向量垂直条件与模平方展开",
                       f"消去内积得 |b|²={b_squared}，内积 {dot} 满足柯西不等式。")


def linear_terms(raw):
    if not re.fullmatch(r"(?:[+-]?\d{0,6}a_?\d{1,5})(?:[+-]\d{0,6}a_?\d{1,5}){0,7}", raw):
        return None
    terms = [(int(coefficient + "1" if coefficient in ("", "+", "-") else coefficient),
              int(index)) for coefficient, index in re.findall(r"([+-]?\d*)a_?(\d+)", raw)]
    if any(index == 0 for _, index in terms):
        return None
    return terms


def arithmetic_series(stem):
    match = re.fullmatch(
        rf"记S_?n为等差数列\{{a_?n?\}}的前n项和,若([^,]+)=({RATIONAL}),"
        rf"([^,]+)=({RATIONAL}),则S_?(\d{{1,4}})=", stem,
    )
    if not match:
        return None
    first, u, second, v, n = match.groups()
    first, second = linear_terms(first), linear_terms(second)
    n, u, v = int(n), F(u), F(v)
    if not first or not second or not n:
        return None
    (a, b), (c, d) = [(sum(k for k, _ in terms), sum(k * (i - 1) for k, i in terms))
                       for terms in (first, second)]
    determinant = a * d - b * c
    if not determinant:
        return None
    start = (u * d - v * b) / determinant
    step = (a * v - c * u) / determinant
    value = n * (2 * start + (n - 1) * step) / 2
    if (sum(start + i * step for i in range(n)) != value
            or any(sum(k * (start + (i - 1) * step) for k, i in terms) != given
                   for terms, given in ((first, u), (second, v)))):
        return None
    return checked(value, "等差数列线性方程与逐项累加",
                   f"首项 {start}，公差 {step}。回代两条条件与前 {n} 项逐项累加均一致。")


def radical_value(num, square):
    """Format num / sqrt(square) exactly for rational num and square."""
    root_num, root_den = isqrt(square.numerator), isqrt(square.denominator)
    if root_num ** 2 == square.numerator and root_den ** 2 == square.denominator:
        return str(num / F(root_num, root_den))
    numerator = num / square.numerator
    radicand = square.numerator * square.denominator
    # Pull out square factors before writing the rationalized fraction.
    for factor in range(2, 2 + min(isqrt(radicand), 1000)):
        while not radicand % (factor * factor):
            radicand //= factor * factor
            numerator *= factor
    sign = "-" if numerator < 0 else ""
    numerator = abs(numerator)
    coefficient = str(numerator.numerator) if numerator.numerator != 1 else ""
    denominator = f"/{numerator.denominator}" if numerator.denominator != 1 else ""
    return f"{sign}{coefficient}√{radicand}{denominator}"


def tangent_sum(stem):
    match = re.fullmatch(
        rf"已知(?:α|a)为第([一二三四])象限角,β为第([一二三四])象限角,"
        rf"tan(?:α|a)\+tanβ=({RATIONAL}),tanα(?:[·×*])?tanβ="
        rf"(?:√(\d{{1,6}})([+-]\d{{1,6}})|({RATIONAL})),则sin\(α\+β\)=",
        stem,
    )
    if not match:
        return None
    a, b, total, root, shift, scalar = match.groups()
    total = F(total)
    if root:
        # A shifted radical only yields a rational normalization denominator
        # for this form when the rational part of the product is one.
        n, shift = int(root), int(shift)
        if shift != 1 or n < 1 or isqrt(n) ** 2 == n:
            return None
        p_approx = n ** 0.5 + shift
        norm_square = total * total + n
    else:
        product = F(scalar)
        p_approx = product
        norm_square = total * total + (1 - product) ** 2
    tangent_sign = dict(一=1, 二=-1, 三=1, 四=-1)
    cosine_sign = dict(一=1, 二=-1, 三=-1, 四=1)
    first_sign, second_sign = tangent_sign[a], tangent_sign[b]
    if (abs(float(total * total - 4 * p_approx)) < 1e-10 and root
            or total * total < 4 * p_approx or not norm_square
            or p_approx * first_sign * second_sign <= 0
            or first_sign == second_sign and total * first_sign <= 0):
        return None
    numerator = total * cosine_sign[a] * cosine_sign[b]
    value = radical_value(numerator, norm_square) if numerator else "0"
    return checked(value, "正切和积转化与象限验号",
                   f"sin(α+β) 分子为 {numerator}，分母平方为 {norm_square}。")


def cubic_options(stem, options):
    match = re.fullmatch(rf"设函数f\(x\)=({SIGNED})x\^?3([+-]\d{{1,6}})ax\^?2([+-]\d{{1,6}}),则", stem)
    if not match or not options:
        return None
    leading, mixed, constant = map(F, match.groups())
    if not leading or not mixed:
        return None
    second_extreme_value_factor = 4 * mixed ** 3 / (27 * leading ** 2)
    matches = []
    for label, value in options:
        root = re.fullmatch(rf"当a([<>])({RATIONAL})时,f\(x\)(?:有|的)([一三])个零点", value)
        extreme = re.fullmatch(rf"当a([<>])({RATIONAL})时,x=0是f\(x\)的极([大小])值点", value)
        center = re.fullmatch(rf"存在a,使得点\(({RATIONAL}),f\(\1\)\)为曲线y=f\(x\)的对称中心", value)
        if root:
            direction, bound, count = root.groups()
            if count != "三":
                return None
            # Three distinct crossings iff the two extrema have opposite signs.
            f_bound = constant + second_extreme_value_factor * F(bound) ** 3
            valid = (constant * f_bound <= 0 and
                     constant * second_extreme_value_factor * (1 if direction == ">" else -1) < 0)
        elif extreme:
            direction, bound, kind = extreme.groups()
            valid = (F(bound) * mixed * (-1 if kind == "大" else 1) >= 0 and
                     mixed * (1 if direction == ">" else -1) * (-1 if kind == "大" else 1) > 0)
        elif re.fullmatch(r"存在a、b,使得x=b为曲线f\(x\)的对称轴", value):
            # Translating the argument does not eliminate the odd cubic term.
            valid = False
        elif center:
            x = F(center[1])
            a = -3 * leading * x / mixed
            valid = 3 * leading * x + mixed * a == 0
        else:
            return None
        if valid:
            matches.append(label)
    if matches:
        return checked("".join(sorted(matches)), "三次函数导数、极值与平移对称",
                       f"驻点为 0 及 -2({mixed})a/[3({leading})]。"
                       f"两处函数值为 {constant} 及 {constant}+({second_extreme_value_factor})a³。"
                       "对称中心在二阶导数为零处。")


def sine_phase(stem, options):
    """Exact comparison of sine functions with explicitly transcribed phase."""
    match = re.fullmatch(
        rf"对于函数f\(x\)=sin(?:\()?({RATIONAL})x(?:([+-]\d*)π(?:/([1-9]\d{{0,5}}))?)?(?:\))?"
        rf"和g\(x\)=sin(?:\()?({RATIONAL})x(?:([+-]\d*)π(?:/([1-9]\d{{0,5}}))?)?(?:\))?,下列正确的有",
        stem,
    )
    if not match or not options:
        return None
    a, num_a, den_a, b, num_b, den_b = match.groups()
    a, b = F(a), F(b)
    if not a or not b:
        return None
    # For negative frequency, replacing sin(−u) with −sin(u) preserves
    # the zero and axis locations and leaves the maximum of a sine unchanged.
    phase = [F(int(n + "1" if n in ("+", "-") else n or 0), int(d or 1))
             for n, d in [(num_a, den_a), (num_b, den_b)]]
    phase_a, phase_b = [p if k > 0 else -p for k, p in zip((a, b), phase)]
    same_period = abs(a) == abs(b)
    same_phase_grid = same_period and not (phase_a - phase_b) % 1
    values = {"有相同零点": same_phase_grid, "有相同最大值": True,
              "有相同的最小正周期": same_period, "的图像有相同对称轴": same_phase_grid}
    answers = []
    for label, value in options:
        predicate = value.removeprefix("f(x)与g(x)")
        if predicate not in values or predicate == value:
            return None
        if values[predicate]:
            answers.append(label)
    return checked("".join(sorted(answers)), "正弦函数相位网格与周期",
                   f"绝对频率为 {abs(a)} 与 {abs(b)}，同向相位差为 ({phase_a-phase_b})π。")


def frustum(stem, options):
    match = re.fullmatch(
        rf"已知正三棱台ABC-A'B'C'的体积为({RATIONAL}),AB=({RATIONAL}),"
        rf"(?:A'B'|A_?1B_?1)=({RATIONAL}),则AA'与平面ABC所成角的正切值为", stem,
    )
    if not match or not options:
        return None
    volume, a, b = map(F, match.groups())
    if min(volume, a, b) <= 0 or a == b:
        return None
    # V = sqrt(3)h(a²+ab+b²)/12. Horizontal displacement = |a−b|/sqrt(3).
    tangent = 12 * volume / ((a * a + a * b + b * b) * abs(a - b))
    if any(not re.fullmatch(RATIONAL, value) for _, value in options):
        return None
    matches = [label for label, value in options if F(value) == tangent]
    if len(matches) == 1:
        return checked(matches[0], "棱台体积与侧棱正投影", f"由体积解高，用高除以顶点投影位移，得 {tangent}。")


def ellipse_midpoint(stem, options):
    match = re.fullmatch(
        rf"已知曲线C:x\^?2\+y\^?2=({RATIONAL})\(([xy])([<>])0\),"
        r"从C上任意一点P向([xy])轴作垂线段PP',P'为垂足,则线段PP'的中点M的轨迹方程为",
        stem,
    )
    if not match or not options:
        return None
    radius_sq, bounded_axis, relation, axis = match.groups()
    radius_sq = F(radius_sq)
    if radius_sq <= 0:
        return None
    expected = {name: radius_sq if name == axis else radius_sq / 4 for name in "xy"}
    matches = []
    for label, value in options:
        option = re.fullmatch(
            rf"([xy])\^?2/({RATIONAL})\+([xy])\^?2/({RATIONAL})=1\(([xy])([<>])0\)",
            value,
        )
        if not option or option[1] == option[3] or not F(option[2]) or not F(option[4]):
            return None
        if ({option[1]: F(option[2]), option[3]: F(option[4])} == expected
                and (option[5], option[6]) == (bounded_axis, relation)):
            matches.append(label)
    if len(matches) == 1:
        return checked(matches[0], "垂足中点坐标代换",
                       f"平行于{axis}轴的坐标不变，另一坐标缩半。新式分母为 {expected['x']}、{expected['y']}。")


GRID_PROMPT = (
    r"在下图的([2-7])[*×]\1方格表中(?:有|选)([2-7])个方格,要求每行和每列均恰有(?:[一1]|[-一][·*])个方格被选中,"
    r"则共有_*种选法[:;]在符合上述要求的选法中,选中方格中的([二三四五六七2-7])个数之和的最([大小人])值是_*"
)


def grid_pixels(q, gray, page, n):
    if gray is None or gray.ndim != 2 or len(q.get("parts", ())) != 1:
        return None
    fragment = q["parts"][0]
    if fragment["page"] != page.get("number"):
        return None
    import cv2
    import numpy as np
    from recover_p import read_digits

    height, width = gray.shape
    top, bottom = int(height*fragment["top"]), round(height*fragment["bottom"])
    image = gray[top:bottom]
    if not image.size:
        return None
    dark = (image < 180).astype("uint8")
    horizontal = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((1, max(18, width//10)), np.uint8))
    vertical = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((max(18, height//25), 1), np.uint8))
    horizontal_runs = cv2.connectedComponentsWithStats(horizontal)[2][1:]
    vertical_runs = cv2.connectedComponentsWithStats(vertical)[2][1:]
    solutions = set()
    for x, y, span, thickness, _ in horizontal_runs:
        if thickness > 8:
            continue
        cross_x = [(u+du//2) for u, v, du, dv, _ in vertical_runs
                   if x-5 <= u < x+span+5 and v-6 <= y <= v+dv+5 and du <= 8]
        xs = sorted(cross_x)
        if len(xs) != n+1 or xs[0]-x > 6 or x+span-xs[-1] > 6:
            continue
        ys = sorted(v+dv//2 for u, v, du, dv, _ in horizontal_runs
                    if abs(u-x) <= 5 and abs(du-span) <= 8 and dv <= 8)
        if len(ys) != n+1:
            continue
        dx, dy = np.diff(xs), np.diff(ys)
        if min(dx.min(), dy.min()) < 18 or np.ptp(dx) > .18*np.mean(dx) or np.ptp(dy) > .18*np.mean(dy):
            continue
        if any(vertical[ys[0]+4:ys[-1]-3, u-2:u+3].any(axis=1).mean() < .93 for u in xs):
            continue
        solutions.add((tuple(xs), tuple(ys)))
    if len(solutions) != 1:
        return None
    xs, ys = solutions.pop()
    rows = []
    for t, b in zip(ys, ys[1:]):
        row = [read_digits(image[t+5:b-4, l+5:r-4]) for l, r in zip(xs, xs[1:])]
        if any(value is None for value in row):
            return None
        rows.append(row)
    return rows


def grid_assignment(stem, q=None, gray=None, page=None):
    match = re.match(GRID_PROMPT, stem)
    if not match or match[1] != match[2] or match[3] not in (match[1], "零一二三四五六七"[int(match[1])]):
        return None
    n, direction = int(match[1]), "大" if match[4] == "人" else match[4]
    printed = re.fullmatch(r"(?:[。.]?)矩阵=\[([^]]+)\]", stem[match.end():])
    rows = ([row.split(",") for row in printed[1].split(";")] if printed
            else grid_pixels(q, gray, page, n) if q else None)
    if rows is None:
        return None
    if len(rows) != n or any(len(row) != n or any(not re.fullmatch(SIGNED, value) for value in row)
                             for row in rows):
        return None
    matrix = [[int(value) for value in row] for row in rows]
    scores = [sum(matrix[i][j] for i, j in enumerate(order)) for order in permutations(range(n))]
    optimum = max(scores) if direction == "大" else min(scores)
    grid = "；".join("、".join(row) for row in rows)
    return checked(f"{len(scores)};{optimum}", "列指标排列与格表逐项求和",
                   f"逐行读得格表 {grid}。遍历 {len(scores)} 个互不重复的列排列，最{direction}和为 {optimum}。")


def indexed_match(stem, index):
    match = re.search(rf"\({index}\)(.*?)(?=\(\d\)|$)", stem)
    return match[1] if match else ""


def basketball(stem):
    if "各次投中与否相互独立" not in stem:
        return None
    rules = re.search(
        r"第[一·*]阶段由参赛队中[一·*]名队员投篮(\d{1,2})次,[若荐](\d{1,2})次都未投中,"
        r"则该队被淘汰,比赛成绩为0分[:;。]若至少投中1次,则该队进入第二阶段,"
        r"由该队的另[一·*]名队员投篮(\d{1,2})次,每次投中得(\d{1,4})分,未投中得0分",
        stem,
    )
    first = re.fullmatch(
        rf"若p=({RATIONAL}),q=({RATIONAL}),([甲乙])参加第一阶段比赛,求甲、乙所在队的比赛成绩不少于(\d{{1,4}})分的概率[。.]?",
        indexed_match(stem, 1),
    )
    players = re.search(r"设甲每次投中的概率为p,乙每次投中的概率为[qg],各次投中与否相互独立", stem)
    if not rules or not first or not players:
        return None
    n, misses, m, score = map(int, rules.groups())
    p, q, first_player, cutoff = first.groups()
    p, q, cutoff = F(p), F(q), int(cutoff)
    if not (0 <= p <= 1 and 0 <= q <= 1 and 1 <= n == misses <= 30 and 1 <= m <= 30
            and score > 0 and 0 < cutoff <= m * score):
        return None
    first_prob, second_prob = (p, q) if first_player == "甲" else (q, p)
    need = (cutoff + score - 1) // score
    advance = 1 - (1 - first_prob) ** n
    distribution = [comb(m, i) * second_prob ** i * (1 - second_prob) ** (m - i)
                    for i in range(m + 1)]
    if sum(distribution) != 1:
        return None
    target = advance * sum(distribution[need:])
    targets = [("1", target, f"晋级概率 {advance} 乘第二阶段至少命中 {need} 次的二项概率。")]
    second = indexed_match(stem, 2)
    max_score = re.search(r"\(i\)为使得甲、乙所在队的比赛成绩为(\d{1,4})分的概率最大,应该由谁参加第一阶段比赛", second)
    max_mean = re.search(r"\(ii\)为使得甲、乙所在队的比赛成绩的数学期望最大,应该由谁参加第一阶段比赛", second)
    ordering = re.match(r"假设0<([pq])<([pq])(?:<1)?[。.,]", second)
    if n == m and n > 1 and ordering and ordering[1] != ordering[2]:
        weaker = "甲" if ordering[1] == "p" else "乙"
        stronger = "乙" if weaker == "甲" else "甲"
        if max_score and int(max_score[1]) == m * score:
            targets.append(("2(i)", weaker,
                            "满分概率除以两人命中概率的乘积的 n 次方，得 uⁿ−(u−1)ⁿ，"
                            "其中 u 为第一人命中概率的倒数。该式随 u 严格增加。"))
        if max_mean:
            targets.append(("2(ii)", weaker,
                            f"期望除以 {m * score} 和两人命中概率的乘积，得到首位队员失手概率的前 {n} 项幂和。"
                            f"{weaker}的失手概率比{stronger}大，故该顺序的期望更大。"))
    return targets


def triangle_conditions(stem):
    conditions = re.search(rf"已知sinA\+√(\d{{1,6}})cosA=({RATIONAL})[。.]", stem)
    second = re.fullmatch(rf"若a=({RATIONAL}),√(\d{{1,6}})bsinC=csin2B,求△ABC的周长[。.]?",
                          indexed_match(stem, 2))
    if not conditions or not second or not indexed_match(stem, 1).startswith("求A"):
        return None
    a_root, maximum = int(conditions[1]), F(conditions[2])
    if maximum <= 0 or maximum ** 2 != 1 + a_root:
        return None
    a, b_root = F(second[1]), int(second[2])
    if a <= 0 or not 0 < b_root < 4:
        return None
    return a_root, maximum, a, b_root


def triangle(stem):
    conditions = triangle_conditions(stem)
    if not conditions:
        return None
    a_root, maximum, a, b_root = conditions
    angle_a = asin(1 / float(maximum))
    angle_b = acos(sqrt(b_root) / 2)
    angle_c = pi - angle_a - angle_b
    if angle_c <= 0:
        return None
    side_b = float(a) * sin(angle_b) / sin(angle_a)
    side_c = float(a) * sin(angle_c) / sin(angle_a)
    return [("1", degrees(angle_a), f"由柯西等号得 sin A=1/{maximum}，cos A>0。"),
            ("2", float(a) + side_b + side_c,
             f"正弦定理消去边长，得 2cos B=√{b_root}。再求 C 并用正弦定理还原周长。")]


def radical_sum(terms):
    combined = {}
    for coefficient, radicand in terms:
        factor = next(n for n in range(isqrt(radicand), 0, -1) if radicand % (n*n) == 0)
        key = radicand // (factor*factor)
        combined[key] = combined.get(key, F(0)) + coefficient*factor
    result = []
    for radicand, coefficient in sorted(combined.items()):
        if not coefficient:
            continue
        if radicand == 1:
            result.append(str(coefficient))
            continue
        numerator = str(coefficient.numerator) if coefficient.numerator != 1 else ""
        denominator = f"/{coefficient.denominator}" if coefficient.denominator != 1 else ""
        result.append(f"{numerator}√{radicand}{denominator}")
    return "+".join(result)


def triangle_drafts(stem, expected_angle):
    conditions = triangle_conditions(stem)
    if not conditions:
        return {}
    a_root, maximum, a, b_root = conditions
    # sin C = sin(A+B) and b+c = a*(sin B+sin C)/sin A.
    perimeter = radical_sum(((a, 1), (a*maximum/2, 4-b_root),
                             (a/2, b_root), (a/2, a_root*(4-b_root))))
    drafts = {"2": (f"由正弦定理，b/c=sin B/sin C。代入题设并消去 sin B、sin C，"
                    f"得 2cos B=√{b_root}。由 C=180°−A−B，"
                    f"周长=a+a(sin B+sin C)/sin A。\n周长={perimeter}。")}
    if expected_angle.isdecimal():
        drafts["1"] = (f"柯西不等式给出 sin A+√{a_root}cos A≤√(1+{a_root})={maximum}。"
                       f"等号成立时 sin A=1/{maximum} 且 cos A>0。\nA={expected_angle}°。")
    return drafts


def work_targets(stem):
    stem = normalize(stem)
    return basketball(stem) or triangle(stem) or []


def display(target):
    if isinstance(target, F):
        denominator = target.denominator
        for prime in (2, 5):
            while denominator % prime == 0:
                denominator //= prime
        if denominator == 1:
            from result_checks import exact_decimal
            return exact_decimal(target) or str(target)
    return f"{target:.10g}" if isinstance(target, float) else str(target)


def claimed_length(value):
    value = re.sub(r"\\sqrt\{(\d{1,6})\}", r"√\1", value).rstrip(".")
    unsigned = r"\d{1,6}(?:\.\d{1,8}|/[1-9]\d{0,5})?"
    term = rf"(?:{unsigned}|(?:\d{{1,6}}\*?)?√\d{{1,6}}(?:/[1-9]\d{{0,5}})?)"
    # Each term has a separate optional sign, so signs inside the body are
    # forbidden before the split.
    if not re.fullmatch(rf"[+-]?{term}(?:[+-]{term}){{0,7}}", value):
        return None
    total = 0
    for sign, token in re.findall(r"([+-]?)([^+-]+)", value):
        match = re.fullmatch(r"(\d{0,6})\*?√(\d{1,6})(?:/([1-9]\d{0,5}))?", token)
        amount = (int(match[1] or 1) * sqrt(int(match[2])) / int(match[3] or 1)
                  if match else float(F(token)))
        total += -amount if sign == "-" else amount
    return total


def evaluate(stem, answer, parts):
    """Check separately parsed claims. These records do not certify the derivation."""
    found = []
    parts = {str(key): value for key, value in parts.items()}
    stem = normalize(stem)
    targets = work_targets(stem)
    if not targets:
        return None
    probability = any("晋级概率" in evidence for _, _, evidence in targets)
    drafts = {} if probability else triangle_drafts(stem, display(targets[0][1]))
    if probability:
        drafts["1"] = f"{targets[0][2]}\n所求概率为{display(targets[0][1])}。"
        choices = [f"({part[2:-1]}){evidence} 应由{target}参加第一阶段。"
                   for part, target, evidence in targets if part.startswith("2(")]
        if len(choices) == 2:
            drafts["2"] = "\n".join(choices)
    for part, target, evidence in targets:
        # Never assign the complete answer to one part of a multi-part problem.
        block = str(parts.get(part, "")) if part in parts else ""
        if not block and part.startswith("2("):
            combined = normalize(str(parts.get("2", "")))
            label = part[2:-1]
            match = re.search(rf"\({label}\)(.*?)(?=\(i{{1,2}}\)|$)", combined)
            block = match[1] if match else ""
        normalized = normalize(block)
        expected = display(target)
        claims = []
        if isinstance(target, str):
            claims = re.findall(r"(?:应(?:该)?由|因此由|让)([甲乙])参加第一阶段", normalized)
            if normalized in ("甲", "乙"):
                claims = [normalized]
        elif "晋级概率" in evidence:
            claims = re.findall(rf"(?:不少于\d+分的概率(?:为|是|=)|所求概率(?:为|是|=)|^)"
                                rf"({RATIONAL})(?=[。;]|\.(?!\d)|$)", normalized)
            claims = [expected if F(value) == target else value for value in claims]
        elif part == "1":
            claims = re.findall(r"(?:∠?A=|^)([\dπ/]+°?)(?=[。;]|\.(?!\d)|$)", normalized)
            parsed = []
            for value in claims:
                if value.endswith("°") and re.fullmatch(RATIONAL, value[:-1]):
                    number = float(F(value[:-1]))
                elif "π" in value and re.fullmatch(r"\d{0,3}π(?:/[1-9]\d{0,5})?", value):
                    numerator, separator, denominator = value.partition("/")
                    number = 180 * F(int(numerator[:-1] or 1), int(denominator or 1))
                else:
                    continue
                parsed.append(expected if abs(number - target) < 1e-8 else value)
            claims = parsed
        else:
            claims = re.findall(r"(?:周长(?:为|是|=)|^)([0-9√+\-*/().\\{}sqrt]+)(?=[。;]|$)", normalized)
            parsed = []
            for value in claims:
                number = claimed_length(value)
                if number is None:
                    continue
                if abs(number - target) < 1e-8:
                    parsed.append(expected)
                elif not re.fullmatch(r"[+-]?\d+\.\d+", value.rstrip(".")):
                    parsed.append(value)
            claims = parsed
        item = record(part, expected, claims, evidence, bool(block))
        if part[0] in drafts:
            item["sectionDraft"] = drafts[part[0]]
        found.append(item)
    if found:
        return "数学条件独立复算与分问回代", found


def solve(q, gray, page):
    if q.get("hold"):
        return None
    stem = normalize(q.get("stem") or q.get("text", "")).rstrip(".。_")
    kind = q.get("type")
    if kind == "choice":
        options = options_for(q)
        if q.get("multiple"):
            return cubic_options(stem, options) or sine_phase(stem, options) or printed_sine_phase(stem, q, gray, page, options)
        return (complex_modulus(stem, options) or vector_norm(stem, options)
                or frustum(stem, options) or ellipse_midpoint(stem, options)
                or extra_choices(stem, q, gray, page, options))
    if kind == "fill":
        return arithmetic_series(stem) or tangent_sum(stem) or grid_assignment(stem, q, gray, page)


def document_lines(q, page):
    if len(q.get("parts", ())) != 1:
        return []
    part = q["parts"][0]
    if part["page"] != page.get("number"):
        return []
    return [line for line in page.get("lines", ()) if part["top"] <= line["y"] < part["bottom"]]


def printed_sine_phase(stem, q, gray, page, options):
    pattern = re.fullmatch(
        r"对于函数f\(x\)=sin(\d{1,2})x和g\(x\)=sin(\d{1,2})x-(?:[2π]),下列正确的有[^\d]{0,2}", stem
    )
    if not pattern or gray is None:
        return None
    import cv2
    import numpy as np
    from recover_p import numeral_templates, read_digits, stretch
    from PIL import Image, ImageDraw, ImageFont
    from pathlib import Path
    import os

    lines = document_lines(q, page)
    data = [line["items"] for line in lines if "下列正确的有" in line["text"]]
    if len(data) != 1 or len(data[0]) != 4:
        return None
    _, phase, upper, _ = data[0]
    if normalize(phase["text"]) != pattern[2]+"x-":
        return None
    lower = [item for row in lines for item in row.get("items", ())
             if .012 < item["y"]-upper["y"] < .028 and abs(item["x0"]-upper["x0"]) < .010]
    if len(lower) != 1:
        return None
    lower = lower[0]
    height, width = gray.shape
    left, right = [round((upper[k]+padding)*width) for k, padding in (("x0", -.002), ("x1", .002))]
    top, bottom = round((upper["y"]-.50*upper["h"])*height), round((lower["y"]+.50*lower["h"])*height)
    crop = gray[top:bottom, left:right]
    if not crop.size:
        return None
    runs = np.flatnonzero(((crop<150).sum(axis=1) >= .55*crop.shape[1]))
    middle = runs[(runs > .25*len(crop)) & (runs < .68*len(crop))]
    if len(middle) not in (1, 2, 3) or np.ptp(middle) != len(middle)-1:
        return None
    rule = np.flatnonzero((crop[middle] < 150).any(axis=0))
    if len(rule) < 12 or np.ptp(rule) != len(rule)-1:
        return None
    crop = crop[:, rule[0]:rule[-1]+1]
    sample = stretch((crop[:middle[0]-1]<150).astype("uint8")*255)
    if sample is None:
        return None
    denominator = read_digits(crop[middle[-1]+2:])
    if not denominator or not 1 <= int(denominator) <= 99:
        return None
    pi_scores = []
    for font_name in ("times.ttf", "timesi.ttf", "cambria.ttc"):
        path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / font_name
        try:
            font = ImageFont.truetype(str(path), 60)
        except OSError:
            continue
        canvas = Image.new("L", (96, 96))
        ImageDraw.Draw(canvas).text((12, 4), "π", font=font, fill=255)
        pi_scores.append(float(np.abs(sample-stretch(np.asarray(canvas))).mean()))
    if not pi_scores:
        return None
    best = min(pi_scores)
    if best > .30 or best+.035 >= min(float(np.abs(sample-template).mean())
                                    for _, _, template in numeral_templates()):
        return None
    result = sine_phase(f"对于函数f(x)=sin{pattern[1]}x和g(x)=sin({pattern[2]}x-π/{denominator}),下列正确的有", options)
    if result:
        result["detail"] += f" 原图分式读作 π/{denominator}。"
    return result


def numeric_options(q, gray, page, options):
    if gray is None:
        return options
    from recover_p import fraction
    lines = document_lines(q, page)
    for line in lines:
        items = line.get("items", [])
        labels = [i for i, item in enumerate(items) if re.match(r"[A-D]\.", normalize(item["text"]))]
        if len(labels) != len(options):
            continue
        result = []
        complete = [item for row in lines for item in row.get("items", ())]
        for index, stop in zip(labels, labels[1:] + [len(items)]):
            head = normalize(items[index]["text"])
            label, value = head[0], head[2:]
            if not value:
                if index+1 >= stop:
                    return []
                top = items[index+1]
                lower = [item for item in complete if .012 < item["y"]-top["y"] < .032
                         and abs(item["x0"]-top["x0"]) < .012]
                if len(lower) != 1:
                    return []
                read = fraction(gray, top, lower[0])
                if not read:
                    return []
                value = read[0]
            if not re.fullmatch(RATIONAL, value):
                return []
            result.append((label, value))
        return result
    return options


def extra_choices(stem, q, gray, page, options):
    intersection = re.fullmatch(
        rf"设函数f\(x\)=a\(x\+1\)2-({RATIONAL}),g\(x\)=cosx\+2ax\(a为常数\),"
        r"当x∈\(-1,1\)时,曲线y=f\(x\)和y=g\(x\)恰有一个交点,则a=", stem
    )
    logarithm = re.fullmatch(
        r"设函数f\(x\)=\(x\+a\)ln\(x\+b\),若f\(x\)≥0,则a2\+b2的最小值为", stem
    )
    if intersection:
        offset = F(intersection[1])
        value = offset + 1
        if value <= 0:
            return None
        method = "偶函数交点成对与零点回代"
        proof = (f"相减得偶函数 a(x²+1)−cos x−({offset})。非零根必成对，唯一根只能是 x=0，"
                 f"故 a={value}。此值下差函数是 {value}x²+1−cos x，且仅在 x=0 为零。")
    elif logarithm:
        value = F(1, 2)
        method = "对数定义域内同号与平方和"
        proof = ("在 x>−b 上，ln(x+b) 在 x=1−b 异号。线性因子须在同一点变号，故 b−a=1。"
                 "平方和满足 2(a²+b²)=(a+b)²+(b−a)²，取 a+b=0 达到最小值 1/2。")
    else:
        return None
    values = numeric_options(q, gray, page, options)
    if not values or not all(re.fullmatch(RATIONAL, s) for _, s in values):
        return None
    matches = [label for label, number in values if F(number) == value]
    if len(matches) == 1:
        return checked(matches[0], method, proof + " 从原选项读取 " + "、".join(f"{label}={s}" for label, s in values) + "。")
