"""Locate printed prompts and option labels for editable handwriting marks."""
import re
import unicodedata


OPTION = re.compile(r'(?<![A-Za-z])([A-E])\s*[.、:。．](?!\d)')
OPTION_NUMBER = re.compile(r'^\s*([A-E])\s*[.、:。．]')
NEGATIVE = re.compile(
    r'不一定正确|不一定成立|不正确|不符合|不成立|不合理|不恰当|不准确|不科学|不可能|'
    r'不属于|不能说明|不能解释|不能推断|不能得出|不能达到|不能实现|不能用来|'
    r'不可行|不可取|(?:有|存在)误|(?:有|存在)错误|错误|说法不当|不当|'
    r'不是|不能|不宜|无关|不包括|不涉及|不相符|不支持')
POSITIVE = re.compile(
    r'一定正确|正确|符合|成立|合理|恰当|准确|科学|可能|属于|能够说明|能说明|'
    r'能够解释|能解释|可行|最(?:大|小|优|好|接近)')
PROMPT_END = re.compile(r'^[的是为项者个\s()（）,，。.:：?？]*$')
QUERY = re.compile(r'下列|以下|哪[个项一者些种]|何者|选出|应选|选择|判断|其中')
QUANTITY = re.compile(
    r'(?:平均数|中位数|众数|方差|标准差|概率|取值范围|最大值|最小值|'
    r'半衰期|周期|频率|加速度|速度|动能|电流|电压|质量之比|比值|距离|'
    r'物质的量|质量分数|浓度|体积|面积|斜率|模长|长度)(?:约为|等于|是|为)$')


def direct_prompt(question, trace, pages):
    """Mark a direct calculation only after the complete option row was located."""
    if trace['polarity']!='unknown' or set(trace['options'])!=set(question.get('alphabet') or 'ABCD'):
        return
    stem=normalized(question.get('stem') or question.get('text','').split('A.')[0])
    # Axis ticks/labels may follow the question in the OCR reading order.
    lines=[re.sub(r'\s+', '',line) for line in stem.splitlines()]
    while len(lines)>1 and re.fullmatch(r'[A-Za-z0-9./天↑↓₀-₉]+',lines[-1]):
        lines.pop()
    stem=''.join(lines)
    if re.search(r'不|无|非|错|误|除外|相反',stem):return
    empty=bool(re.search(r'\(\)',stem))
    stem=stem.rstrip('()。:？?')
    quantity=QUANTITY.search(stem)
    if not (empty or quantity or re.search(r'[=为]$|等于$',stem)):return
    trace['polarity']='options'
    if not quantity:return
    # Match the final printed words, not the same quantity in an earlier line.
    first=min((v['page'],v['box'][1]) for v in trace['options'].values())
    for part in reversed(question['parts']):
        page=pages.get(part['page'],{})
        for row in reversed(page.get('lines',[])):
            if not part['top']<=row['y']<part['bottom'] or (part['page'],row['y'])>=first:continue
            for text,span,_ in sources(row,page.get('glyphs',[])):
                i=text.rfind(quantity[0])
                if i>=0:
                    trace.update(polarity='positive',prompt=location(part['page'],span(i,i+len(quantity[0]))))
                    return


def normalized(value):
    return unicodedata.normalize('NFKC', value)


def location(page, box):
    return {'page': page, 'box': [round(max(0, min(1, v)), 5) for v in box]}


def text_span(item, start, end):
    """Estimate a substring box within one OCR word using relative glyph widths."""
    text = item['text']
    width = [1 if unicodedata.east_asian_width(c) in 'WF' else .55 for c in text]
    total = sum(width)
    x0, x1 = item['x0'], item['x1']
    height = item.get('h', .018)
    return [x0+(x1-x0)*sum(width[:start])/total, item['y']-height/2,
            x0+(x1-x0)*sum(width[:end])/total, item['y']+height/2]


def glyph_span(glyphs, start, end):
    hit = glyphs[start:end]
    return [min(g[1] for g in hit), min(g[2] for g in hit),
            max(g[3] for g in hit), max(g[4] for g in hit)]


def sources(row, glyphs):
    """Yield text and box lookups from OCR regions and native glyphs."""
    for item in row.get('items') or [row]:
        if not item.get('text') or item['x0'] >= item['x1']:
            continue
        if len(normalized(item['text'])) == len(item['text']):
            yield normalized(item['text']), lambda a, b: text_span(item, a, b), 1
        h = max(.006, item.get('h', row.get('h', .016)))
        run = sorted((g for g in glyphs
                      if len(normalized(g[0])) == 1
                      and item['x0']-.004 <= (g[1]+g[3])/2 <= item['x1']+.004
                      and abs(item['y']-(g[2]+g[4])/2) <= .65*h),
                     key=lambda g: g[1])
        if run:
            yield ''.join(normalized(g[0]) for g in run), lambda a, b: glyph_span(run, a, b), 2


def labels(text, span, table=False):
    text = text.strip('\x00')
    seen = {}
    for match in [*OPTION.finditer(text), *filter(None, [OPTION_NUMBER.match(text)])]:
        key = match[1]
        seen[match.start(1)] = (key, span(*match.span(1)))
    if not seen and (re.fullmatch('[A-E]', text) or re.match(r'^([A-E])\1[一-龥]', text)):
        seen[0] = (text[0], span(0, 1))
    if not seen and table and re.fullmatch(r'(?:选项)?[A-E]+', text):
        for offset, key in enumerate(text):
            if key in 'ABCDE':
                seen[offset] = (key, span(offset, offset+1))
    return list(seen.values())


