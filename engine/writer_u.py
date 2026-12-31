"""Local writer prototypes. An imported draft can only select an installed ID."""
from writer_index_y import read_index
import re
from math import isfinite
from pathlib import Path
from random import Random
from functools import lru_cache
from PIL import Image
import numpy as np
import cv2
from online_ink import raster
from dragon import LAB
from src.p0_personal_v10.math_engine import axis_composite

ROOT=LAB/'writers'


@lru_cache(maxsize=1)
def _coverage():
    index=Path(__file__).with_name('writer_index_y.json.gz')
    return read_index(index)


@lru_cache(maxsize=4096)
def candidates(key,ch,include_other_groups=False):
    """Prefer samples in the same style group and from the same collection."""
    ids,groups,characters,positions=_coverage()
    if key not in positions:return ()
    home=positions[key]
    kind='C' if '\u3400'<=ch<='\u9fff' else key[:1]
    indexed=characters.get(ch,())
    picked=[]
    for same_group in (True,False):
        if not same_group and not include_other_groups:break
        for same_kind in (True,False):
            if not same_kind and not include_other_groups:break
            picked.extend(ids[i] for i in indexed if i!=home and
                          (groups[i]==groups[home])==same_group and
                          (ids[i].startswith(kind))==same_kind)
    return tuple(picked)


def installed(key):
    return (isinstance(key,str) and re.fullmatch('[CN][0-9]{4,6}',key)
            and (ROOT/(key+'.npz')).is_file() and not (ROOT/(key+'.npz')).is_symlink())

@lru_cache(maxsize=5)
def archive(key):
    if not installed(key):return None
    return np.load(ROOT/(key+'.npz'),allow_pickle=False)

@lru_cache(maxsize=2048)
def prototype(key,ch):
    db=archive(key)
    if db is None or ch not in db.files:return
    a=db[ch]
    if a.dtype==np.dtype('<u2') and key.startswith('C20') and len(key)==6:
        a=raster(a)
        if a is None:return
    if a.ndim!=2 or a.dtype!=np.uint8 or not 1<=min(a.shape)<=max(a.shape)<=1024:return
    # Suppress paper fibres and isolated dots without erasing i/j dots.
    a=np.pad(a,3)
    _,labels,stats,_=cv2.connectedComponentsWithStats((a>57).astype(np.uint8))
    ok=stats[:,4]>=max(2,int(stats[1:,4].max(initial=0)*.012))
    ok[0]=False
    a=np.where(ok[labels],a,0).astype(np.uint8)
    a=cv2.GaussianBlur(a,(3,3),.58)
    a=np.clip((a.astype('float32')-30)*2.9,0,255).astype(np.uint8)
    x,y,w,h=cv2.boundingRect(a)
    if not w*h:return
    return Image.fromarray(a[y:y+h,x:x+w])

def glyph(key,ch,size,beat,order,*,variants=0,fallback=False):
    m=prototype(key,ch)
    if type(variants) in (int,float) and isfinite(variants) and variants>0 and m is not None:
        # Stable across processes and document reloads. Most characters remain
        # in the chosen hand, even with the variation slider at its maximum.
        random=Random(f'{key}/{ch}/{beat:.6f}')
        pool=candidates(key,ch)
        if pool and random.random()<min(100,variants)*.007:
            pick=random.choice(pool)
            alternative=prototype(pick,ch)
            if alternative is not None:
                key,m=pick,alternative
    if m is None and fallback:
        for pick in candidates(key,ch,True):
            alt=prototype(pick,ch)
            if alt is not None:
                key,m=pick,alt
                break
    if m is None:return
    w,h=m.size
    han='一'<=ch<='鿿'
    small=ch in 'aceimnorsuvwxz'
    desc=ch in 'gjpqy'
    mid=ch in '+-=<>'
    if han:
        scale=.87*size/max(w,h)
    elif mid:
        scale=.63*size/max(w,h)
    else:
        scale=min((.54 if small else .74)*size/h,(.94 if ch in 'WMwm' else .78)*size/w)
    drift=(100-order)/100
    dims=(max(1,round(w*scale*(1+.055*drift*np.cos(beat)))),max(1,round(h*scale)))
    sample=m.resize(dims,Image.Resampling.LANCZOS)
    # Some SD19 marker strokes are several times a gel pen's width.
    # Thin broad strokes before composition, protecting their narrow joins.
    if key.startswith('N') and min(dims)>=12:
        a=np.pad(np.asarray(sample),3)
        r=cv2.distanceTransform((a>110).astype(np.uint8),cv2.DIST_L2,5)
        ridge=r[(r>=cv2.dilate(r,np.ones((3,3),np.uint8))) & (r>1)]
        target=max(1.1,size*.033)
        if ridge.size and np.median(ridge)>target+1:
            delta=min(size*.05,(float(np.median(ridge))-target)*.78)
            local=cv2.dilate(r,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
            # Smooth the thinning field as well as the contour. Sharp changes
            # around a join otherwise leave a halo of disconnected spikes.
            amount=cv2.GaussianBlur(np.clip(local-target,0,delta),(0,0),1.25)
            kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
            for _ in range(int(np.ceil(delta))):
                weight=np.minimum(1,amount)
                a=np.rint(a*(1-weight)+cv2.erode(a,kernel)*weight).astype(np.uint8)
                amount-=weight
        # Remove scanner stair-steps at the working resolution before resizing.
        # A soft threshold retains the original pen ends and detached i/j dots.
        a=cv2.GaussianBlur(a,(0,0),min(1.28,max(.52,size*.014)))
        a=np.clip((a.astype(np.float32)-75)*2.55,0,255).astype(np.uint8)
        sample=Image.fromarray(a[3:-3,3:-3])
    if drift:sample=sample.rotate(2.7*drift*np.sin(beat),Image.Resampling.BICUBIC,expand=True)
    tile=Image.new('RGBA',sample.size,(14,14,14,0))
    tile.putalpha(sample)
    baseline=round(sample.height/2+size*(.32 if han else .255)) if han or mid else round(sample.height*(.77 if desc else .97))
    return axis_composite(tile,baseline,ch)
