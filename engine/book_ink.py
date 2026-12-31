"""Render local handwritten overlays separately from the original page."""
import json,sys,re,io,base64,random
import ink_s
from PIL import Image,ImageDraw,ImageFont

INK=(14,14,14)
def url(image):
    f=io.BytesIO()
    image.save(f,'PNG')
    return 'data:image/png;base64,'+base64.b64encode(f.getvalue()).decode()
def tile(text,size,seed,style='personal'):
    return ink_s.tile(text,size,INK,seed,style)

def paragraphs(text):
    """Keep multiline LaTeX environments intact when pasted into the editor."""
    group=[]
    depth=0
    for line in text.splitlines():
        group.append(line.strip())
        depth+=len(re.findall(r'\\begin\s*\{',line))-len(re.findall(r'\\end\s*\{',line))
        if depth<=0:
            yield ' '.join(group)
            depth=0
            group=[]
    if group:
        yield ' '.join(group)


def units(text):
    """Wrap prose around an expression without breaking its operators."""
    for part in re.findall(r'[一-鿿，。：；、！？]+|[^一-鿿，。：；、！？]+',text):
        if re.match(r'[一-鿿，。：；、！？]',part):
            yield from part
            continue
        if not re.search(r'[=+*/^²√≥≤<>∈⊥⇌↑↓]',part):
            yield from re.findall(r'[a-zA-Z0-9_.]+|.',part)
            continue
        start=0
        depth=0
        for i,char in enumerate(part):
            if char in '([{（':
                depth+=1
            elif char in ')]}）':
                depth=max(0,depth-1)
            elif not depth and char in ',;':
                yield part[start:i+1]
                start=i+1
        if part[start:]:
            yield part[start:]


def wrap(text):
    for para in paragraphs(text):
        # Keep LaTeX command arguments and environments on their source line.
        # Splitting by character count can turn both fragments into literal text.
        if re.search(r'\\[a-zA-Z]+|\^\{|\_\{|(?<!\\)\$',para):
            if para.strip():
                yield para.strip()
            continue
        line='';weight=0
        for term in units(para.strip()):
            cost=sum(1 if ord(c)>256 else .57 for c in term)
            if weight+cost>35 and line:
                yield line.strip()
                weight=0;line=''
            weight+=cost
            line+=term
        if line.strip():yield line.strip()

def reflow(text,number,style,limit):
    """Measure mixed prose/math and break only between independent clauses."""
    size=round(32*ink_s.control('fontSize',100,75,130)/100)
    for i,para in enumerate(wrap(text)):
        if not para:continue
        seed=number*31+i
        if not re.search(r'\\begin|\\end',para) and re.search(r'[$，。；]',para):
            # Protect separators inside inline expressions and command arguments.
            chunks=[];start=0;depth=0;inline=False
            for j,ch in enumerate(para):
                if ch=='$' and (j==0 or para[j-1]!='\\'):inline=not inline
                if ch in '({[（':depth+=1
                elif ch in ')}]）':depth=max(0,depth-1)
                if ch in '，。；' and depth==0 and not inline:
                    chunks.append(para[start:j+1]);start=j+1
            if start<len(para):chunks.append(para[start:])
            if 1<len(chunks)<=32 and '$$' not in para:
                line='';pending=None
                for chunk in chunks:
                    sample=tile(line+chunk,size,seed,style)
                    if line and pending and sample and sample.width>limit:
                        yield pending
                        seed+=1
                        line=chunk;pending=tile(chunk,size,seed,style)
                    else:
                        line+=chunk;pending=sample
                if pending:yield pending
                continue
        yield tile(para,size,seed,style)

