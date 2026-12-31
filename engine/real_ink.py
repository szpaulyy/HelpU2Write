"""Optional, locally installed digit and mathematical pen trajectories."""
import dataclasses
import gzip
import json
import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

STORE = Path(__file__).resolve().parents[2] / 'fontlab' / 'trajectories'


@lru_cache(maxsize=2)
def bank(name):
    if name not in ('digits','symbols'):
        return {}
    try:
        with gzip.open(STORE / (name+'.json.gz'), 'rt', encoding='utf8') as f:
            obj = json.load(f)
        return obj if isinstance(obj,dict) else {}
    except (OSError,ValueError,EOFError):
        return {}


def paint(paths, width, height, thickness):
    """Rasterize strokes independently. Do not connect separate pen-downs."""
    mask = np.zeros((height*3,width*3), np.uint8)
    radius = max(1,round(thickness*1.5))
    space = np.array([width*3-2*radius-2,height*3-2*radius-2],np.float32)
    if min(space)<1:
        return None
    for path in paths:
        pts = np.asarray(path,dtype=np.float32)
        if pts.ndim!=2 or pts.shape[1]!=2 or not len(pts) or not np.isfinite(pts).all():
            return None
        pts = np.rint(np.clip(pts,0,1000)*space/1000+radius+1).astype(np.int32)
        if len(pts)==1:
            cv2.circle(mask, tuple(pts[0]), radius, 255,-1,cv2.LINE_AA)
        else:
            cv2.polylines(mask,[pts],False,255,2*radius,cv2.LINE_AA)
    return Image.fromarray(cv2.resize(mask,(width,height),interpolation=cv2.INTER_AREA))


def shape(box, char, key, amount, beat):
    """Fit the pen trace to the original layout, preserving script baselines."""
    if len(char)!=1 or min(box.w,box.h)<5:
        return box
    phase = int(beat*100003+ord(char)*71)
    if char in '0123456789' and isinstance(key,str) and key:
        writers=bank('digits')
        writer=writers.get(key)
        if not writer:
            return box
        pool=writer.get(char)
    elif amount and (math.sin(phase*1.613)+1)*50 < amount:
        pool=bank('symbols').get(char)
    else:
        return box
    if not isinstance(pool,list) or not pool:
        return box
    # Narrow 1s, deep integrals and tiny indices should not inherit a broad nib.
    size=min(max(box.w,box.h)*.081,min(box.w,box.h)*.28)
    try:
        alpha=paint(pool[phase%len(pool)],box.w,box.h,max(1.3,size))
    except (ValueError,TypeError,IndexError):
        return box
    if alpha is None or not alpha.getbbox():
        return box
    result=Image.new('RGBA',alpha.size,(14,14,14,0))
    result.putalpha(alpha)
    return dataclasses.replace(box,ink=result)
