"""Original pen trajectories for short handwritten answers, laid out by the V11 KaTeX bridge."""
from functools import lru_cache
import atexit, re, math
from PIL import Image,ImageDraw
from pen_paths import PATHS as extra_paths, adjust
from src.p0_personal_v10.math_symbols import PATHS as prior_paths, ALIASES, ARROWS
from src.p0_personal_v11.ink_math import MathEngine
from src.p0_personal_v10.math_engine import Box,axis_composite,row,MathError,rect,scene,tag,dim,text as node_text

# Anchors follow the pen, baseline y=20. Adjacent strokes are lifted, not joined.
P={
 '≥': [[(2,1.8),(7,4.4),(14.5,9.4),(15.3,10.4),(10.1,12.1),(2.1,16.4)],[(1.1,20.5),(6,20),(15.6,19.1)]],
 '>': [[(2,3.4),(7,6),(15.4,10.4),(15.9,11.3),(10.1,13.6),(1.2,18)]],
 '=': [[(1,10),(6,9.6),(14,9.1)],[(1,15),(6.5,14.9),(14.2,14.1)]],
 '+': [[(1,12.3),(6.8,11.8),(14,11.3)],[(8.5,5.3),(7.7,11.5),(7,19)]],
 '-': [[(1,12.2),(6.5,11.8),(13,11.4)]],
 '×': [[(2,6),(7.8,12.8),(13.3,18)],[(14,6),(8,11),(1,18.2)]],
 '∞': [[(8,13),(4.5,9.4),(1,10.4),(.4,15),(3,17.5),(7.4,14.5),(12,9.7),(16,9.7),(17,14),(14.3,17.5),(11,16.5),(7.5,12.7)]],
 'α': [[(11.3,13),(9.2,9.6),(5.2,8.7),(1.8,12.6),(.9,18.4),(4.2,20.1),(8.6,17.6),(14.6,8.3)],[(9.8,11),(11.2,16.7),(13.7,20),(16,18.7)]],
 'π': [[(.4,11),(4,9.7),(12.6,9.2),(16,8)],[(5.2,10),(4,16.6),(1.6,20.4)],[(11.5,10),(10.4,17),(11.3,20),(14.3,19.5)]],
 '0': [[(6,3.5),(2,6),(.9,13),(2,19),(6,20.2),(10,16.4),(11.3,8),(9,3.3),(5.3,4)]],
 '1': [[(1,7.3),(4.9,3.2),(5.4,3.6),(4.6,11.3),(3.4,20.4)]],
 '2': [[(.8,6.8),(3.6,3.2),(8.3,3.2),(10.2,7.1),(6.9,13.3),(.4,19.8),(4.2,19.8),(11.6,19.1)]],
 '3': [[(.6,5),(4,3.7),(10,3.3),(6.4,8),(4.2,10.1),(8.4,10.5),(11,15),(8.2,19.9),(3.2,20.1),(.1,17.2)]],
 '4': [[(7.1,2.6),(.4,13.6),(3.3,14.2),(13.6,13.4)],[(10.6,6.3),(9.2,14),(8.7,20.5)]],
 '5': [[(11,3.6),(3,3.7),(1.8,10.3),(7,9.8),(10.6,13),(9.6,17.8),(5.1,20.6),(.6,18.6)]],
 '6': [[(9,2.3),(4.4,6.6),(1,14.6),(2,19),(6,20),(10.5,17),(10,12.2),(6,11),(1.2,14)]],
 '7': [[(1,4),(5.7,3.8),(12.5,3.3),(8,11),(4.7,20.2)]],
 '8': [[(6.3,10.5),(1.7,6.6),(4.2,3.1),(9.2,3.4),(10.3,6.7),(6.3,10.5),(.9,15.7),(2,19.8),(7,20.1),(10.5,16.9),(9.6,13.5),(5.5,10)]],
 '9': [[(9.5,6),(6.5,3.2),(2.6,4.7),(.4,9.4),(3.2,12),(8,10.8),(10.8,5.1),(9.7,12.1),(6.6,20.4)]],
 'x': [[(.6,10.6),(3,9.2),(5.1,10),(7.6,16.7),(10.1,20),(13.2,18.8)],[(13.9,8.8),(11.5,9.1),(6.6,15.1),(2.8,19.8),(.5,19.6)]],
 'y': [[(2,9.6),(1.5,17.5),(4.6,19),(9.2,15.5),(12.3,9.3),(9.3,21.2),(5.4,27.5),(1.1,27.6),(.1,25.9)]],
 'e': [[(1.4,15.4),(6,14),(10.1,10.7),(7.1,8.3),(2.7,11),(1,16.6),(3.6,20),(8.6,19.5),(11.1,17.8)]],
 'c': [[(10.5,11),(8.6,8.6),(4.5,9.1),(1.3,13.9),(1.6,18.6),(5.5,20.1),(10.1,18.2)]],
 'o': [[(7.7,9.4),(4,9.3),(1,14.2),(1.7,18.8),(5.7,20.2),(9.2,16.6),(10.1,11.8),(7.4,9.2),(5.1,10.3)]],
 's': [[(9.8,10),(7,8.7),(2.6,10),(2.5,12.4),(7.6,15.2),(8.5,18.2),(4,20.4),(.2,19.3)]],
 'i': [[(2.7,9.4),(1.6,15),(1.2,19.5),(3.3,19.6)],[(3.4,4),(3.8,4.8)]],
 'n': [[(2.6,9.5),(1.5,16.3),(.8,20),(4.5,12.7),(9,9.1),(11,11.3),(10,18.9),(12.4,19.4)]],
 'l': [[(4.2,1.3),(2.7,9),(1.4,17.7),(2,20),(4.6,18.7)]],
 'a': [[(9.4,11.9),(7.9,9),(4.2,9.7),(1,14.4),(1.6,19),(5.6,19.7),(9.1,15.4),(11,9.6),(10.2,17.8),(12.7,20)]],
 't': [[(5.5,4),(3,16),(3.8,20),(8.1,19)],[(.3,10),(8.9,9.1)]],
 '(': [[(6.6,1),(2.4,7.1),(1.4,14.1),(2.8,20.6),(5.3,24)]],
 '[': [[(7.1,1),(1.5,1.8),(1,10.5),(.8,23.3),(6.1,23)]],
}
for a,b,w in [('≥','≤',17),('>','<',17),('(',')',8),('[',']',8)]:
    P[b]=[[(w-x,y) for x,y in st] for st in P[a]]