def slot_parts(answer):
    """Semicolons in a formula, or LaTeX spacing commands, are not answer breaks."""
    parts=[]
    start=depth=0
    delimiter=None
    for match in re.finditer(r'\\[^\n]|\$\$?|\r?\n|[;；{}]',answer):
        tok=match[0]
        if delimiter:
            if tok==delimiter:delimiter=None
        elif tok in ('$', '$$', r'\(', r'\['):
            delimiter={r'\(':r'\)', r'\[':r'\]'}.get(tok,tok)
        elif tok=='{':depth+=1
        elif tok=='}':depth=max(0,depth-1)
        elif not depth and tok in (';', '；', '\n', '\r\n'):
            parts.append(answer[start:match.start()].strip())
            start=match.end()
    parts.append(answer[start:].strip())
    return parts


def ink(answer,number,slots,style='personal',room=None):
    if not answer.strip():return []
    pieces=slot_parts(answer)
    hand=random.Random(number*13331+911)
    freedom=1-ink_s.control('order',60,0,100)/100
    if len(pieces)==len(slots) and any(pieces) and all(len(t)<=120 for t in pieces):
        overlays=[]
        for i,(text,s) in enumerate(zip(pieces,slots)):
            if not text:continue
            l,t,r,b=s['box']
            display=re.sub(r'(?<=×10)([-−]\d+)$',r'^{\1}',text)
            im=tile(display,60,number*31+i,style)
            if im is None:break
            aspect=s.get('aspect',1.413)
            if type(aspect) not in (float,int) or not .01<=aspect<=30:aspect=1.413
            bracket=s.get('kind')=='bracket'
            multi=bracket and bool(re.fullmatch(r'[A-Ea-e](?:[\s、,，]*[A-Ea-e]){1,4}',text.strip()))
            if multi:
                # The first stroke belongs beside the opening arc. Let later
                # letters cross the closing arc, constrained by the page edge.
                start=l+min(.055*(r-l),.06*(b-t)*aspect)
                factor=ink_s.control('fontSize',100,75,130)/100
                height=min((b-t)*.99*factor, (1-start)*im.height/(aspect*im.width),
                           b+t,2-b-t)
                width=height*aspect*im.width/im.height
                if height<.004:break
                y=(t+b-height)*.5
                overlays.append(dict(page=s['page'],kind=s['kind'],value=text,
                              box=[start,y,min(1.,start+width),y+height],image=url(im)))
                continue
            ratio=min((r-l)*(.82 if bracket else .91)/im.width,
                      (b-t)*aspect*(.76 if bracket else .93)/im.height)
            ratio*=min(1.06,ink_s.control('fontSize',100,75,130)/100)
            width=im.width*ratio
            height=im.height*ratio/aspect
            if height<.0065:break
            # Use only the free space inside this slot. Cap drift by the ink
            # height so a short answer never wanders down a long blank.
            dx=0 if bracket else min(height*aspect*.23, (r-l-width)*.39)
            dy=0 if bracket else min(height*.10, (b-t-height)*.39)
            x=(l+r-width)*.5+hand.uniform(-dx,dx)*freedom
            y=(t+b-height)*.5+hand.uniform(-dy,dy)*freedom
            overlays.append(dict(page=s['page'],kind=s['kind'],value=text,
                        box=[x,y,x+width,y+height],image=url(im)))
        if len(overlays)==sum(bool(t) for t in pieces):return overlays
    limit=1160
    if isinstance(room,dict):
        try:
            l,_,r,_=room['box']
            limit=min(limit,max(240,int((r-l)*room['size'][0])-20))
        except (KeyError,IndexError,TypeError,ValueError,OverflowError):pass
    lines=list(reflow(answer,number,style,limit))
    lines=[i for i in lines if i is not None]
    if not lines:return []
    for a in lines:a.thumbnail((1160,420),Image.Resampling.LANCZOS)
    # The preview scales the whole bitmap to narrow pages. Avoid shrinking
    # otherwise readable ink merely to fit unused transparent space.
    # A small change of writing angle per line keeps fractions, scripts and
    # chemical bonds together. Expand before layout to preserve every stroke.
    runs=[]
    for line in lines:
        angle=freedom*hand.uniform(-1,1)*min(1.25,550/line.width)
        if abs(angle)>.06 and line.width>80:
            line=line.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        inset=3+round(freedom*hand.uniform(0,14))
        gap=round(15*ink_s.control('lineGap',100,45,220)/100)
        runs.append((line,inset,max(36,line.height)+max(6,gap+round(freedom*hand.uniform(-6,6)))))
    block_width=max(line.width+inset for line,inset,_ in runs)+9
    block=Image.new('RGBA',(block_width,sum(step for _,_,step in runs)))
    y=0
    for line,inset,step in runs:
        block.alpha_composite(line,(inset,y+4))
        y+=step
    return [dict(kind='note',image=url(block),value=answer)]

