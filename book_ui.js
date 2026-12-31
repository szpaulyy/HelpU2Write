'use strict';

// The legacy local reader still uses the same book model and page editor.
if(studio) installHelpU2Write();

function installHelpU2Write(){
  document.title='帮你写 HelpU2Write · 手写工作台';
  const paths={
    image:'M3 5h18v14H3z M3 16l6-6 5 5 3-3 4 4 M16 8h.1',
    camera:'M3 7h4l2-3h6l2 3h4v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
    pdf:'M5 2h10l4 4v16H5z M14 2v6h5 M9 13h6m-6 4h4',
    open:'M3 18V5h7l2 3h9v3 M3 19l3-8h16l-3 8H3',
    pen:'M15 4l5 5 M3 21l2-6L17 3a2 2 0 0 1 3 0l1 1a2 2 0 0 1 0 3L9 19z M14 21h7',
    api:'M8 3v5m8-5v5M5 8h14v3a7 7 0 0 1-14 0zM12 18v4',
    help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2c-2 1-2 2-2 3 M12 17h.1',
    mobile:'M6 3q0-1 1-1h10q1 0 1 1v18q0 1-1 1H7q-1 0-1-1z M11 18h2',
    demo:'M5 3h14v18H5z M9 8h6m-6 4h4m-4 4h6',
    lock:'M4 10h16v11H4z M7 10V7a5 5 0 0 1 10 0v3 M12 14v3',
    right:'M4 12h16m-6-6 6 6-6 6',next:'M8 5l7 7-7 7',
    refresh:'M3 4v6h6M21 20v-6h-6M4 10a8 8 0 0 1 14-4l2 2M20 14a8 8 0 0 1-14 4l-2-2',
    check:'M5 12l4 4L19 6',x:'M6 6l12 12M6 18L18 6'
  };
  function icon(name){
    const ns='http://www.w3.org/2000/svg',s=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
    s.classList.add('ic');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');
    p.setAttribute('d',paths[name]);s.append(p);return s;
  }
  function decorate(id,key){
    const b=$('#'+id);b.prepend(icon(key));return b;
  }
  const header=$('header'),logo=$('header a');
  logo.className='brand';logo.href='/book.html?mode=ink';
  logo.innerHTML='<img src="/inkisle.svg" alt=""><strong>帮你写</strong><span>HelpU2Write</span>';
  logo.onclick=e=>{if(working||!guard())e.preventDefault()};
  for(const node of header.querySelectorAll(':scope > .slash,:scope > .tag,:scope > strong'))node.remove();
  const home=el('div');home.id='home';
  const guide=el('dialog');guide.id='inkGuide';
  guide.innerHTML='<button type="button" aria-label="关闭指南"></button><h2>开始第一次练习</h2>'+
    '<h3>01　选一张空白试卷</h3><p>拍照时保留纸张四角，避开姓名和反光。可以拖框只识别需要的题区。PDF 支持连续题号，最多 32 页。</p>'+
    '<h3>02　调整笔迹</h3><p>打开笔迹设置，选择预设或点「看图挑字」。数字轨迹会覆盖数字字形。把实写符号占比调高，试试数字与符号例句。喜欢的组合可用「记住」保存在本机。</p>'+
    '<h3>03　核对答案和答位</h3><p>手填后点「重新落笔」。也可在「自接 API」中填写兼容的聊天接口。检查选中的文字与可选裁图后再确认发送，第三方可能收费。圈点方向与答题位置均可修改。</p>'+
    '<h3>04　导出和继续编辑</h3><p>照片用「下载已写原图」保留原拍摄角度和四周环境。页外长答可框选答位，也能用「导出本页」保存。要日后修改请另存整卷练习稿。</p>'+
    '<h3>手机使用</h3><p>手机轻量版可直接拍照、手动标记和下载。在同一可信 Wi-Fi 下，双击电脑的「帮你写-手机连接.cmd」并用手机扫描屏幕二维码。电脑的接口与本地题库不会对手机开放。</p>';
  guide.querySelector('button').append(icon('x'));guide.querySelector('button').onclick=()=>guide.close();
  const help=btn('使用指南',()=>guide.showModal());help.prepend(icon('help'));help.id='inkHelp';
  const status=el('span','本机运行','online');
  header.querySelector('.spacer').after(status);
  $('#provider').before($('#editPen'),help);
  for(const [id,name] of Object.entries({open:'open',provider:'api',editPen:'pen',camera:'camera',choosePhoto:'image',pdf:'pdf'}))
    decorate(id,name);
  $('#pdf').classList.remove('solid');$('#camera').classList.remove('solid');$('#choosePhoto').classList.add('solid');
  $('main').before(home);document.body.append(guide);document.body.classList.add('starting');
  home.innerHTML='<div class="hero">'+
    '<div class="intro"><div class="kicker"><i></i> 原卷手写工作台</div>'+
    '<h1>把答案写回<em>原卷<svg viewBox="0 0 160 18" aria-hidden="true"><path d="M3 14Q71 -1 155 7Q89 5 32 15" fill="none" stroke="#f5c75c" stroke-width="5" stroke-linecap="round"/></svg></em></h1>'+
    '<p>拍照识题，选好笔迹。自己填写或接入你的 API，<br>把手写答案、算式和勾画一起保存到原图。</p>'+
    '<div id="imports"></div><small>也可拖放图片或 PDF 至此　·　最大 32 MB</small></div>'+
    '<div class="showpiece"><div class="dots"></div><div class="pad"><div class="sheet"><div class="tape"></div>'+
    '<canvas id="proofSheet" width="1020" height="604" aria-label="当前笔迹在练习题上的实际效果"></canvas>'+
    '<div class="pen-body"><i></i></div></div></div><button id="changeProof"></button></div></div>'+
    '<div class="quick-title"><h2>快速开始</h2><span>不接 API 也可以手动练习</span></div>'+
    '<div class="shortcuts"></div><div class="homefoot"><span></span><button id="phoneHelp">手机轻量版</button></div>';
  $('#imports').append($('#choosePhoto'),$('#camera'),$('#pdf'));
  $('#phoneHelp').prepend(icon('mobile'));$('#phoneHelp').onclick=()=>{guide.showModal();guide.scrollTop=guide.scrollHeight};
  $('.homefoot span').append(icon('lock'),'识题与笔迹处理在本机完成，调用外部接口前会请你确认。');
  const list=$('.shortcuts');
  function shortcut(name,title,caption,onClick){
    const b=btn('',onClick,'shortcut'),text=el('span');
    text.append(el('b',title),el('small',caption));b.append(icon(name),text,icon('next'));list.append(b);return b;
  }
  const demo=shortcut('demo','试写一张样卷','用示例题体验改答与勾画',safe(openDemo));demo.id='trySheet';
  shortcut('pen','挑选我的笔迹','看图挑字，调整角标和涂改',()=>$('#editPen').click());
  shortcut('open','继续上次练习','打开 JSON 练习稿，兼容旧版 .dragon',()=>$('#open').click());
  window.inkWorkspace=()=>{
    if(!document.body.classList.contains('starting'))return;
    document.body.classList.remove('starting');
    home.hidden=true;$('#open').before($('#camera'),$('#choosePhoto'),$('#pdf'));
    $('#hand').after($('#editPen'));
    $('#inkHelp').title='使用指南';
  };
  const change=$('#changeProof');
  const examples=['日常演算','工整小字','潇洒长挑','圆润慢写','左倾细笔'];
  let sampleIndex=0,revision=0;
  change.onclick=()=>{
    sampleIndex=(sampleIndex+1)%examples.length;
    nextPen={...newMarkDefaults,...penPresets[examples[sampleIndex]]};redraw(examples[sampleIndex]);
  };
  $('#penPanel').addEventListener('close',()=>{if(!doc)redraw('当前笔迹')});
  $('#hand').addEventListener('change',()=>{if(!doc)redraw('当前笔迹')});
  if(!doc&&!nextPen.weight)nextPen={...newMarkDefaults,...penPresets[examples[0]]};
  const data=()=>{
    const place=(x,y,b,d)=>({page:1,box:[x/1020,y/604,b/1020,d/604]});
    const q=(printed,text,type,top,bottom)=>({printed,text,type,kind:type,answer:'',ink:[],slots:[],startPage:1,endPage:1,parts:[{page:1,top,bottom}]});
    const first=q(1,'下列函数中，属于奇函数的是（　）\nA. y = x²　 B. y = x³　 C. y = |x|　 D. y = 1','choice',.1,.43);
    first.slots=[{...place(552,120,664,162),kind:'bracket',aspect:604/1020}];
    first.trace={polarity:'positive',prompt:place(374,122,471,153),options:{}};
    for(const [i,k] of [...'ABCD'].entries())first.trace.options[k]=place(63+233*i,210,89+233*i,243);
    const second=q(2,'解方程 x² − 5x + 6 = 0。','work',.43,1);second.placement=place(95,363,929,563);
    return [first,second];
  };
  const answers=['B',String.raw`解：$x=\frac{5\pm\sqrt{5^2-4\times6}}{2}$，得 $x_1=2$，$x_2=3$。`];
  function blankPage(canvas){
    canvas.width=1020;canvas.height=604;
    const c=canvas.getContext('2d',{willReadFrequently:true});
    c.fillStyle='#fffef9';c.fillRect(0,0,1020,604);
    c.fillStyle='#8290a5';c.font='24px Microsoft YaHei';c.fillText('数学  /  随堂练习',56,63);
    c.fillText('01',929,63);
    c.strokeStyle='#c6cfda';c.lineWidth=1.5;
    for(const y of [86,279,571]){c.beginPath();c.moveTo(54,y);c.lineTo(969,y);c.stroke()}
    c.fillStyle='#263246';c.font='32px Microsoft YaHei';
    c.fillText('1.  下列函数中，属于奇函数的是',57,152);
    c.fillText('（',530,152);c.fillText('）',652,152);
    c.font='34px Georgia, serif';['A.   y = x²','B.   y = x³','C.   y = |x|','D.   y = 1'].forEach((v,i)=>c.fillText(v,63+233*i,239));
    c.font='32px Microsoft YaHei';c.fillText('2.  解方程  x² − 5x + 6 = 0 。',57,341);
    return c;
  }
  async function redraw(name){
    const ticket=++revision,c=blankPage($('#proofSheet')),pen=nextPen;
    change.replaceChildren(icon('refresh'),name+'　换一种');
    const sheet={pen,markSeed:71+ticket},q=data()[0];
    for(const [i,key] of [...'ABCD'].entries()){
      c.save();c.strokeStyle='#121212';c.lineCap='round';
      freeMark(c,q,i===1?'tick':'slash',65+i,1,63+233*i,210,26,33,1020,604,sheet);c.restore();
    }
    c.save();c.strokeStyle='#141414';c.lineCap='round';promptMark(c,'line',q,1,374,125,100,30,1020,sheet);c.restore();
    // A fixed example remains local, including when an API session is configured.
    c.save();c.translate(593,125);c.scale(1.68,1.68);c.strokeStyle='#161616';c.lineWidth=1.28;
    c.stroke(new Path2D('M5 0L2 20M2 2Q21 -3 9 9L4 10C24 7 17 22 2 20'));c.restore();
    try{
      const r=await fetch('/api/book-ink',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({printed:2,answer:answers[1],slots:[],style:$('#hand').value||'personal',pen})});
      const row=await r.json();
      const ink=await image(row.ink[0].image);
      if(ticket!==revision)return;
      const scale=Math.min(758/ink.width,182/ink.height);
      c.drawImage(ink,88,462-ink.height*scale/2,ink.width*scale,ink.height*scale);
    }catch{
      if(ticket===revision){c.fillStyle='#68768f';c.font='26px Microsoft YaHei';c.fillText('试写引擎暂不可用，请检查本机运行环境。',92,455)}
    }
  }
  async function openDemo(){
    const page=el('canvas');blankPage(page);
    await load({format:'dragonpaper/book-1',layoutOnly:true,name:'数学 · 随堂练习',pages:[{number:1,image:page.toDataURL()}],
      questions:data(),style:$('#hand').value||'personal',pen:{...nextPen},showTraces:true});
    const missed=await applySet(doc.questions.map((q,i)=>[q,answers[i]]),doc.style,false);
    notice(missed.length?'示例有未落笔答案，请检查本机字库':'示例答案可修改 · 未调用外部 API');
  }
  for(const type of ['dragover','drop','dragleave'])home.addEventListener(type,e=>{
    e.preventDefault();home.classList.toggle('drag',type==='dragover');
    if(type!=='drop'||working)return;
    const file=e.dataTransfer.files[0];if(!file)return;
    if(file.size>32*1024*1024)return notice('文件超过 32 MB');
    if(file.type==='application/pdf')safe(async()=>{if(guard())await importBook(file,'layout',file.name.replace(/\.pdf$/i,''))})();
    else if(/^image\/(jpeg|webp|png)$/.test(file.type))$('#choosePhoto').importImage(file);
    else notice('请拖入 JPG、PNG、WebP 或 PDF 文件');
  });
  redraw(examples[0]);
}
