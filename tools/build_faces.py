"""Pack verified local OFL faces. Run with fonttools[woff] in the build environment."""
from pathlib import Path
from fontTools.ttLib import TTFont
from base64 import b64encode
from hashlib import sha256
import io,json

root=Path(__file__).resolve().parents[1]
fonts=root.parent/'fontlab/extra'
hashes={p['filename']:p['sha256'] for p in json.loads((fonts/'installed-sources.json').read_text())}
data=[]
notice=(fonts/'YShi-OFL.txt').read_text(encoding='utf-8-sig')+'\n'+(fonts/'Jason-README.md').read_text(encoding='utf-8-sig')
for file,label in [('YShiWrittenSC-Regular.ttf','YShi · 简体'),('JasonHandwriting2.ttf','清松 · 秀气'),('JasonHandwriting4.ttf','清松 · POP')]:
    raw=(fonts/file).read_bytes()
    assert sha256(raw).hexdigest()==hashes[file]
    face=TTFont(io.BytesIO(raw))
    notice+='\n'+str(face['name'].getDebugName(0))
    chars=''.join(chr(n) for n in sorted(face.getBestCmap()) if n>=32 and n<65536)
    face.flavor='woff2'
    buf=io.BytesIO()
    face.save(buf)
    data.append([label,chars,b64encode(buf.getvalue()).decode()])
    print(label,len(chars),len(buf.getvalue()),flush=True)
(root/'mobile/faces.js').write_text('/* '+notice.replace('*/','* /')+' */\nwindow.HandFaces='+json.dumps(data,ensure_ascii=True)+';\n',encoding='utf8')
