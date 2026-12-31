"""Convert editable answer text into local handwriting without system-font fallback."""
import atexit
from functools import lru_cache
import numpy as np
import cv2
from contextvars import ContextVar
settings=ContextVar('pen',default={})

def control(key,default,low,high):
    v=settings.get().get(key,default)
    return min(high,max(low,v)) if type(v) in (int,float) and math.isfinite(v) else default

@lru_cache(maxsize=4096)
def supports(name,char):
    if not name.startswith(('DragonStudy','extra/')):return api._supports(name,char)
    font=api._load_font(str(LAB/name),48)
    mask=font.getmask(char)
    return bool(mask.getbbox()) and bytes(mask)!=bytes(font.getmask(chr(0x10ffff)))

import math
import re

from PIL import Image, ImageDraw

import api
from dragon import LAB
import pen_math
import real_ink
import writer_u
from src.p0_personal_v10.math_engine import MathError, axis_composite, empty, row


STYLES = {
    'peak': ('DragonPenPeak.ttf', .99),
    'study1': ('DragonStudyJason1.ttf', 1.03),
    'study5': ('DragonStudyJason5.ttf', .90),
    'studyP': ('DragonStudyPeak.ttf', 1.07),
    'studyY': ('DragonStudyYozai.ttf', 1.12),
    'personal': ('DragonPenJason1.ttf', 1.00),
    'compact': ('DragonPenJason5.ttf', 0.94),
    'loose': ('DragonPenYozai.ttf', 1.08),
}
_FONTS = tuple(dict.fromkeys([style[0] for style in STYLES.values()] + ['DragonPenPeak.ttf']))
# Local user-installed handwriting fonts only. Never take a path from a draft.
for file in (LAB/'extra').glob('*'):
    if file.suffix.lower() in ('.ttf','.otf') and file.is_file() and not file.is_symlink() and file.resolve().parent==LAB.resolve()/'extra':
        STYLES['local_'+file.name]=('extra/'+file.name,1.)
_CHECK = (
    [(2, 12), (6.5, 17.5), (7.5, 18), (12, 10), (17, 4.5)],
)
_CROSS = (
    [(2, 4), (7, 9), (11.5, 14), (16, 19)],
    [(16, 3), (12, 8), (6, 14.5), (1.5, 20)],
)
_MATH = re.compile(r'[\\^_=√₀-₉⁰-⁹²³¹∫∑∞≥≤⇌]')
_DISPLAY = re.compile(r'(?<!\\)\$\$([^$]+)(?<!\\)\$\$|\\\[(.+?)\\\]')


@lru_cache(maxsize=4096)
def _outline(name, char, size):
    # Compare against the bundled cmap before asking FreeType for a mask.
    # Otherwise an unsupported character silently turns into a .notdef box.
    source = LAB / name
    font = api._load_font(str(source), max(8, size * 2))
    left, top, right, bottom = font.getbbox(char, anchor='ls')
    im = Image.new('L', (max(2, right-left+8), max(2, bottom-top+8)))
    ImageDraw.Draw(im).text((4-left, 4-top), char, font=font, fill=255, anchor='ls')
    bounds = im.getbbox()
    if bounds is None:
        raise MathError(f'没有可用的手写字形「{char}」')
    ink = im.crop(bounds)
    ink = ink.resize(tuple(max(1, round(n/2)) for n in ink.size), Image.Resampling.LANCZOS)
    baseline = min(ink.height, max(0, round((4-top-bounds[1])/2)))
    glyph = Image.new('RGBA', ink.size, (21, 21, 24, 0))
    glyph.putalpha(ink)
    return axis_composite(glyph, baseline, char)


