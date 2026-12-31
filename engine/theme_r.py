"""Papers divided by theme rather than by question format."""
import re,unicodedata
def norm(t):return unicodedata.normalize('NFKC',t).strip()
THEME=re.compile(r'^[一二三四五六七八九十]+、[一-鿿]{1,13}$')
def prepare(pages):
    if not pages:return pages,{}
    start=''.join(norm(r['text']) for r in pages[0]['lines']if r['y']<.4)
    if not re.search(r'分设试卷和答题纸.*\d+个大题.*\d+个小题',start):return pages,{}
    heads=[(page['number'],r) for page in pages for r in page['lines']if THEME.fullmatch(norm(r['text']))]
    if len(heads)<2 or not norm(heads[0][1]['text']).startswith('一、'):return pages,{}
    prepared=[];passages={};regions={};group=0
    for pg in pages:
        lines=[];n=pg['number']
        for r in pg['lines']:
            name=norm(r['text'])
            if THEME.fullmatch(name):
                group+=1
                passages[group]=[]
                regions[group]=dict(page=n,top=max(.01,r['y']-.012))
                lines.append(dict(r,text='一、选择题'))
            elif group and not (r['y']>.88 and '页' in name):
                lines.append(r)
                if 'bottom' not in regions[group]:
                    if re.match(r'^\d+[.、]',name):regions[group]['bottom']=r['y']-.012
                    elif .045<r['y']<.91:passages[group].append(name)
        prepared.append(dict(pg,lines=lines,glyphs=[g for g in pg.get('glyphs',[]) if not (.9<g[2]<.94 and .36<g[1]<.65 and g[0] in '第页共/0123456789')]))
    return prepared,{i:(''.join(v),regions[i]) for i,v in passages.items()}

def classify(q,passages):
    if not passages:return
    t=q['text']
    if re.search(r'\(1\).*\(2\)',t,re.S) or ('求' in t and not re.search(r'_{2,}|A[.、]',t)):
        kind='work'
    elif re.search(r'_{2,}',t):kind='fill'
    else:kind='multi' if '多选' in t else 'choice'
    q.update(kind=kind,multiple=kind=='multi',type='choice' if kind=='multi' else kind,forceVisual=True)
    if re.search(r'D\..*E\.|选项ABCDE',t,re.S):q['alphabet']='ABCDE'
    if q['type']!='choice':q.update(stem=t,options=[])
    if re.match(r'^(若|当|由图|据此|根据上述)',t) and q['section'] in passages:
        q['passage'],region=passages[q['section']]
        if region['page']==q['startPage'] and region['top']<region.get('bottom',0)<=q['parts'][0]['top']+.001:
            q['passageRegion']=region

