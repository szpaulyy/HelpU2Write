"""Import CASIA POT records locally. Keep pen-up boundaries, never unpack paths."""
from pathlib import Path
import argparse
import re
import struct
import zipfile

import cv2
import numpy as np


def records(data):
    """Yield one GBK character and its unsigned pen coordinates at a time."""
    at = 0
    while at < len(data):
        if len(data)-at < 16:
            raise ValueError("truncated POT header")
        length, code, count = struct.unpack_from('<HIH', data, at)
        if length < 16 or length % 4 or at+length > len(data):
            raise ValueError("invalid POT record size")
        points = np.frombuffer(data, '<u2', (length-8)//2, at+8).reshape(-1, 2)
        at += length
        if not (points[-1] == 65535).all() or code > 65535:
            raise ValueError("invalid POT terminator or character")
        try:
            char = code.to_bytes(2, 'big').rstrip(b'\0').decode('gbk')
        except UnicodeError:
            continue
        if len(char) != 1 or not char.isprintable() or char.isspace() or char in '/\\.':
            continue
        boundaries = points[:-1, 0] == 65535
        if int(boundaries.sum()) != count or np.any(points[:-1, 1][boundaries]):
            continue
        if count and len(points) > count+1:
            yield char, points[:-1]


def raster(points):
    """Render centre lines at double resolution and retain single-point dots."""
    if points.dtype != np.dtype('<u2') or points.ndim != 2 or points.shape[1] != 2:
        return None
    breaks = points[:, 0] == 65535
    if len(points) > 16384 or not len(points) or not breaks[-1] or breaks.all():
        return None
    clean = points[~breaks].astype(np.float32)
    origin = clean.min(axis=0)
    scale = 148 / max(1., float((clean.max(axis=0)-origin).max()))
    xy = np.rint((points.astype(np.float32)-origin)*scale+8).astype(np.int32)
    mask = np.zeros((166,166), np.uint8)
    start = 0
    # Shorter strokes on a dense character need air between the components.
    width = 5 if breaks.sum() >= 10 else 6
    for end in np.flatnonzero(breaks):
        line = xy[start:end]
        start = end+1
        if len(line) == 1:
            cv2.circle(mask, tuple(line[0]), width//2+1, 255, -1, cv2.LINE_AA)
        elif len(line) > 1:
            cv2.polylines(mask, [line], False, 255, width, cv2.LINE_AA)
    small = cv2.resize(mask, (83,83), interpolation=cv2.INTER_AREA)
    x,y,w,h = cv2.boundingRect(small)
    return small[y:y+h,x:x+w] if w*h else None


def save_writer(data, writer, folder):
    if not re.fullmatch(r'[0-9]{3}', writer):
        raise ValueError('unexpected writer id')
    dest = folder/('C20'+writer+'.npz')
    if dest.exists():
        return False
    samples = dict(records(data))
    if len(samples) < 2000:
        raise ValueError('incomplete writer '+writer)
    tmp = dest.with_suffix('.tmp')
    with tmp.open('wb') as fp:
        np.savez(fp, **samples)
    tmp.replace(dest)
    return True


def install(archive, folder):
    folder.mkdir(parents=True, exist_ok=True)
    total = added = 0
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            match = re.fullmatch(r'([0-9]{3})\.pot', entry.filename)
            if not match or entry.file_size > 8_000_000:
                continue
            added += int(save_writer(z.read(entry), match[1], folder))
            total += 1
    if not total:
        raise ValueError('no matching POT writers')
    print(f'{added} new writers, {total} checked')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--writers', type=Path, default=Path(__file__).resolve().parents[2]/'fontlab/writers')
    opt = parser.parse_args()
    install(opt.archive, opt.writers)