class PaperMath(pen_math.HandMath):
    def __init__(self, style):
        super().__init__()
        self.style = style
        self.script_parent_size = 0
        self.face, self.width = STYLES.get(style, STYLES['personal'])

    def handwritten_outline(self, char, size):
        key='digits' if char.isdigit() else 'letters' if char.isascii() else 'han'
        chosen=settings.get().get(key)
        face,scale=STYLES.get(str(chosen),(self.face,self.width))
        for name in (face, *_FONTS):
            if supports(name, char):
                base = _outline(name, char, size)
                self.beat += 1.73
                if not char.isalnum() or size < 20:
                    return base
                # Vary individual letters without displacing the formula axis.
                t = self.beat + ord(char)*.013
                w, h = base.ink.size
                drift=(100-control('order',60,0,100))/40
                shape = (max(1,round(w*scale*(1+.042*drift*math.sin(t)))),
                         max(1,round(h*(1+.029*drift*math.cos(t*1.7)))))
                sample = base.ink.resize(shape, Image.Resampling.LANCZOS)
                sample = sample.rotate(2.3*drift*math.sin(t*.91),Image.Resampling.BICUBIC,expand=True)
                baseline = round(base.baseline*shape[1]/h+(sample.height-shape[1])/2)
                return axis_composite(sample,baseline,char)
        raise MathError(f'没有可用的手写字形「{char}」')

    def han_glyph(self, char, size):
        return self.handwritten_outline(char, size)

    def roman(self, literal, size):
        return row([(self.glyph(char, size), 0) for char in literal], max(1, round(size*.035*self.tracking())))

    def tracking(self):
        return control('letterGap',100,45,240)/100

    def row_parts(self, parts, size, display):
        pieces=super().row_parts(parts,size,display)
        scale=self.tracking()
        if scale==1:return pieces
        # Change the space between atoms, leaving a fraction, root or exponent
        # as one unit. Never subtract more than the available gap.
        return [(box,max(0,round(gap*scale+size*.034*(scale-1)))) for box,gap in pieces]

    def glyph(self, char, size, wide=0):
        box=self._glyph(char,size,wide)
        pen=settings.get()
        if not wide and (pen.get('penDigits') or pen.get('realSymbols')):
            box=real_ink.shape(box,char,pen.get('penDigits'),
                               control('realSymbols',0,0,100),self.beat)
        script=self.script_motion(char,size,wide)
        if script:
            phase=self.beat*1.31+ord(char)*.47
            height=box.h
            scale=1+.036*script*math.sin(phase)
            resized=box.ink.resize((max(1,round(box.w*scale)),max(1,round(height*scale))),Image.Resampling.LANCZOS)
            tilted=resized.rotate(2.7*script*math.cos(phase),Image.Resampling.BICUBIC,expand=True)
            box=axis_composite(tilted,round(box.baseline*scale+(tilted.height-resized.height)/2),char)
        variation=control('sizeJitter',0,0,13)
        if not variation or wide or not char.isalnum() or size<32:return box
        factor=1+variation*.01*math.sin(1.37*self.beat+ord(char)*.57)
        shape=(max(1,round(box.w*factor)),max(1,round(box.h*factor)))
        return axis_composite(box.ink.resize(shape,Image.Resampling.LANCZOS),
                              round(box.baseline*factor),char)

    def scripts(self,node_type,parts,size,display):
        # The base is emitted at the parent size. Only the smaller descendants
        # inherit the compact handwritten treatment, including nested scripts.
        previous=self.script_parent_size
        self.script_parent_size=max(size,previous)
        try:
            flow=control('scriptFlow',68,0,100)/100
            if flow and node_type in ('msup','msubsup'):
                return self.stacked_script(node_type,parts,size,display,flow)
            return super().scripts(node_type,parts,size,display)
        finally:
            self.script_parent_size=previous

    def stacked_script(self,node_type,parts,size,display,flow):
        base=self.node(parts[0],size,display)
        small=max(8,round(size*.62))
        upper=self.node(parts[-1],small,False)
        lower=self.node(parts[1],small,False) if node_type=='msubsup' else None
        visible=base.ink.getchannel('A').getbbox()
        # KaTeX emits an empty base for prescripts, as in isotope labels.
        baseline=base.baseline if visible else round(size*.73)
        sway=round(size*.027*flow*math.sin(self.beat))
        bearing=max(1,round(size*(.045-.018*flow))) if visible else 0
        x=base.w+bearing if visible else 0
        default_upper=baseline-max(round(size*.42),round(baseline*.63))-upper.h
        attached_upper=baseline-max(round(size*.29),round(baseline*.41))-upper.baseline
        upper_y=round(default_upper+(attached_upper-default_upper)*flow)+sway
        lower_y=max(0,baseline+round(size*(.06-.20*flow))+sway)
        if lower:
            bounds=upper.ink.getchannel('A').getbbox()
            if bounds:
                upper_y=min(upper_y,lower_y-bounds[3]-max(2,round(size*.05)))
        top=min(0,upper_y)
        pieces=[(base,0,-top),(upper,x,upper_y-top)]
        boxes={'base':pen_math.rect(base,0,-top),'sup':pen_math.rect(upper,x,upper_y-top)}
        if lower:
            lower_x=max(base.w,x-sway) if visible else 0
            pieces.append((lower,lower_x,lower_y-top))
            boxes['sub']=pen_math.rect(lower,lower_x,lower_y-top)
        width=max(item.w+left for item,left,_ in pieces)
        height=max(item.h+y for item,_,y in pieces)
        return pen_math.scene(width,max(height,baseline-top+1),baseline-top,pieces,
                              record=dict(type='scripts',baseline=baseline-top,boxes=boxes))

    def radical(self,parts,size,display,indexed):
        if not indexed:
            return super().radical(parts,size,display,indexed)
        previous=self.script_parent_size
        self.script_parent_size=max(size,previous)
        try:
            return super().radical(parts,size,display,indexed)
        finally:
            self.script_parent_size=previous

    def script_motion(self,char,size,wide):
        if not wide and size<=.76*self.script_parent_size and char in '0123456789+−-':
            return control('scriptFlow',68,0,100)/100
        return 0

    def _glyph(self, char, size, wide=0):
        category='digits' if char.isascii() and char.isdigit() else 'letters' if char.isascii() and char.isalpha() else 'han'
        key=settings.get().get(category) or self.style
        rare=settings.get().get('rare')
        if isinstance(rare,str) and rare.startswith('C20') and not wide and '一'<=char<='鿿':
            # The supplementary POT pack should never replace common text.
            if writer_u.prototype(rare,char) is not None:
                key=rare
        if isinstance(key,str) and key[:1] in ('C','N') and not wide and (
                '一'<=char<='鿿' or char.isascii() and char.isalnum() or char in '+-=<>−'):
            self.beat+=1.73
            box=writer_u.glyph(key,'-' if char=='−' else char,size,self.beat,control('order',60,0,100),
                               variants=control('glyphVariants',0,0,100),fallback=True)
            if box is not None:return box
        script=self.script_motion(char,size,wide)
        if script and char in pen_math.P:
            self.beat+=1.8
            return pen_math.trajectory(char,size,beat=self.beat,flow=self.flow*.7,script=script)
        if '一' <= char <= '鿿':
            return self.han_glyph(char, size)
        if char in '✓✔✗✘':
            return self.mark(char, size)
        if '①' <= char <= '⑳':
            return self.circled_number(char, size)
        if char in '，。：；、！？“”‘’《》【】（）、·' or (
            char.isascii() and char.isalnum() and char not in pen_math.P
            and pen_math.ALIASES.get(char, char) not in pen_math.prior_paths
        ):
            return self.handwritten_outline(char, size)
        # Chinese and Latin outlines differ by face. Keep math operators and
        # structural strokes from the pen engine, with only slight changes in
        # proportions when switching styles.
        if (self.style != 'personal' or settings.get().get('digits' if char.isdigit() else 'letters')) and char.isascii() and char.isalnum():
            return self.handwritten_outline(char, size)
        try:
            return super().glyph(char, size, wide)
        except MathError:
            return self.handwritten_outline(char, size)

    def mark(self, char, size):
        mask = Image.new('L', (size, size))
        draw = ImageDraw.Draw(mask)
        for path in (_CHECK if char in '✓✔' else _CROSS):
            pen_math.stroke(draw, [(x*size/22, y*size/22) for x,y in path], max(1, size*.057))
        ink = Image.new('RGBA', mask.size, (21, 21, 24, 0))
        ink.putalpha(mask)
        return axis_composite(ink, round(size*.87), char)

    def circled_number(self, char, size):
        digit = self.roman(str(ord(char)-ord('①')+1), max(8, round(size*.69)))
        width = max(size, digit.w + max(6, round(size*.21)))
        mask = Image.new('L', (width, size))
        points = []
        for i in range(18):
            angle = .55+i*math.tau/16
            radius = .43+.012*math.sin(i*.93 + self.beat)
            points.append((width*(.5+radius*math.cos(angle)),
                           size*(.5+radius*math.sin(angle))))
        pen_math.stroke(ImageDraw.Draw(mask), points, max(1, size*.048))
        ink = Image.new('RGBA', mask.size, (21, 21, 24, 0))
        ink.putalpha(mask)
        bounds = digit.ink.getbbox()
        digits = digit.ink.crop(bounds)
        ink.alpha_composite(digits, ((width-digits.width)//2, (size-digits.height)//2))
        return axis_composite(ink, round(size*.83), char)

    def plain(self, text, size):
        pieces = [
            (empty(max(1, round(size*.24))), 0) if char.isspace() else (self.glyph(char, size), 0)
            for char in text
        ]
        return row(pieces, max(1, round(size*.045*self.width*self.tracking())))


@lru_cache(maxsize=len(STYLES))
def _engine(style):
    if style not in STYLES and not writer_u.installed(style):
        raise MathError('无效的手写字形')
    engine = PaperMath(style)
    atexit.register(engine.close)
    return engine


def _runs(text):
    """Keep explicit formula delimiters and otherwise pass whole equations to KaTeX."""
    start = 0
    for match in _DISPLAY.finditer(text):
        yield from pen_math._mixed_runs(text[start:match.start()])
        yield next(group for group in match.groups() if group is not None), True
        start = match.end()
    yield from pen_math._mixed_runs(text[start:])


def tile(text, size, color, seed, style):
    if not text.strip():
        return None
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]|\\(?:def|href|input|include|html|newcommand)\b', text):
        raise MathError('答文含有不支持的公式命令或控制字符')
    engine = _engine(style)
    engine.beat = (seed * 1.618033989) % 997
    engine.flow = control('mathFlow',65,0,100)/100
    parts = []
    # Render at a larger size so pressures and small scripts remain legible.
    master_size = 90
    for literal, explicit in _runs(text):
        if not literal.strip():
            continue
        if explicit or _MATH.search(literal) or re.search(r'\d\s*/\s*\d|[a-zA-Z]\s*/\s*[a-zA-Z]', literal):
            image, baseline, _ = engine.render(pen_math.tex(literal), size=master_size)
            box = pen_math.Box(image, baseline)
        else:
            box = engine.plain(literal, master_size)
        parts.append((box, 0))
    composed = row(parts, max(1, round(master_size*.065*engine.width*engine.tracking()))).ink
    alpha = composed.getchannel('A')
    if not alpha.getbbox():
        raise MathError('答文没有可见的手写笔迹')
    # Measure local stroke widths at high resolution before downsampling.
    alpha=alpha.crop(alpha.getbbox())
    shear=math.tan(math.radians(control('slant',0,-12,16)))
    if shear:
        extra=math.ceil(abs(shear)*alpha.height)
        alpha=alpha.transform((alpha.width+extra,alpha.height),Image.Transform.AFFINE,
                 (1,shear,-extra if shear>0 else 0,0,1,0),Image.Resampling.BICUBIC)
    a=np.pad(np.asarray(alpha),7)
    binary=(a>125).astype(np.uint8)
    dist=cv2.distanceTransform(binary,cv2.DIST_L2,5)
    # Infer thickness locally so fraction bars do not dominate thin scripts.
    peak=cv2.dilate(dist,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,11)))
    # Thin mathematical bars retain their taper after composition.
    target=2.30+(control('weight',100,70,140)-100)*.028
    delta=np.clip((target-peak)*.61,-1.60,1.28)
    for _ in range(2):
        amount=np.minimum(1,np.abs(delta))
        kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
        edge=np.where(delta>0,cv2.dilate(a,kernel),cv2.erode(a,kernel))
        a=np.rint(a*(1-amount)+edge*amount).astype(np.uint8)
        delta-=np.sign(delta)*amount
    if a.shape[1]>140 and a.size<3000000:
        # Keep roots, bars, and scripts connected as the pen rises and falls.
        yy,xx=np.indices(a.shape,dtype=np.float32)
        drift=(100-control('order',60,0,100))*.010*control('wave',100,0,210)/100
        # Move neighbouring strokes together. Low-frequency motion preserves
        # junctions, fraction bars and the relative position of subscripts.
        phase=(seed*1.618033989)%6.2831853
        yy+=drift*(2.65*np.sin(xx*.017+phase)+.85*np.sin(xx*.045+phase*1.73))
        xx+=drift*(1.45*np.sin(yy*.041+xx*.021+phase)+.55*np.sin(xx*.058-phase))
        a=cv2.remap(a,xx,yy,cv2.INTER_LINEAR)
    # Subpixel smoothing suppresses raster stair steps on long strokes.
    alpha=Image.fromarray(cv2.GaussianBlur(a,(5,5),.68))
    alpha=alpha.crop(alpha.getbbox())
    span=engine.width*control('glyphWidth',100,78,128)/100
    alpha = alpha.resize((max(1,round(alpha.width*size/master_size*span)),max(1,round(alpha.height*size/master_size))), Image.Resampling.LANCZOS)
    color=(14,14,14)
    output = Image.new('RGBA', alpha.size, tuple(color)+(0,))
    output.putalpha(alpha)
    return output
