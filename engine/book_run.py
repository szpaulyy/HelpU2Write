"""Local multi-page PDF run, with one resident local model at a time."""
import argparse,sys,re,json,tempfile,subprocess,os
from pathlib import Path
import cv2,numpy as np
import dragon,agent_runtime as rt
import booklet,booklet_solver,book_result,book_review,book_ink
os.environ['DRAGON_SEND_PUBLIC']='0'

def log(s):print('BOOK '+s,flush=True)
def read_pdf(src,work):
    deps=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
    bin=deps/'native/poppler/Library/bin'
    meta=subprocess.check_output([bin/'pdfinfo.exe',src],stderr=subprocess.DEVNULL,timeout=30)
    pages=int(re.search(rb'Pages:\s*(\d+)',meta)[1])
    if not 1<=pages<=32:raise ValueError('PDF 仅支持 1 至 32 页')
    log(f'共 {pages} 页，提取本机 PDF 字符和位置')
    try:
        subprocess.run([deps/'python/python.exe','-B','-X','utf8',Path(__file__).with_name('pdf_characters.py'),src,work/'glyph'],
                       check=True,timeout=90,capture_output=True)
    except (OSError,subprocess.SubprocessError):
        log('本机 PDF 字符层不可用，改用像素识别')
    rows=[];files={};total=0
    for n in range(1,pages+1):
        log(f'识别第 {n}/{pages} 页')
        target=work/f'page-{n}'
        subprocess.run([bin/'pdftoppm.exe','-scale-to','1950','-f',str(n),'-l',str(n),'-png','-singlefile',src,target],
                       check=True,timeout=40,stderr=subprocess.DEVNULL)
        img=target.with_suffix('.png')
        total+=img.stat().st_size
        if total>56*1024**2:raise ValueError('转页后超过 56 MB，请分卷导入')
        files[n]=img
        g=work/f'glyph-{n}.json'
        gray=cv2.imdecode(np.fromfile(img,dtype=np.uint8),0)
        rows.append(dict(number=n,lines=rt._ocr_lines(rt._enhance_gray(gray)) or [],
                         glyphs=json.loads(g.read_text('utf8')) if g.is_file() else []))
        dragon._cache.clear()
    import spreads
    leaves=spreads.split_pages(files,work)
    if leaves:
        log(f'识别双页扫描，按装订线拆分为 {len(leaves)} 个印刷页')
        return spreads.recognize(leaves)
    return rows,files

def solve(questions,files):
    import answer_quality
    from src.p0_personal_v11.runtime import serving
    pending=[q for q in questions if not q.get('hold') and not q.get('crosscheck')]
    if not pending:return
    with serving(port=18091,threads=5,context=6144,image_tokens=(256,704),profile='4b-q5') as (model,_,_):
        for group in booklet.grouped(pending):
            for i in range(0,len(group),6):
                batch=group[i:i+6]
                log('本机解题 '+', '.join(str(q['printed']) for q in batch))
                try:
                    answers,meta=booklet_solver.infer(model,batch,files)
                    for q in batch:
                        key=str(q['printed'])
                        if meta.get('basis',{}).get(key):q['modelBasis']=meta['basis'][key]
                        if key in answers:answers[key]=answer_quality.restrict(q,answers[key])
                        q['initialAnswer']=answers.get(key,'')
                        count=len(q['slots'])
                        wrong_count=q['type']=='fill' and count>1 and len(re.split('[;；]',answers.get(key,'')))!=count
                        issue=answer_quality.issue(q,answers.get(key,''))
                        if issue:
                            q['firstIssue']=issue
                            answers.pop(key,None)
                        if wrong_count or issue:
                            log('单独补答第 '+key+' 题')
                            follow=dict(q,text=q['text']+(f'\n逐个回答 {count} 空，依次用英文分号分开，不带单位。' if wrong_count else ''))
                            try:
                                extra,details=answer_quality.retry(model,follow,files)
                                if details.get('missing'):q['missingParts']=details['missing']
                                if extra.get(key):answers[key]=answer_quality.restrict(q,extra[key])
                            except Exception as exc:
                                log('第 '+key+' 题补答失败，保留原结果 '+type(exc).__name__)
                        q['answer']=answers.get(key,'')
                        q['source']='local-4b' if q['answer'] else 'unresolved'
                except Exception as e:log('本组保留待核 '+type(e).__name__)
        import choice_review
        for q in pending:
            if not q.get('multiple'):continue
            try:choice_review.apply(q,choice_review.review(model,q,files))
            except Exception as exc:log('逐项判定未完成 '+type(exc).__name__)
    batches=list(book_review.batches(pending))
    if not batches:return
    try:
        with serving(port=18092,threads=5,profile='9b') as (model,_,_):
            for rows,maps in batches:
                log('本机独立换序复选 '+', '.join(maps))
                opinions=book_review.review(model,rows,maps)['answers']
                for q in pending:
                    opinion=opinions.get(str(q['printed']))
                    if opinion:q['peerReview']=dict(opinion,agrees=opinion['choice']==q['answer'] if opinion['choice'] else None)
    except Exception as e:log('复选未完成，首答保留 '+type(e).__name__)

