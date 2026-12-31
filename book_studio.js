'use strict';
const $=q=>document.querySelector(q);
const studio=new URLSearchParams(location.search).get('mode')==='ink';
let anchor=null, freshPaper=false;
const styles={personal:'日常笔迹',compact:'紧凑小字',loose:'舒展字形',peak:'劲笔',study1:'习字 · 日常',study5:'习字 · 紧凑',studyP:'习字 · 劲笔',studyY:'习字 · 舒展'};
function paintTrace(c,q,n,w,h){
  const t=q.trace,a=q.answer.trim().toUpperCase();
  if(!t||!['positive','negative','options'].includes(t.polarity)||!(/^[A-E]+$/.test(a))||new Set(a).size!==a.length||(!q.multiple&&q.kind!=='multi'&&a.length>1)||(!q.alphabet?.includes('E')&&a.includes('E')))return;
  const neg=t.polarity==='negative';
  function stroke(r,kind,k){
    if(!r||r.page!==n||!Array.isArray(r.box)||r.box.length!==4||!r.box.every(v=>Number.isFinite(v)&&v>=0&&v<=1))return;
    let [x,y,b,d]=r.box.map((v,i)=>v*(i%2?h:w)),u=b-x,v=d-y;
    if(u<=0||v<=0||v>Math.max(.07*h,.06*w)||u>.7*w)return;
    c.save();c.strokeStyle='#0e0e0e';c.lineCap='round';c.lineJoin='round';
    if(kind==='line'||kind==='circle')promptMark(c,kind,q,n,x,y,u,v,w);
    else freeMark(c,q,kind,k,n,x,y,u,v,w,h);
    c.restore();
  }
  if(t.polarity!=='options')stroke(t.prompt,neg?'circle':'line',0);
  for(const k of 'ABCDE')stroke(t.options?.[k],neg?(a.includes(k)?'cross':'tick'):(a.includes(k)?'tick':'slash'),k.charCodeAt(0));
}
function traceEditor(box,q){
  if(q.type!=='choice')return;
  const panel=el('details'),t=q.trace||{options:{},polarity:'unknown'};
  const dir=el('select');dir.setAttribute('aria-label','设问方向');
  for(const [v,label] of Object.entries({unknown:'不标注',options:'只标选项',positive:'正向 · 划线',negative:'逆向 · 圈题'}))dir.add(new Option(label,v));
  dir.value=t.polarity||'unknown';
  const title=el('summary');
  const refresh=()=>{title.textContent='圈点设置 · '+dir.selectedOptions[0].text+' · 已定位 '+Object.keys(t.options||{}).length+' 项'};
  const update=()=>{q.trace=t;changed=true;original=false;refresh();painting=draw()};
  dir.onchange=()=>{t.polarity=dir.value;update()};
  refresh();panel.append(title,dir,el('p','补定位时，用鼠标框住原卷上的设问词或选项字母。按 Esc 取消。'));
  const row=el('div','','row');
  for(const key of ['设问',...(q.alphabet==='ABCDE'?'ABCDE':'ABCD')])row.append(btn(key,()=>{
    anchor=r=>{if(key==='设问')t.prompt=r;else (t.options??={})[key]=r;update()};
    $('#paper').classList.add('aim');notice('请框选第 '+q.printed+' 题的'+key);
  }));
  row.append(btn('换本题勾叉',()=>reroll(q)),btn('清除定位',()=>{t.options={};delete t.prompt;update()}));
  panel.append(row);markPositions(panel,q,t);box.append(panel);
}
function cancelAnchor(){anchor=null;$('#paper').classList.remove('aim');$('#rect').hidden=true}
let startPoint;
function point(e){
  const r=$('#paper').getBoundingClientRect();
  return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];
}
$('#paper').onpointerdown=e=>{
  if(!anchor||working)return;
  e.preventDefault();e.target.setPointerCapture(e.pointerId);
  startPoint=[...point(e),e.clientX,e.clientY];
};
$('#paper').onpointermove=e=>{
  if(!anchor||anchor.point||!startPoint)return;
  const [,,x,y]=startPoint,r=$('#rect');r.hidden=false;
  Object.assign(r.style,{left:Math.min(x,e.clientX)+'px',top:Math.min(y,e.clientY)+'px',width:Math.abs(x-e.clientX)+'px',height:Math.abs(y-e.clientY)+'px'});
};
$('#paper').onpointerup=async e=>{
  if(!anchor||!startPoint)return;
  const [x,y]=startPoint,[b,d]=point(e),set=anchor,pg=doc.pages[page],canvas=e.target;
  startPoint=null;cancelAnchor();
  const ratio=canvas.height/(await image(pg.image)).height;
  const box=[Math.min(x,b),Math.min(y,d)*ratio,Math.max(x,b),Math.max(y,d)*ratio];
  if(box.some(v=>v<0||v>1)||(!set.point&&(box[2]-box[0]<.002||box[3]-box[1]<.002)))return notice('请在原图内重新框选');
  notice('定位已更新');await set({page:pg.number,box});
};
window.addEventListener('keydown',e=>{if(e.key==='Escape'){cancelAnchor();startPoint=null}});
async function writeInk(q,answer,style){
  const manualChoice=q.placement&&q.type==='choice'&&/^[A-E](?:[\s、,，]*[A-E]){0,4}$/i.test(answer.trim());
  let slots=q.placement?[]:q.slots;
  if(manualChoice){
    const base=await image(doc.pages.find(p=>p.number===q.placement.page).image);
    slots=[{...q.placement,kind:'bracket',aspect:base.height/base.width}];
  }
  const res=await fetch('/api/book-ink',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({printed:q.printed,answer,slots,room:q.placement?undefined:q.room,style,pen:doc.pen,strictInk:true})});
  const data=await res.json();
  if(!res.ok||data.inkError||answer&&!data.ink?.length)throw Error(data.inkError||data.error||'请核对公式或缺字');
  if(q.placement&&data.ink.length&&(!manualChoice||data.ink[0].kind==='note'))return [await fitAnswer(data.ink[0],q.placement)];
  return data.ink.map(m=>m.kind==='note'?{...m,page:q.endPage}:m);
}
async function applySet(items,style,fromApi){
  const missed=[];
  for(const [i,[q,text]] of items.entries()){
    notice('本机落笔 '+(i+1)+' / '+items.length);
    try{
      q.ink=await writeInk(q,text,style);q.answer=text;q.inkStyle=style;
      if(fromApi){q.source='user-api';q.edited=false}
      changed=true;
    }catch(e){missed.push(q.printed);q.inkIssue=e.message;if(fromApi)pending.set(q,text);continue}
    delete q.inkIssue;
  }
  original=false;await go(doc.pages[page].number);return missed;
}
async function cutParts(q){
  const images=[];
  for(const s of [...(q.passageRegion?[q.passageRegion]:[]),...q.parts]){
    const im=await image(doc.pages.find(pg=>pg.number===s.page).image);
    const c=el('canvas');c.width=im.width;
    const top=Math.max(0,Math.floor(s.top*im.height));
    c.height=Math.ceil(s.bottom*im.height)-top;
    c.getContext('2d').drawImage(im,0,-top);
    let tile=c,encoded=c.toDataURL('image/jpeg',.94);
    while(encoded.length>1350000&&tile.width>400){
      const smaller=el('canvas');smaller.width=Math.floor(tile.width*.83);smaller.height=Math.max(1,Math.floor(tile.height*.83));
      smaller.getContext('2d').drawImage(c,0,0,smaller.width,smaller.height);tile=smaller;
      encoded=tile.toDataURL('image/jpeg',.9);
    }
    images.push(encoded);
  }
  return images;
}
function setupStudio(){
  if(studio){
    setupPen();
    setupPhotos();providerControls();
    fetch('/api/book-faces').then(r=>r.json()).then(({files,writers,penDigits,realSymbols})=>{
      $('#penDigits').disabled=!penDigits;
      $('#realSymbols').disabled=!realSymbols;
      const count=writers.filter(key=>key.startsWith('C')).length;
      const online=writers.filter(k=>/^C20\d{3}$/.test(k)).length;
      $('#writerCount').textContent=writers.length?'本机样本 · 中文 '+(count-online)+' 份，在线笔迹补字 '+online+' 份，英数字 '+(writers.length-count)+' 份，外加 '+files.length+' 款字体。在线笔迹已存本机。':'未发现额外书写样本。可使用已安装的内置手写字形。';
      for(const key of writers){
        const chinese=key.startsWith('C');
        const label=(catalog[key]?.group||(chinese?'中文':'英文数字'))+' · '+key;
        styles[key]=label;
        const ids=/^C20\d{3}$/.test(key)?['rare']:chinese?['hand','han','letters','digits']:['letters','digits'];
        for(const id of ids){
          const select=$('#'+id);select.add(new Option(label,key));
          if((id==='hand'?doc?.style:doc?.pen?.[id])===key)select.value=key;
        }
      }
      for(const name of files){
        const key='local_'+name, jason=/^JasonHandwriting([2-9])\.ttf$/.exec(name);
        const label=jason?'清松 '+jason[1]+' · '+['','','秀气','呆萌','POP','行楷','Q萌','飘逸','随性','文青'][+jason[1]]:
          name==='YShiWrittenSC-Regular.ttf'?'写意体 · 简体':name;
        styles[key]=label;
        for(const id of ['hand','han','letters','digits']){
          const select=$('#'+id);select.add(new Option(label,key));
          if((id==='hand'?doc?.style:doc?.pen?.[id])===key)select.value=key;
        }
      }
      $('#writerGroup').onchange();
    }).catch(()=>{$('#writerCount').textContent='暂时无法读取样本，请确认 API 版已启动，刷新后重试。'});
    document.body.classList.add('studio');
    setupPhotoFlow();
    $('header strong').textContent='原卷手写';
    $('#pdf').classList.add('solid');
    $('#pdf').onclick=()=>{endpoint='layout';$('#pick').click()};
    $('#heading').append(el('h2','第一次使用'),el('p','拍照或导入空白试卷。识别完成后，在同一个窗口里挑笔迹、核对题目、连接自己的 API。'),el('p','想自己答题，关闭窗口就能手填。试写、圈点和涂改都在本机完成。'));
  }
  for(const [k,label] of Object.entries(styles))$('#hand').add(new Option(label,k));
  $('#hand').onchange=safe(async()=>{
    if(!doc){nextPen={...nextPen,han:'',letters:'',digits:'',rare:'',penDigits:''};return}
    if(pending.size){$('#hand').value=doc.style||'personal';return notice('请先完成待落笔的答案')}
    doc.style=$('#hand').value;changed=true;
    doc.pen={...doc.pen,han:'',letters:'',digits:'',rare:'',penDigits:''};
    const missed=await applySet(doc.questions.filter(q=>q.answer&&!q.hold).map(q=>[q,q.answer]),doc.style,false);
    notice(missed.length?'以下题保留原字形 '+missed.join('、'):'已应用'+styles[doc.style]);
  });
  $('#traces').onchange=()=>{if(doc){doc.showTraces=$('#traces').checked;changed=true;painting=draw()}};
  $('#provider').onclick=()=>{
    if(pending.size)return notice('请完成待落笔答案');
    if(apiSession){
      $('#base').value=apiSession.baseUrl;$('#model').value=apiSession.model;$('#secret').value=apiSession.apiKey;
    }
    const list=$('#requests');list.replaceChildren();
    $('#attach').disabled=!freshPaper;$('#attach').checked=false;
    $('#warning').textContent=freshPaper?'可选附图。仅限空白原卷，请先核对裁图并排除姓名、笔迹等个人信息。':'重开的练习稿仅发送文字。';
    const correction=doc?.photoCorrection;
    if(correction?.glare)$('#warning').textContent='照片可能有过曝反光。请核对裁图中题字是否完整，必要时关闭闪光灯或换角度重拍。 '+$('#warning').textContent;
    $('#warning').classList.toggle('glare',!!correction?.glare);
    for(const q of (doc?.layoutOnly?doc.questions:[]).filter(q=>!q.hold&&!q.answer)){
      const row=el('div','','request'),label=el('label'),check=el('input'),text=el('textarea'),passage=el('textarea');
      check.type='checkbox';check.checked=true;label.append(check,' 第 '+q.printed+' 题');
      text.value=q.text;text.rows=3;passage.value=q.passage||'';passage.hidden=!q.passage;
      const type=el('select');type.setAttribute('aria-label','第 '+q.printed+' 题题型');
      for(const [key,name] of Object.entries({choice:'单选',multi:'多选',fill:'填空',work:'解答'}))type.add(new Option(name,key));
      type.value=q.multiple||q.kind==='multi'?'multi':q.type;
      const head=el('div','','row');head.append(label,type);
      row.append(head);
      if(q.reviewNote)row.append(el('small',q.reviewNote));
      row.append(passage,text);row.request={q,check,text,passage,type};list.append(row);
    }
    const noQuestions=!list.children.length;
    showPhotoFlow(!noQuestions);
    $('#submitApi').hidden=noQuestions;$('#all').parentElement.hidden=noQuestions;
    if(noQuestions)$('#warning').textContent='可先保存本次会话配置，之后拍照或导入空白试卷。已有答案的题目不会重复发送。';
    $('#apiError').textContent='';$('#settings').showModal();
  };
  let generation=0;
  $('#attach').onchange=async()=>{
    const gen=++generation;
    for(const row of $('#requests').children){
      row.querySelectorAll('img').forEach(i=>i.remove());
      if($('#attach').checked&&row.request.check.checked)for(const src of await cutParts(row.request.q)){
        if(gen!==generation)return;const im=el('img');im.src=src;row.append(im);
      }
    }
  };
  $('#requests').onchange=e=>{if(e.target.type==='checkbox'&&$('#attach').checked){$('#attach').checked=false;$('#attach').onchange()}};
  $('#all').onclick=()=>{const a=Array.from($('#requests').children,r=>r.request.check),on=!a.every(c=>c.checked);a.forEach(c=>c.checked=on);$('#attach').checked=false;$('#attach').onchange()};
  $('#settings').onclose=()=>{generation++;$('#secret').value='';$('#requests').replaceChildren()};
  $('#cancelApi').onclick=()=>$('#settings').close();
  $('#submitApi').onclick=safe(async()=>{
    const rows=Array.from($('#requests').children).filter(r=>r.request.check.checked);
    const baseUrl=$('#base').value.trim(),model=$('#model').value.trim(),apiKey=$('#secret').value.trim();
    if(!rows.length||!baseUrl||!model)return $('#apiError').textContent='请选择题目并填写接口地址、模型名';
    const pics=$('#attach').checked,autoPhoto=photoSources.has(doc)&&$('#autoPhoto').checked;
    const questions=rows.map(row=>{
      const {q,text,passage,type}=row.request;
      return {printed:q.printed,type:type.value==='multi'?'choice':type.value,kind:type.value,multiple:type.value==='multi',alphabet:q.alphabet,text:text.value,passage:passage.value,
        images:pics?Array.from(row.querySelectorAll('img'),im=>im.src):undefined};
    });
    if(pics&&rows.some((row,i)=>questions[i].images.length!==row.request.q.parts.length+Number(!!row.request.q.passageRegion)))return $('#apiError').textContent='裁图尚未完成，请重新检查附图';
    if(!confirm('向 '+baseUrl+' 发送 '+questions.length+' 题'+(pics?'及已预览的原卷裁图':'文字')+'？服务商可能收费。'))return;
    $('#settings').close();notice('等待自选 API 返回…');
    const res=await fetch('/api/book-provider',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({baseUrl,model,apiKey,questions})});
    const data=await res.json();if(!res.ok)throw Error(data.error);
    const todo=[];
    for(const [index,row] of rows.entries()){
      const {q,text,passage}=row.request,a=data.answers[q.printed];
      if(a){
        const {type,kind,multiple}=questions[index];
        Object.assign(q,{text:text.value,passage:passage.value,type,kind,multiple});todo.push([q,a])
      }
    }
    const missed=await applySet(todo,doc.style||'personal',true);
    if(autoPhoto&&!missed.length&&todo.length===questions.length&&!data.errors?.length)return downloadOriginal();
    notice('已落笔 '+(todo.length-missed.length)+' / '+questions.length+(missed.length?' · 待改 '+missed.join('、'):'')+(data.errors?.length?' · '+data.errors[0].message:''));
  });
}
function noteNumber(c,n,x,y){
  const paths=['M8 1C-2 0 -4 29 6 25C15 22 17 -1 8 1','M2 7L9 1L6 25','M0 7C5 -5 21 1 9 14L0 25L15 24','M1 4Q17 -3 8 11Q22 20 0 25','M10 1L0 17L16 16M12 6L10 25','M15 1L4 2L1 12C19 6 15 29 0 24','M13 0C-7 14 1 33 12 22C19 12 9 8 2 15','M0 3L15 1L4 25','M7 12C-9 4 17 -6 13 5C11 12 -5 18 2 24C16 30 18 17 7 12','M12 9C4 24 -6 7 7 2C18 -3 13 17 3 25'];
  c.save();c.translate(x,y);c.lineCap='round';c.lineWidth=2.4;c.strokeStyle='#0e0e0e';
  for(const k of String(n)){if(paths[k])c.stroke(new Path2D(paths[k]));c.translate(17,0)}
  c.stroke(new Path2D('M1 24L2 25'));c.restore();
}
const catalog=typeof writerCatalog==='object'?writerCatalog:{};
const penFields=[
  ['weight','笔画粗细 %',70,140,100],['order','工整度',0,100,60],
  ['fontSize','字号 %',75,130,100],['glyphWidth','字形宽度 %',78,128,100],
  ['letterGap','字距 %',45,240,100],['lineGap','行距 %',45,220,100],
  ['slant','右倾角度 °',-12,16,0],['sizeJitter','单字大小起伏 %',0,13,0],
  ['wave','基线起伏 %',0,210,100],['mathFlow','算式笔势 %',0,100,65],
  ['scriptFlow','角标笔势 %',0,100,68],['glyphVariants','同字换形 %',0,100,0],
  ['realSymbols','实写符号占比 %',0,100,0],
  ['density','涂改笔数',2,10,4],['promptFlow','圈词起伏 %',0,100,65],
  ['freedom','勾叉随性度',0,100,82],['markSize','勾叉大小 %',60,220,112],
  ['bodyBias','偏向正文 %',0,100,86],['markSpread','大小随机幅度',0,100,76],
  ['markAngle','倾斜范围 ±°',0,40,24],['flourish','甩尾幅度',0,100,77]
];
const penPresets={
  '工整小字':{weight:96,order:92,fontSize:89,glyphWidth:96,letterGap:90,lineGap:87,slant:1,sizeJitter:2,wave:40,freedom:45,markSize:88,mathFlow:18,markSpread:18,markAngle:8,flourish:22,promptFlow:15,markForm:'dash'},
  '日常演算':{weight:105,order:81,wave:58,mathFlow:42,scriptFlow:52,slant:4,sizeJitter:3,letterGap:112,bodyBias:88},
  '随手速记':{order:32,slant:10,glyphWidth:92,letterGap:73,lineGap:80,sizeJitter:9,wave:170,freedom:100,markSize:125,bodyBias:95},
  '舒展大字':{weight:111,order:71,fontSize:116,glyphWidth:111,letterGap:144,lineGap:158,slant:2,sizeJitter:3},
  '左倾细笔':{weight:85,order:74,slant:-8,glyphWidth:93,letterGap:124,lineGap:118,sizeJitter:5,markSize:98},
  '潇洒长挑':{order:35,weight:107,fontSize:107,glyphWidth:104,slant:10,letterGap:111,sizeJitter:8,wave:152,mathFlow:89,freedom:100,markSize:141,markSpread:86,markAngle:29,flourish:100,markForm:'flick'},
  '狂野混写':{order:21,weight:111,slant:8,glyphWidth:98,sizeJitter:12,wave:186,letterGap:125,lineGap:125,mathFlow:100,freedom:100,markSpread:100,markSize:151,bodyBias:96,flourish:100,markAngle:36,promptFlow:100},
  '圆润慢写':{weight:119,order:76,fontSize:108,glyphWidth:114,slant:-1,letterGap:120,mathFlow:48,markForm:'arc',markAngle:14,markSpread:35,flourish:85},
  '瘦长连写':{weight:97,order:46,glyphWidth:82,slant:12,letterGap:64,lineGap:115,wave:127,sizeJitter:6,markForm:'hook',markAngle:27,markSize:116},
  '理科板书':{weight:122,order:91,fontSize:120,letterGap:134,lineGap:162,sizeJitter:2,mathFlow:30,markForm:'spear',markAngle:9,markSpread:22},
  '紧凑草稿':{order:29,fontSize:83,glyphWidth:87,letterGap:56,lineGap:59,sizeJitter:10,slant:7,wave:135,mathFlow:84,markSize:89,markForm:'dash'},
  '轻笔回锋':{weight:84,order:56,fontSize:101,letterGap:124,lineGap:122,slant:3,sizeJitter:5,markForm:'hook',flourish:96,markAngle:23}
};
function syncSliders(p={}){
  $('#markForm').value=p?.markForm||'random';
  if(!$('#markForm').value)$('#markForm').value='random';
  for(const [key,,,,v] of penFields){
    const slider=$('#'+key);slider.value=p?.[key]??v;slider.oninput();
  }
}
function syncPen(p={}){
  syncSliders(p);
  for(const id of ['han','letters','digits','rare','penDigits'])$('#'+id).value=p?.[id]||'';
  $('#correction').value=Object.hasOwn(correctionStyles,p?.correction)?p.correction:'rush';
  $('#writerGroup').value=p?.writerGroup||'';
  $('#writerGroup').onchange();
  $('#penPanel').querySelectorAll('.preset-list button').forEach(b=>b.classList.remove('selected'));
}
function setupPen(){
  const panel=el('dialog');panel.id='penPanel';
  panel.innerHTML='<h2>黑色中性笔</h2><p>更换参数不会调用 API。预设保留已选字形，字号在答题框内自动缩放。</p>';
  document.body.append(panel);
  const presets=el('div','','preset-list'),grid=el('div','','pen-grid');
  const layout=el('div','','pen-layout'),tuning=el('div'),specimen=el('div');
  layout.append(tuning,specimen);panel.append(layout);tuning.append(presets,grid);
  for(const [name,p] of Object.entries(penPresets)){
    const button=btn(name,()=>{
      for(const sibling of presets.children)sibling.classList.toggle('selected',button===sibling);
      syncSliders(p);refresh();
    });
    presets.append(button);
  }
  for(const [key,label,min,max] of penFields){
    const l=el('label',label+' '),out=el('output'),s=el('input');
    s.type='range';s.min=min;s.max=max;s.id=key;s.setAttribute('aria-label',label);
    s.oninput=()=>out.value=s.value;l.append(out,s);grid.append(l);
  }
  const group=el('div','','pen-faces');
  const filter=el('select');filter.id='writerGroup';filter.setAttribute('aria-label','样本风格');
  filter.add(new Option('全部风格',''));
  for(const name of ['均衡','修长','宽扁','左倾','右倾','细笔','厚笔'])filter.add(new Option(name,name));
  const groupCount=el('span','','pen-meta');
  filter.onchange=()=>{
    let count=0;
    for(const id of ['han','letters','digits','rare']){
      const menu=$('#'+id);
      for(const option of menu.options){
        const record=catalog[option.value];
        const match=!filter.value||record?.group===filter.value;
        if((id==='digits'||id==='rare')&&match&&/^[CN]\d+$/.test(option.value))count++;
        option.hidden=!!option.value&&!match&&!option.selected;
      }
    }
    groupCount.textContent=count+' 份样本可选';
  };
  const selector=el('div','','row');
  selector.append(filter,groupCount);
  const penDigits=el('select');penDigits.id='penDigits';penDigits.setAttribute('aria-label','数字轨迹');
  penDigits.add(new Option('数字跟随下方字形',''));
  for(let n=1;n<=30;n++)penDigits.add(new Option('原笔迹数字 · '+n,'P'+String(n).padStart(2,'0')));
  selector.append(penDigits);
  const form=el('select');form.id='markForm';form.setAttribute('aria-label','勾叉笔形');
  for(const [id,title] of Object.entries({random:'逐项随机',flick:'长挑',arc:'圆弧',dash:'短促',hook:'回锋',spear:'斜扫'}))
    form.add(new Option(title,id));
  const markTools=el('div','','row');
  let markSeed=52;
  markTools.append(el('b','勾叉笔形'),form,btn('换一组预览',()=>{markSeed=newMarkSeed();showMarks()}));
  tuning.append(markTools);
  for(const [id,title] of Object.entries({han:'中文',letters:'字母',digits:'数字',rare:'理科补字'})){
    const l=el('label',title),select=el('select');select.id=id;
    select.add(new Option(id==='rare'?'自动补字':'随主字形',''));
    if(id!=='rare')for(const [key,name] of Object.entries(styles))select.add(new Option(name,key));
    l.append(el('br'),select);group.append(l);
  }
  const optionsFor=id=>Array.from($('#'+id).options,o=>o.value).filter(k=>k&&(!filter.value||catalog[k]?.group===filter.value));
  group.querySelector('#digits').addEventListener('change',()=>{penDigits.selectedIndex=0;refresh()});
  const pick=arr=>arr[Math.floor(Math.random()*arr.length)];
  const randomize=()=>{
    penDigits.selectedIndex=0;
    for(const id of ['han','letters','digits','rare']){
      const candidates=optionsFor(id);
      if(candidates.length)$('#'+id).value=pick(candidates);
    }
    filter.onchange();refresh();
  };
  const choices=el('div','','row');
  choices.append(btn('随机组合',randomize),btn('随机同一人',()=>{
    const pool=optionsFor('han').filter(k=>/^C\d+$/.test(k));
    if(!pool.length)return;
    const key=pick(pool);
    for(const id of ['han','letters','digits'])$('#'+id).value=key;
    $('#rare').value='';
    penDigits.selectedIndex=0;
    filter.onchange();refresh();
  }),btn('全部随机',()=>{pick(Array.from(presets.children)).click();markSeed=newMarkSeed();randomize()}));
  const counts=el('p','正在读取本机字库…','pen-meta');counts.id='writerCount';
  specimen.append(selector,group,choices,counts);
  specimen.append(createFacePicker(panel,filter,optionsFor,()=>readPen(),()=>refresh()));
  const kind=el('select');kind.id='correction';
  const readPen=()=>({markMotion:3,penDigits:penDigits.value,han:$('#han').value,letters:$('#letters').value,digits:$('#digits').value,rare:$('#rare').value,writerGroup:filter.value,markForm:form.value,
    ...Object.fromEntries(penFields.map(([key])=>[key,+$('#'+key).value])),correction:kind.value});
  const sample=el('textarea'),proof=el('img'),state=el('p');
  sample.value=String.raw`解得 $x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}$，故 $x>0$。`;
  sample.value+='\n' + String.raw`由 $v^2-v_0^2=2ax$，得 $a=\frac{v^2-v_0^2}{2x}$。`;
  sample.rows=2;sample.maxLength=350;sample.setAttribute('aria-label','试写内容');
  sample.style.cssText='width:100%;padding:8px;border:1px solid #bdceca;border-radius:6px';
  proof.style.cssText='display:block;max-width:100%;margin:5px auto';
  let proofVersion=0,delay;
  function refresh(){
    clearTimeout(delay);proofVersion++;
    showMarks();
    state.textContent='参数已改动，正在准备预览…';
    delay=setTimeout(()=>{if(panel.open)preview()},420);
  }
  const preview=async()=>{
    clearTimeout(delay);
    if(!sample.value.trim())return;
    const version=++proofVersion;
    state.textContent='正在试写…';
    try{
      const r=await fetch('/api/book-ink',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({printed:1,answer:sample.value,style:$('#hand').value||'personal',slots:[],pen:readPen()})});
      const ink=await r.json();
      if(version!==proofVersion||!panel.open)return;
      if(!ink.ink?.length)throw Error(ink.inkError||ink.error||'请检查试写内容');
      proof.src=ink.ink[0].image;state.textContent='试写预览 · 未改动原卷';
    }catch(e){if(version===proofVersion){proof.removeAttribute('src');state.textContent=e.message}}
  };
  const trial=btn('本机试写',preview);
  const example=el('div','','pen-preview'),help=el('div','','row');
  const marks=el('canvas');marks.width=720;marks.height=88;
  const correctionPreview=el('canvas');correctionPreview.width=720;correctionPreview.height=94;
  correctionPreview.setAttribute('aria-label','涂改效果预览');
  let correctionSeed=17;
  marks.setAttribute('aria-label','圈词、划线和勾叉预览');
  function showMarks(){
    const ctx=marks.getContext('2d',{willReadFrequently:true});
    ctx.fillStyle='white';ctx.fillRect(0,0,720,88);
    ctx.fillStyle='#536660';ctx.font='24px SimSun, serif';
    const sheet={pen:readPen(),markSeed};
    ctx.fillText('正确',30,52);ctx.fillText('错误',135,52);
    const q={printed:2,trace:{options:{}}};
    for(const [i,key] of ['A','B','C'].entries()){
      const x=235+161*i;
      ctx.fillText(key+'. 选项正文',x,52);
      q.trace.options[key]={page:1,box:[x/720,28/88,(x+20)/720,54/88]};
    }
    ctx.strokeStyle='#0e0e0e';ctx.lineCap='round';ctx.lineJoin='round';
    promptMark(ctx,'line',q,1,30,31,48,23,1100,sheet);
    promptMark(ctx,'circle',q,1,135,31,48,23,1100,sheet);
    for(const [i,type] of ['slash','tick','cross'].entries())
      freeMark(ctx,q,type,65+i,1,235+161*i,28,20,26,720,88,sheet);
    const preview=correctionPreview.getContext('2d');
    preview.fillStyle='white';preview.fillRect(0,0,720,94);
    preview.fillStyle='#536660';preview.font='26px Microsoft YaHei';
    preview.fillText('涂改示例',30,57);
    preview.save();preview.strokeStyle='#141414';preview.lineWidth=2.05;preview.lineCap='round';preview.lineJoin='round';
    const digits=['M1 6 Q10 -5 15 3 C20 11 3 20 1 24 Q8 23 18 24','M1 3 Q9 -1 15 2 L6 11 C23 7 15 29 0 23'];
    for(const [i,start] of [201,408].entries()){
      preview.save();preview.translate(start,34);preview.rotate(i?-.046:.022);
      preview.stroke(new Path2D('M0 10 Q6 5 10 19 T18 21 M17 7 Q13 10 1 24 M29 12 L49 11 M29 18 L48 17'));
      preview.translate(59,0);preview.stroke(new Path2D(digits[i]));
      preview.translate(21,1);preview.stroke(new Path2D(digits[1-i]));preview.restore();
    }
    preview.restore();
    const edit=makeCorrection({page:1,box:[.26,.20,.43,.76]},sheet.pen,correctionSeed);
    drawEdits(preview,1,720,94,{pen:sheet.pen,edits:[edit]});
    preview.fillStyle='#536660';preview.font='20px Microsoft YaHei';
    preview.fillText(correctionStyles[edit.kind],540,58);
  }
  let previousTrial=null;
  const science=btn('理科例句',()=>{
    if(previousTrial===null){
      previousTrial=sample.value;
      sample.value='羟基、羧基与肽键。熵变与焓变。\n乙醇 $C_2H_5OH$，硫酸根 $SO_4^{2-}$。';
      science.textContent='还原试写';
    }else{
      sample.value=previousTrial;previousTrial=null;science.textContent='理科例句';
    }
    refresh();
  });
  const digitsTrial=btn('数字与符号',()=>{
    if(previousTrial===null)previousTrial=sample.value;
    science.textContent='还原试写';
    sample.value='0123456789  $a_1^2+b_2^3=c_3^4$\n$θ≈π$，$x∈A$，$a≠b$，$α>β$。';
    refresh();
  });
  help.append(trial,science,digitsTrial,state);example.append(sample,help,proof,marks,correctionPreview);specimen.prepend(example);
  panel.addEventListener('input',e=>{
    if(e.target===bank||e.target===filter)return;
    if(grid.contains(e.target)||e.target===form)for(const b of presets.children)b.classList.remove('selected');
    if(['freedom','markSize','bodyBias','markForm','markAngle','flourish','markSpread','promptFlow','correction','density'].includes(e.target.id)){showMarks();return}
    refresh();
  });
  panel.addEventListener('close',()=>{clearTimeout(delay);proofVersion++;proof.removeAttribute('src');state.textContent=''});
  kind.setAttribute('aria-label','涂改样式');
  for(const [key,label] of Object.entries(correctionStyles))kind.add(new Option(label,key));
  const edits=el('div','','row');
  edits.append(el('b','框选涂改'),kind,btn('换涂改预览',()=>{
    const settings=readPen();
    const previous=makeCorrection({},settings,correctionSeed).kind;
    correctionSeed=newMarkSeed();
    if(settings.correction==='random'){
      // Advance until the user can see another style, even when the first
      // random draw selects the previous one again.
      while(makeCorrection({},settings,correctionSeed).kind===previous)correctionSeed=(correctionSeed+1)>>>0;
    }
    showMarks();
  }));
  tuning.append(edits);
  const actions=el('div','','row');
  actions.classList.add('pen-actions');
  const bank=el('select');bank.setAttribute('aria-label','本机笔迹方案');
  for(let n=1;n<=8;n++)bank.add(new Option('方案 '+n,'dragon.pen.v1.'+n));
  const remember=()=>{try{localStorage.setItem(bank.value,JSON.stringify(readPen()));state.textContent='已在本机保存方案 '+(bank.selectedIndex+1)}catch{state.textContent='浏览器未允许本机存储，仍可保存整卷'}};
  const recall=()=>{try{const saved=localStorage.getItem(bank.value);if(!saved){state.textContent='该方案尚未保存';return}syncPen(JSON.parse(saved));refresh()}catch{state.textContent='无法读取本机方案'}};
  actions.append(bank,btn('记住',remember),btn('读取',recall),el('div','','spacer'),btn('重置',()=>{syncPen();refresh()}),btn('取消',()=>panel.close()),btn('应用到整卷',safe(async()=>{
    panel.close();nextPen=readPen();
    if(!doc)return notice('已设定笔迹，下一张照片或试卷将自动应用');
    doc.pen=nextPen;
    changed=true;
    const missed=await applySet(doc.questions.filter(q=>q.answer&&!q.hold).map(q=>[q,q.answer]),doc.style||'personal',false);
    notice(missed.length?'保留原笔迹的题号 '+missed.join('、'):'已应用黑色中性笔设置');
  }),'solid'));panel.append(actions);
  const bar=el('div','','row');
  bar.append(btn('笔迹设置',()=>{if(pending.size)return notice('请先完成待落笔答案');syncPen(doc?.pen||nextPen);panel.showModal();panel.scrollTop=0;refresh()}),
    btn('换组勾叉',()=>reroll()),btn('框选涂改',()=>{
      if(!doc||original)return notice('请先返回作答页');
      anchor=r=>{(doc.edits??=[]).push(makeCorrection(r,doc.pen));changed=true;painting=draw()};
      $('#paper').classList.add('aim');notice('拖动框选涂改区域 · Esc 取消');
    }),btn('撤销涂改',()=>{if(doc?.edits?.length){doc.edits.pop();changed=true;painting=draw()}}));
  bar.firstElementChild.id='editPen';
  $('#hand').after(bar);
}
function createFacePicker(panel,filter,optionsFor,readPen,refresh){
  const section=el('details','','face-picker');
  const fields=el('select');
  fields.setAttribute('aria-label','候选字形类别');
  for(const [key,name] of [['han','中文'],['rare','理科补字'],['fonts','手写字体'],['letters','字母'],['digits','数字']]){
    fields.add(new Option(name,key));
  }
  const cards=el('div','','face-cards');
  const status=el('p','','pen-meta');
  status.setAttribute('role','status');
  let previous=[],version=0;
  async function sample(){
    const current=++version;
    const fonts=fields.value==='fonts',field=fonts?'han':fields.value;
    const pool=fonts?Array.from($('#han').options,o=>o.value).filter(k=>k.startsWith('local_')):
      optionsFor(field).filter(key=>/^[CN]\d+$/.test(key)&&
        (field==='han'||field==='rare'?key.startsWith('C'):key.startsWith('N')));
    if(pool.length===0){
      cards.replaceChildren();
      status.textContent='当前风格尚无此类样本。可切换到全部风格。';
      return;
    }
    const fresh=pool.filter(key=>!previous.includes(key));
    const available=(fresh.length>=4?fresh:pool).slice();
    const keys=[];
    while(keys.length<4&&available.length){
      const index=Math.floor(Math.random()*available.length);
      keys.push(available.splice(index,1)[0]);
    }
    previous=keys;
    status.textContent='正在本机生成候选…';
    cards.replaceChildren();
    try{
      const response=await fetch('/api/book-ink',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({answer:'',printed:1,slots:[],style:$('#hand').value||'personal',
          pen:readPen(),faceCandidates:{field,keys}})
      });
      const data=await response.json();
      if(current!==version||!panel.open||!section.open)return;
      if(!response.ok||!data.candidates?.length)throw Error('候选未生成，请换一批试试。');
      for(const item of data.candidates){
        const label=styles[item.key]||item.key;
        const card=btn('',()=>{
          $('#'+field).value=item.key;
          if(field==='digits')$('#penDigits').selectedIndex=0;
          filter.onchange();
          for(const button of cards.children)button.setAttribute('aria-pressed',String(button===card));
          status.textContent='已选择 '+label+'，点「应用到整卷」生效。';
          refresh();
        });
        const picture=el('img');
        picture.src=item.image;
        picture.alt=label+' 试写';
        card.setAttribute('aria-pressed',String($('#'+field).value===item.key));
        card.append(picture,el('span',label));
        cards.append(card);
      }
      status.textContent='点击试写图即可选中。';
    }catch(error){
      if(current===version)status.textContent=error.message;
    }
  }
  const tools=el('div','','row');
  tools.append(fields,btn('换一批候选',sample));
  section.append(el('summary','看图挑字'),tools,status,cards);
  section.addEventListener('toggle',()=>{if(section.open&&panel.open)sample()});
  for(const control of [filter,fields]){
    control.addEventListener('change',()=>{if(section.open)sample()});
  }
  panel.addEventListener('close',()=>{version++;section.open=false});
  return section;
}