P['−']=P['-']
P.update(extra_paths)
P['→']=[[(1,12.4),(9,11.9),(19,11.6)],[(13,6.8),(19.6,11.4),(13.8,16.2)]]
P['←']=[[(21-x,y) for x,y in s] for s in P['→']]
P['°']=[[(4.4,2.7),(2.1,3.3),(1.2,5.7),(2.3,7.8),(4.8,8),(6.5,6.1),(6.1,3.7),(4.3,2.7)]]
P['!']=[[(3.4,3.6),(2.7,9.6),(2.2,15.1)],[(2,19.2),(1.8,20)]]
P['⇌']=[[(1,9.4),(10,9.1),(22,8.8),(17,5)],[(22,14),(12,14.4),(1,14.6),(5.5,18.5)]]
P['⇒']=[[(1,9.6),(10,9.2),(15,9.1)],[(1,14.6),(7,14.3),(15.1,14)],
        [(12,5),(16.6,8.3),(21,11.5),(17,14.6),(11.8,18.1)]]
P['⇔']=[[(6,9.6),(11,9.2),(16,9)],[(6,14.6),(9,14.4),(16,14)],
        [(14,5.4),(21.5,11.6),(14,18.2)],[(8.2,5.8),(1,12.2),(8.2,18.6)]]

def stroke(draw,pts,width,curvature=.5,phase=0,pressure=0):
    """Cubic interpolation through pen anchors and pressure along arclength."""
    pp=[pts[0],*pts,pts[-1]]
    line=[]
    for a,b,c,d in zip(pp,pp[1:],pp[2:],pp[3:]):
        n=max(3,math.ceil(math.dist(b,c)/1.1))
        for j in range(n):
            t=j/n
            # Blend the rounded path with a straight segment at angular glyphs.
            def position(k):
                straight=b[k]+t*(c[k]-b[k])
                rounded=b[k]+.5*t*(c[k]-a[k]+t*(2*a[k]-5*b[k]+4*c[k]-d[k]+t*(3*(b[k]-c[k])+d[k]-a[k])))
                return (1-2*curvature)*straight+2*curvature*rounded
            line.append((position(0),position(1)))
    line.append(pts[-1])
    for i,(x,y) in enumerate(line):
        f=i/(len(line)-1)
        variation=.071*pressure*math.sin(phase+f*6.8)*math.sin(math.pi*f) if pressure else 0
        r=width*.5*(1+.14*math.sin(f*5-.9)-.29*math.exp(-35*f)-.4*math.exp(-24*(1-f))+variation)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=255)

FRACTION_NUM=.64
FRACTION_GAP=.08
SMALL_DIGIT_WIDTH=.103
FRACTION_WEIGHT=.090
FRACTION_PAD=.105
DENOMINATOR_SCALE=.84
FRACTION_AXIS=.40

