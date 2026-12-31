"""Read a single question photo in its own coordinate system."""
import re

import cv2
import numpy as np
from PIL import Image, ImageOps

import booklet


def read_photo(source, work, runtime):
    try:
        with Image.open(source) as image:
            if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 32000000:
                raise ValueError('请选择 3200 万像素以下的 JPEG、PNG 或 WebP 照片')
            image = ImageOps.exif_transpose(image).convert('RGBA')
            page = Image.new('RGB', image.size, 'white')
            page.paste(image, mask=image.getchannel('A'))
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('无法读取原题照片') from exc
    if min(page.size) < 80:
        raise ValueError('照片太小，请重新拍摄')
    # The corrected photo is the shared coordinate plane for OCR and ink.
    page.thumbnail((2800, 2800), Image.Resampling.LANCZOS)
    from photo_x import correct
    correction = correct(page)
    page = correction.page
    target = work / 'page-1.png'
    page.save(target)
    gray = np.asarray(page.convert('L'))
    rows = runtime._ocr_lines(runtime._enhance_gray(gray)) or []
    return [dict(number=1, lines=rows, glyphs=[], deskew=correction.deskew,
                 photoCorrection=correction.metadata())], {1: target}


def questions(rows):
    page = rows[0]
    lines = page['lines']
    if not lines:
        if page.get('photoCorrection',{}).get('glare'):
            raise ValueError('照片有可能遮住题字的反光，请关闭闪光灯或换角度重拍')
        raise ValueError('未识别到题目文字，请对准原题并重新拍摄')
    # A photo may follow a narrow crop, with the first line flush with its top.
    parsed = booklet.parse([dict(page, source={'pdfPage': 1},photo=True)])
    if not parsed:
        first = next((r for r in lines if r['text'].strip()), lines[0])
        heading = booklet.START.match(booklet.normal(first['text']))
        no = int(heading[1]) if heading else 1
        top = max(0, first['y'] - max(.015, first.get('h', .02)))
        text = booklet.normal('\n'.join(r['text'] for r in lines))
        if heading:
            text = re.sub(r'^\s*\d{1,2}\s*[.、,)]\s*', '', text)
        parsed = [dict(printed=no, q=no, label=str(no), startPage=1, endPage=1,
                       y=first['y'], x0=first['x0'], text=text, stem=text,
                       parts=[dict(page=1, top=top, bottom=1., ocr=text, native='', source='ocr')])]
        if not heading:
            parsed[0]['reviewNote'] = '照片未识别到题号，按单题处理，请核对题面'
    for q in parsed:
        text = q['text']
        labels = list(re.finditer(r'(?<![A-Za-z])([A-E])[.、:。．]', text))
        if [m[1] for m in labels] in [list('ABCD'), list('ABCDE')]:
            q['alphabet'] = ''.join(m[1] for m in labels)
            q['options'] = [(m[1],text[m.end():labels[i+1].start() if i+1<len(labels) else None].strip())
                            for i,m in enumerate(labels)]
            q['stem'] = text[:labels[0].start()].strip()
        # A variable at the end of "求 B：" is not an option label.
        multi_part = re.search(r'[(（]1[)）].*[(（]2[)）]', text, re.S)
        choice = (len(q.get('options', [])) >= 2 or
                  len({m[1] for m in labels}) >= 2 and not multi_part or
                  not multi_part and re.search(r'选项|正确的是|错误的是|符合的是', text))
        multiple = q.get('multiple') or bool(re.search('多选|不定项|所有正确选项', text))
        fill = q.get('type') == 'fill' or re.search(r'_{2,}|＿{2,}|填空', text)
        q['type'] = 'choice' if choice else 'fill' if fill else 'work'
        if q['type']!='choice':multiple=False
        q.update(kind='multi' if multiple else q['type'], multiple=bool(multiple),
                 options=q.get('options', []), forceVisual=True)
        if any(c in text for c in '√∫∑^') and text.count('{')!=text.count('}'):
            q['reviewNote']='公式识别有缺漏，请核对文字。使用视觉模型时可勾选原卷裁图。'
        elif len(text.strip()) < 8:
            q['reviewNote'] = '识别文字较少，请检查照片是否清晰、题干是否完整'
    return parsed


