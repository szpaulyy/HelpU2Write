"""Recover printed answer rules that the photo OCR drops."""
import re

import cv2
import numpy as np


_FILL_CUE = re.compile(r'[_＿]{2,}|填空|(?:为|等于)\s*(?:[VΩA℃]|[。．]|$)|内阻为|动势为|离心率为')
_WORK_CUE = re.compile(r'证明|写出过程|[（(][12][）)]')


def _rules(gray, part):
    height, width = gray.shape
    top = max(0, round(part['top']*height))
    stop = round(part['bottom']*height)
    # The parser's last line bounds may omit the underline below its baseline.
    stop = min(height, stop+round(.009*width))
    band = (gray[top:stop] < 150).astype(np.uint8)
    if band.size == 0:
        return []
    length = max(14, round(.026*width))
    bars = cv2.morphologyEx(band, cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
    found = []
    for x, y, span, thick, area in cv2.connectedComponentsWithStats(bars)[2][1:]:
        # A sloping rule has a taller bounding box than its stroke width.
        if (span > .24*width or thick > max(4, .003*width+span*.019)
                or area/span > max(3,.003*width)):
            continue
        font = max(7, round(.018*width))
        left, right = x+max(2, span//10), x+span-max(2, span//10)
        answer = band[max(0, y-font):y-1, left:right]
        under = band[y+thick:min(len(band), y+thick+font), left:right]
        if not answer.size or answer.mean() > .012 or (under.size and under.mean() > .017):
            continue
        # Avoid table intersections and require neighbouring text on the same baseline.
        surrounds = band[max(0, y-font):y+max(1, font//4)]
        edges = [band[max(0,y-font):y+thick+font, a:b]
                 for a,b in ((max(0,x-2),x+3),(x+span-3,min(width,x+span+2)))]
        if any(e.size and e.sum(axis=0).max() > max(4,font*.52) for e in edges):
            continue
        adjacent = [surrounds[:,max(0,x-font):max(0,x-3)],
                    surrounds[:,min(width,x+span+3):min(width,x+span+font)]]
        if not any(a.size and a.sum() >= max(4,font*.55) for a in adjacent):
            continue
        found.append(tuple(map(int, (x, top+y, span, font))))
    found.sort(key=lambda r:r[1])
    lines = []
    for rule in found:
        if not lines or rule[1]-lines[-1][0][1]>rule[3]*.35:
            lines.append([])
        lines[-1].append(rule)
    return [rule for line in lines for rule in sorted(line)]


def refine(questions, gray):
    """Update photo answers only when the prompt and the pixel evidence agree."""
    height, width = gray.shape
    for q in questions:
        text = q.get('text', '')
        if q.get('hold') or q.get('type') not in ('fill', 'work') or len(q.get('parts', ())) != 1:
            continue
        if _WORK_CUE.search(text) or q['type'] == 'work' and not _FILL_CUE.search(text):
            continue
        part = q['parts'][0]
        rules = _rules(gray, part)
        previous = q.get('slots', [])
        if len(rules) <= len(previous) or len(rules) > 12:
            continue
        slots = []
        for x, y, span, font in rules:
            # Tight phone crops often have type much taller than 1.8% of the
            # image width. Grow upwards only through clear pixels over the rule.
            upper=max(round(part['top']*height),y-round(.035*width))
            pixels=gray[upper:y-1,x+2:x+span-2]
            active=np.flatnonzero((pixels<165).any(axis=1))
            safe=upper+int(active[-1])+3 if active.size else upper
            font=max(font,y-safe)
            box = [(x+2)/width, max(0,y-font)/height, (x+span-2)/width, (y-1)/height]
            slots.append(dict(page=part['page'],kind='line',box=box,aspect=height/width))
        q.update(type='fill', kind='fill', slots=slots)
        q.pop('room', None)
