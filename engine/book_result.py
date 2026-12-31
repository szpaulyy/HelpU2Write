"""Join independent checks, retain every primary answer, determine editable ink slots."""
from pathlib import Path
import re, json, base64, itertools
import numpy as np
import cv2
import dragon,math_recovery,physics_m,book_checks,science_checks,quantity_checks,algebra_checks,limit_checks
from paper_slots import printed_choice,blank_margin,number_margin

def solve_again(q,gray,page,path,documents=None,images=None):
    import science_n,geometry_n,derived_checks
    science_n.enrich(q,gray,page)
    source=q.get('answer','')
    sample=re.search(r'(\d{2,6})块稻田',q.get('stem',''))
    freq=re.search(r'频数[ \t]+(\d+(?:[ \t]+\d+){2,15})\s*(?:\n|$)',q.get('stem',''))
    if sample and freq and sum(map(int,freq[1].split()))!=int(sample[1]):
        q['reviewNote']='转录的频数合计为 '+str(sum(map(int,freq[1].split())))+'，与总数 '+sample[1]+' 不一致。请核对原图、缺失组及转录。'
        return
    revised=math_recovery.recover_pdf(gray,q,page['lines'],page.get('glyphs',[]))
    if revised is not q:
        q.update(revised)
        q['text']=q['stem']+'\n'+' '.join(k+'.'+v for k,v in q['options'])
    check=math_recovery.solve(q) or physics_m.solve(q,gray,page.get('glyphs',[])) or book_checks.solve(q) or science_n.solve(q,gray,page)
    if not check:check=geometry_n.solve(q,gray,page) or derived_checks.solve(q)
    if not check and documents is not None:
        import chart_reader,orbitals
        if q['type']=='choice' and not q.get('multiple'):check=orbitals.solve(q,documents)
        if not check:check=chart_reader.solve(q,images,documents)
        if not check:
            import graph_o
            check=graph_o.solve(q,images,documents)
    if not check and not q.get('multiple'):
        check=quantity_checks.solve(q) or science_checks.solve(q) or algebra_checks.solve(q) or limit_checks.solve(q)
    if not check:
        import recalculate
        check=recalculate.solve(q,gray,page)
    if not check:
        import math_p,recover_p
        recovered=recover_p.recover(q,gray,page)
        check=math_p.solve(recovered,gray,page)
        if check and recovered is not q:
            q['recoveredStem']=recovered['stem']
    if not check:
        import math_q
        check=math_q.solve(q,gray,page)
    if not check:
        import math_r,exact_r
        check=math_r.solve(q,gray,page) or exact_r.solve(q,gray,page)
    if not check:return
    if check.get('partial'):
        if '弹簧原长' in q['text'] and 'cm' in q['text'] and len(re.findall('_{3,}',q['text']))==3:
            from scale_reader import read_scale
            reading=read_scale(cv2.imdecode(np.fromfile(path,dtype='uint8'),1),page['lines'],q['y'],q['parts'][0]['bottom'])
            if reading:
                length,measure=reading
                solution=';'.join([length,*check['parts'].values()])
                q['crosscheck']=dict(value=solution,choice=solution,agrees=solution==source,
                    method='标尺主刻度和小格插值、弹力与拟合截距回代',measurement=measure,
                    detail='按蓝色指示线与十等分刻度读数 '+length+' cm。'+check['detail'],scope='标尺估读存在像素误差。')
                q['source']='recalculated'
                q['answer']=solution
                return
        q['partialCheck']=check
        fields=re.split('[;；]',source)
        if '直径' in check['parts'] and len(fields)==len(re.findall(r'_{2,}',q['text'])) and re.fullmatch(r'\d+(\.\d+)?',fields[0]):
            fields[0]=check['parts']['直径']
            q['answer']=';'.join(f.strip() for f in fields)
            q['source']='partial-recalculation'
        if len(fields)==3 and len(check.get('parts',{}))==2 and all(re.fullmatch(r'\d+(\.\d+)?',v.strip()) for v in fields):
            q['answer']=';'.join([fields[0],*check['parts'].values()])
            q['source']='partial-recalculation'
        return
    if 'value' in check:
        q['crosscheck']=dict(check,agrees=source==check['value'])
        q['source']='recalculated'
        q['answer']=check['value']

def blank_lines(glyphs):
    underscores=sorted((g for g in glyphs if g[0]=='_'),key=lambda g:(round(g[2],3),g[1]))
    groups=[]
    for g in underscores:
        if not groups or g[1]-groups[-1][-1][3]>.005 or abs(g[2]-groups[-1][0][2])>.002:
            groups.append([])
        groups[-1].append(g)
    return [[round(g[0][1]+.001,5),round(g[0][2]-.018,5),round(g[-1][3]-.001,5),round(g[0][2]-.001,5)]
            for g in groups if len(g)>=3 and g[-1][3]-g[0][1]>.024]

