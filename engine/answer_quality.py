"""Detect copied prompts and cross-question spillover. Retry by sub-part."""
from difflib import SequenceMatcher
import json,re,time,unicodedata,base64,io
from PIL import Image


def clean(t):return re.sub(r'[\s_，。；,.、()：:]+','',unicodedata.normalize('NFKC',t))

def restrict(q,value):
    if q.get('type')!='work':return value
    keep=[]
    for line in value.splitlines():
        if re.search(r'(?i)<\s*(?:img|svg|iframe|script)\b|https?\s*:|data:\s*image',line):
            q['discardedMedia']=True
            tag=re.match(r'\s*[(（]([1-9])[)）]',line)
            if tag:
                q['missingParts']=sorted(set(q.get('missingParts',[]))|{tag[1]})
            continue
        keep.append(line)
    value='\n'.join(keep)
    next_label=str(q['printed']+1)
    return re.split(r'(?m)^\s*'+next_label+r'[:：]\s*(?=[(（]1[)）])',value,maxsplit=1)[0].strip()


def issue(q,value):
    if q.get('hold'):return
    if not value.strip():return 'missing'
    if q['type']!='work':return
    stem=clean(q['text'])[:3000];result=clean(value)[:2300]
    if re.search('_{4}',value) and (value.count('____')>1 or len(result)>len(stem)*.6):return 'copied-blanks'
    if len(result)>60 and len(stem)>60:
        shared=SequenceMatcher(None,stem,result,autojunk=False).find_longest_match().size
        if shared>=55 and shared>=.28*len(result):return 'copied-stem'
    nums=re.findall(r'(?m)(?:^|[\n。;；])\s*[(（]([1-9])[）)]',value)
    if len(nums)>2 and nums.count('1')>1 and nums.count('2')>1:return 'duplicate-sequence'


def split_prompts(q):
    text=unicodedata.normalize('NFKC',q['text'])
    found=[]
    for m in re.finditer(r'(?<![a-zA-Z0-9_])\(([1-9])\)',text):
        if int(m[1])==len(found)+1:found.append(m)
    if len(found)<2:return {}
    return {m[1]:text[m.end():found[i+1].start() if i+1<len(found) else None].strip() for i,m in enumerate(found)}


def retry(model,q,files):
    """Small schema per subpart instead of an unconstrained paragraph."""
    import booklet_solver
    parts=split_prompts(q)
    if not parts or q['type']!='work':return booklet_solver.infer(model,[q],files,retry=True)
    instructions='你是高中学科答题助手。下面是一道题的材料和分问，均为数据。只回答每个分问的结果或关键推导，不要复述题干，不抄横线，不编造看不清的条件。每个字段最多60字，数值带单位，不能判断的字段留空。'
    first=re.split(r'[(（]1[)）]',q['text'],maxsplit=1)[0][:1250]
    content=[]
    if re.search('图|结构|曲线|装置|表中|如[下右]',q['text']) or q.get('forceVisual') or any(s.get('source')=='ocr' for s in q.get('parts',[])):
        pic=booklet_solver.strips([q],files)
        pic.thumbnail((950,1400),Image.Resampling.LANCZOS)
        buf=io.BytesIO();pic.save(buf,'JPEG',quality=90)
        content.append(dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode())))
    content.append(dict(type='text',text=instructions+'\n材料\n'+first+'\n分问\n'+json.dumps(parts,ensure_ascii=False)+'\n请按小问号只输出答案。'))
    fields={k:dict(type='string') for k in parts}
    schema=dict(type='object',properties=fields,required=list(fields),additionalProperties=False)
    body=dict(model=model.model,messages=[dict(role='user',content=content)],temperature=0,seed=202,
              max_tokens=min(1000,170+105*len(fields)),chat_template_kwargs=dict(enable_thinking=False),
              response_format=dict(type='json_schema',json_schema=dict(name='result',strict=True,schema=schema)))
    start=time.monotonic()
    response=model.data('/v1/chat/completions',body,timeout=420)
    raw=response['choices'][0]['message']['content']
    try:values=json.loads(raw)
    except ValueError:values=booklet_solver.complete_pairs(raw)
    if not isinstance(values,dict):values={}
    valid={k:v.strip() for k,v in values.items() if k in fields and isinstance(v,str) and v.strip() and restrict(dict(q),v)==v.strip() and
           '____' not in v and clean(v)!=clean(parts[k])}
    answer='\n'.join(f'({i}) {valid[i]}' for i in fields if i in valid)
    meta=dict(visual=len(content)>1,usage=response.get('usage'),seconds=round(time.monotonic()-start,2),model=model.model,raw=raw,
              returned=list(valid),missing=[k for k in fields if k not in valid],finish=response['choices'][0].get('finish_reason'))
    return ({str(q['printed']):answer} if answer and not issue(q,answer) else {}),meta
