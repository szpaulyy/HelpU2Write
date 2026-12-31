"""Local Dragon-STEM adapter with an opt-in public paper route."""
from pathlib import Path
import sys, json, hashlib, re, os
ROOT=Path(__file__).resolve().parents[4]
LAB=ROOT/'data'/'p0-v13'/'fontlab'
sys.path.extend([str(ROOT),str(LAB/'vendor')])
FONT=str(LAB/'DragonPenJason1.ttf')
FALLBACK=str(LAB/'DragonPenYozai.ttf')
_cache={}
def recognize(gray):
    from src.p0_personal_v05.ocr import Detector,rectify
    from src.p0_personal_v03.paddle import PaddleOCR
    import cv2
    key=(gray.shape,hashlib.sha256(gray.tobytes()).hexdigest())
    if key not in _cache:
        rgb=cv2.cvtColor(gray,cv2.COLOR_GRAY2RGB)
        det=Detector().detect(rgb)
        rows=PaddleOCR().recognize([rectify(rgb,line['quad'])[0] for line in det])
        _cache[key]=[(line['quad'],row['text'],row['score']) for line,row in zip(det,rows) if row['text']]
        print(f'[小做题龙] 本地 PP-OCR 检出 {len(_cache[key])} 个文字区域')
    return _cache[key]

def questions(lines):
    """Keep the printed item number and a distinct key for every section."""
    import unicodedata
    section=0
    typ=None
    groups=[]
    active=None
    instructions=False
    for ln in lines or []:
        s=unicodedata.normalize('NFKC',ln['text']).strip()
        if re.match(r'^注意事项[:：]?$',s):
            instructions=True
        if re.match(r'^[、.]\s*(?:单项)?选择题[:：].*小题',s):
            s='一'+s
        if m:=re.match(r'^[一二三四五六七八九十]+[、. ]\s*(单项选择|单选题|选择|填空|计算|解答|判断|证明)',s):
            if instructions:
                groups.clear()
                section=0
                instructions=False
            typ={'单项选择':'choice','单选题':'choice','选择':'choice','判断':'fill','填空':'fill'}.get(m[1],'work')
            if groups:section+=1
            active=None
            continue
        if ln['y']>.965:continue
        if typ=='choice' and ln['x0']<.19 and (not active or len(re.findall(r'[A-D][.、,]', ' '.join(active['texts'])))>=2):
            s=re.sub(r'^(\d{1,2}),(?=[\u4e00-\u9fff])',r'\1.',s)
        # A leading digit can be part of the stem (or OCR for 工). Only
        # accept this ambiguous case in an explicit choice section at the margin.
        numeric=typ=='choice' and ln['x0']<.16 and (not active or len(re.findall(r'[A-D][.、,]', ' '.join(active['texts'])))>=3)
        if m:=re.match(r'^(\d{1,2})[.、)]\s*'+('' if numeric else r'(?!\d)')+r'(.+)',s):
            no=int(m[1])
            if not no:continue
            if active and ln['x0']>active['x0']+.054:
                active['texts'].append(s)
                continue
            active=dict(q=100*section+no,printed=no,section=section,type=typ,y=ln['y'],x0=ln['x0'],texts=[m[2]])
            groups.append(active)
        elif active:
            active['texts'].append(s)
    seen=set()
    for g in groups:
        if g['q'] in seen:raise ValueError('题号重复，请将左右分栏分别裁成单页')
        seen.add(g['q'])
        text=' '.join(g.pop('texts'))
        # Keep in-stem enumeration such as 等位基因B、b. Restrict relaxed
        # option markers to complete, ordered runs with enough punctuation.
        text=re.sub(r'(?<=等位基因)([A-D])、(?=[a-d])',r'\1和',text)
        if g.get('type')=='choice':
            candidate=re.sub(r'(?<!\S)B3\.', 'B.',text)
            candidate=re.sub(r'(?<!\S)(?:D\)|1\))\.', 'D.',candidate)
            candidate=re.sub(r'(?<!\S)([A-D])(?=[\u4e00-\u9fff\d])',r'\1.',candidate)
            if (len(re.findall(r'(?<![A-Za-z])[A-D][.,、]',text))>=2 and
                re.findall(r'(?<![A-Za-z])([A-D])[.,、]',candidate)==list('ABCD')):
                text=candidate
        # Only recover comma-shaped option dots when the full A-D run exists.
        if re.findall(r'(?<![A-Za-z])([A-D])[.、,]',text)==list('ABCD'):
            text=re.sub(r'(?<![A-Za-z])([A-D]),',r'\1.',text)
        opt=re.split(r'(?:\(([A-D])\)|(?<![A-Za-z])([A-D])[.、])',text)
        g['options']=[[opt[i] or opt[i+1],opt[i+2].strip()] for i in range(1,len(opt),3)]
        g['stem']=opt[0].strip()
        if g.get('type')=='choice' and not g['options'] and '选项 ' in g['stem']:
            # A table's first column may be read as symbols rather than
            # letters. Preserve the table for the vision pass; do not invent
            # labels or pass a guessed ordering to the text reviewer.
            title,table=g['stem'].split('选项 ',1)
            if title.strip().endswith(('的是','为')) and len(table)>30:
                g['optionTable']=True
        if g.get('type')=='choice' and g['y']>.84 and not g['options'] and not g.get('optionTable') and not re.search(r'[（(]\s*[）)]',g['stem']):
            g['skip']=True
            g['incomplete']=True
        g['label']=str(g['printed'])
        if g['type']=='choice' and g['stem'].endswith('('):
            g['stem']+=')'
        if g['type']=='fill':
            g['stem']=re.sub('_+', '__', g['stem'])

        if not g['type']:g['type']='choice' if len(g['options'])>=2 else ('work' if re.search('证明|计算|求解|解方程',text) else 'fill')
    return groups

