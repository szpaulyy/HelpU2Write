"""Build a small browser-side style index from the installed writer prototypes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import cv2
import numpy as np
from online_ink import raster


PROJECT = Path(__file__).resolve().parents[1]
WRITERS = PROJECT.parent / 'fontlab' / 'writers'
SAMPLES = {
    'C': '中解设故若已知求得试题正确的是选项原因下列方程公式分数等于证明显然计算结果当时因为所以横纵上下左右函数定理个物化生',
    'N': '023456789ABDGHKLMNOPQRUVWXYabehkmnoprstuvxyz',
}
GROUP = (('修长', '宽扁'), ('左倾', '右倾'), ('细笔', '厚笔'))


def dimensions(image):
    mask = (image >= 86).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = stats[:, cv2.CC_STAT_AREA] >= max(2, stats[1:, -1].max(initial=0) * .012)
    keep[0] = False
    mask = keep[labels].astype(np.uint8)
    left, top, width, height = cv2.boundingRect(mask)
    if min(width, height) < 5:
        return None
    ink = mask[top:top+height, left:left+width]
    rows = np.linspace(1., 0., height)
    mass = ink.sum(axis=1)
    centers = (ink @ np.arange(width)) / np.maximum(1, mass)
    # Estimate the displacement of the stroke centre between the upper and
    # lower parts. Trim outer rows, where accents and ink specks can dominate.
    valid = (rows >= .12) & (rows <= .88) & (mass > 0)
    slope = np.polyfit(rows[valid], centers[valid], 1, w=np.sqrt(mass[valid]))[0] / height
    distance = cv2.distanceTransform(np.pad(ink, 1), cv2.DIST_L2, 5)
    ridge = (distance >= cv2.dilate(distance, np.ones((3, 3), np.uint8))) & (distance > 0)
    stroke = 2 * np.median(distance[ridge]) / np.sqrt(width * height)
    return np.array([np.log(width / height), np.degrees(np.arctan(slope)), stroke])


def scan(directory, family):
    by_writer, by_char, counts = {}, defaultdict(list), {}
    keys = re.compile(f'{family}[0-9]{{4,6}}')
    for file in sorted(directory.glob(f'{family}*.npz')):
        name = file.stem
        if not keys.fullmatch(name) or file.is_symlink():
            continue
        with np.load(file, allow_pickle=False) as data:
            chars = {ch for ch in data.files if len(ch) == 1}
            counts[name] = len(chars)
            metrics = {}
            online = name.startswith('C20') and len(name)==6
            sample_text = '羧羟羰醛酰烃酯肽熵焓钛钴钒锰醚苷酮苯烯炔烷镁铝钠' if online else SAMPLES[family]
            for ch in dict.fromkeys(sample_text):
                if ch not in chars:
                    continue
                a = raster(data[ch]) if online else data[ch]
                if a is None:
                    continue
                value = dimensions(a)
                if value is not None:
                    metrics[ch] = value
                    by_char[ch].append(value)
            by_writer[name] = metrics
    return by_writer, by_char, counts


def index(directory, family):
    writers, glyphs, counts = scan(directory, family)
    # Compare the same character before summarising across each writer. This
    # prevents missing narrow or broad letters from biasing whole profiles.
    reference = {ch: np.median(values, axis=0) for ch, values in glyphs.items()}
    mixed_reference = np.median(list(reference.values()), axis=0)
    measured = {}
    for ident, glyph_map in writers.items():
        if glyph_map:
            measured[ident] = np.median([value-reference[ch] for ch, value in glyph_map.items()], axis=0)
    values = np.array(list(measured.values()))
    median = np.median(values, axis=0)
    spread = np.maximum([.035, 2.0, .009], 1.4826 * np.median(abs(values-median), axis=0))
    result = {}
    for ident in writers:
        delta = measured.get(ident, median)
        # Aspect and stroke use deviation from the family median. Direction is
        # defined relative to the same character's shape across the collection.
        signed = (delta-median) / spread
        signed[1] = delta[1] / spread[1]
        dimension = int(np.argmax(abs(signed)))
        group = GROUP[dimension][int(signed[dimension]>0)] if abs(signed[dimension]) >= .8 else '均衡'
        aspect, _, stroke = mixed_reference + delta
        result[ident] = dict(
            group=group,
            count=counts[ident],
            aspect=round(float(np.exp(aspect)), 3),
            slant=round(float(delta[1]), 1),
            stroke=round(float(stroke), 3),
            measured=len(writers[ident]),
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--writers', type=Path, default=WRITERS)
    parser.add_argument('--output', type=Path, default=PROJECT/'writer_catalog.js')
    options = parser.parse_args()
    cv2.setNumThreads(1)
    combined = {}
    for family in SAMPLES:
        collection = index(options.writers, family)
        print(family, len(collection), dict(Counter(row['group'] for row in collection.values())), flush=True)
        combined.update(collection)
    payload = ',\n'.join(json.dumps(key)+':'+json.dumps(row, ensure_ascii=False, separators=(',', ':'))
                           for key, row in combined.items())
    options.output.write_text('// Generated by engine/catalog_x.py from local writer characteristics.\n'
                              'const writerCatalog={\n'+payload+'\n};\n', encoding='utf-8')


if __name__ == '__main__':
    main()