def slots(q,rows,gray):
    if q.get('hold'):return []
    def safe(n,b,kind):
        l,t,r,bottom=b
        if not 0<=l<r<=1 or not 0<=t<bottom<=1:return
        im=gray[n];h,w=im.shape
        crop=im[round(t*h)+1:round(bottom*h)-1,round(l*w)+1:round(r*w)-1]
        if crop.size and (crop<140).mean()<.012:
            return dict(page=n,kind=kind,box=b)
    if q['type']=='choice':
        for s in q['parts']:
            n=s['page'];page=rows[n]
            marks=[]
            glyphs=page.get('glyphs',[])
            for a,b in zip(glyphs,glyphs[1:]):
                if a[0] not in ('(','（') or b[0] not in (')','）'):continue
                y=(a[2]+a[4]+b[2]+b[4])/4
                if not s['top']<y<s['bottom'] or abs(a[2]-b[2])>.004 or not .016<b[1]-a[3]<.1:continue
                h=min(.011,max(.0075,(a[4]-a[2])*.82))
                slot=safe(n,[a[3]+.001,y-h,b[1]-.001,y+h],'bracket')
                if slot:marks.append(slot)
            if len(marks)==1:return marks
            b=printed_choice(gray[n],page['lines'],s['top']+.01,s['bottom']+.009)
            if b and (slot:=safe(n,b,'bracket')):return [slot]
        n=q['startPage'];im=gray[n];lines=rows[n]['lines']
        b=blank_margin(im,lines,q,q['parts'][0]['bottom']+.01)
        if b and (slot:=safe(n,b,'margin')):return [slot]
        b=number_margin(im,lines,q)
        if b and (slot:=safe(n,b,'margin')):return [slot]
        # No printed brackets and the option table could not be transcribed.
        # Keep a blank strip left of the recognized question number only.
        x=q['x0'];y=q['y']
        if x>.062 and (slot:=safe(n,[x-.049,y-.009,x-.006,y+.009],'margin')):return [slot]
        if x>=.036 and (slot:=safe(n,[max(.006,x-.044),y-.009,x-.006,y+.009],'margin')):return [slot]
    if q['type']=='fill':
        found=[]
        for s in q['parts']:
            n=s['page']
            glyphs=[g for g in rows[n].get('glyphs',[]) if s['top']<g[2]<s['bottom']]
            import geometry_n
            boxes=blank_lines(glyphs) or geometry_n.underlines(gray[n],s,glyphs,rows[n]['lines'])
            for b in boxes:
                slot=safe(n,b,'line')
                if not slot:return []
                found.append(slot)
        return found
    return []

def prepare(questions,documents,paths,*,layout_only=False):
    rows={d['number']:d for d in documents}
    gray={n:cv2.imdecode(np.fromfile(paths[n],dtype='uint8'),0) for n in rows}
    for q in questions:
        n=q['startPage']
        q['initialAnswer']=q.get('answer','')
        if not layout_only and not q.get('hold'):
            try:
                solve_again(q,gray[n],rows[n],paths[n],rows,gray)
                if not q.get('crosscheck'):
                    import readouts
                    evidence=readouts.scan(q,rows,paths)
                    if not evidence and not q.get('plot'):
                        import table_p,field_p
                        evidence=table_p.scan(q,rows,paths)
                        if not evidence and not q.get('plot'):
                            evidence=field_p.scan(q,rows,paths)
                    if not evidence and not q.get('plot'):
                        import physics_p,chem_p,bio_p,physics_q,chem_q
                        import physics_r,plots_r
                        for reader in (physics_p.scan,chem_p.scan,bio_p.scan,physics_q.scan,chem_q.scan,physics_r.scan,plots_r.scan):
                            evidence=reader(q,rows,paths)
                            if evidence or q.get('plot'):break
                    if evidence:
                        q['crosscheck']=dict(evidence,agrees=q['answer']==evidence['value'])
                        q.update(answer=evidence['value'],source='recalculated')
            except (ValueError,ArithmeticError,IndexError,KeyError,TypeError,cv2.error) as e:
                q['checkError']=type(e).__name__
        q['slots']=slots(q,rows,gray)
        if q.get('type')=='work':
            import space_p
            room=space_p.region(q,gray[q['endPage']])
            if room:q['room']=room
            else:q.pop('room',None)
        if q.get('peerReview'):
            choice=q['peerReview']['choice']
            q['peerReview']['agrees']=q['answer']==choice if choice else None
    return questions

def assemble(name,questions,paths):
    pages=[dict(number=n,image='data:image/png;base64,'+base64.b64encode(Path(paths[n]).read_bytes()).decode('ascii')) for n in sorted({s['page'] for q in questions for s in q['parts']})]
    return dict(format='dragonpaper/book-1',name=name,pages=pages,questions=questions)

