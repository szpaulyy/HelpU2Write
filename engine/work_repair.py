"""Revise complete, independently derived subanswers and retain an audit trail."""
import re
import work_checks

MARKER = re.compile(r'(?<![A-Za-z0-9_])[(（]([1-9])[)）]|(?m:^[ \t]*([1-9])[.、]\s*)')


def supported_groups(report):
    groups = {}
    for item in report['items']:
        if re.fullmatch(r'[1-9][a-z]?', item['part']):
            groups.setdefault(int(item['part'][0]), []).append(item)
    return groups


def equivalent_check(old, proposed):
    after = {item['part']:item for item in proposed['items']}
    return all(item['part'] in after and item['expected']==after[item['part']]['expected']
               for item in old['items'])


def apply(q):
    report = work_checks.check(q)
    if not report:
        return
    q['workCheck'] = report
    if q.get('repair') or not q.get('answer'):
        return report
    answer = q['answer']
    headers = list(MARKER.finditer(answer))
    numbers = [int(marker[1] or marker[2]) for marker in headers]
    if not numbers or numbers != sorted(set(numbers)):
        return report
    groups = supported_groups(report)
    edits = []
    for i, (number, header) in enumerate(zip(numbers, headers)):
        items = groups.get(number, [])
        if not any(item['status']=='conflict' for item in items):
            continue
        if len(items)==1 and items[0].get('lastField'):
            old,new=items[0]['lastField']
            stop=headers[i+1].start() if i+1<len(headers) else len(answer)
            block=answer[header.end():stop]
            field=re.fullmatch(r'\s*[^;；\n]+[;；][ \t]*('+re.escape(old)+r')[。.]?\s*',block)
            if field:
                edits.append((header.end()+field.start(1),header.end()+field.end(1),new,number))
            continue
        drafts = {item.get('sectionDraft') for item in items}
        if len(drafts) != 1 or None in drafts:
            continue
        end = headers[i+1].start() if i+1 < len(headers) else len(answer)
        original = answer[header.end():end]
        if re.search(r'(?m)^\s*\d{2,}\s*[：:]|(?:^|[。；;\n])\s*\d+(?:\.(?!\d)|、)', original):
            continue
        edits.append((header.end(),end,' '+drafts.pop()+'\n',number))
    if not edits:
        return report
    candidate = answer
    for start,end,value,_ in reversed(edits):
        candidate = candidate[:start]+value+candidate[end:]
    candidate = candidate.rstrip()
    verified = work_checks.check(dict(q,answer=candidate))
    if not verified or report['method']!=verified['method'] or not equivalent_check(report,verified):
        return report
    changed = {edit[-1] for edit in edits}
    fresh = supported_groups(verified)
    if not all(fresh.get(i) and all(item['status']=='match' for item in fresh[i]) for i in changed):
        return report
    if any(fresh.get(i)!=items for i,items in groups.items() if i not in changed):
        return report
    q.setdefault('initialAnswer', answer)
    q['beforeRepair'] = answer
    q['answer'] = candidate
    q['repair'] = dict(method=report['method'],detail='重新推导并比对第 '+ '、'.join(map(str,sorted(changed)))+
                       ' 问的可核验结果。其他小问保留原答。',parts=sorted(changed),
                       before=report)
    q['workCheck'] = verified
    return verified