def render_book(doc,folder):
    import space_p
    folder.mkdir(exist_ok=True,parents=True)
    layout=[]
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',22)
    for q in doc['questions']:
        try:
            q['ink']=space_p.place(ink(q['answer'],q['printed'],q['slots'],q.get('style','personal')),q.get('room'))
        except ink_s.MathError as error:
            q['ink']=[]
            q['inkError']=str(error)
        for mark in q['ink']:
            if mark['kind']=='note':mark['page']=q['endPage']
    for pg in doc['pages']:
        page=pg['number']
        def decode(s):return Image.open(io.BytesIO(base64.b64decode(s.split(',')[1])))
        original=decode(pg['image']).convert('RGB')
        w,h=original.size
        marks=[(q['printed'],m) for q in doc['questions'] for m in q['ink'] if m['page']==page]
        notes=[(n,decode(m['image'])) for n,m in marks if m['kind']=='note']
        for _,im in notes:
            if im.width>w-125:
                im.thumbnail((max(1,w-125),im.height),Image.Resampling.LANCZOS)
        ext=sum(im.height+56 for n,im in notes)+50
        result=Image.new('RGB',(w,h+ext),'#faf9f3')
        result.paste(original)
        draw=ImageDraw.Draw(result)
        draw.text((44,h+7),'小做题龙  ·  AI 练习稿     /     原卷第 '+str(page)+' 页     /     请核对未复算的答案',font=font,fill='#526b6a')
        for number,m in marks:
            if m['kind']=='note':continue
            x,y,r,b=[round(a*z) for a,z in zip(m['box'],(w,h,w,h))]
            im=decode(m['image']).resize((r-x,b-y),Image.Resampling.LANCZOS)
            result.paste(im,(x,y),im)
            layout.append(dict(printed=number,page=page,kind=m['kind'],box=m['box'],text=m['value']))
        y=h+50
        for n,im in notes:
            draw.line((40,y,w-40,y),fill='#ccdad6')
            label=tile(f'{n}.',23,n)
            result.paste(label,(46,y+14),label)
            result.paste(im,(105,y+14),im)
            layout.append(dict(printed=n,page=page,kind='note',y=y+14,width=im.width,height=im.height))
            y+=im.height+56
        result.save(folder/f'{page}.png')
    (folder/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=1),'utf8')
    return layout
def measured_plot(plot):
    schemas={'平衡常数温度表':(3,['温度 K','平衡常数']),'双因素对照表':(4,['光照强度','CO2浓度','净光合速率']),
             '圆盘纸带的累计位移':(1,['纸带加速度 m/s²','圆盘M点向心加速度 m/s²']),
             '测量头主尺和转动尺':(1,['主尺 mm','转动尺估读格数','测量头读数 mm'])}
    if not isinstance(plot,dict) or not isinstance(plot.get('kind'),str) or plot['kind'] not in schemas:return
    count,fields=schemas[plot['kind']]
    data=plot.get('series')
    if not isinstance(data,dict):return
    for key in fields:
        values=data.get(key)
        if not isinstance(values,list) or len(values)!=count or not all(type(v) in (int,float) and abs(v)<1e6 for v in values):return
    series={key:data[key] for key in fields}
    if plot['kind']=='圆盘纸带的累计位移':
        for key,count in [('计数点累计距离 cm',5),('三点纸带计数点横坐标',3),('两段逐差加速度 m/s²',1),('计数点时间间隔 s',1)]:
            vals=data.get(key)
            if isinstance(vals,list) and len(vals)==count and all(type(v) in (int,float) and abs(v)<1e6 for v in vals):
                series[key]=vals
    return dict(kind=plot['kind'],series=series)

