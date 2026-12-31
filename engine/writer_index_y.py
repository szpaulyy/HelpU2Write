"""Index the character coverage of the public CASIA and NIST sample packs."""
import collections
import gzip
import json
from pathlib import Path
import re
import zipfile

HERE=Path(__file__).resolve().parent


def build(root=HERE.parents[1]/'fontlab'/'writers', catalog_file=HERE.parent/'writer_catalog.js',
          dest=HERE/'writer_index_y.json.gz'):
    catalog=catalog_file.read_text('utf-8-sig')
    groups=json.loads(catalog[catalog.index('{'):].strip().removesuffix(';'))
    ids=sorted(key for key in groups if re.fullmatch('[CN][0-9]{4,6}',key)
               and (root/(key+'.npz')).is_file() and not (root/(key+'.npz')).is_symlink())
    if not ids:
        raise ValueError('没有可用的书写样本，已保留现有索引')
    coverage=collections.defaultdict(list)
    for ordinal,key in enumerate(ids):
        with zipfile.ZipFile(root/(key+'.npz')) as archive:
            for name in set(archive.namelist()):
                if name.endswith('.npy') and len(name)==5:
                    coverage[name[0]].append(ordinal)
    data={'ids':ids,'groups':[groups[key]['group'] for key in ids],'characters':dict(sorted(coverage.items()))}
    tmp=dest.with_suffix('.gz.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    tmp.replace(dest)
    return data


def read_index(path):
    """Treat a missing or out-of-date optional index like a single-writer install."""
    try:
        with gzip.open(path,'rt',encoding='utf8') as source:
            data=json.load(source)
        ids,groups,chars=data['ids'],data['groups'],data['characters']
        if not isinstance(ids,list) or not isinstance(groups,list) or len(ids)!=len(groups):
            raise ValueError
        if any(not re.fullmatch('[CN][0-9]{4,6}',key) for key in ids) or len(set(ids))!=len(ids):
            raise ValueError
        if not all(isinstance(g,str) for g in groups) or not isinstance(chars,dict):
            raise ValueError
        if any(len(ch)!=1 or not isinstance(rows,list) for ch,rows in chars.items()):
            raise ValueError
        if any(type(i) is not int or not 0<=i<len(ids) for rows in chars.values() for i in rows):
            raise ValueError
        return ids,groups,chars,{key:i for i,key in enumerate(ids)}
    except (OSError,EOFError,ValueError,KeyError,TypeError):
        return (),(),{},{}


if __name__=='__main__':
    data=build()
    print('Writers:',len(data['ids']))
    print('Characters:',len(data['characters']))