def run(src,output,local_rules=False,answers_only=False,layout_only=False,photo=False):
    with tempfile.TemporaryDirectory() as directory:
        work=Path(directory)
        if photo:
            import photo_u
            log('正在识别原题照片')
            rows,files=photo_u.read_photo(src,work,rt)
            qs=photo_u.questions(rows)
            photo_u.frame(qs,rows[0],files[1])
        else:
            rows,files=read_pdf(src,work)
            qs=booklet.parse(rows)
        if not qs:raise ValueError('未发现带题号的完整试卷')
        log(f'识别 {len(qs)} 题，其中跨页 {sum(q["startPage"]!=q["endPage"] for q in qs)} 题')
        for q in qs:
            q['answer']=''
            booklet.mark_hold(q)
            if q['type']=='choice' and q['endPage']==len(rows) and q['y']>.83 and not q['options'] and not re.search('选项|[A-D][.、]',q['text']):
                q['hold']='缺少续页内容，暂不作答'
        book_result.prepare(qs,rows,files,layout_only=layout_only)
        if photo:photo_u.place(qs,files[1],rows[0]['lines'])
        if layout_only:
            import marks_s,base64
            log('定位设问与选项，保留空白答位')
            marks_s.annotate(qs,rows,files)
            pages={page['number']:page for page in rows}
            for q in qs:
                if q.get('trace'):
                    marks_s.direct_prompt(q,q['trace'],pages)
            for q in qs:q['ink']=[]
            doc=book_result.assemble('原卷识题',qs,files)
            existing={pg['number'] for pg in doc['pages']}
            for n,file in files.items():
                if n not in existing:
                    doc['pages'].append(dict(number=n,image='data:image/png;base64,'+base64.b64encode(file.read_bytes()).decode('ascii')))
            doc['pages'].sort(key=lambda pg:pg['number'])
            for pg in doc['pages']:
                if 'source' in rows[pg['number']-1]:pg['source']=rows[pg['number']-1]['source']
            doc.update(layoutOnly=True,style='personal',showTraces=True)
            if photo:doc.update(name='原题照片',photo=True,deskew=rows[0].get('deskew',0),
                                photoCorrection=rows[0].get('photoCorrection',{}))
            output.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':')),'utf8')
            return
        if answers_only:
            import practice_q
            practice_q.run(qs,files,src,output,local_rules)
            return
        if not local_rules:
            try:solve(qs,files)
            except Exception as e:log('本机推理未完成，已保留计算结果 '+type(e).__name__)
        for q in qs:
            if q.get('partialCheck') and q.get('answer'):
                n=q['startPage']
                gray=cv2.imdecode(np.fromfile(files[n],dtype=np.uint8),0)
                q['initialAnswer']=q['answer']
                book_result.solve_again(q,gray,rows[n-1],files[n])
        log('生成逐题手写图层')
        import work_repair
        for q in qs:
            work_repair.apply(q)
        doc=book_result.assemble('整卷练习',qs,files)
        existing={pg['number'] for pg in doc['pages']}
        for n,file in files.items():
            if n not in existing:
                import base64
                doc['pages'].append(dict(number=n,image='data:image/png;base64,'+base64.b64encode(file.read_bytes()).decode('ascii')))
        doc['pages'].sort(key=lambda pg:pg['number'])
        for pg in doc['pages']:
            if 'source' in rows[pg['number']-1]:pg['source']=rows[pg['number']-1]['source']
        book_ink.render_book(doc,work/'preview')
        output.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':')),'utf8')
        log('已完成本机整卷处理')
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('source',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--rules-only',action='store_true')
    cli.add_argument('--layout-only',action='store_true')
    cli.add_argument('--photo',action='store_true',help='识别单张照片并保留照片坐标')
    cli.add_argument('--answers-only',action='store_true',help='只输出客观题核验 JSON，省去长答与手写渲染')
    args=cli.parse_args()
    run(args.source.resolve(),args.output.resolve(),args.rules_only,args.answers_only,args.layout_only or args.photo,args.photo)