def model_answers(model,qs,image):
    from src.p0_personal_v11.reasoning import _image_part
    import time
    keys=[str(q['q']) for q in qs]
    prompt=('根据原卷图片作答。只回答所列题目，id为内部编号，section从0开始，printed是该大题内小题号。OCR可能有误，以图片为准。'
            '逐题核对印刷题号和选项，先辨明题目问正确还是错误，检查图表、单位与上下标，再选答案。'
            '选择题只填一个选项字母，填空只写结果，计算题写简洁步骤。数学用纯文本，不用LaTeX。条件不全则给空字符串。'
            '返回单个JSON对象，键为id，值为答案字符串，计算题用换行分隔步骤。题目：'+json.dumps([
            dict(id=str(q['q']),section=q.get('section'),printed=q.get('printed'),type=q['type'],stem=q['stem'][:90]) for q in qs],ensure_ascii=False))
    top=min((q.get('y',0) for q in qs),default=0)
    if .18<top<.85 and all(q.get('printed') for q in qs):
        # Preserve the full width (including diagrams) and remove the cover
        # instructions before the model's bounded-resolution resize.
        from PIL import Image
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder, Image.open(image) as page:
            crop=Path(folder)/'visible.png'
            page.crop((0,int(page.height*(top-.055)),page.width,page.height)).save(crop)
            part=_image_part(crop)
    else:
        part=_image_part(image)
    body=dict(model=model.model,messages=[dict(role='user',content=[part,dict(type='text',text=prompt)])],
              temperature=0,seed=42,max_tokens=min(1400,120+len(qs)*55),response_format=dict(type='json_schema',json_schema=dict(name='answers',strict=True,schema=dict(type='object',properties={str(q['q']):(dict(type='string',enum=['A','B','C','D','']) if q['type']=='choice' else dict(type='string')) for q in qs},required=keys,additionalProperties=False))),
              chat_template_kwargs=dict(enable_thinking=False))
    start=time.monotonic()
    data=model.data('/v1/chat/completions',body,timeout=300)
    choice=data['choices'][0]
    results=json.loads(choice['message']['content'])
    if not isinstance(results,dict) or set(results)!=set(keys):raise ValueError('本机模型输出的题号格式不符')
    return {k:str(v).strip() for k,v in results.items() if k in keys and type(v) in (str,float,int)},dict(model=model.model,usage=data.get('usage'),elapsed=time.monotonic()-start,finish=choice.get('finish_reason'))

def whole_problem(q,result):
    """A verified subexpression of noisy OCR is not an answer to a problem."""
    if result.get("status")!="verified" or not result.get("answer"):return False
    check=result.get("verification",{})
    if not check.get('passed'):return False
    if q['type']=='choice':
        return result['answer'].get('choice') in {k for k,_ in q.get('options',[])}
    if check.get('scope')=='题设与选项，不含模型讲解':return True
    return bool(re.fullmatch(r'(?:计算[:：]?)?[\d()+*/.×÷\s\-]{3,80}(?:=)?_*',q['stem']))

