"""Convert authorized training samples to local, normalized pen strokes."""
from collections import defaultdict
import argparse
import gzip
import json
import re
import shutil
import subprocess
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import cv2
import numpy as np
from real_ink import STORE


def normalize(lines, invert=False):
    paths=[np.asarray(line,dtype=np.float32) for line in lines if len(line)]
    if not paths:
        return
    points=np.vstack(paths)
    if len(points)>10000 or not np.isfinite(points).all():
        return
    minimum=points.min(axis=0)
    span=points.max(axis=0)-minimum
    if min(span)<1:
        return
    result=[]
    for path in paths:
        path=(path-minimum)*1000/span
        if invert:
            path[:,1]=1000-path[:,1]
        clean=cv2.approxPolyDP(path,3.2,False).reshape(-1,2)
        result.append(np.rint(clean).astype(int).tolist())
    return result


def digits(text):
    samples=defaultdict(lambda:defaultdict(list))
    for segment in text.split('.SEGMENT DIGIT')[1:]:
        header=re.search(r'"([0-9])"\s+\.COMMENT\s+(\d)\s+(\d+)',segment)
        if not header or header[1]!=header[2]:
            continue
        lines=[]
        for stroke in re.findall(r'\.PEN_DOWN(.*?)\.PEN_UP',segment,flags=re.S):
            lines.append([(int(a),int(b)) for a,b in re.findall(r'(-?\d+)\s+(-?\d+)',stroke)])
        paths=normalize(lines,True)
        if paths:
            samples[f'P{int(header[3]):02d}'][header[1]].append(paths)
    return samples


# Only standalone, shape-compatible symbols. Leave structural operators to
# the formula engine. No validation/test labels, generated inks or page text.
SYMBOLS = {
    'nu':'ν', 'xi':'ξ', 'Psi':'Ψ', 'wedge':'∧', 'approx':'≈', 'prod':'∏',
    'Theta':'Θ', 'div':'÷', 'zeta':'ζ', 'Pi':'Π', 'phi':'φ', 'gamma':'γ',
    'oint':'∮', 'ne':'≠', 'epsilon':'ϵ', 'in':'∈', 'subseteq':'⊆', 'equiv':'≡',
    'neg':'¬', 'int':'∫', 'oplus':'⊕', 'upsilon':'υ', 'Upsilon':'Υ', 'psi':'ψ',
    'sigma':'σ', 'theta':'θ', 'ominus':'⊖', 'Rightarrow':'⇒', 'iff':'⇔',
    'leftarrow':'←', 'rightleftharpoons':'⇌'
}
# Visually ambiguous at script size in the 2024 excerpt (arrow looks like
# an equality, open capital theta, disjoint waves, and S-like integrals).
OMIT = {'02d228d27e479f00','021087f7047f5a00','02aa3ae265d99e81',
        '0109da9e9566d74a','00c63417d1821a8c','00c0af89f6128b01',
        '03389b8a95d13017','03c090aebf755ef3','02b471f766d965a1'}


def symbols(archive):
    result=defaultdict(list)
    with tarfile.open(archive,'r|gz') as tar:
        for entry in tar:
            if not entry.isfile() or not re.fullmatch(r'[^/]+/symbols/[^/]+\.inkml',entry.name) or entry.size>250000:
                continue
            if Path(entry.name).stem in OMIT:
                continue
            raw=tar.extractfile(entry).read()
            if b'<!' in raw:
                continue
            root=ET.fromstring(raw)
            tags={a.get('type'):a.text for a in root.findall('{*}annotation')}
            if tags.get('inkCreationMethod')!='human' or tags.get('splitTagOriginal')!='symbols':
                continue
            code=tags['label']
            ch=SYMBOLS.get(code.lstrip('\\'), code if code in ('>','*') else None)
            if not ch:
                continue
            lines=[[[float(v) for v in pt.split()[:2]] for pt in stroke.text.split(',') if pt.strip()]
                   for stroke in root.findall('{*}trace')]
            paths=normalize(lines)
            if paths:
                result[ch].append(paths)
    return result


def save(name,data):
    if not data:
        raise ValueError('No usable samples')
    STORE.mkdir(exist_ok=True,parents=True)
    target=STORE/(name+'.json.gz')
    tmp=target.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    tmp.replace(target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pen',type=Path,help='UCI PenDigits zip')
    parser.add_argument('--math',type=Path,help='MathWriting sample tgz')
    args=parser.parse_args()
    if args.pen:
        exe=shutil.which('gzip') or 'C:/Program Files/Git/usr/bin/gzip.exe'
        with zipfile.ZipFile(args.pen) as z:
            original=z.read('pendigits-orig.tra.Z')
        text=subprocess.run([exe,'-dc'],input=original,check=True,capture_output=True,timeout=60).stdout
        data=digits(text.decode('ascii'))
        if len(data)!=30 or any(len(group)!=10 for group in data.values()):
            raise ValueError('Incomplete UCI training archive')
        save('digits',data)
        print('Digit writers',len(data),'traces',sum(len(rows) for w in data.values() for rows in w.values()))
    if args.math:
        data=symbols(args.math)
        save('symbols',data)
        print('Symbols',''.join(data),'classes',len(data),'traces',sum(map(len,data.values())))
