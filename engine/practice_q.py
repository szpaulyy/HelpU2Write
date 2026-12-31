"""Short-answer practice and a separate local feedback ledger. No key access at inference."""
from pathlib import Path
import argparse,hashlib,json,re,sqlite3
import choice_q
from contextlib import closing

def digest(data):return hashlib.sha256(data).hexdigest()
def review_reason(q):
    if q.get('reviewNote'):return q['reviewNote']
    stem=re.sub(r'\s+','',q.get('text',''))
    if (not q.get('passage') and re.match(r'^(?:若|已知)?曲线在点[（(].{1,36}?[）)]处的切线也是[曲由]线',stem)
            and stem.count('=')<=2):
        return '未识别到第一条曲线的方程，请核对原图。'

def batches(qs):
    batch=[];size=0
    for q in qs:
        n=len(q['text'])+len(q.get('passage',''))
        if batch and (len(batch)>=7 or n+size>2600):
            yield batch
            batch=[];size=0
        batch.append(q);size+=n
    if batch:yield batch

def run(questions,files,src,output,rules_only=False):
    if output.exists():raise FileExistsError('请给新一轮结果指定未使用的文件名')
    qs=[q for q in questions if q['type'] in ('choice','fill') and not q.get('hold')]
    ids=[str(q['printed'])for q in qs]
    if len(ids)!=len(set(ids)):raise ValueError('存在重复题号，需分卷识别')
    todo=[q for q in qs if not q.get('crosscheck') and not review_reason(q)]
    errors=[];tokens=0
    if todo and not rules_only:
        from src.p0_personal_v11.runtime import serving
        import booklet_solver
        with serving(port=18116,profile='9b',threads=7,context=6144,image_tokens=(256,840))as (model,_,info):
            for batch in batches(q for q in todo if choice_q.available(q)):
                for variant in (0,1):
                    try:
                        out=choice_q.solve(model,batch,variant)
                        tokens+=out['usage']['completion_tokens']
                        for q in batch:
                            label=out['answers'][str(q['printed'])]
                            if variant:q['second']=label
                            else:q['answer']=label
                    except Exception as exc:errors.append([str([q['printed']for q in batch]),type(exc).__name__])
            for q in todo:
                if choice_q.available(q):continue
                try:
                    a,meta=booklet_solver.infer(model,[q],files,compact=True)
                    q['answer']=a.get(str(q['printed']),'')
                    tokens+=meta['usage']['completion_tokens']
                except Exception as exc:errors.append([q['printed'],type(exc).__name__])
    rows={}
    for q in qs:
        reason=None if q.get('crosscheck') else review_reason(q)
        a='' if reason else q.get('answer','')
        b=None if reason else q.get('second')
        method=(q.get('crosscheck')or {}).get('method')
        status=('复算' if method else '待核' if not a or b!=a else '同模型两次一致')
        rows[str(q['printed'])]=dict(answer=a,second=b,method=method,status=status,reviewNote=reason,kind=q.get('kind'),
          page=q['startPage'],fingerprint=digest(re.sub(r'\s','',q['text']).encode()))
    data=dict(paper=digest(Path(src).read_bytes()),questions=rows,skipped=len(questions)-len(qs),errors=errors,
              model='rules' if rules_only else '9b',completionTokens=tokens)
    with output.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=1)

def grade(result,keyfile,db):
    payload=Path(result).read_bytes()
    report=json.loads(payload);key=json.loads(Path(keyfile).read_text('utf-8-sig'))
    if key['paper']!=report['paper']:raise ValueError('参考与题卷摘要不一致')
    marks=[]
    for no,truth in key['answers'].items():
        if no not in report['questions'] or not isinstance(truth,str) or not truth.strip():raise ValueError('无效参考题号或答案')
        q=report['questions'][no]
        def normalize(s):
            s=s.strip().replace('；',';').replace('−','-')
            if q['kind']=='multi' and re.fullmatch('[A-E]+',s):s=''.join(sorted(s))
            return s
        marks.append((no,q['fingerprint'],q.get('method') or q['status'],q['answer'],truth,int(normalize(q['answer'])==normalize(truth))))
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute('CREATE TABLE IF NOT EXISTS marks(run TEXT,no TEXT,question TEXT,method TEXT,guess TEXT,truth TEXT,ok INTEGER,PRIMARY KEY(run,no))')
        conn.executemany('INSERT OR REPLACE INTO marks VALUES(?,?,?,?,?,?,?)',[(digest(payload),*row)for row in marks])
    return dict(correct=sum(row[-1]for row in marks),graded=len(marks),missingKey=len(report['questions'])-len(marks),
                missed=[row[0]for row in marks if not row[-1]])
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for field in ('result','key','db'):parser.add_argument(field,type=Path)
    args=parser.parse_args()
    print(json.dumps(grade(args.result,args.key,args.db),ensure_ascii=False))