SCRIPT_DIGITS={
    '0': [[(6,3.8),(2.7,5.5),(1.2,11),(1.8,17.8),(5,20),(9,17.5),(10.3,11.8),(9.6,5.3),(5.8,3.7)]],
    '1': [[(1,7),(5,3),(4.4,19.6)],[(1.7,20.1),(4.6,19.7),(8.2,19.4)]],
    '2': [[(1,7),(3.7,3.8),(8,3.5),(10.3,6.1),(8,11),(1,19.4),(6.5,18.9),(11.2,19.5)]],
    '3': [[(1,4.6),(6,3.4),(10.3,5),(7.6,9),(4.2,10.6),(9.1,11.7),(11,15.5),(8,19.6),(3.4,19.8),(.5,17.7)]],
    '4': [[(6.5,3.2),(1,12.5),(3,14),(12.6,13.4)],[(9.5,4),(9.2,13),(8.6,19.7)]],
    '5': [[(10.8,4),(3.8,3.6),(2.5,9.2),(2.6,10.5),(6.8,9.5),(10.1,12.9),(9.2,17.3),(5.8,20),(.9,18.9)]],
    '6': [[(9.9,3.1),(6.9,3.8),(3.9,7.4),(1.3,14.1),(2.2,18.9),(5.6,20.1),(9.2,17.5),(10,13.8),(7.9,11.3),(3.3,12)]],
    '7': [[(1,4.1),(11.4,3.6),(8,11),(5.6,20)],[(4,11.3),(9.9,10.6)]],
    '8': [[(8.1,10.2),(3.3,8.8),(2.4,5.7),(6.1,3.5),(9.6,4.9),(9.8,7.1),(6,11),(1.4,15.2),(2,18.9),(6.2,20.2),(10.2,17.7),(9.3,14.2),(5.5,11.3)]],
    '9': [[(9.9,6.2),(6.4,3.5),(2,5.3),(1.2,10.2),(5,12.3),(10,8.1),(9.4,14.5),(5.5,20),(3.1,20.3)]],
}


def trajectory(c,size,base=20,stretch=1,beat=0,flow=0,script=0):
    k=size/25
    kx=k if stretch==1 else k*min(1.5,math.sqrt(stretch))
    left=5*kx
    im=Image.new('L',(round(35*kx),round(37*k*stretch)))
    pen=ImageDraw.Draw(im)
    slant=.042+(.045+.08*flow)*math.sin(beat)
    span=1+(.045+.035*flow)*math.cos(beat*.82)
    # Approved short expression, 28 px digit height. Constrain the fitted
    # proportions to 3. Transfer only a fraction of the pen width to other digits.
    if c=='3':
        span*=.69
        slant-=.055
    elif c.isdigit():
        span*=1.10
    paths=P[c] if c in P else prior_paths[ALIASES.get(c,c)]
    if c in SCRIPT_DIGITS and script and math.sin(beat*1.37) > 1-1.9*script:
        paths=SCRIPT_DIGITS[c]
    if script:
        span*=1+.085*script*math.cos(beat*1.43)
        slant+=.133*script*math.sin(beat*.91)
    for j,points in enumerate(paths):
        path=[]
        for x,y in points:
            x,y=adjust(x,y)
            # Low-frequency pen motion, shared by neighbouring anchors.
            x=x*span+slant*(16-y)+.21*math.sin(beat+.29*y)
            y=y+(.032+.028*flow)*math.sin(beat+j)*(x-7)+.072*math.cos(beat+.24*x)
            path.append((left+x*kx,(y+4)*k*stretch))
        if c=='3':
            thickness=.077
        elif c.isdigit() and size<=76:
            thickness=SMALL_DIGIT_WIDTH
        else:
            thickness=.072 if c.isdigit() else .058
        stroke(pen,path,size*(thickness+(.004+.004*flow+.005*script)*math.sin(beat+1.8*j))*(1.28 if c in '.,:·⋅' else 1),
               phase=beat+j*1.7,pressure=flow)
    box=im.getbbox()
    ink=Image.new('RGBA',im.size,(21,21,24,0));ink.putalpha(im)
    return axis_composite(ink.crop(box),round((base+4+.43*math.sin(beat*.63))*k*stretch)-box[1],c)