def frame(questions, page, path):
    """Find shared image cuts above item numbers, including tall fractions."""
    gray=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
    h,w=gray.shape
    dark=(gray[:,int(w*.015):int(w*.985)]<162).sum(axis=1)
    for i,q in enumerate(questions):
        if not q.get('parts') or not q.get('y'):continue
        y=q['y']
        row=min(page['lines'], key=lambda r:abs(r['y']-y))
        em=max(8,round(row.get('h',.02)*h))
        center=round(y*h)
        lo=max(0,center-round(1.55*em))
        if i:lo=max(lo,round((y+questions[i-1]['y'])*h*.5))
        hi=center-round(.34*em)
        if hi<=lo:continue
        blank=np.flatnonzero(dark[lo:hi]<=max(1,w*.001))
        if blank.size:
            # Closest uninterrupted band of white rows above the question.
            splits=np.flatnonzero(np.diff(blank)>1)
            first=blank[splits[-1]+1] if splits.size else blank[0]
            cut=(lo+(first+blank[-1])*.5)/h
        else:
            cut=max(lo,center-round(.73*em))/h
        q['parts'][0]['top']=round(cut,6)
        if i:questions[i-1]['parts'][-1]['bottom']=round(cut,6)
    if questions:questions[-1]['parts'][-1]['bottom']=1.


def beside_prompt(q,lines,gray):
    """Try the clear space immediately after a prompt above a diagram."""
    h,w=gray.shape
    part=q['parts'][0]
    for row in lines:
        if not part['top']<=row['y']<part['bottom']:continue
        if not re.search(r'(?:(?:正确|错误|不当|符合)的是|(?:期|率|值|度|量|数|比)为)\s*[：:]?$',row['text']):continue
        em=max(12,round(row.get('h',.02)*h))
        mid=round(row['y']*h)
        l=round(row['x1']*w+.52*em)
        r=l+round((2.5 if q.get('multiple') else 1.5)*em)
        t=mid-round(.73*em)
        b=mid+round(.73*em)
        if r>w-3 or t<part['top']*h or b>part['bottom']*h:continue
        if (gray[t-1:b+1,l-2:r+2]<175).any():continue
        return dict(page=part['page'],kind='margin',box=[l/w,t/h,r/w,b/h],aspect=h/w)


def place(questions, path, lines=()):
    """Prefer the detected slots, then use clean space below the local question."""
    gray = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    h, w = gray.shape
    import blanks_v
    blanks_v.refine(questions,gray)
    for q in questions:
        for slot in q['slots']:
            slot['aspect'] = h / w
        if (q['type']=='choice' and not q.get('hold') and lines and len(q['slots'])==1
                and q['slots'][0]['kind']=='margin' and q['slots'][0]['box'][2]<.08):
            larger=beside_prompt(q,lines,gray)
            if larger:q['slots']=[larger]
        if q.get('hold') or q['slots'] or q.get('room'):
            continue
        if q['type']=='choice' and lines:
            slot=beside_prompt(q,lines,gray)
            if slot:
                q['slots']=[slot]
                continue
        part = q['parts'][-1]
        bottom = min(1., part['bottom']+.025 if q is questions[-1] else part['bottom'])
        left, right = round(.05*w), round(.95*w)
        start, end = round(part['top']*h), round(bottom*h)-4
        if end<=start:
            continue
        band = gray[start:end,left:right]
        # Reject faint shadows using relative local contrast, and reject any printed region.
        darkness = cv2.subtract(cv2.GaussianBlur(band, (0, 0), 5), band)
        visible=(darkness>22)&(band<193)
        # Dust and pale diagonal watermarks should not consume the answer area.
        _,ids,stats,_=cv2.connectedComponentsWithStats(visible.astype(np.uint8))
        keep=stats[:,cv2.CC_STAT_AREA]>=max(5,round(w*.009))
        keep[0]=False
        active = np.flatnonzero(keep[ids].any(axis=1))
        if active.size==0:
            continue
        top = start+int(active[-1])+max(8,round(.012*w))
        if end-top<max(16,round(.028*w)):
            continue
        if q['type']=='choice':
            width = max(20,round(.052*w))
            height = min(end-top,width)
            q['slots'] = [dict(page=1,kind='margin',box=[left/w,top/h,(left+width)/w,(top+height)/h],aspect=h/w)]
        else:
            q['room'] = dict(page=1,box=[left/w,top/h,right/w,end/h],size=[w,h])
