"""Build a relocatable static site without credentials or a server dependency."""
from pathlib import Path
import argparse, hashlib, json, re, shutil
from package_apps import website
root=Path(__file__).resolve().parents[1]
mobile=root/'mobile'
template=root/'website'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True,help='new or managed public directory')
parser.add_argument('--packages',type=Path,required=True,help='package_apps.py output')
args=parser.parse_args()
out=args.out
dest=out/'downloads'
dest.mkdir(parents=True,exist_ok=True)
def read(p):return p.read_text(encoding='utf-8-sig')
def write(p,v):p.write_bytes(v.encode())
def copy(src,dst):
 if src.resolve()!=dst.resolve():shutil.copyfile(src,dst)
def versions(v):
 return {'Windows':f'HelpU2Write-{v}.exe','Android':f'HelpU2Write-{v}.apk','Linux DEB':f'helpu2write_{v}_all.deb','TAR.GZ':f'HelpU2Write-{v}.tar.gz','网页 ZIP':f'HelpU2Write-web-{v}.zip'}
version='1.5.1'
for name,target in zip(['帮你写.exe','帮你写-Android.apk','helpu2write_1.5.1_all.deb','HelpU2Write-Linux.tar.gz','HelpU2Write-web.zip'],versions(version).values()):
 if (args.packages/name).is_file():copy(args.packages/name,dest/target)
source=f'HelpU2Write-{version}-source.zip'
if (args.packages/source).is_file():copy(args.packages/source,dest/source)
assets=['ink2.png','ink3.png','ink4.png','home.css']
for name in assets:copy(template/name,out/name)
copy(mobile/'icon-192.png',out/'icon.png')
copy(root/'LICENSE',out/'LICENSE.txt')
page=read(template/'index.html')
if not (out/'ink0.png').exists():
 page=page.replace('src="ink0.png"','src="ink2.png"').replace('<button aria-pressed="true" data-i="0">内置手写</button>','').replace('false" data-i="2"', 'true" data-i="2"')
history={}
allowed={source,'HelpU2Write-1.5.0-source.zip'}
for v in ['1.5.1','1.5.0','1.4.0','1.3.0','1.2.0','1.1.0']:
 files=versions(v)
 allowed.update(files.values())
 if v==version:
  for file in files.values():
   if not (dest/file).is_file():
    page=re.sub('<a download href="downloads/'+re.escape(file)+'">[^<]+</a>','<small>此构建未提供安装包</small>',page)
 else:
  row={k:'downloads/'+n for k,n in files.items() if (dest/n).is_file()}
  if row:history[v]=row
if not history:page=re.sub(r'<details><summary>历史版本下载.*?</details>','',page)
if (dest/source).exists():
 page=page.replace('<!--SOURCE-->',f'<p><a download href="downloads/{source}">下载开源代码 ZIP</a>　含构建方法、许可及 GitHub 发布配置</p>')
write(out/'index.html',page)
write(out/'home.js','const historyLinks='+json.dumps(history,ensure_ascii=False)+';\n'+read(template/'home.js'))
files=sorted(dest.iterdir())
if any(p.is_symlink() or not p.is_file() or p.name not in allowed for p in files):
 raise ValueError('unrecognized file in downloads')
