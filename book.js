'use strict';

const el=(tag,value='',cls='')=>{let e=document.createElement(tag);e.textContent=value;e.className=cls;return e};
const btn=(text,fn,cls)=>{const b=el('button',text,cls);b.onclick=fn;return b};
const notice=text=>$('#status').textContent=text;
const noteLocations=new Map();
let lastReview=null;
let doc,page=0,original=false,changed=false,preview=0,working=false,painting;
const pending=new Map();
const busy=on=>{
  working=on;
  $('#list').inert=on;
  $('#edition').disabled=on;
  $('#hand').disabled=on;
  $('#traces').disabled=on;
  document.querySelectorAll('button').forEach(b=>b.disabled=on);
  document.querySelectorAll('textarea').forEach(t=>t.disabled=on);
  $('#save').disabled=on||!doc;
};
const safe=fn=>async(...args)=>{
  if(working)return;
  busy(true);
  try{await fn(...args)}catch(e){notice(e.message)}finally{busy(false)}
};
function image(data){
  if(typeof data!=='string'||!data.startsWith('data:image/png;base64,'))throw Error('无效的本机图层');
  const im=new Image();im.src=data;return im.decode().then(()=>im);
}
async function draw(){
  const seq=++preview,pg=doc.pages[page];
  const base=await image(pg.image),w=base.width,h=base.height;
  const list=doc.questions.flatMap(q=>q.ink.filter(m=>m.page===pg.number).map(m=>({n:q.printed,m})));
  const photos=await Promise.all(list.map(o=>image(o.m.image)));
  if(seq!==preview)return;
  const canvas=$('#paper');canvas.width=w;
  const noteWidth=im=>Math.min(im.width,Math.max(1,w-125));
  const noteHeight=im=>Math.max(1,Math.round(im.height*noteWidth(im)/im.width));
  const notes=photos.reduce((v,im,i)=>v+(list[i].m.kind==='note'?noteHeight(im)+56:0),0);
  canvas.height=h+(original?0:(doc.layoutOnly?0:50)+notes);
  // Option placement reads this canvas repeatedly. Keep one raster backend
  // across the first draw, re-opening a draft, and the PNG download.
  const c=canvas.getContext('2d',{willReadFrequently:true});
  c.fillStyle='#faf9f3';c.fillRect(0,0,w,canvas.height);
  c.drawImage(base,0,0);
  noteLocations.clear();

  if(original)return;
  if(pg.hand){
    const manual=await image(pg.hand);
    if(seq!==preview)return;
    c.drawImage(manual,0,0,w,h);
  }
  if(doc.showTraces!==false)for(const q of doc.questions)paintTrace(c,q,pg.number,w,h);
  c.font='22px "Microsoft YaHei"';c.fillStyle='#526b6a';c.textBaseline='top';
  if(!doc.layoutOnly)c.fillText('小做题龙  ·  AI 练习稿     /     原卷第 '+pg.number+' 页     /     请核对未复算的答案',44,h+12);
  let y=h+(doc.layoutOnly?0:50);
  for(const [i,{m,n}] of list.entries()){
    const im=photos[i];
    if(m.kind==='note'){
      c.fillStyle='#ccdad6';c.fillRect(40,y,w-80,1);c.fillStyle='#386b65';
      noteLocations.set(n,y);if(doc.layoutOnly)noteNumber(c,n,46,y+20);else c.fillText(n+'.',46,y+16);c.drawImage(im,105,y+14,noteWidth(im),noteHeight(im));y+=noteHeight(im)+56;
    }else{
      const [x,t,r,b]=m.box.map((v,j)=>Math.round(v*(j%2?h:w)));
      c.drawImage(im,x,t,r-x,b-t);
    }
  }
  drawEdits(c,pg.number,w,h);
}
function detail(title,text){
  const d=el('details');d.append(el('summary',title),el('p',text));return d;
}
function fields(q,n){
  const box=el('article'),line=el('div','','row');
  line.append(el('b','第 '+q.printed+' 题'));
  const check=q.crosscheck,peer=q.peerReview;
  const flag=el('span','','flag');
  function badge(){
    const current=pending.has(q);
    flag.className='flag'+(check&&check.value===q.answer&&!current&&!q.edited?'':' warn');
    flag.textContent=q.hold?'仅识题':current?'待重新落笔':q.reviewNote?'需查原图':q.edited?'已修改 · 待核':q.source==='user-api'?'API · 待核':q.workCheck?.status==='conflict'?'子问冲突':check&&check.value!==q.answer?'与复算不符':q.repair?'已纠正部分结果':check?'已按题干复算':q.optionReview?.agrees===false?'逐项意见不同':q.workCheck||q.partialCheck?'部分复算':q.assistance?'辅助稿 · 待核':!q.answer?'待补答':'模型待核';
  }
  badge();line.append(flag);box.append(line);
  if(q.startPage!==q.endPage){
    const links=el('div','','row');links.append(el('small','跨页联读'));
    for(const part of q.parts)links.append(btn('第 '+part.page+' 页',()=>go(part.page),part.page===n?'on':''));
    box.append(links);
  }
  const location=q.ink.length?q.ink.map(m=>m.page).filter((v,i,a)=>a.indexOf(v)===i).join('、'):'';
  if(location)box.append(btn('定位手写 · 第 '+location+' 页'+(q.ink[0].kind==='note'?'下方手写区':q.ink[0].kind==='margin'?'题旁空白':'原卷答位'),safe(()=>locate(q,true))));
  if(q.hold){box.append(el('p',q.hold));return box}
  const input=el('textarea');input.rows=q.type==='work'?5:1;input.maxLength=1300;
  input.setAttribute('aria-label','第 '+q.printed+' 题答案');
  input.value=pending.get(q)??q.answer;
  input.oninput=()=>{
    if(input.value===q.answer)pending.delete(q);else pending.set(q,input.value);
    badge();notice(pending.size?'修改后请点重新落笔':'');
  };
  box.append(input);if(q.inkIssue)box.append(el('p',q.inkIssue,'flag warn'));traceEditor(box,q);
  if(doc.layoutOnly&&q.type==='fill'&&q.slots.length>1&&!q.placement){
    const group=el('div','','row'),parts=[];
    const sync=()=>{
      const values=input.value.split(/[;；\n]/);
      parts.forEach((field,i)=>{field.value=values[i]||'';field.disabled=values.length>parts.length});
    };
    for(const [i,slot] of q.slots.entries()){
      const label=el('label','第 '+(i+1)+' 空'),field=el('input');
      field.type='text';field.maxLength=120;field.style.cssText='width:100%;padding:6px;border:1px solid #b8ceca;border-radius:5px';
      label.style.cssText='flex:1 0 95px;font-size:12px;color:#47635e';
      field.oninput=()=>{
        const joined=parts.map(f=>f.value.replace(/[;；]/g,'')).join(';');
        input.value=joined.replace(/^;+$/,'');input.oninput();
      };
      parts.push(field);label.append(field);group.append(label);
    }
    input.addEventListener('input',sync);sync();box.append(group,el('p','按原题顺序分空修改，已有单位可省略。'));
  }
  const buttons=el('div','','row');
  buttons.append(btn('重新落笔',safe(async()=>{
    const text=input.value.trim();
    if(doc.layoutOnly){
      q.ink=await writeInk(q,text,doc.style||'personal');q.answer=text;q.inkStyle=doc.style;
      delete q.inkIssue;q.edited=true;pending.delete(q);changed=true;original=false;
      await go(q.ink[0]?.page||n);return notice('已更新第 '+q.printed+' 题');
    }
    const res=await fetch('/api/book-ink',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({printed:q.printed,answer:text,slots:q.slots,room:q.room,measured:q.type==='work'?q.plot:undefined,
        workText:q.type==='work'?(q.text||'').slice(0,10000):undefined,
        scaleReading:q.plot?.kind==='直线图反求横坐标'?[q.plot.series['题设长度 cm']?.[0],q.plot.series['质量估读 g']?.[0]]:undefined,
        fieldReading:q.plot?.kind==='磁场斜线和电流平台'?[q.plot.series['初始磁感应强度 T']?.[0],q.plot.series['第一段末磁感应强度 T']?.[0],
          q.plot.series['区段边界 s']?.[0],q.plot.series['区段边界 s']?.[1],q.plot.series['第二段电流 A']?.[0]]:undefined})});
    const data=await res.json();if(!res.ok)throw Error(data.error);
    if(data.inkError)throw Error(data.inkError);
    if(text&&!data.ink.length)throw Error('答案未能生成，请检查公式');
    q.ink=data.ink.map(m=>m.kind==='note'?{...m,page:q.endPage}:m);
    q.answer=text;q.edited=true;pending.delete(q);changed=true;original=false;
    if(q.type==='work')q.workCheck=data.workCheck;
    if(q.optionReview)q.optionReview.agrees=q.optionReview.choice?q.optionReview.choice===text:null;
    await go(q.ink[0]?.page||n);notice('已更新第 '+q.printed+' 题，请保存整卷');
  }),'solid'));
  if(studio)placementButtons(buttons,q);
  if(peer?.choice&&peer.choice!==q.answer){
    buttons.append(btn('改用复选 '+peer.choice,()=>{input.value=peer.choice;input.oninput();input.focus()},'change'));
  }
  box.append(buttons);
  if(q.reviewNote)box.append(el('p',q.reviewNote,'flag warn'));
  if(q.recoveredStem)box.append(detail('结合原图恢复的条件',q.recoveredStem));
  if(q.discardedMedia)box.append(el('p','模型生成的外部图片标记已移除，请核对缺失的结构式。'));
  if(q.optionEvidence){
    for(const [k,d] of Object.entries(q.optionEvidence))box.append(el('p','选项核对 '+k+' · '+d.verdict+'。'+d.reason));
  }
  if(q.repair){
    box.append(detail('本机纠错记录',q.repair.detail+'\n修正前\n'+q.beforeRepair+'\n'+q.repair.before.detail));
    buttons.append(btn('取回原答',()=>{input.value=q.beforeRepair;input.oninput();input.focus()},'change'));
  }
  if(q.optionReview){
    const r=q.optionReview;
    const verdict=Object.keys(r.verdict).sort().map(key=>key+' '+r.verdict[key]).join('　');
    const info=detail('逐项判定 · '+(r.choice||'未能确定'),verdict+'\n本题选择'+(r.negative?'错误':'正确')+'项。换序检查使用同一本机模型，可能与首次作答一起出错。');
    info.open=r.agrees===false;box.append(info);
    if(r.choice&&r.choice!==q.answer){
      const extra=[...r.choice].filter(k=>!q.answer.includes(k)).join('、');
      const removed=[...q.answer].filter(k=>!r.choice.includes(k)).join('、');
      box.append(el('p','逐项意见与当前答案相比'+(extra?'多选了 '+extra:'')+(removed?' 少选了 '+removed:'')+'。请核对题干与图示。'));
    }
    if(r.choice&&r.choice!==q.answer)buttons.append(btn('填入 '+r.choice,()=>{input.value=r.choice;input.oninput();input.focus()},'change'));
  }
  if(q.assistance?.uncertain)box.append(el('p','此题有图文或推导疑点，请对照原题。'));
  if(q.firstIssue&&!q.edited&&!q.assistance)box.append(el('p',q.answer?'首答不完整，已分题补答 · 待核':'首答缺失或与题干重复 · 待补'));
  if(q.missingParts?.length&&!q.edited&&!q.assistance)box.append(el('p','缺少小问 '+q.missingParts.join('、')));
  if(q.workCheck){
    const c=q.workCheck;
    const report=detail('分步核验 · '+c.coverage.matches+'/'+c.coverage.checks+' 项相符',c.method+'\n'+c.detail+'\n'+c.scope);
    report.open=c.status==='conflict';
    box.append(report);
  }
  if(q.plot){
    const chart=q.plot;
    const series=Object.entries(chart.series).map(([k,v])=>k+'　'+v.map(x=>typeof x==='number'?Number(x.toPrecision(6)):x).join(' → ')).join('\n');
    box.append(detail('查看读图记录 · '+chart.kind,'原卷第 '+chart.page+' 页\n'+series+'\n'+chart.unit));
  }
  if(q.assistance)box.append(detail('Codex 辅助作答依据',q.assistance.reason+'\n本机候选　'+(q.localAnswer||'未作答')));
  if(q.modelBasis)box.append(detail('首答依据 · 模型生成，待核',q.modelBasis));
  if(peer)box.append(el('p','9B 换序复选 · '+(peer.choice||'未判定')+'，仅供对照'));
  if(check||q.partialCheck){
    const c=check||q.partialCheck;
    box.append(detail('查看复算依据 · '+c.value,c.method+'\n'+c.detail+'\n'+c.scope));
  }
  box.append(detail('查看识别文字与原始候选',(q.passage||'')+'\n'+q.text+'\n\n初始候选　'+(q.initialAnswer||'未生成')));
  return box;
}
async function go(n){
  cancelAnchor();startPoint=null;
  if(!doc)return;
  const index=doc.pages.findIndex(p=>p.number===n);if(index<0)return;
  page=index;const questions=doc.questions.filter(q=>q.parts.some(part=>part.page===n));
  const origin=doc.pages[index].source;
  $('#page').textContent='原卷第 '+n+' 页'+(origin?' · PDF '+origin.pdfPage:'');
  $('#orig').textContent=original?'返回作答':'对照原图';
  $('#blank').hidden=true;
  if(studio)window.inkWorkspace?.();
  $('#heading').replaceChildren(el('h2',doc.name),el('p',doc.questions.length+' 题 · '+doc.questions.filter(q=>q.startPage!==q.endPage).length+' 道跨页 · '+doc.questions.filter(q=>q.crosscheck).length+' 道有复算记录'),
    el('p','本页 '+questions.length+' 题。分空答案用英文分号隔开。长答优先写入题后空白。'));
  const pages=el('div','','row');
  for(const pg of doc.pages)pages.append(btn(pg.number,()=>go(pg.number),pg.number===n?'on':''));
  if(doc.layoutOnly)$('#heading').children[1].textContent=doc.questions.length+' 题 · 已作答 '+doc.questions.filter(q=>q.answer).length+' 题 · 跨页 '+doc.questions.filter(q=>q.startPage!==q.endPage).length+' 题';
  if(doc.photo&&doc.deskew)$('#heading').append(el('p','已自动校正倾斜 '+Math.abs(doc.deskew)+'°，手写位置以校正后的照片为准。'));
  $('#heading').append(pages);
  $('#list').replaceChildren(...questions.map(q=>fields(q,n)));
  $('#viewport').scrollTop=$('aside').scrollTop=0;
  painting=draw();
  await painting;
}
function guard(){return !(changed||pending.size)||confirm('尚有未保存的修改，仍要切换试卷吗？')}
async function load(data){
  if(data.format!=='dragonpaper/book-1'||!Array.isArray(data.pages)||!data.pages.length||data.pages.length>32||
     !Array.isArray(data.questions)||!data.questions.every(q=>Number.isInteger(q.printed)&&Array.isArray(q.parts)&&Array.isArray(q.ink)&&Array.isArray(q.slots)&&typeof q.answer==='string'))
     throw Error('请打开整卷 JSON 或旧版 .dragon。单页稿请在原工作台打开。');
  if(studio)syncPen(data.pen);
  freshPaper=false;$('#hand').value=data.style||'personal';$('#traces').checked=data.showTraces!==false;
  doc=data;if(doc.layoutOnly&&doc.markSeed==null)doc.markSeed=newMarkSeed();lastReview=null;changed=original=false;pending.clear();
  if(studio)$('#downloadPhoto').hidden=true;
  if(doc.edition||doc.chapter==='续页实测')switchSet(doc.edition||'');
  document.querySelectorAll('[data-k]').forEach(b=>b.classList.toggle('on',doc.subject?doc.subject===b.dataset.k:doc.name.includes(b.textContent)));
  await go(doc.pages[0].number);
  notice(doc.layoutOnly?'已识题 · 可手填或调用自己的 API':'本机练习稿 · 请核对模型答案');
}
function download(blob,name){
  const a=el('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),15000);
}
const sample=safe(async k=>{
  if(!guard())return;
  notice('正在打开本机练习稿…');
  let r=await fetch('/api/practice/'+k);
  if(!r.ok&&!doc&&k.length>1)r=await fetch('/api/practice/'+k.slice(-1));
  if(!r.ok)throw Error('找不到对应的试卷文件，请确认当前服务已更新');
  await load(await r.json());
});
function switchSet(prefix){
  $('#edition').value=prefix;
  const recent=['V','W','X'].includes(prefix);
  const names=recent?['新课标Ⅱ数学','北京物理','黑吉辽蒙化学','四川生物','山东多选']:['O','T','U'].includes(prefix)?['全国甲卷数学','黑吉辽蒙物理','北京化学','安徽生物','济南多选']:prefix?['上海数学','河南物理','河南化学','黑吉辽蒙生物']:['北京数学','四川物理','安徽化学','山东生物'];
  document.querySelectorAll('[data-k]').forEach((b,i)=>{if(i===4)b.dataset.k=recent?'S':'J';b.hidden=!names[i];b.textContent=names[i]||'济南多选'});
}
document.querySelectorAll('[data-k]').forEach(b=>b.onclick=()=>sample($('#edition').value+b.dataset.k));
$('#edition').onchange=async()=>{
  const subject=document.querySelector('[data-k].on')?.dataset.k||'M';
  const set=$('#edition').value;
  await sample(set+(['S','J'].includes(subject)?(['O','T','U'].includes(set)?'J':['W','V','X'].includes(set)?'S':'B'):subject));
  if(doc) switchSet(doc.edition||'');
};
$('#prev').onclick=()=>go(doc?.pages[page-1]?.number);
$('#next').onclick=()=>go(doc?.pages[page+1]?.number);
$('#orig').onclick=()=>{if(doc){original=!original;go(doc.pages[page].number)}};
$('#zoom').onclick=()=>$('#paper').classList.toggle('big');
$('#save').onclick=()=>{
  if(pending.size)return notice('请先对改动的答案重新落笔');
  download(new Blob([JSON.stringify(doc)],{type:'application/json'}),doc.name.replace(/\.(?:dragon|json)$/i,'')+'.json');changed=false;notice('已导出整卷 JSON 练习稿');
};
$('#export').onclick=safe(async()=>{
  if(!doc||original||pending.size)return notice('请返回作答并完成重新落笔');
  await painting;
  const name=doc.name+'-第'+doc.pages[page].number+'页.png';
  const data=await new Promise(resolve=>$('#paper').toBlob(resolve));
  if(!data)throw Error('图像未能导出');
  download(data,name);
});
$('#open').onclick=()=>$('#draft').click();
$('#draft').onchange=safe(async e=>{
  const file=e.target.files[0];e.target.value='';
  if(!file||!guard())return;
  if(file.size>100*1024*1024)throw Error('练习稿超过 100 MB');
  await load(JSON.parse(await file.text()));
});
$('#pdf').onclick=()=>$('#how').showModal();$('#cancel').onclick=()=>$('#how').close();
let endpoint;
for(const [id,route] of [['#quick','scan'],['#full','solve']])$(id).onclick=()=>{endpoint=route;$('#how').close();$('#pick').click()};
$('#pick').onchange=safe(async e=>{
  const f=e.target.files[0];e.target.value='';
  if(!f||!guard())return;
  if(f.size>32*1024*1024)throw Error('PDF 超过 32 MB');
  await importBook(f,endpoint,f.name.replace(/\.pdf$/i,''));
});
async function importBook(f,route,name){
  notice(route==='photo'?'正在本机识别照片…':'正在读取 PDF…');
  const r=await fetch('/api/book-'+route,{method:'POST',headers:{'Content-Type':route==='photo'?'image/png':'application/pdf'},body:f});
  if(!r.ok)throw Error((await r.json()).error);
  const reader=r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf='',complete=false;
  for(;;){
    const {done,value}=await reader.read();if(done)break;
    buf+=value;
    const events=buf.split('\n\n');buf=events.pop();
    for(const evt of events){
      if(!evt.startsWith('data: '))continue;
      const data=JSON.parse(evt.slice(6));
      if(data.type==='error')throw Error(data.text);
      if(data.type==='log')notice(data.text);
      if(data.type==='done'){
        data.book.name=name;
        if(studio){
          data.book.style=$('#hand').value||'personal';
          data.book.pen={...newMarkDefaults,...(doc?.pen||nextPen)};
          data.book.showTraces=$('#traces').checked;
        }
        await load(data.book);freshPaper=route==='layout'||route==='photo';complete=true;changed=true;
      }
    }
  }
  if(!complete)throw Error('连接中断，请重新导入');
}
window.addEventListener('beforeunload',e=>{if(changed||pending.size){e.preventDefault();e.returnValue=''}});
const selected=new URLSearchParams(location.search).get('paper');
const initial=/^(?:[NR]?[MPCB]|[OTU][MPCBJ]|[VWX][MPCBS])$/.test(selected||'')?selected:'XM';
switchSet(initial.slice(0,-1));
setupStudio();if(!studio)sample(initial).then(async()=>{
  const number=Number(new URLSearchParams(location.search).get('q'));
  const question=doc?.questions.find(q=>q.printed===number);
  if(question)await locate(question);
});
$('#review').onclick=safe(async()=>{
  if(!doc)return;
  const flags=doc.questions.filter(q=>!q.hold&&(q.reviewNote||!q.answer||q.missingParts?.length||q.optionReview?.agrees===false||q.workCheck?.status==='conflict'||(q.crosscheck&&q.answer!==q.crosscheck.value)));
  if(!flags.length){notice('没有明确冲突或缺答，未核验题仍需检查');return}
  const i=(flags.indexOf(lastReview)+1)%flags.length;
  lastReview=flags[i];await locate(lastReview);notice('疑点 '+(i+1)+' / '+flags.length);
});
async function locate(question,inkOnly=false){
  if(inkOnly)original=false;
  const mark=question.ink[0];
  const target=inkOnly?mark.page:(question.plot?.page||question.startPage);
  await go(target);
  const siblings=doc.questions.filter(q=>q.parts.some(part=>part.page===target));
  const card=$('#list').children[siblings.indexOf(question)];
  if(card){
    const info=card.querySelector('details');
    if(info&&(question.plot||question.workCheck))info.open=true;
    card.scrollIntoView({block:'nearest'});
    card.style.boxShadow='inset 4px 0 #23816b';
  }
  const canvas=$('#paper');
  const pos=question.parts.find(p=>p.page===target);
  const scale=canvas.clientWidth/canvas.width;
  const base=await image(doc.pages[page].image);
  if(doc.pages[page].number===target&&pos){
    const y=inkOnly?(mark.kind==='note'?noteLocations.get(question.printed):mark.box[1]*base.height):pos.top*base.height;
    $('#viewport').scrollTop=Math.max(0,y*scale-65);
  }
}
