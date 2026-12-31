"""Recover bounded print layouts from grayscale pixels and existing OCR boxes."""

from functools import lru_cache
from pathlib import Path
import os
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from math_p import normalize


def ink_box(mask):
    points = cv2.findNonZero(mask)
    if points is None:
        return None
    return cv2.boundingRect(points)


def stretch(mask):
    bounds = ink_box(mask)
    if bounds is None:
        return None
    x, y, w, h = bounds
    return cv2.resize(mask[y:y + h, x:x + w], (24, 36),
                      interpolation=cv2.INTER_AREA).astype("float32") / 255


@lru_cache(maxsize=1)
def numeral_templates():
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    bank = []
    for name in ("times.ttf", "cambria.ttc", "simsun.ttc"):
        try:
            font = ImageFont.truetype(str(fonts / name), size=60)
        except OSError:
            continue
        for symbol in "0123456789":
            image = Image.new("L", (96, 96))
            ImageDraw.Draw(image).text((12, 4), symbol, font=font, fill=255)
            mask = np.asarray(image)
            _, _, w, h = ink_box(mask)
            bank.append((symbol, w / h, stretch(mask)))
    return bank


def read_digits(gray, maximum=4, corroboration=None):
    if gray.size == 0:
        return None
    reads = []
    for threshold in (150, 180):
        mask = (gray < threshold).astype("uint8") * 255
        components = cv2.connectedComponentsWithStats(mask)[2][1:]
        glyphs = [(int(x), int(y), int(w), int(h)) for x, y, w, h, area in components
                  if area >= 5]
        if not 1 <= len(glyphs) <= maximum:
            return None
        heights = [height for _, _, _, height in glyphs]
        if min(heights) < 10 or min(heights) < .80 * max(heights):
            return None
        bottom = max(y + h for _, y, _, h in glyphs)
        value = ""
        for index, (x, y, w, h) in enumerate(sorted(glyphs)):
            if bottom - y - h > .18 * max(heights):
                return None
            sample = stretch(mask[y:y+h, x:x+w])
            scores = {}
            for symbol, ratio, template in numeral_templates():
                distance = float(np.abs(sample - template).mean()) + .18 * abs(w / h - ratio)
                scores[symbol] = min(distance, scores.get(symbol, float("inf")))
            ranking = sorted(scores, key=scores.get)
            if len(ranking) < 2:
                return None
            margin = .012 if corroboration and len(corroboration) == len(glyphs) and corroboration[index] == ranking[0] else .035
            if scores[ranking[0]] > .32 or scores[ranking[1]] - scores[ranking[0]] < margin:
                return None
            value += ranking[0]
        reads.append(value)
    if reads[0] == reads[1] and (len(reads[0]) == 1 or not reads[0].startswith("0")):
        return reads[0]


def fraction(gray, upper, lower):
    """Read aligned digit groups separated by a visible physical rule."""
    h, w = gray.shape
    if not .012 < lower["y"] - upper["y"] < .032:
        return None
    if abs(lower["x0"] + lower["x1"] - upper["x0"] - upper["x1"]) > .016:
        return None
    left = round(w * (min(upper["x0"], lower["x0"]) - .003))
    right = round(w * (max(upper["x1"], lower["x1"]) + .003))
    top = round(h * (upper["y"] - .54 * upper["h"]))
    stop = round(h * (lower["y"] + .54 * lower["h"]))
    if not (0 <= left < right <= w and 0 <= top < stop <= h):
        return None
    band = gray[top:stop, left:right]
    mask = (band < 155).astype("uint8")
    rules = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, max(8, round(.45 * band.shape[1]))), np.uint8))
    bars = [(x, y, width, height) for x, y, width, height, _ in
            cv2.connectedComponentsWithStats(rules)[2][1:]
            if .25 * len(band) < y < .68 * len(band) and height <= 4 and width >= .60 * band.shape[1]
            and x < .5 * band.shape[1] < x + width]
    if len(bars) != 1:
        return None
    _, y, _, thickness = bars[0]
    raw_upper = normalize(upper["text"])
    numerator = read_digits(band[:max(0, y - 1)], corroboration=raw_upper)
    denominator = read_digits(band[y + thickness + 2:])
    if numerator and denominator and int(denominator):
        return f"{numerator}/{denominator}", [left, top, right, stop]


def recover_frustum(q, gray, lines):
    if q.get("type") != "choice" or q.get("multiple"):
        return q
    band = next((line for line in lines if "正三棱台" in line["text"] and "体积为" in line["text"]), None)
    if band is None or len(band.get("items", ())) != 3:
        return q
    intro, numerator, dimensions = band["items"]
    tail = re.fullmatch(r",AB=(\d+),A_?1B_?1=(\d+),则AA'与平", normalize(dimensions["text"]))
    lead = re.fullmatch(r"\d{1,2}\.已知正三棱台ABC[-一]A'B'C'的体积为", normalize(intro["text"]))
    if not lead or not tail or not re.fullmatch(r"\d{1,4}", normalize(numerator["text"])):
        return q
    items = [item for line in lines if line is not band for item in line.get("items", ())]
    volume_hits = [result for item in items if (result := fraction(gray, numerator, item))]
    if len(volume_hits) != 1 or not any(normalize(line["text"]) == "面ABC所成角的正切值为" for line in lines):
        return q
    option_rows = [line for line in lines if re.match(r"A[.．]", line["text"]) and len(line.get("items", ())) >= 4]
    if len(option_rows) != 1:
        return q
    option_row = option_rows[0]
    tokens = option_row["items"]
    leaders = [(index, match.group(1), match.group(2)) for index, token in enumerate(tokens)
               if (match := re.fullmatch(r"([A-D])\.?(\d{0,4})", normalize(token["text"])))]
    if [label for _, label, _ in leaders] != list("ABCD"):
        return q
    values, boxes = [], [volume_hits[0][1]]
    for pos, (index, label, number) in enumerate(leaders):
        stop = leaders[pos + 1][0] if pos + 1 < len(leaders) else len(tokens)
        payload = tokens[index + 1:stop]
        if number and not payload:
            # The OCR explicitly read the inline option. A bare letter
            # requires the independent evidence of a printed stacked fraction.
            values.append((label, number))
        elif not number and len(payload) == 2:
            result = fraction(gray, *sorted(payload, key=lambda item: item["y"]))
            if not result:
                return q
            value, box = result
            values.append((label, value))
            boxes.append(box)
        else:
            return q
    a, b = tail.groups()
    volume = volume_hits[0][0]
    stem = f"已知正三棱台ABC-A'B'C'的体积为{volume},AB={a},A1B1={b},则AA'与平面ABC所成角的正切值为"
    return dict(q, stem=stem, options=values,
                printRecovery=dict(method="分数线与纵向数字二阈值复读", boxes=boxes))


def recover(q, gray, page):
    if q.get("hold") or gray is None or gray.ndim != 2 or len(q.get("parts", ())) != 1:
        return q
    part = q["parts"][0]
    if part.get("page") != page.get("number"):
        return q
    lines = [line for line in page.get("lines", ()) if part["top"] <= line["y"] < part["bottom"]]
    if "正三棱台" in q.get("stem", ""):
        return recover_frustum(q, gray, lines)
    return q
