"""Build a continuous question stream from ordered pages of one paper."""
import re
import unicodedata
from collections import defaultdict

HEADER=re.compile(r'^(?:[一二三四五六七八九十]+[、.。,]?|第[一二三四五六七八九十]+部分)?\s*(非选择题|单项选择|单选题|多项选择|多选题|不定项选择|选择题|填空题|计算题|解答题|实验题|证明题)')
START=re.compile(r'^\s*(\d{1,2})\s*[.、,)）]\s*(.+)')
def normal(t):
    return unicodedata.normalize('NFKC',t).strip()

def parse(pages):
    """Pages carry number, lines and optional PDF glyphs. Never use a reference key."""
    import theme_r
    pages,passages_r=theme_r.prepare(pages)
    current='choice'
    items=[]
    group=0
    for page in pages:
        n=page['number']
        # Cropped scans may start immediately below the publisher banner.
        # Widen the top only for a plausible continuation of the printed sequence.
        last_no=items[-1]['printed'] if items else 0
        edge=[r['y'] for r in page['lines'] if .015<r['y']<=.046 and r['x0']<.21
              and last_no and re.match(r'^'+str(last_no+1)+r'[.、)]\s*\D',normal(r['text']))]
        edge.extend(r['y'] for r in page['lines'] if .015<r['y']<=.046 and HEADER.match(normal(r['text'])))
        top_limit=max(.01,min(edge)-.013) if edge else .046
        if page.get('photo'):top_limit=0
        rows=[r for r in page['lines'] if top_limit<r['y']<.989 and
              not (r['y']<.14 and re.search(r'锦宏教育|客服微信|微信公众号',r['text'])) and
              not (r['y']>.88 and re.search(r'第.{1,4}[页六].*共',r['text']))]
        bottom_limit=max([.959]+[min(.998,r['y']+.015) for r in rows if r['y']>.943 and
            not re.fullmatch(r'[\d /—-]+',normal(r['text']))])
        anchors=[]
        for pos,r in enumerate(rows):
            text=normal(r['text'])
            if re.fullmatch(r'第[一二三四五]部分',text) and pos+1<len(rows):
                spec=normal(rows[pos+1]['text'])
                if re.match('本部分共[0-9]+[小]?题',spec):
                    text='一、选择题' if '选项' in spec else '二、解答题'
            if re.fullmatch(r'[一二三四五六][、.]未知',text) and current=='multi':
                # Some converted papers substitute an unknown section title.
                # Require a new numbered exercise with subparts or experimental figures.
                lead=''.join(normal(t['text']) for t in rows[pos+1:pos+6])
                if re.search('测量|实验|回答下列|\\(1\\)|填入',lead):text='三、实验题'
            m=HEADER.match(re.sub(r'^[:：][、.]','一、',text))
            if not m and re.match(r'^[一二三四五六七八九十]+[、.]',text):
                m=HEADER.match('一、'+text.split(':',1)[-1])
            if m:
                if n==1 and not group:
                    anchors.clear()
                group+=1
                s=m[1]
                title=text+''.join(normal(t['text']) for t in rows[pos+1:pos+3] if not START.match(normal(t['text'])))
                current=('work' if s.startswith(('非','解','计','实','证')) else
                    'fill' if s.startswith('填') else 'multi' if s.startswith(('多','不定项')) or re.search('多个选项|一项或多|选对但选不全|少选得|有多项符合|一[个项]或[几多][个项]|选对但不全',title) else 'choice')
                anchors.append((r,None))
                continue
            last=next((v['printed'] for _,v in reversed(anchors) if v is not None),items[-1]['printed'] if items else 0)
            m=START.match(text)
            # A stand-alone question number can precede (1) on a separate line.
            if not m and current=='work' and pos+1<len(rows) and re.fullmatch(r'\d{1,2}[.、]',text):
                following=normal(rows[pos+1]['text'])
                if int(text[:-1])==last+1 and re.match(r'^\(1\)',following) and 0<rows[pos+1]['y']-r['y']<.055:
                    m=START.match(text+following)
            if not m and last and re.match(str(last+1)+r'(?=暂无|如图|已知|下列|某|设|\(\d+分\))',text):
                m=START.match(text[:len(str(last+1))]+'.'+text[len(str(last+1)):])
            if not m or r['x0']>(.33 if page.get('source') else .207):continue
            no=int(m[1])
            if not no or (last and (no<=last or no>last+4)):continue
            if re.match(r'^\d+\.\d',text) and no!=last+1:continue
            rec=dict(printed=no,q=no,section=group,kind=current,type='choice' if current=='multi' else current,
                     multiple=current=='multi',y=r['y'],x0=r['x0'],label=str(no),parts=[])
            if page.get('source'):rec['forceVisual']=True
            anchors.append((r,rec))
        def add(q,top,bottom):
            if bottom<=top:return
            content=[r for r in rows if top<=r['y']<bottom]
            native=''.join(g[0] for g in page.get('glyphs',[]) if top<=(g[2]+g[4])/2<bottom)
            q['parts'].append(dict(page=n,top=round(top,5),bottom=round(bottom,5),
                    ocr='\n'.join(r['text'] for r in content),native=native))
        if items:
            end=anchors[0][0]['y']-.012 if anchors else bottom_limit
            leading=[r for r in rows if r['y']<end]
            if leading and (end>.09 or any(re.match(r'^\([2-9]\)',normal(r['text']))for r in leading)) and not all(re.match(r'^(?:第[一二三四五]部分|第\d+页|.{0,12}试卷.{0,6}页)',normal(r['text'])) for r in leading):
                add(items[-1],.045,end)
        for i,(row,q) in enumerate(anchors):
            if q is None:continue
            end=anchors[i+1][0]['y']-.012 if i+1<len(anchors) else bottom_limit
            add(q,max(top_limit-.002,row['y']-.012),end)
            items.append(q)
    passages={}
    for q in items:
        t=[]
        for part in q['parts']:
            native=part['native']
            raw=part['ocr']
            # Embedded Chinese text is generally more reliable than supersampled OCR.
            use_native=len(re.findall('[一-龥]',native))>=max(6,len(re.findall('[一-龥]',raw))*.55)
            part['source']='pdf' if use_native else 'ocr'
            t.append(native if use_native else raw)
        text=re.sub(r'^(?:[A-Za-z]?(?:化学|物理|数学|生物)?(?:试题)?)?第\d+页(?:\(共\d+页\)|共\d+页)', '',normal('\n'.join(t)))
        text=re.sub(r'学科网\(北京\)股份有限公司','',text)
        if q['type']=='work' and sum(len(re.findall(r'_{3,}',s['native'])) for s in q['parts'])>=2 and re.search('测量|测定|实验小组',text) and '实验' in text and not re.search('写出必要|推导|证明|试计算|反应|物质的量',text) and '(3)' not in text:
            q['kind']=q['type']='fill'
        text=re.sub(r'^\s*'+str(q['printed'])+r'\s*[.,、)]\s*','',text)
        q['startPage']=q['parts'][0]['page']
        q['endPage']=q['parts'][-1]['page']
        shared=re.search(r'阅读下列材料[,。]完成(\d{1,2})[~～—至-](\d{1,2})小题[。.]',text)
        if shared and q['printed']<int(shared[1])<=int(shared[2])<=int(shared[1])+10:
            for no in range(int(shared[1]),int(shared[2])+1):
                passages[no]=text[shared.end():].strip()
            text=text[:shared.start()]
        if q['printed'] in passages:q['passage']=passages[q['printed']]
        q['text']=text
        q['options']=[]
        q['stem']=text
        if q['type']=='choice':
            matches=list(re.finditer(r'([A-D])(?:[.、:。]|\s+(?=[一-龥]))',text))
            if [v[1] for v in matches]!=list('ABCD'):
                matches=list(re.finditer(r'([A-D])(?:[.,、:。]|(?<=A)(?=\d)|\s+(?=[一-龥]))',text))
            if [v[1] for v in matches]==list('ABCD'):
                q['stem']=text[:matches[0].start()].strip()
                q['options']=[[v[1],text[v.end():matches[i+1].start() if i<3 else None].strip()] for i,v in enumerate(matches)]
        theme_r.classify(q,passages_r)
        if re.fullmatch(r'(?:\d+[.、]?)?暂无[。. ]*',text):q['hold']='原卷未提供题目'
    return items

def mark_hold(q):
    raw=re.sub(r'\s+','',q.get('text','')+q.get('passage','')+''.join(p.get('ocr','')+p.get('native','') for p in q.get('parts',[])))
    if re.search('质粒|引物|基因工程|基因编辑|基因敲除|表达载体|基因重组技术|微生物.{0,120}(分离|培养|筛选)|培养基|接种环|PCR|基因克隆|病毒.{0,80}(改造|培养|制备|增殖|复制)|细菌.{0,60}(转化|接种|培养)',raw,re.I):
        q['hold']='仅保留题位，不自动生成实验操作答案'
    if re.search('质粒.{0,800}(酶切|重组|转化|PCR)|稀释涂布|单克隆抗体.{0,400}(病毒|制备|细胞融合)|制备.{0,50}单克隆抗体|菌.{0,30}(?:工程改造|进行改造|基因改造|改造后释放)|改造.{0,18}(?:菌株|肠道菌|细菌)',raw):
        q['hold']='仅保留题位，不自动生成实验操作答案'

def grouped(items):
    groups=defaultdict(list)
    for q in items:
        key=(q['startPage'],q['type']=='work')
        groups[key].append(q)
    return list(groups.values())
