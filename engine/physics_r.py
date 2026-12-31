"""Independent checks for optical polarization, orbital momentum and source resistance."""
import re
import unicodedata
from fractions import Fraction
from geometry_n import checked


def normalize(text):
    text = unicodedata.normalize('NFKC', text)
    return re.sub(r'\s+', '', text).replace('\uf03d', '=')


def polarization(q, stem):
    if not all(term in stem for term in ('自然光经过两个偏振片', '绕圆心转动',
                '周期为T', '光强最小', '时间间隔')):
        return
    if re.search('同时转动|都转动|反向转动|不匀速', stem):
        return
    answer = []
    for key, text in q.get('options', []):
        match = re.fullmatch(r'(\d+(?:\.\d+)?)?T(?:[。.]|$)', text)
        if not match:
            return
        if Fraction(match[1] or '1') == Fraction(1, 2):
            answer.append(key)
    if len(q.get('options', [])) == 4 and len(answer) == 1 and not q.get('multiple'):
        return checked(answer[0], '偏振消光周期', '相对透光轴转过半圈时，再次垂直，消光间隔为旋转周期的一半。')


def momentum(q, stem):
    if q.get('type') != 'fill':
        return
    if not re.search(r'氢原子核外电子以半径r绕核做匀速圆周运动.{0,8}电子质量为m.{0,6}元电荷为e.{0,8}静电力常数为k.{0,10}电子动量大小', stem):
        return
    return checked('e√(km/r)', '库仑力提供向心力', '联立 ke²/r²=mv²/r 和 p=mv，取大小的正根。')


def battery(q, stem):
    if q.get('type') != 'fill':
        return
    if '测量电源电动势和内阻' not in stem or not re.search(r'电动势为_+V.{0,5}内阻为_+', stem):
        return
    current = re.findall(r'([0-9]+(?:\.[0-9]+)?)A', stem)
    voltage = re.findall(r'([0-9]+(?:\.[0-9]+)?)V', stem)
    if len(current) != 2 or len(voltage) != 2:
        return
    i1, i2 = map(Fraction, current)
    u1, u2 = map(Fraction, voltage)
    if i1 == i2 or min(i1, i2, u1, u2) < 0:
        return
    r = (u1-u2)/(i2-i1)
    e = u1+i1*r
    if r < 0 or e <= 0:
        return
    def display(value):
        return format(float(value), '.12g') if value.denominator <= 10000 else str(value)
    return checked(f'{display(e)};{display(r)}', '两组电流电压联立', f'用 U=E−Ir 分别代入两组读数 ({i1}, {u1}) 和 ({i2}, {u2})，消去 E 后回代。')


def scan(q, pages, files):
    if q.get('hold'):
        return
    stem = normalize(q.get('stem') or q.get('text', ''))
    normalized = {**q, 'options': [(k, normalize(v)) for k, v in q.get('options', [])]}
    return polarization(normalized, stem) or momentum(normalized, stem) or battery(normalized, stem)
