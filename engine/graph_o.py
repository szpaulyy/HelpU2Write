"""Read spatially stacked ratios and compute outcomes from the printed conditions."""
import math
import re
from fractions import Fraction

import cv2
import numpy as np

from geometry_n import checked


def fraction_crops(gray, upper, lower):
    """Return two ink crops only when a fraction bar separates the text boxes."""
    h, w = gray.shape
    ax, bx = [(item['x0'] + item['x1']) * w / 2 for item in (upper, lower)]
    ay, by = [item['y'] * h for item in (upper, lower)]
    widths = [(item['x1'] - item['x0']) * w for item in (upper, lower)]
    span = max(widths)
    if abs(ax - bx) > .32 * span or not .007 * h < by - ay < .032 * h:
        return
    center = (ax + bx) / 2
    left = max(0, round(center - .6 * span))
    right = min(w, round(center + .6 * span))
    band = gray[round(ay):round(by), left:right]
    if band.size == 0:
        return
    runs = cv2.morphologyEx((band < 162).astype('uint8'), cv2.MORPH_OPEN,
                            np.ones((1, max(3, round(.58 * span))), np.uint8))
    rows = np.flatnonzero(runs.any(axis=1))
    if not len(rows) or np.ptp(rows) > .21 * (by - ay):
        return
    if not .3 * len(band) <= np.mean(rows) <= .7 * len(band):
        return
    top = max(0, round(ay - upper['h'] * h * .57))
    bottom = min(h, round(by + lower['h'] * h * .57))
    return [gray[top:round(ay) + int(rows[0]), left:right],
            gray[round(ay) + int(rows[-1]) + 1:bottom, left:right]]


