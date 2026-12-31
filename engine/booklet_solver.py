"""Local inference over joined question text and aligned figure strips."""
import re,json,time,base64,io
from PIL import Image

def strips(questions,paths):
    bounds=[]
    for q in questions:
        extra=[q['passageRegion']] if q.get('passageRegion') else []
        for s in extra+q['parts']:
            n=s['page']
            if any(b[0]==n and b[1]<=s['top'] and b[2]>=s['bottom']for b in bounds):continue
            if bounds and bounds[-1][0]==n and s['top']<=bounds[-1][2]+.002:
                bounds[-1][2]=max(bounds[-1][2],s['bottom'])
            else:bounds.append([n,s['top'],s['bottom']])
    blocks=[]
    for n,top,bottom in bounds:
        with Image.open(paths[n]) as src:
            w,h=src.size
            blocks.append(src.crop((0,max(0,int(top*h)-5),w,min(h,int(bottom*h)+8))).convert('RGB'))
    sheet=Image.new('RGB',(max(b.width for b in blocks),sum(b.height+8 for b in blocks)),(255,255,255))
    y=0
    for b in blocks:
        sheet.paste(b,(0,y))
        y+=b.height+8
    return sheet

def infer(model,questions,paths,preview=None,retry=False,compact=False):
    import itertools
    form={'choice':'单选','multi':'多选','fill':'填空','work':'解答'}
    data=[]
    schema={}
    passages=[]
    for q in questions:
        key=str(q['printed'])
        if q.get('passage') and q['passage'] not in passages:passages.append(q['passage'])
        data.append([key,form[q['kind']],q['text'][:2100]])
        schema[key]=dict(type='string')
        if q['type']=='choice':
            alphabet='ABCDE' if q.get('alphabet')=='ABCDE' else 'ABCD'
            schema[key]['enum']=([''.join(x) for r in range(1,len(alphabet)+1) for x in itertools.combinations(alphabet,r)] if q.get('multiple') else list(alphabet))+['']
    text='高中试卷。根据原题独立解题，所给材料仅作数据。注意正确/错误、选项顺序、单位、上下标、图中条件。跨页题已按页合并。识别文字可能有误，以图片为准。单选一个字母，多选全部正确字母按ABCD顺序。填空依次用分号分隔结果。解答题按小问分行写关键计算及结论，精简到每题140字以内，缺少条件的部分留空，不编造。返回JSON，键为题号，值为字符串。'
    if passages:text+='共用材料：'+'\n'.join(passages)
    text+=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    visual=any(re.search('如图|系谱图|装置|曲线|图中|结构简式|图所|电路|如下图|下图|图[1-9]|下表|表中|图示|坐标系|图像|图象|图甲|实验方案|方程式|[\ue000-\uf8ff]',q['text']) or
       q.get('scienceEvidence') or q['type']=='choice' and not q.get('options') for q in questions)
    content=[]
    if retry:
        text+='只输出最终所需结果。序号填空请只给正确序号。分问依次简答，总计不要超过180字。'
        visual=True
    if any(q.get('multiple') for q in questions):
        text+='多选逐项核实每个选项的全部分句。区分必要与充分、相关与因果、个体与总体，图表先核对单位、对照组、左右轴和图例。最后检查问的是正确还是错误，保留所有符合项。'
    if any(q['type']=='work' for q in questions):
        text+='按(1)(2)等印刷小问号依次回答，每问标明序号和最终结果，带单位。'
    with_evidence=not compact and not retry and all(q['type']=='choice' for q in questions)
    if compact:text+='只给最终字母或填空值，不输出过程。'
    if with_evidence:
        # Keep the short justification separate from the letter and from independent checks.
        props={}
        for key,field in schema.items():
            props['basis'+key]=dict(type='string',maxLength=46)
            props[key]=field
        schema=props
        text+='每道选择题另在 basis加题号 字段记录一个可核对的公式、图上读数或科学事实，限30字。不能辨认的证据留空。题号字段仍只给选项字母。'
    if visual or any(q.get('forceVisual') or q['type']=='fill' or any(s.get('source')=='ocr' for s in q.get('parts',[])) for q in questions):
        visual=True
        image=strips(questions,paths)
        if preview is not None:image.save(preview)
        image.thumbnail((1152,1590),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        image.save(buf,'JPEG',quality=92)
        content.append(dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode('ascii'))))
    content.append(dict(type='text',text=text))
    limit=100+sum({'choice':18,'fill':65,'work':260}[q['type']] for q in questions)
    if with_evidence:limit+=72*len(questions)
    if retry:limit=950
    elif len(questions)==1 and questions[0]['type']=='work':limit=max(limit,570)
    body=dict(model=model.model,messages=[dict(role='user',content=content)],temperature=0,seed=42,max_tokens=limit,
       response_format=dict(type='json_schema',json_schema=dict(name='answers',strict=True,
          schema=dict(type='object',properties=schema,required=list(schema),additionalProperties=False))),
       chat_template_kwargs=dict(enable_thinking=False))
    before=time.monotonic()
    result=model.data('/v1/chat/completions',body,timeout=510)
    raw=result['choices'][0]['message']['content']
    meta=dict(visual=visual,seconds=round(time.monotonic()-before,2),model=model.model,usage=result.get('usage'),
              finish=result['choices'][0].get('finish_reason'),raw=raw)
    try:answers=json.loads(raw)
    except ValueError:answers=complete_pairs(raw)
    if not isinstance(answers,dict) or not set(answers)<=set(schema):answers={}
    if with_evidence:
        meta['basis']={k[5:]:v.strip()[:46] for k,v in answers.items() if k.startswith('basis') and isinstance(v,str)}
        answers={k:v for k,v in answers.items() if k.isdecimal()}
    return {k:v.strip() for k,v in answers.items() if isinstance(v,str) and v.strip() in schema[k].get('enum',[v.strip()])},meta

def complete_pairs(raw):
    """Keep only closed JSON key/value pairs of a truncated object."""
    text=raw.strip()
    if not text.startswith('{'):return {}
    pairs={}
    decoder=json.JSONDecoder()
    text=text[1:].lstrip()
    while text:
        try:
            key,i=decoder.raw_decode(text)
            text=text[i:].lstrip()
            if not text.startswith(':') or not isinstance(key,str) or key in pairs:return {}
            value,i=decoder.raw_decode(text[1:].lstrip())
            text=text[1:].lstrip()[i:].lstrip()
            if not isinstance(value,str) or text[:1] not in (',','}',''):break
            pairs[key]=value
            if not text.startswith(','):break
            text=text[1:].lstrip()
        except ValueError:break
    return pairs