def preview_faces(request,pen,style):
    """Render up to four local candidates using a fixed short comparison."""
    samples={'han':'求函数的最大值', 'letters':r'$AB\cdot BC=xy$', 'digits':r'$a_2^5+123=689$'}
    samples['rare']='羟羧醛酯肽熵焓'
    if not isinstance(request,dict):
        return []
    field,keys=request.get('field'),request.get('keys')
    if not isinstance(field,str) or field not in samples or not isinstance(keys,list) or not 1<=len(keys)<=4:
        return []
    if not isinstance(style,str) or (style not in ink_s.STYLES and not ink_s.writer_u.installed(style)):
        style='personal'
    results=[]
    for key in keys:
        if not isinstance(key,str) or not (key in ink_s.STYLES or ink_s.writer_u.installed(key)):
            continue
        if field=='han' and re.fullmatch(r'N\d+',key):
            continue
        token=ink_s.settings.set({**pen,field:key,'glyphVariants':0})
        try:
            im=tile(samples[field],42,6,style)
            if im is not None:
                results.append(dict(key=key,image=url(im)))
        except ink_s.MathError:
            continue
        finally:
            ink_s.settings.reset(token)
    return results


if __name__=='__main__':
    import space_p
    row=json.loads(sys.stdin.buffer.read())
    pen=row['pen'] if isinstance(row.get('pen'),dict) else {}
    ink_s.settings.set(pen)
    style=row.get('style','personal')
    if 'faceCandidates' in row:
        print(json.dumps(dict(candidates=preview_faces(row['faceCandidates'],pen,style)),ensure_ascii=True))
        sys.exit(0)
    ink_error=None
    try:
        if not isinstance(style,str) or (style not in ink_s.STYLES and not ink_s.writer_u.installed(style)):
            raise ink_s.MathError('无效的手写字形')
        result=space_p.place(ink(row['answer'],int(row['printed']),row['slots'],style,row.get('room')),row.get('room'))
    except ink_s.MathError as error:
        result=[]
        ink_error=str(error)
    if 'workText' in row:
        import work_checks
        q=dict(type='work',text=row['workText'],answer=row['answer'])
        measured=measured_plot(row.get('measured'))
        if measured:q['plot']=measured
        scale=row.get('scaleReading')
        if isinstance(scale,list) and len(scale)==2 and all(type(x) in (float,int) and 0<x<1e5 for x in scale):
            q['plot']=dict(kind='直线图反求横坐标',series={'题设长度 cm':[scale[0]],'质量估读 g':[scale[1]]})
        field=row.get('fieldReading')
        if isinstance(field,list) and len(field)==5 and all(type(x) in (float,int) and 1e-9<abs(x)<1e5 for x in field):
            q['plot']=dict(kind='磁场斜线和电流平台',series={'初始磁感应强度 T':field[:1],'第一段末磁感应强度 T':field[1:2],
                '区段边界 s':field[2:4],'第二段电流 A':field[4:5]})
        report=work_checks.check(q)
        result=dict(ink=result,workCheck=report)
    if 'style' in row or row.get('strictInk') or ink_error:
        if isinstance(result,list):
            result=dict(ink=result)
        result['style']=style
        if ink_error:
            result['inkError']=ink_error
    print(json.dumps(result,ensure_ascii=True))