class HandMath(MathEngine):
    beat=0
    flow=0
    def row_parts(self,parts,size,display):
        placed=super().row_parts(parts,size,display)
        if len(placed)!=len(parts):return placed
        for i,part in enumerate(parts[:-1]):
            if tag(part)!='mo' or node_text(part)!='−' or tag(parts[i+1])!='mn':continue
            if i and node_text(parts[i-1]) not in {'(', '[', '{', '=', ',', '<', '>', '≤', '≥', '≈'}:continue
            # Short unary sign. Use the digit's baseline, independent of the
            # variable-sized fences and scripts elsewhere on this line.
            digit=placed[i+1][0]
            dh=.74*size
            phase=self.beat+i
            width=max(4,round(dh*(.417+.01*math.sin(phase))))
            depth=max(1,round(.117*dh))
            mask=Image.new('L',(width,2*depth+3))
            center=depth+1
            slope=-.026+.009*math.cos(phase)
            stroke(ImageDraw.Draw(mask),[(depth*.39,center-slope*width/2),
                   (.5*width,center+.04*depth),(width-1-depth*.39,center+slope*width/2)],depth)
            ink=Image.new('RGBA',mask.size,(21,21,24,0))
            ink.putalpha(mask)
            sign=axis_composite(ink,center+round(.394*dh),'−')
            placed[i]=(sign,placed[i][1])
            placed[i+1]=(digit,max(1,round(.325*dh)))
        return placed
    def glyph(self,char,size,wide=0):
        if char in ARROWS and (char not in P or wide):
            self.beat+=1.8
            long=char in '⟵⟶⟷⟸⟹⟺'
            return self.arrow(char,max(wide,round(size*(1.25 if long else .81))),size)
        if char in P or ALIASES.get(char,char) in prior_paths:
            self.beat+=1.8
            # Keep digits and variables close to the selected hand, and give
            # independent strokes such as integrals and relation signs more motion.
            return trajectory(char,size,beat=self.beat,flow=self.flow*(.32 if char.isalnum() else 1))
        return super().glyph(char,size,wide)
    def roman(self,literal,size):
        if not any(c in P for c in literal):return super().roman(literal,size)
        return row([(self.glyph(c,size) if c in P else super(HandMath,self).roman(c,size),0) for c in literal],max(2,round(size*.08)))
    def frame(self,char,height,size,baseline):
        if char not in '()[]{}|∣‖∥⟨⟩⌊⌋⌈⌉':
            return MathEngine.frame(char,height,size,baseline)
        self.beat+=1.8
        # A glyph's ink covers less than one em. Place the fence in the
        # measured row bounds, keeping pressure independent of its height.
        paths=P.get(char) or prior_paths[char]
        points=[(x,y) for path in paths for x,y in path]
        left,top=min(x for x,y in points),min(y for x,y in points)
        right,bottom=max(x for x,y in points),max(y for x,y in points)
        width=max(4,round((right-left)*size/25+size*.18))
        pad=max(2,round(size*.047))
        if char in '‖∥':
            width=max(2*pad+4,round(size*.23))
        span=max(1,width-1-2*pad)
        slant=(.042+.042*self.flow)*size*math.sin(self.beat)
        alpha=Image.new('L',(width,height))
        draw=ImageDraw.Draw(alpha)
        for path in paths:
            anchors=[]
            for x,y in path:
                u=(y-top)/(bottom-top)
                v=(x-left)/max(1,right-left)
                wobble=self.flow*.012*size*math.sin(self.beat+u*math.tau)*math.sin(math.pi*u)
                at=max(1.5,min(width-2.5,pad+v*span+slant*(.5-u)+wobble))
                anchors.append((at,pad+u*max(1,height-1-2*pad)))
            angular=char in '[]⟨⟩⌊⌋⌈⌉'
            stroke(draw,anchors,max(1.,size*.055),curvature=.03 if angular else .5)
        ink=Image.new('RGBA',alpha.size,(21,21,24,0))
        ink.putalpha(alpha)
        return Box(ink,baseline,({"type":"fence","symbol":char,"boxes":{"fence":[0,0,width,height]}},),
                   frozenset({char}))
    def arrow(self,char,width,size):
        left,right,kind=ARROWS[char]
        height=max(8,round(.34*size))
        pad=max(2,round(size*.037))
        lo,hi=pad,width-1-pad
        center=(height-1)/2
        reach=min(size*.21,width*.27)
        spread=max(2,center-pad)
        drift=min(spread*.36,size*(.012+.027*self.flow))*math.sin(self.beat)
        bow=min(spread*.25,size*.026)*self.flow*math.cos(self.beat)
        alpha=Image.new('L',(width,height))
        draw=ImageDraw.Draw(alpha)
        weight=max(1.,size*.042)

        def shaft(level,start=lo,end=hi):
            stroke(draw,[(start,level+drift),((start+end)*.5,level+bow),
                        (end,level-drift)],weight,phase=self.beat,pressure=self.flow)

        def head(tip,direction,level,upper=True,lower=True):
            x=tip-direction*reach
            wing=reach*.24*self.flow*math.cos(self.beat)
            points=([(x-direction*wing,max(pad*.7,level-spread*.88))] if upper else [])+[(tip,level)]
            if lower:points.append((x+direction*(reach*.09+wing),min(height-1-pad*.7,level+spread*.78)))
            stroke(draw,points,weight,curvature=.10,phase=self.beat,pressure=self.flow)

        if kind in ('harpoon','reverse-harpoon','parallel'):
            upper_right=kind!='reverse-harpoon' and char!='⇆'
            for upper in (True,False):
                direction=1 if upper==upper_right else -1
                level=center+(-1 if upper else 1)*spread*.47
                shaft(level)
                if kind=='parallel':
                    half=spread*.49
                    tip=hi if direction>0 else lo
                    x=tip-direction*reach*.67
                    stroke(draw,[(x,level-half),(tip,level),(x,level+half)],weight)
                else:
                    head(hi if direction>0 else lo,direction,level,upper,not upper)
        elif kind=='double':
            start=lo+reach*.46 if left else lo
            end=hi-reach*.46 if right else hi
            shaft(center-spread*.36,start,end)
            shaft(center+spread*.36,start,end)
            if left:head(lo,-1,center)
            if right:head(hi,1,center)
        else:
            shaft(center)
            if left:head(lo,-1,center+drift)
            if right:head(hi,1,center-drift)
            if kind=='mapsto':
                stroke(draw,[(lo+1,center-spread*.67),(lo,center+spread*.67)],weight)
        ink=Image.new('RGBA',alpha.size,(21,21,24,0))
        ink.putalpha(alpha)
        return axis_composite(ink,round(center+.25*size),char)
    def limits(self,node_type,parts,size,display,attributes):
        symbol=node_text(parts[0])
        if (tag(parts[0])!='mo' or symbol not in ARROWS or
                not parts[0].get('minsize')):
            return super().limits(node_type,parts,size,display,attributes)
        # KaTeX marks annotated arrows with a minimum width. Measure their
        # labels first so a long Chinese condition stays over the full shaft.
        small=max(8,round(size*.63))
        over=self.node(parts[-1],small,False) if node_type in ('mover','munderover') else None
        under=self.node(parts[1],small,False) if node_type in ('munder','munderover') else None
        width=max(min(10*size,dim(parts[0].get('minsize'),size)),
                  round(size*.81),*(b.w for b in (over,under) if b))
        base=self.glyph(symbol,size,width)
        gap=max(2,round(size*.08))
        y=over.h+gap if over else 0
        bottom=y+base.h
        pieces=[(base,0,y)]
        boxes={'base':rect(base,0,y)}
        for name,box,top in (('over',over,0),('under',under,bottom+gap)):
            if box:
                x=(width-box.w)//2
                pieces.append((box,x,top))
                boxes[name]=rect(box,x,top)
        height=bottom+(gap+under.h if under else 0)
        return scene(width,height,y+base.baseline,pieces,record={'type':'limits','boxes':boxes})
    def accent(self,mark,size,width):
        mark={'⟶':'→','⟵':'←','⃗':'→'}.get(mark,mark)
        if mark not in ('→','←','↔','⟷') or width<9:
            return super().accent(mark,size,width)
        height=max(7,round(.21*size))
        mask=Image.new('L',(width,height))
        draw=ImageDraw.Draw(mask)
        self.beat+=.83
        pad=max(2,round(size*.038))
        tip=width-pad
        center=height*.51
        reach=min(width*.34,size*.15)
        weight=max(1.,size*.035)
        drift=height*.14*self.flow*math.sin(self.beat)
        bow=height*.10*self.flow*math.cos(self.beat)
        stroke(draw,[(pad,center+.6-drift),(width*.47,center+bow),(tip,center+drift)],
               weight,phase=self.beat,pressure=self.flow)
        stroke(draw,[(tip-reach,height*.18),(tip,center+drift),(tip-reach*.86,height*.8)],
               weight,curvature=.12)
        if mark in ('↔','⟷'):
            stroke(draw,[(pad+reach,height*.18),(pad,center+.6-drift),(pad+reach*.86,height*.8)],
                   weight,curvature=.12)
        if mark=='←':
            mask=mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        tile=Image.new('RGBA',mask.size,(21,21,24,0))
        tile.putalpha(mask)
        return Box(tile,0)
    def han_glyph(self,char,size):
        # Use the same local CJK outline for text inside TeX and inline prose.
        import api,dragon
        image=api.text_layer(char,.83*size,dragon.FONT,0,(21,21,24),
                             thicken=0,seed=round(self.beat),profile={'weight':1.0})
        bounds=image.getbbox()
        if bounds:
            return axis_composite(image.crop(bounds),min(bounds[3]-bounds[1],round(.85*size)),char)
        return super().han_glyph(char,size)
    def radical(self,parts,size,display,indexed):
        body=(self.node(parts[0],size,display) if indexed else
              row(self.row_parts(parts,size,display),max(1,size//40)))
        index=self.node(parts[1],max(8,round(.47*size)),False) if indexed else None
        offset=max(9,round(.51*size),index.w+4 if index else 0)
        top=max(6,round(.19*size),index.h//2+3 if index else 0)
        w=offset+body.w+max(4,round(.095*size))
        h=top+body.h+max(4,round(.09*size))
        pieces=[(body,offset,top)]
        y=max(2,round(.06*size))
        boxes=dict(radicand=rect(body,offset,top),cover=[offset-2,0,w,2*y+1])
        if index:
            pieces.append((index,0,0))
            boxes['index']=rect(index,0,0)
        b=scene(w,h,top+body.baseline,pieces,record=dict(type='root',boxes=boxes))
        a=b.ink.getchannel('A')
        draw=ImageDraw.Draw(a)
        x=offset-2
        depth=h-y
        hook=max(top+2,depth-.22*size)
        self.beat+=1.31
        # Draw the hook and overbar in one pass, preserving the join.
        phase=self.beat
        swing=min(size*.043*self.flow, (top-y)/2.8)
        rise=min(size*(.021+.04*self.flow),body.w*.04)*math.sin(phase)
        entry=.023*size*self.flow*math.sin(phase*.87)
        stroke(draw,[(max(2,x-.45*size+entry),hook+entry),(x-.35*size,hook-.025*size),
                     (x-.23*size,depth),(x-.13*size,(depth+y)*.57),(x,y),
                     (x+.21*body.w,max(2,y+swing*math.cos(phase))),
                     (x+.48*body.w,max(2,y+rise*.62)),
                     (x+.77*body.w,max(2,y-swing*math.sin(phase))),
                     (w-3,max(2,y+rise))],max(1.6,.051*size),curvature=.12,
               phase=self.beat,pressure=self.flow)
        b.ink.putalpha(a)
        return b
    def scripts(self,node_type,parts,size,display):
        # Bring ordinary subscripts close to the baseline. Preserve the
        # existing collision handling for stacked or compound annotations.
        if node_type!='msub' or any(tag(e) not in ('mrow','mn','mi','mo') for e in parts[1].iter()):
            return super().scripts(node_type,parts,size,display)
        base=self.node(parts[0],size,display)
        lower=self.node(parts[1],max(8,round(.65*size)),False)
        x=base.w+max(1,size//24)
        shift=round(size*.035*self.flow*math.sin(self.beat))
        y=max(0,base.baseline-min(round(size*.14),lower.h//3)+shift)
        boxes=dict(base=rect(base,0,0),sub=rect(lower,x,y))
        return scene(x+lower.w,max(base.h,y+lower.h,base.baseline+1),base.baseline,
                     [(base,0,0),(lower,x,y)],record=dict(type='scripts',baseline=base.baseline,boxes=boxes))
    def fraction(self,parts,size,display,bar):
        if not bar:return super().fraction(parts,size,display,bar)
        # Give short, single-digit numerators a lighter upper storey.
        compact=tag(parts[0])=='mn' and len(node_text(parts[0]))==1 and size>=58
        n=self.node(parts[0],max(8,round((FRACTION_NUM if compact else .82)*size)),False)
        d=self.node(parts[1],max(8,round(DENOMINATOR_SCALE*size)),False)
        # Keep side clearance for the tapered rule while reducing the
        # vertical space between the rule and adjacent ink.
        side=max(3,round(FRACTION_PAD*size))
        gap=max(3,round(FRACTION_GAP*size))
        w=max(n.w,d.w)+2*side
        y=n.h+gap
        self.beat+=1.19
        # Writers rarely center both rows exactly. Shift each within the
        # reserved side bearing, where the rule still covers the whole term.
        offset=min(side*.51,size*.041)*self.flow
        dx=(w-d.w)//2+round(offset*math.cos(self.beat))
        nx=(w-n.w)//2+round(offset*math.sin(self.beat))
        roof_near_rule=any(item['type']=='root' and item['boxes']['cover'][1]<gap for item in d.geometry)
        extra=max(2,round(size*.055)) if roof_near_rule else 0
        dy=y+gap+1+extra
        b=scene(w,dy+d.h,y+round(FRACTION_AXIS*size),[(n,nx,0),(d,dx,dy)],record=dict(type='fraction',boxes=dict(numerator=rect(n,nx,0),denominator=rect(d,dx,dy),rule=[0,y-1,w,y+1])))
        a=b.ink.getchannel('A')
        amplitude=min((.028+.044*self.flow)*size,w*.018,gap*.65)
        tilt=amplitude*math.sin(self.beat)
        bow=amplitude*.72*math.cos(self.beat)
        weight=max(1.65,size*(.052 if w>=.74*size else .049))
        entry=2+round(min(side*.22,w*.034)*self.flow*(1+math.sin(self.beat*.57)))
        tail=w-3-round(min(side*.22,w*.034)*self.flow*(1+math.cos(self.beat*.63)))
        # Let the bar settle before the pen lifts, inside the reserved gap.
        stroke(ImageDraw.Draw(a),[(entry,y+tilt),(.20*w,y+.72*bow+.21*tilt),
                                   (.56*w,y-.38*bow),(.82*w,y-.28*tilt),
                                   (tail,y-tilt)],weight,
               phase=self.beat,pressure=self.flow)
        b.ink.putalpha(a)
        return b

_UNIT = r'(?:km|cm|mm|μm|nm|mL|kg|mg|mol|mmol|kPa|Pa|kJ|J|Hz|kHz|kV|mV|mA|kΩ|Ω|m|s|min|h|L|g|N|W|V|A|K)'
_UNIT_SUFFIX = re.compile(
    r'(?<=\d)\s+(' + _UNIT + r'(?:[/·]' + _UNIT + r')?(?:\^[+-]?\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+)?)$'
)


_MARKS={'\u0304':'bar','\u0305':'overline','\u0302':'hat','\u0307':'dot','\u0308':'ddot','\u20d7':'vec','\u0303':'tilde'}
_MARKED=re.compile(r'([A-Za-zα-ωΑ-Ω])(['+''.join(_MARKS)+r'])')
def _accented(text):
    return _MARKED.sub(lambda m:'\\'+_MARKS[m[2]]+'{'+m[1]+'}',text)

def _product_fraction(text, atom):
    """Stack a product divided by a single atom or an explicit group."""
    boundaries = '=+-,;，；<>≤≥≠≈±'
    groups = {'(': ')', '[': ']', '{': '}'}
    segments = []
    start = 0
    pending = []
    for index, char in enumerate(text):
        if char in groups:
            pending.append(groups[char])
        elif char in groups.values():
            if not pending or pending.pop() != char:
                return text
        elif not pending and char in boundaries:
            segments.extend((text[start:index], char))
            start = index + 1
    if pending:
        return text
    segments.append(text[start:])
    factor = re.compile(atom)
    separator = re.compile(r'\s*(?:[×·]\s*)?')
    for index in range(0, len(segments), 2):
        segment = segments[index]
        if segment.count('/') != 1:
            continue
        left, right = segment.split('/')
        top, bottom = left.strip(), right.strip()
        if not factor.fullmatch(bottom):
            continue
        position = 0
        count = 0
        while position < len(top):
            item = factor.match(top, position)
            if not item:
                break
            position = item.end()
            count += 1
            if position < len(top):
                position = separator.match(top, position).end()
                if position == len(top):
                    count = 0
        if position != len(top) or count < 2:
            continue
        # A rate such as "9.8 m/s" retains its slash.
        if _UNIT_SUFFIX.search(top+'/'+bottom):
            continue
        if bottom.startswith('(') and bottom.endswith(')'):
            bottom = bottom[1:-1]
        before = left[:len(left)-len(left.lstrip())]
        after = right[len(right.rstrip()):]
        segments[index] = before+r'\frac{'+top+'}{'+bottom+'}'+after
    return ''.join(segments)

def tex(s):
    s=s.strip().strip('$').strip()
    # KaTeX appends an invisible function-application node to a bare
    # operator name. In a subscript this can add a third child to msub.
    # A stand-alone min/max label is upright text, unlike a limit operator.
    s=re.sub(r'([_^])\s*(?:\{\s*\\(min|max|sup|inf)\s*\}|\\(min|max|sup|inf)(?![A-Za-z]))',
             lambda m:m[1]+r'{\mathrm{'+(m[2] or m[3])+'}}',s)
    if (s[:2],s[-2:]) in {(r'\(',r'\)'),(r'\[',r'\]')}:
        s=s[2:-2].strip()
    s=s.replace('>=','≥').replace('<=','≤').replace('−','-')
    s=s.replace('!=','≠').replace('->','→').replace('％','%')
    # With an explicit number-unit space, preserve the slash as part of
    # the unit. Otherwise "9.8 m/s²" looks like a fraction of "9.8 m".
    unit=_UNIT_SUFFIX.search(s)
    if unit and '\\' not in s:
        value=s[:unit.start()]
        symbol,_,power=unit[1].partition('^')
        if not power:
            exponent=re.search(r'[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+$',symbol)
            if exponent:
                power=exponent[0].translate(str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻','0123456789+-'))
                symbol=symbol[:exponent.start()]
        # Put the exponent on the last unit, not on the whole rate.
        units=re.split(r'([/·])',symbol)
        unit_tex=''.join(r'\mathrm{'+part+'}' if i%2==0 else part for i,part in enumerate(units))
        return tex(value)+r'\,'+unit_tex+('^{'+power+'}' if power else '')
    s=re.sub(r'[₀₁₂₃₄₅₆₇₈₉₊₋]+',lambda m:'_{'+m[0].translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉₊₋','0123456789+-'))+'}',s)
    s=re.sub(r'[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+',lambda m:'^{'+m[0].translate(str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻','0123456789+-'))+'}',s)
    if '\\' in s:return _accented(s).replace(r'\geqslant',r'\geq ').replace(r'\leqslant',r'\leq ')
    # In plain input, a set's literal braces must survive TeX grouping.
    s=re.sub(r'(?<![\^_])\{((?:[^{}]|\{[^{}]*\})+)\}',r'\\{\1\\}',s)
    s=re.sub(r'\binf\b','∞',s).replace('*','·').replace('%',r'\%')
    # Group combining marks with their base before assigning radical extent.
    # In particular, √p followed by a combining hat must not become \sqrt{p}̂.
    s=_accented(s)
    marked=r'\\(?:bar|hat|dot|ddot|vec|tilde|overline)\{[a-zA-Zα-ωΑ-Ω]\}'
    s=re.sub(r'√('+marked+r'|\d+(?:\.\d+)?|[a-zA-Zα-ω])',r'\\sqrt{\1}',s)
    s=re.sub(r'(?:sqrt|√)\(((?:[^()]|\([^()]*\))+)\)',r'\\sqrt{\1}',s)
    s=re.sub(r'\^\(([^()]+)\)',r'^{\1}',s)
    s=re.sub(r'\^([+-]?\d+)',r'^{\1}',s)
    # Slash shorthand: one product divided by a grouped expression or single atom.
    def frac(m):
        def unwrap(x):return x[1:-1] if x.startswith('(') and x.endswith(')') else x
        return m[1]+r'\frac{'+unwrap(m[2])+'}{'+unwrap(m[3])+'}'
    power=r'(?:[\^_]\{[^{}]*\})*'
    trig=r'(?:sin|cos|tan)\s+(?:[A-Za-zα-ω]|\([^()]+\))'
    atom=r'(?:'+trig+'|'+marked+r'|\([^()]+\)|\\sqrt\{(?:[^{}]|\{[^{}]*\})+\}|\d+(?:\.\d+)?|[a-zA-Zα-ω])'+power
    if '/' in s:
        s=_product_fraction(s,atom)
    # Never turn 1/x² into (1/x)², nor a partial match of a/b/c into a different expression.
    s=re.sub(r'(^|[+−=,(\[\-<>≥≤±≠])\s*('+atom+r'|[a-zA-Z0-9.π α-ω·]+?)/('+atom+r')(?![\^_/.\dA-Za-zα-ω])',frac,s)
    s=re.sub(r' {2,}',r'\\quad ',s)
    s=re.sub(r'(?<=[a-zA-Z0-9)])\s+(?=(?:ln|sin|cos|tan|log)\b)',r'\\,',s)
    s=re.sub(r'(?<![a-zA-Z])(sin|cos|ln|tan|log)(?![a-zA-Z])',r'\\\1\\,',s)
    if r'\frac' in s and s.count('[')==s.count(']'):
        s=s.replace('[',r'\left[').replace(']',r'\right]')
    if r'\frac' in s and s.count('(')==s.count(')') and s.endswith(')'):
        depth=0
        for i in range(len(s)-1,-1,-1):
            depth+=(s[i]==')')-(s[i]=='(')
            if depth==0:
                if r'\frac' in s[i:]:s=s[:i]+r'\left('+s[i+1:-1]+r'\right)'
                break
    return s

engine=HandMath()
atexit.register(engine.close)
@lru_cache(maxsize=128)
def _master_geometry(text,seed):
    engine.beat=seed%31
    im,baseline,_=engine.render(tex(text),size=90,display=False)
    bounds=im.getbbox()
    if not bounds:
        raise MathError('No visible ink')
    return im.getchannel('A').crop(bounds),baseline-bounds[1]


def master(text,seed):
    return _master_geometry(text,seed)[0]


master.cache_clear=_master_geometry.cache_clear


def _tile(text,size,ink,weight,seed):
    alpha,baseline=_master_geometry(text,seed)
    height=max(2,round(alpha.height*size/90))
    width=max(2,round(alpha.width*size/90))
    alpha=alpha.resize((width,height),Image.Resampling.LANCZOS)
    tile=Image.new('RGBA',(width,height),tuple(ink)+(0,))
    tile.putalpha(alpha.point(lambda p:min(255,round(p*weight))))
    return tile,round(baseline*size/90)

_INLINE_MATH=re.compile(r'(?<!\\)\$(?!\$)([^$\n]+)(?<!\\)\$|\\\((.+?)\\\)')

def _mixed_runs(text):
    """Keep explicit math groups intact inside Chinese prose."""
    start=0
    for match in _INLINE_MATH.finditer(text):
        if match.start()>start:
            yield text[start:match.start()],False
        yield match[1] if match[1] is not None else match[2],True
        start=match.end()
    if start<len(text):yield text[start:],False


def render(text,size,ink,weight=1.,seed=0):
    if not text or len(text)>240:return None
    if re.search('[一-鿿]',text):
        explicit=bool(_INLINE_MATH.search(text))
        if not explicit and not re.search(r'[≥≤=<>+^²√/\\×÷⇌→]',text):return None
        if not explicit and re.search(r'\\(?:text|textrm|textnormal)\s*\{',text):
            # Splitting at Chinese characters would unbalance the text group.
            try:
                tile,_=_tile(text,size,ink,weight,seed)
            except (MathError,FileNotFoundError,ValueError):
                pass
            else:
                return tile
        import api,dragon
        parts=[]
        runs=[]
        for part,formula in _mixed_runs(text):
            if formula:runs.append((part,True))
            else:runs.extend((word,False) for word in re.split('([一-鿿，。：；、！？]+)',part))
        for part,formula in runs:
            part=part.strip()
            if not part:continue
            if not formula and re.match('[一-鿿，。：；、！？]',part):
                # The personal typeface has a smaller ink body than its em.
                tile=api.text_layer(part,.83*size,dragon.FONT,0,ink,thicken=0,seed=seed,profile={'weight':weight})
                bounds=tile.getbbox()
                if not bounds:continue
                tile=tile.crop(bounds)
                baseline=min(tile.height,round(.85*size))
            else:
                try:tile,baseline=_tile(part,size,ink,weight,seed)
                except (MathError,FileNotFoundError,ValueError):return None
            parts.append((tile,baseline))
        if not parts:return None
        gap=max(1,round(.08*size))
        ascent=max(0,*(baseline for _,baseline in parts))
        descent=max(1,*(tile.height-baseline for tile,baseline in parts))
        out=Image.new('RGBA',(sum(tile.width for tile,_ in parts)+gap*(len(parts)-1),ascent+descent))
        x=0
        for tile,baseline in parts:
            out.alpha_composite(tile,(x,ascent-baseline))
            x+=tile.width+gap
        return out
    try:tile,_=_tile(text,size,ink,weight,seed)
    except (MathError,FileNotFoundError,ValueError):return None
    return tile