def prompt_matches(text):
    # Prefer an explicit cue over words such as “正确” in background material.
    for regex, polarity in ((NEGATIVE, 'negative'), (POSITIVE, 'positive')):
        for match in regex.finditer(text):
            start, end = match.span()
            if polarity == 'positive' and (text[max(0, start-1):start] in ('不', '非') or
                                            any(m.start() <= start < m.end() for m in NEGATIVE.finditer(text))):
                continue
            tail = text[end:]
            query = bool(QUERY.search(text[max(0, start-20):end+10]))
            ending = bool(PROMPT_END.fullmatch(tail))
            if query or ending and re.search(r'的|是|为|项|[?？()]', tail):
                yield start, end, polarity, (2 if query else 0) + (2 if ending else 0)


def options_in_order(candidates, alphabet):
    groups = {}
    for key, page, row, box, quality in candidates:
        if key not in alphabet:
            continue
        # OCR and PDF coordinates for the same printed letter overlap.
        place = next((place for place in groups if place[:2] == (page, row)
                      and abs(place[2]-box[0]) < .017), (page, row, box[0]))
        if place not in groups or quality > groups[place][2]:
            groups[place] = (key, box, quality)
    ordered = sorted((page, row, x, key, box, quality)
                     for (page, row, x), (key, box, quality) in groups.items())
    # The strongest complete A–D/E sequence handles rows or columns of options.
    best = {}
    for index, (page, row, x, key, box, quality) in enumerate(ordered):
        for n in range(len(alphabet)-1, -1, -1):
            if key != alphabet[n] or n and n-1 not in best:
                continue
            score, first, previous = best[n-1] if n else (0, index, {})
            current = (score+quality, first, {**previous, key: location(page, box)})
            if n not in best or (current[0], current[1]) >= (best[n][0], best[n][1]):
                best[n] = current
    if len(alphabet)-1 in best:
        return best[len(alphabet)-1][2]
    # An incomplete row can still anchor an unambiguous printed label.
    return {key: location(page, box) for page, row, x, key, box, quality in ordered
            if sum(record[3] == key for record in ordered) == 1}


def diagram_labels(row, path, alphabet):
    """Accept short image labels only if the entire row independently reads A–D."""
    items = row.get('items') or []
    if (not path or alphabet != 'ABCD' or len(items) != len(alphabet)
            or any(not re.fullmatch(r'[A-Za-z0-9]{1,2}', item['text']) for item in items)):
        return {}
    import cv2
    import numpy as np
    from plots_r import letter
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        return {}
    h, w = image.shape
    observed = []
    for item in sorted(items, key=lambda t: t['x0']):
        half = item.get('h', row.get('h', .018))*.66
        x0 = max(0, round((item['x0']-.004)*w))
        x1 = min(w, round((item['x1']+.004)*w))
        y0 = max(0, round((item['y']-half)*h))
        y1 = min(h, round((item['y']+half)*h))
        tile = image[y0:y1, x0:x1] < 150
        if tile.size == 0 or tile.sum() < 12:
            return {}
        observed.append((letter(tile), [x0/w,y0/h,x1/w,y1/h]))
    if [key for key, _ in observed] == list(alphabet):
        return dict(observed)
    return {}


def annotate(questions, documents, paths=None):
    """Attach normalized page locations. Ambiguous prompts use unknown polarity."""
    pages = {page['number']: page for page in documents}
    for question in questions:
        if question['type'] != 'choice' or question.get('hold'):
            continue
        options = []
        prompts = []
        visual_rows = []
        for part in question['parts']:
            number = part['page']
            page = pages.get(number, {})
            for row in page.get('lines', []):
                y = row['y']
                if not part['top'] <= y < part['bottom']:
                    continue
                if paths and number in paths:
                    visual_rows.append((number, row))
                table = normalized(row['text']).lstrip().startswith('选项')
                for string, span, confidence in sources(row, page.get('glyphs', [])):
                    found = labels(string, span, table)
                    for key, box in found:
                        options.append((key, number, y, box, confidence+int(len(string)>1)))
                    if not found:
                        prompts.extend((number, y, confidence, score, polarity, span(a,b))
                                       for a,b,polarity,score in prompt_matches(string))
        alphabet = question.get('alphabet') or 'ABCD'
        positions = options_in_order(options, alphabet)
        if len(positions) < len(alphabet):
            for number, row in visual_rows:
                recovered = diagram_labels(row, paths[number], alphabet)
                if recovered:
                    positions = {key: location(number, box) for key, box in recovered.items()}
                    break
        # A clipped dot can make "D.water" look like "D水…". Only repair
        # the final missing label if its column and vertical order agree.
        last=alphabet[-1]
        if set(positions)==set(alphabet[:-1]):
            prev=positions[alphabet[-2]]
            candidates=[]
            for number,row in visual_rows:
                if number!=prev['page']:continue
                for item in row.get('items') or [row]:
                    if not re.match('^'+last+r'[一-龥]{2}',normalized(item.get('text',''))):continue
                    box=text_span(item,0,1)
                    if box[1]<prev['box'][1]-.008:continue
                    if any(pos['page']==number and abs(pos['box'][0]-box[0])<.009 and
                           pos['box'][3]<box[1] for pos in positions.values()):
                        candidates.append(location(number,box))
            if len(candidates)==1:positions[last]=candidates[0]
        trace = {'polarity': 'unknown', 'prompt': None, 'options': positions}
        if prompts:
            first_option = min(((pos['page'], pos['box'][1]) for pos in positions.values()), default=(float('inf'), 1))
            valid = [item for item in prompts if item[:2] < first_option]
            if valid:
                number, y, confidence, score, polarity, box = max(
                    valid, key=lambda item: (item[3], item[0], round(item[1], 4), item[2]))
                trace.update(polarity=polarity, prompt=location(number, box))
        question['trace'] = trace