def answer(qs,image,ws,manual_only=False):
    import limit_checks,algebra_checks,science_checks,quantity_checks
    local=None
    limits={}
    answers={}
    report=dict(source=hashlib.sha256(image.read_bytes()).hexdigest(),items={},cost=0,font=Path(FONT).name)
    public=os.environ.get('DRAGON_SEND_PUBLIC')=='1' and not manual_only
    report['mode']='public-api' if public else ('manual' if manual_only else 'local')
    prior=ws/'prior.json'
    previous=json.loads(prior.read_text('utf8')) if prior.is_file() else {}
    cache=previous.get('items',{}) if previous.get('source')==report['source'] else {}
    pending=[]
    for q in qs:
        key=str(q['q'])
        check=limit_checks.solve(q) or algebra_checks.solve(q) or science_checks.solve(q) or quantity_checks.solve(q)
        if check:
            limits[key]=check
        manual=str(q.get('revision') or '').strip()
        if manual:
            answers[key]=manual
            report['items'][key]=dict(source='edited')
            continue
        if check and not manual_only and not q.get('skip'):
            answers[key]=check['value']
            report['items'][key]=dict(source='verified-transcript')
            continue
        text=q['stem']+'\n'+'\n'.join(f'{k}. {v}' for k,v in q.get('options',[]))
        signature=hashlib.sha256((q['type']+text).encode()).hexdigest()
        old=cache.get(key,{})
        if not manual_only and old.get('source') in ('public-candidate','local-candidate') and (old.get('source')=='public-candidate') != public:
            old={}
        if old.get('signature')==signature and old.get('answer') and 'revision' not in q:
            answers[key]=old['answer']
            report['items'][key]=dict(old,reused=True)
            continue
        if manual_only or q.get('skip'):continue
        if local is None:
            from src.p0_personal_v13.reasoning import DragonProvider
            local=DragonProvider('symbolic')
        result=local.solve(text.strip(),public=False)
        if not whole_problem(q,result): result={}
        if result.get('status')=='verified' and result.get('answer'):
            answers[key]=str(result['answer']['value'])
            if q['type']=='work':
                answers[key]='\n'.join((step.get('latex') or step['text']) for step in result['steps'])+'\n答：'+answers[key]
            report['items'][key]=dict(source='verified-transcript',verification=result['verification'])
        else:
            pending.append(q)
    if pending and public:
        from public_paper import solve
        print(f'[render] 正在用免费 API 处理公开卷，{len(pending)} 题。',flush=True)
        try:
            predictions,report['inference']=solve(ws/'public-input.png',pending,ws)
        except (ValueError,RuntimeError,OSError) as exc:
            report['error']=type(exc).__name__
            print('[render] '+(str(exc)[:100] if isinstance(exc,ValueError) else '接口未完成，本页可手动校订'))
            predictions={}
        for q in pending:
            key=str(q['q'])
            row=predictions.get(key,{})
            answers[key]=row.get('answer','')
            report['items'][key]=dict(source='public-candidate' if answers[key] else 'unresolved',note=row.get('note',''))
    elif pending:
        print(f'[小做题龙] {len(pending)} 题交给本机视觉模型。首次加载需要一些时间。',flush=True)
        try:
            from src.p0_personal_v11.runtime import serving
            with serving(port=18089,threads=5) as (backend,_,info):
                results,stats=model_answers(backend,pending,image)
                answers.update(results)
                report['inference']=stats
        except Exception as exc:
            print('[小做题龙] 本机模型未返回完整答案：',str(exc)[:200])
            report['error']=type(exc).__name__
        if report.get('inference'):
            # Release 4B before loading the larger local reviewer. A failed
            # optional review cannot invalidate or overwrite the primary pass.
            try:
                import second_reader
                reviews,stats=second_reader.run([q for q in pending if answers.get(str(q['q']))],serving)
                if stats:report['secondRead']=stats
                for k,review in reviews.items():
                    review['agrees']=review['choice']==answers[k] if review['choice'] else None
                    report['items'][k]=dict(source='local-candidate',peerReview=review)
            except Exception as exc:
                report['reviewError']=type(exc).__name__
                print('[小做题龙] 换序复选未完成，首答保留待核。')
    from domain_checks import verify
    rows=[]
    for q in qs:
        key=str(q['q'])
        value=answers.get(key,'').strip()
        if q['type']=='choice':
            m=re.fullmatch(r'[\(（]?([A-Da-d])[）\).]?',value)
            value=m[1].upper() if m else ''
        if not value or value.lower() in ('null','none','?','未知','无法判断','无法确定'):value=''
        row=report['items'].setdefault(key,dict(source='local-candidate' if value else 'unresolved'))
        row['transcriptEdited']=bool(q.get('transcriptEdited'))
        row.pop('crosscheck',None)
        limit=limits.get(key)
        check=(limit or verify(q)) if value else None
        if check:
            agrees=(science_checks.agrees(value,limit) if limit and 'exact' in limit else
                    limit_checks.agrees(value,limit) if limit else value==check['choice'])
            row['crosscheck']=dict(check,agrees=agrees)
        source_text=q['stem']+'\n'+'\n'.join(f'{k}. {v}' for k,v in q.get('options',[]))
        row.update(answer=value,signature=hashlib.sha256((q['type']+source_text).encode()).hexdigest())
        print(f"[小做题龙] Q{key} {row['source']} {value[:40]}")
        rows.append(dict(q=q['q'],answer=value,lines=value.splitlines()))
    (ws/'answers.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    return rows

def label(path):
    from PIL import Image,ImageFont,ImageDraw
    with Image.open(path) as src:im=src.convert('RGB')
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',max(11,round(im.width*.011)))
    draw=ImageDraw.Draw(im)
    text='小做题龙 · AI 练习稿'
    draw.text((im.width-6,im.height-4),text,font=font,fill='#315567',anchor='rb',stroke_width=1,stroke_fill='white')
    im.save(path)

def paper_gray(gray):
    import cv2,numpy as np
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21))
    background=cv2.morphologyEx(gray,cv2.MORPH_CLOSE,kernel)
    return cv2.divide(gray,np.maximum(background,1),scale=255)