write(out/'SHA256SUMS.txt',''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  downloads/'+p.name+'\n' for p in files))
html=website().decode('utf8')

for name in ('scan-data.js','llama.js','personal.js','faces.js','pdf-runtime.js'):
 if not (mobile/name).exists():continue
 src=read(mobile/name)
 old='<script>'+src+'</script>'
 assert old in html,name
 html=html.replace(old,'')
 write(out/name,src)
runtime="""const runtimes={};
function loadRuntime(name,attempt=0){
 return runtimes[name]||=(new Promise((resolve,reject)=>{
   const js=document.createElement('script');
   js.src='./'+name+(attempt?'?retry='+attempt:'');
   js.onload=resolve;
   js.onerror=()=>{
     delete runtimes[name];js.remove();
     if(attempt<2)setTimeout(()=>resolve(loadRuntime(name,attempt+1)),600*(attempt+1));
     else reject(Error('组件下载失败，请检查网络重试，或使用离线版。'));
   };
   document.head.append(js);
 }));
}
"""
html=html.replace('const Scan=(()=>{',runtime+'const Scan=(()=>{').replace('const code=await unzip(ScanAssets.code);',"await loadRuntime('scan-data.js');signal.throwIfAborted();const code=await unzip(ScanAssets.code);").replace('const wasm=await Scan.unzip(modelWasm);',"await loadRuntime('llama.js');signal.throwIfAborted();const wasm=await Scan.unzip(modelWasm);")
html=html.replace('<body><header>','<body><div id="boot" style="position:fixed;inset:0;z-index:1000;background:#f4f6fe;display:grid;place-items:center;color:#314cb2">正在载入手写字库和试卷工具…</div><header>').replace('</body>','<script>document.getElementById("boot").remove()</script></body>')
assert 'id="boot"' in html and 'loadRuntime(' in html
# Public page: no fonts or PDF code on the critical rendering path.
html=html.replace('async function open(file){',"""async function open(file){
    await loadRuntime('pdf-runtime.js');""")
html=html.replace('const output=!pdf&&doc.pages.length>1?',"""if(!pdf&&doc.pages.length>1)await loadRuntime('pdf-runtime.js');
    const output=!pdf&&doc.pages.length>1?""")
start=html.index("  const fontLoads=[];")
end=html.index("  $('manner').onchange=preview;",start)
html=html[:start]+"""  const fontLoads=[];
  async function startFonts(){

    const pending=[];
    try{
      await loadRuntime('faces.js');
      for(const [name,chars,b64] of globalThis.HandFaces||[]){
        const file=new File([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],name+'.woff2');
        pending.push(Sheet.loadFont(file,chars).then(id=>new Option(name,id)).catch(()=>null));
      }
      const options=await Promise.all(pending);
      options.forEach(opt=>{if(opt)$('fontSet').add(opt)});
      if(!options.length||options.some(o=>!o))throw Error();
      preview();return true;
    }catch{return false}
  }
  const basic=loadRuntime('personal.js').then(async()=>{
    await globalThis.PersonalInk.ready;preview();return true;
  }).catch(()=>false);
  const extras=startFonts();
  fontLoads.push(basic,extras);
  Promise.all(fontLoads).then(([standard,extra])=>{
    const note=$('fontProgress');
    if(standard&&extra)note.remove();
    else note.textContent='部分手写字库下载失败，可用已有笔迹。保存草稿后刷新重试。';
    preview();
  });
"""+html[end:]
html=html.replace("  if(!globalThis.PersonalInk)$('fontSet').remove(0);","")
html=html.replace('await globalThis.PersonalInk?.ready;','await Promise.all(fontLoads);')
html=html.replace('<div class="penrow"><label for="fontSet">','<small id="fontProgress" style="display:block;padding:5px 0;color:#46588a">正在载入手写字库，可先扫描或手写。</small><div class="penrow"><label for="fontSet">')
assert 'id="fontProgress"' in html and html.count("await loadRuntime('pdf-runtime.js')")==2
assert len(html)<500000

if not (mobile/'personal.js').exists():
 a=html.index("const basic=loadRuntime('personal.js')")
 html=html[:a]+"const basic=Promise.resolve(true);$('fontSet').remove(0);"+html[html.index("const extras=startFonts()",a):]
html=html.replace('<div class="brand">','<a class="brand" href="index.html" style="text-decoration:none;color:inherit" title="返回官网">',1).replace('</small></div></div><button id="myHand"', '</small></div></a><button id="myHand"',1)
write(out/'editor.html',html)
