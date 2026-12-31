"""Build a self-contained website and Linux packages from the public editor."""
import argparse
from base64 import b64encode
import gzip
from io import BytesIO
from pathlib import Path
import tarfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
MOBILE = ROOT / 'mobile'


def source(path):
    return path.read_text(encoding='utf-8-sig')


def website():
    html = source(MOBILE/'index.html')
    html = html.replace(' · 移动手写', ' · 原卷手写工作台')
    html = html.replace('<link rel="manifest" href="./manifest.webmanifest">', '')
    pic = b64encode((MOBILE/'icon-192.png').read_bytes()).decode('ascii')
    html = html.replace('./icon-192.png', 'data:image/png;base64,'+pic)
    html = html.replace('<link rel="stylesheet" href="./style.css">',
                        '<style>'+source(MOBILE/'style.css')+'</style>')
    for name in ['pdf-runtime.js','paper.js','faces.js','paths.js','personal.js','ink.js','marks.js','vision.js','anchors.js','layout.js','scan-data.js','llama.js','scan.js','hand.js','draft.js','app.js']:
        if name=='personal.js' and not (MOBILE/name).exists():
            html=html.replace('<script src="./personal.js"></script>', '')
            continue
        js = source(MOBILE/name).replace("if(location.protocol!=='file:' && 'serviceWorker' in navigator){",
                                         "if(false){")
        if '</script' in js.lower():
            raise ValueError('Unsafe inline script '+name)
        html = html.replace(f'<script src="./{name}"></script>', '<script>'+js+'</script>')
    if 'src="./' in html or 'href="./' in html:
        raise ValueError('Unresolved web resource')
    return html.encode()


def archive(files):
    stream = BytesIO()
    with tarfile.open(fileobj=stream,mode='w',format=tarfile.GNU_FORMAT) as tar:
        for name,(data,mode) in files.items():
            entry = tarfile.TarInfo(name)
            entry.size,entry.mode = len(data),mode
            entry.uname=entry.gname='root'
            tar.addfile(entry,BytesIO(data))
    return gzip.compress(stream.getvalue(),mtime=0)


def deb_member(name,data):
    header = f'{name+"/":<16}{0:<12}{0:<6}{0:<6}{"100644":<8}{len(data):<10}' + chr(96)+'\n'
    assert len(header)==60
    return header.encode('ascii')+data+(b'\n' if len(data)%2 else b'')


def build(out):
    out.mkdir(exist_ok=True,parents=True)
    html = website()
    (out/'帮你写-网站.html').write_bytes(html)
    with ZipFile(out/'HelpU2Write-web.zip','w',compression=ZIP_DEFLATED) as z:
        z.writestr('index.html',html)
    launcher = source(ROOT/'linux/launch.py').encode()
    icon = (MOBILE/'icon-192.png').read_bytes()
    desktop = """[Desktop Entry]
Version=1.0
Type=Application
Name=帮你写 HelpU2Write
Name[zh_CN]=帮你写
Comment=Annotate practice sheets locally
Exec=helpu2write
Icon=helpu2write
Terminal=false
Categories=Education;Graphics;
StartupWMClass=helpu2write
""".encode()
    license_text = (ROOT/'LICENSE').read_bytes()
    files = {'./usr/bin/helpu2write':(launcher,0o755),
             './usr/share/applications/helpu2write.desktop':(desktop,0o644),
             './usr/share/helpu2write/index.html':(html,0o644),
             './usr/share/icons/hicolor/192x192/apps/helpu2write.png':(icon,0o644),
             './usr/share/doc/helpu2write/copyright':(license_text,0o644)}
    ctrl = b"""Package: helpu2write
Version: 1.5.1
Architecture: all
Section: education
Priority: optional
Maintainer: HelpU2Write <maintainers@example.invalid>
Depends: python3 (>= 3.8)
Recommends: chromium | www-browser
Description: Worksheet editor with optional vision API support
 Add pen strokes, mathematical expressions and corrections to local photos.
"""
    deb = b'!<arch>\n'+deb_member('debian-binary',b'2.0\n')
    deb += deb_member('control.tar.gz',archive({'./control':(ctrl,0o644)}))
    deb += deb_member('data.tar.gz',archive(files))
    (out/'helpu2write_1.5.1_all.deb').write_bytes(deb)
    (out/'HelpU2Write-Linux.tar.gz').write_bytes(archive({
        'HelpU2Write/helpu2write':(launcher,0o755),'HelpU2Write/index.html':(html,0o644),
        'HelpU2Write/LICENSE':(license_text,0o644)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    build(parser.parse_args().out)
