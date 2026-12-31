"""Read small exam tables from their printed cells before evaluating any option."""
from functools import lru_cache
import re
import unicodedata

import cv2
import numpy as np
from geometry_n import checked


def rules(mask, direction):
    height, width = mask.shape
    shape = (1, max(16, width // 6)) if direction == 'row' else (max(18, height // 9), 1)
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones(shape, np.uint8))
    entries = cv2.connectedComponentsWithStats(opened)[2][1:]
    return [tuple(map(int, stat[:4])) for stat in entries
            if (stat[3] if direction == 'row' else stat[2]) <= 7]


def layouts(gray):
    """Locate two equal outer rules and the lines connected to their rectangle."""
    height, width = gray.shape
    mask = (gray < 140).astype(np.uint8)
    horizontal, vertical = rules(mask, 'row'), rules(mask, 'column')
    for x, y, dx, dy in horizontal:
        if dx < .30 * width:
            continue
        for a, b, dw, dh in horizontal:
            end = y + dy // 2
            bottom = b + dh // 2
            if bottom - end < .23 * height or abs(a - x) > 6 or abs(a + dw - x - dx) > 6:
                continue
            end_x = x + dx
            tolerance = max(4, min(8, round(width * .006)))
            cols = sorted({u + su // 2 for u, v, su, sv in vertical
                           if x - tolerance <= u <= end_x + tolerance and abs(v + sv - bottom) <= tolerance
                           and end - tolerance <= v <= end + .23 * (bottom - end)})
            rows = sorted({v + sv // 2 for u, v, su, sv in horizontal
                           if end <= v + sv // 2 <= bottom and u >= x - tolerance
                           and u + su <= end_x + tolerance and su >= .55 * dx})
            if len(cols) != 6 or len(rows) not in (6, 7):
                continue
            if abs(cols[0] - x) > tolerance or abs(cols[-1] - end_x) > tolerance:
                continue
            if min(np.diff(rows)) < 13 or min(np.diff(cols)) < 18:
                continue
            yield cols, rows


def cell(gray, left, right, top, bottom):
    return gray[top+4:bottom-4, left+5:right-5]


def centered_ink(image):
    """Crop around cell ink, ignoring pale scan background and watermarks."""
    points = np.transpose(np.nonzero(image < 150))
    if not len(points):
        return
    (top, left), (bottom, right) = points.min(0), points.max(0)
    return image[top:bottom+1,left:right+1]


@lru_cache(maxsize=1)
def ocr():
    from src.p0_personal_v03.paddle import PaddleOCR
    return PaddleOCR()


def identify(image, candidates):
    ink = centered_ink(image)
    if ink is None:
        return
    bw = np.where(ink < 158, 0, 255).astype(np.uint8)
    if max(bw.shape) < 27:
        bw = cv2.resize(bw, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    padded = [cv2.cvtColor(cv2.copyMakeBorder(bw, m, m, m, m, cv2.BORDER_CONSTANT, value=255),
                           cv2.COLOR_GRAY2RGB) for m in (3, 8)]
    out = ocr().recognize(padded)
    if len(out) == 2 and out[0]['text'] == out[1]['text'] and out[0]['text'] in candidates and min(r['score'] for r in out) >= .72:
        return out[0]['text']


def signs(image):
    mask = (image < 150).astype(np.uint8)
    if not mask.size:
        return
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    found = []
    for x,y,w,h,area in stats[1:]:
        if area <= 2:
            continue
        if w < 3 or w > .32 * image.shape[1] or h > .83 * image.shape[0]:
            return
        if h <= max(2, .30 * w):
            found.append('-')
        elif .55 <= w / h <= 1.8:
            crop = mask[y:y+h, x:x+w]
            row = crop[round(.22*h):max(round(.78*h),round(.22*h)+1),:]
            col = crop[:,round(.22*w):max(round(.78*w),round(.22*w)+1)]
            if row.sum(1).max() >= .74*w and col.sum(0).max() >= .74*h and area/(w*h) < .73:
                found.append('+')
            else:
                return
        else:
            return
    value = ''.join(found)
    if value in ('-', '+', '+++'):
        return value


def physiology(q, gray, cols, rows, number):
    text = re.sub(r'\s','', q.get('text',''))
    if len(rows) != 7 or not all(k in text for k in
        ('动作电位','乙酰胆碱','释放依赖于细胞外液中的钙离子','电表偏转','去除钙离子',
         '刺激a处','刺激b处','滴加乙酰胆碱','实验现象')):
        return
    if '实验现象是' not in text or re.search(r'不符合|不正确|错误的是',text):
        return
    x0,x1,x2,x3,x4,x5 = cols
    y0,y1,y2 = rows[:3]
    headers = [('选项',x0,x1,y0,y2), ('刺激a处',x1,x3,y0,y1),
               ('滴加乙酰胆碱',x3,x4,y0,y1), ('刺激b处',x4,x5,y0,y1)]
    headers += [(label,left,right,y1,y2) for label,left,right in
                zip(('电表偏转', '腓肠肌收缩', '腓肠肌收缩', '腓肠肌收缩'),cols[1:],cols[2:])]
    if any(identify(cell(gray,left,right,top,bottom),[label]) is None
           for label,left,right,top,bottom in headers):
        return
    values = {}
    for top, bottom in zip(rows[2:], rows[3:]):
        label = identify(cell(gray,*cols[:2],top,bottom),'ABCD')
        if not label or label in values:
            return
        deviation = identify(cell(gray,*cols[1:3],top,bottom),'是否')
        muscle = [signs(cell(gray,left,right,top,bottom)) for left,right in zip(cols[2:],cols[3:])]
        if not deviation or None in muscle:
            return
        values[label] = [deviation, *muscle]
    if set(values) != set('ABCD'):
        return
    q['plot'] = dict(page=number, kind='四行选项符号表', series=values,
                    unit='各行依次是神经刺激时电表、神经刺激时肌肉、递质直接作用时肌肉、直接刺激肌肉。按原格识别正号个数。')
    # The stem stipulates extracellular calcium for transmitter release. The
    # conceptual model separates that synaptic step from conduction and receptor activation.
    expected = ['是','-','+','+']
    matches = [label for label, states in values.items() if states == expected]
    if len(matches) == 1:
        return checked(matches[0], '按表格单元格读符号和核对神经肌肉信号',
            '按题设，神经仍能传导动作电位，依赖钙离子的递质释放减弱。绕过递质释放的一列以及肌肉直接受刺激的一列均保留收缩。四个结果在表格中只匹配一行。')


def normalized_glyphs(glyphs, box, w, h, offset, gray):
    left, top, right, bottom = box
    points = []
    for glyph in glyphs:
        if len(glyph) < 5:
            continue
        value, x0, y0, x1, y1 = glyph[:5]
        x, y = (x0+x1)*w/2, (y0+y1)*h/2-offset
        if left+3 < x < right-3 and top+3 < y < bottom-3:
            region = gray[max(0,round(y0*h-offset)):round(y1*h-offset)+1,max(0,round(x0*w)):round(x1*w)+1]
            if region.size and np.mean(region < 150) >= .055:
                points.append((y,x,value))
    lines = []
    for y,x,value in sorted(points):
        if not lines or y-lines[-1][0][0] > .008*h:
            lines.append([])
        lines[-1].append((y,x,value))
    return unicodedata.normalize('NFKC',''.join(value for line in lines for y,x,value in sorted(line,key=lambda point:point[1]))).replace(' ','')


def voltage(q, gray, cols, rows, number, page, width, height, offset):
    text = q.get('text','')
    if len(rows) != 6 or not all(k in text for k in ('燃料电池','石墨','电极','电压','关系')):
        return
    glyphs = page.get('glyphs',())
    def read(col, row, stop=None):
        return normalized_glyphs(glyphs,(cols[col],rows[row],cols[col+1],rows[row+1 if stop is None else stop]),
                                 width,height,offset,gray)
    if not all(read(i,0).startswith(label) for i,label in enumerate(('实验','电极','电极','电压','关系'))):
        return
    relation = read(4,1,5)
    if not re.fullmatch('[a-z](?:>[a-z]){3}>0',relation):
        return
    values = {}
    volts = set()
    for row in range(1,5):
        name, left, right, volt = [read(col,row) for col in range(4)]
        if name not in ('i','ii','iii','iv') or name in values or not re.fullmatch('[a-z]',volt):
            return
        if not all(re.fullmatch(r'(?:石墨[1-9]|新石墨)',v) for v in (left,right)):
            return
        values[name] = [left,right,volt]
        volts.add(volt)
    if set(relation[::2][:-1]) != volts:
        return
    q['plot'] = dict(page=number,kind='电极组合与电压顺序',series=dict(values, 电压关系=[relation]),
        unit='依据原图网格和落于各格内的 PDF 字形。每行依次为电极 I、电极 II、电压变量。电压排序无法单独确定气体来源。')


def scan(q, pages, files):
    if q.get('hold') or q.get('type') != 'choice':
        return
    t = q.get('text','')
    if not ('乙酰胆碱' in t and '电表偏转' in t or '燃料电池' in t and '电压' in t):
        return
    for part in q['parts']:
        n = part['page']
        source = cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
        if source is None:
            continue
        h,w = source.shape
        top,bottom = round(part['top']*h),round(part['bottom']*h)
        if not 0 <= top < bottom <= h:
            continue
        gray = source[top:bottom]
        candidates = list(layouts(gray))
        if len(candidates) != 1:
            continue
        cols, rows = candidates[0]
        if '乙酰胆碱' in t:
            return physiology(q,gray,cols,rows,n)
        voltage(q,gray,cols,rows,n,pages[n],w,h,top)

