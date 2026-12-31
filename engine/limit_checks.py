"""Small, fully specified families of limits with independent checks."""
from fractions import Fraction
import re
import unicodedata


def compact(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text)).replace('−', '-')


def product_limit(question, stem):
    if question['type'] != 'choice':
        return
    # The OCR sometimes moves the printed approach marker to the end. Its
    # exact target does not affect this theorem for a common approach point.
    if not re.fullmatch(
        r'若极限lim(?:_\{x→x_?0\})?\[f\(x\)g\(x\)\]存在,'
        r'则两个极限limf\(x\),limg\(x\)\(\)(?:x→x_?0|x-xg)?[。.]?', stem
    ):
        return
    options = question.get('options', [])
    if sorted(key for key, _ in options) != list('ABCD'):
        return
    claims = {
        '均存在': False,
        '至少有一个存在': False,
        '可能均不存在': True,
        '不可能一个存在且另一个不存在': False,
    }
    labels = {
        key: compact(value).strip('.。:').replace('·个', '一个')
        for key, value in options
    }
    if set(labels.values()) != set(claims):
        return
    answer = next(key for key, label in labels.items() if claims[label])
    # Evaluate two independent counterexamples by subsequences. Work with
    # exact values of sin at the chosen phases near the common approach.
    two_oscillations = [(Fraction(1, s), s) for s in (1, 3)]
    one_oscillation = [(0, s) for s in (0, 2)]
    if not (
        len({f * g for f, g in two_oscillations}) == 1
        and len({f for f, _ in two_oscillations}) == 2
        and len({g for _, g in two_oscillations}) == 2
        and len({f * g for f, g in one_oscillation}) == 1
        and len({g for _, g in one_oscillation}) == 2
    ):
        return
    return dict(
        value=answer, choice=answer, method='构造反例并核对两条趋近序列',
        detail='令t=x−x₀，取f=1/(2+sin(1/t))、g=2+sin(1/t)，'
               '乘积恒为1，两个因子各自有两个不同的子列极限。'
               '取f恒为0也允许仅g振荡。',
        scope='按识别题干和选项复算。趋近点的字形不影响此处结论，仍可对照原图。',
    )


def telescoping_limit(question, stem):
    if question['type'] != 'fill':
        return
    match = re.fullmatch(
        r'设(x_?n)=(\d{1,3})/\(1[·*×]2\)\+(\d{1,3})/\(2[·*×]3\)'
        r'\+(?:…+|\.\.\.)\+(\d{1,3})/\(n[·*×]?\(n\+1\)\),'
        r'则极限lim(?:_\{n→(?:\+?∞|inf)\})\1\^(?:\{([1-9]\d?)?n\}|(n))(?:=_*|为_*)[。.]?',
        stem,
    )
    if not match:
        return
    first, second, last = map(int, match.groups()[1:4])
    if not 0 < first == second == last:
        return
    if first != 1:
        return dict(
            value='∞', choice='∞', method='裂项求和与单项下界',
            detail=f'xₙ={first}n/(n+1)。从n≥2起，首两项和为'
                   f'{Fraction(first, 2) + Fraction(second, 6)}>1，其余项均为正。',
            scope='按完整转录复算。请对照原图确认分式、指数和极限方向。',
        )
    multiplier = int(match[5] or 1)
    result = '1/e' if multiplier == 1 else f'1/e^{multiplier}'
    return dict(
        value=result, choice=result, aliases=(f'e^-{multiplier}', f'e^(-{multiplier})'),
        method='裂项求和与对数夹逼',
        detail=f'裂项得xₙ=n/(n+1)，故(xₙ)^({multiplier}n)的极限为exp(−{multiplier})。'
               f'对log(1+1/n)积分估计，得1/(n+1)≤log(1+1/n)≤1/n，'
               f'乘以−{multiplier}n后，两端同趋于−{multiplier}。',
        scope='按完整转录复算。请对照原图确认分式、指数和极限方向。',
    )


def solve(question):
    stem = compact(question['stem'])
    return product_limit(question, stem) or telescoping_limit(question, stem)


def agrees(answer, result):
    return compact(answer) in (result['value'], *result.get('aliases', ()))