def read_digits(crops):
    from src.p0_personal_v03.paddle import PaddleOCR
    images = []
    for crop in crops:
        yy, xx = np.where(crop < 185)
        if not len(xx):
            return
        ink = crop[yy.min():yy.max() + 1, xx.min():xx.max() + 1]
        for pad in (2, 4):
            padded = cv2.copyMakeBorder(ink, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
            images.append(cv2.cvtColor(padded, cv2.COLOR_GRAY2RGB))
    rows = PaddleOCR().recognize(images)
    result = []
    for i in range(0, len(rows), 2):
        try:
            a, b = rows[i:i+2]
        except ValueError:
            return
        if a['text'] != b['text'] or not re.fullmatch('[1-9][0-9]{0,2}', a['text']) or min(a['score'], b['score']) < .78:
            return
        result.append(int(a['text']))
    return result


def after_label(gray, rows, label, reader=read_digits):
    items = [item for row in rows for item in row.get('items', [row])]
    labels = [item for item in items if item['text'].replace(' ', '').endswith(label)]
    if len(labels) != 1:
        return
    anchor, = labels
    uppers = [item for item in items if re.fullmatch(r'\S{1,3}', item['text']) and
              -.001 <= item['x0'] - anchor['x1'] < .026 and
              .001 < anchor['y'] - item['y'] < .015]
    crops = []
    for upper in uppers:
        for lower in items:
            if not re.fullmatch(r'\S{1,3}', lower['text']):
                continue
            pair = fraction_crops(gray, upper, lower)
            if pair is not None:
                crops.append(pair)
    if len(crops) == 1:
        value = reader(crops[0])
        if value and 0 < value[0] < value[1]:
            return Fraction(*value)


def nearest(options, target, suffix, ratio=False):
    values = {}
    for key, value in options:
        value = re.sub(r'\s', '', value)
        if ratio:
            match = re.fullmatch(r'([1-9]\d?):([1-9]\d?)', value.replace('∶', ':'))
            if not match:
                return
            values[key] = int(match[1]) / int(match[2])
        else:
            match = re.fullmatch(r'([1-9]\d{0,4})' + suffix, value)
            if not match:
                return
            values[key] = float(match[1])
    if set(values) != set('ABCD') or len(set(values.values())) != 4:
        return
    order = sorted((abs(value / target - 1), key) for key, value in values.items())
    if order[0][0] < .11 and order[1][0] > .20:
        return order[0][1]


def orbit(q, gray, rows, page):
    stem = re.sub(r'\s', '', q['stem'])
    if not all(word in stem for word in ('轨道半径约为日地距离的', '太阳质量的', '匀速圆周运动', '运动周期约为')):
        return
    radius = after_label(gray, rows, '轨道半径约为日地距离的')
    mass = after_label(gray, rows, '太阳质量的')
    if not radius or not mass:
        return
    period = 365.25 * math.sqrt(float(radius ** 3 / mass))
    key = nearest(q['options'], period, '天')
    if key:
        q['plot'] = dict(page=page, kind='分子与分母分区识别', series={'半径比':[str(radius)], '质量比':[str(mass)], '周期':[round(period, 2)]}, unit='比例以日地系统为基准，周期单位天')
        return checked(key, '开普勒周期比与印刷分式复读',
                       f'按万有引力提供向心力，周期比平方等于半径比的立方除以质量比，得到约 {period:.2f} 天。')


def decay(q, gray, rows, page):
    stem = re.sub(r'\s', '', q['stem'])
    m = re.search(r'半衰期分别约为(\d{1,4})天和(\d{1,4})万年', stem)
    t = re.search(r'总原子个数经过(\d{1,5})天后变为原来的', stem)
    if not (m and t and '原子个数比约为' in stem):
        return
    elapsed, short, long = int(t[1]), int(m[1]), int(m[2]) * 10000 * 365.25
    if not all((elapsed, short, long)):
        return
    remaining = after_label(gray, rows, f'经过{elapsed}天后变为原来的')
    fast, slow = 2 ** (-elapsed / short), 2 ** (-elapsed / long)
    if not remaining or not fast < remaining < slow:
        return
    original_ratio = (slow - remaining) / (remaining - fast)
    # The printed order of nuclides in the question sentence must be stable.
    if not re.search(r'Be和Be的原子个数比约为', stem):
        return
    key = nearest(q['options'], original_ratio, '', ratio=True)
    if key:
        q['plot'] = dict(page=page, kind='半衰期和分式复读', series={'总数保留比例':[str(remaining)], '短半衰期保留比例':[round(fast, 5)], '长半衰期保留比例':[round(slow, 7)]}, unit='比例')
        return checked(key, '指数衰变与总量守恒',
                       f'按短半衰期核素、长半衰期核素的顺序求得初始个数比 {original_ratio:.5f}。需对照核素印刷上标。')


def solve(q, images, documents):
    if q.get('hold') or q.get('type') != 'choice' or q.get('multiple') or len(q['options']) != 4:
        return
    for part in q['parts']:
        n = part['page']
        rows = [r for r in documents[n]['lines'] if part['top'] <= r['y'] < part['bottom']]
        result = orbit(q, images[n], rows, n) or decay(q, images[n], rows, n) or flow_cell(q, images[n], rows, n, part)
        if result:
            result['scope'] = '按识别到的题面与印刷分式独立复算，请核对题图原始数值。'
            return result


def battery(gray, top, bottom):
    from plot_checks import horizontal
    height, width = gray.shape
    wires = sorted((x, y, span) for x, y, span, thick in horizontal(gray, round(.15 * width))
                   if top * height < y < bottom * height and thick <= .004 * height)
    hits = []
    for i, (x, y, span) in enumerate(wires):
        for u, v, length in wires[i + 1:]:
            if not abs(v - y) <= 2 or not .002 * width < u - x - span < .025 * width:
                continue
            # A battery symbol is a pair of parallel vertical plates of unequal
            # lengths. Both must intersect the same horizontal wire centerline.
            radius = round(height * .016)
            center = round((y + v) / 2)
            sizes = []
            for pin in (x + span - 1, u):
                region = gray[center-radius:center+radius+1, pin-2:pin+3] < 155
                candidates = []
                for col in region.T:
                    above = next((k for k, dark in enumerate(col[radius::-1]) if not dark), radius)
                    below = next((k for k, dark in enumerate(col[radius:]) if not dark), radius)
                    if min(above, below) >= 4 and abs(above - below) <= 4:
                        candidates.append(above + below - 1)
                if candidates:
                    sizes.append(max(candidates))
            if len(sizes) == 2 and 1.27 < max(sizes) / min(sizes) < 2.5:
                hits.append((sizes[0], sizes[1]))
    if len(hits) == 1:
        return hits[0]


def flow_cell(q, gray, rows, page, part):
    text = q['text']
    if not all(k in text for k in ('液流电解池', '海水淡化', 'LiCl形式回收', '含锂废弃物', '下列说法正确的是')):
        return
    tanks = [row['y'] for row in rows if re.search('储[液波]罐', row['text'])]
    species = [row['text'] for row in rows if 'Fe(CN)' in row['text'] and 'Li' in row['text'] and
               all(k not in row['text'] for k in ('电极', '反应式'))]
    if len(tanks) != 1 or len(species) != 2:
        return
    pins = battery(gray, part['top'], min(tanks))
    if not pins:
        return
    q['plot'] = dict(page=page, kind='电源长短线与储液罐识别',
                     series={'电源接线': ['左正、右负' if pins[0] > pins[1] else '左负、右正'],
                             '符号竖线长度': list(pins)},
                     unit='长度单位像素。图中有储液罐与两行含锂配合物。膜种类、离子方向与化学式上下标仍需核对。')

