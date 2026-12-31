'use strict';
(() => {
  const $=id=>document.getElementById(id);
  const canvas=$('stage'), ctx=canvas.getContext('2d');
  const thumbnail=document.createElement('canvas');
  const status=message=>$('status').textContent=message;
  let plate=null,mode='formula',done=[],undone=[],active=null,photoVersion=0,painting=false,framePending=false;

  let sampleSeed=33279;
  function preview() {
    $('sizeValue').value=$('size').value;
    const c=$('preview'), p=c.getContext('2d');
    p.clearRect(0,0,c.width,c.height);
    try {
      const form=Sheet.form($('formula').value,$('fontSet').value,sampleSeed);
      const scale=Math.min(3.1,510/form.w,102/(form.bottom-form.top));
      p.strokeStyle='#191923';p.lineCap=p.lineJoin='round';
      Ink.write(p,form,(c.width-form.w*scale)/2,(c.height-(form.bottom-form.top)*scale)/2,scale,sampleSeed,$('manner').value,Number($('freedom').value));
      $('formula').setCustomValidity('');
    } catch(error) {
      $('formula').setCustomValidity(error.message);
      status(error.message);
    }
  }

  function paint() {
    framePending=false;
    if(!plate)return;
    ctx.drawImage(thumbnail,0,0);
    Sheet.draw(ctx,active?[...done,active]:done,canvas.width,canvas.height);
    if(position)outline(ctx,position.drag||position.target.box);
  }

  function requestPaint() {
    if(!framePending){
      framePending=true;
      requestAnimationFrame(paint);
    }
  }

  function historyChanged() {
    snapshot();
    $('undo').disabled=done.length===0;
    $('redo').disabled=undone.length===0;
    requestPaint();
  }

  function clientPoint(event) {
    const rect=canvas.getBoundingClientRect();
    const clamp=n=>Math.min(1,Math.max(0,n));
    return [clamp((event.clientX-rect.left)/rect.width),clamp((event.clientY-rect.top)/rect.height)];
  }

  function openInput(id) {
    if(position||loading||painting||controller)return;
    snapshot();
    if((done.length||undone.length||questions.length||$('transcript').value||book&&[...book.states.values()].some(s=>s.done.length||s.undone?.length||s.questions.length||s.scanText)) && !confirm('更换文件会清空所有页面的笔迹和答案，继续吗？'))return;
    $(id).click();
  }

  async function decode(file) {
    if(window.createImageBitmap){
      try { return await createImageBitmap(file); } catch {}
    }
    const asset=new Image();
    const url=URL.createObjectURL(file);
    asset.src=url;
    try { await asset.decode(); return asset; }
    finally { URL.revokeObjectURL(url); }
  }

  async function importPhoto(event) {
    const file=event.target.files[0];
    event.target.value='';
    if(!file)return;
    if(/\.(?:json|dragon)$/i.test(file.name||'')||event.target.id==='draftFile')return readDraft(file);
    if(file.type==='application/pdf'||/\.pdf$/i.test(file.name||'')){
      ++photoVersion;return importPaper(file);
    }
    if(file.size>32*1024*1024){status('照片超过 32 MB，请选较小的版本。');return}
    const version=++photoVersion;
    controller?.abort();
    status('正在读取照片…');
    try {
      const image=await decode(file);
      if(version!==photoVersion){image.close?.();return}
      if(!image.width || !image.height || image.width>8192 || image.height>8192 || image.width*image.height>16_000_000){
        image.close?.();
        throw Error('为适应手机内存，请使用 1600 万像素以内的照片。');
      }
      book?.doc.destroy();book=null;showPage(image,1);
    } catch(error) {
      if(version===photoVersion)status(error.message || '读取失败，请改用 JPG 或 PNG。');
    }
  }

  let book=null,batch=false,loading=false;
  function snapshot(){
    if(!book)return;
    book.states.set(book.index,{done,undone,questions,group,revision,region,scanText:$('transcript').value});
    const option=$('pageNumber').options[book.index-1];
    if(option)option.textContent=pageLabel(book.index);
  }
  function pageLabel(i){
    const state=book.states.get(i);
    const note=state?.questions.some(q=>q.issue||!q.box||q.pending)?'待核对':state?.done.length?'已写':state?.questions.length?'待写':'';
    return i+' / '+book.doc.numPages+(note?' · '+note:'');
  }
  function showPage(image,index,singleState){
    clearText();plate?.close?.();plate=image;
    $('demoInk').hidden=true;
    $('advanced').open=false;
    $('workspace').classList.remove('manual');
    const scale=Math.min(1,1600/Math.max(image.width,image.height));
    thumbnail.width=canvas.width=Math.round(image.width*scale);
    thumbnail.height=canvas.height=Math.round(image.height*scale);
    thumbnail.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
    if(book)book.index=index;
    const state=book?.states.get(index)||singleState||{};
    ({done=[],undone=[],questions=[],group=0,revision=0,region=[0,0,1,1]}=state);
    $('transcript').value=state.scanText||'';
    active=null;position=null;$('editAnswers').hidden=!questions.length;
    $('welcome').hidden=true;
    $('workspace').hidden=$('exportBar').hidden=false;
    document.body.classList.add('editing');
    for(const id of ['workspace','exportBar'])$(id).classList.toggle('book',!!book);
    $('pager').hidden=$('pdfSave').hidden=!book;
    $('save').textContent=book?'本页 PNG':'保存已写原图';
    if(book){
      $('prev').disabled=index<=1;$('next').disabled=index>=book.doc.numPages;
      $('pageNumber').value=String(index);
    }
    $('dimensions').textContent=image.width+' × '+image.height+(book?' 本页':' 原图');
    $('zoom').setAttribute('aria-pressed','false');$('zoom').textContent='放大';
    $('frame').classList.remove('zoom','pan','selecting');
    $('frame').scrollTo(0,0);
    historyChanged();status(book?'第 '+index+' 页 · 本机预览，换页会保留笔迹。':'选好笔迹，点「一键自动作答」。');
  }
  function lock(on){
    loading=on;
    for(const el of document.querySelectorAll('header,main>section,footer'))el.inert=on;
  }
  async function importPaper(file){
    if(loading)return;
    lock(true);status('正在打开整卷…');
    let next;
    try{
      next=await Paper.open(file);
      const image=await Paper.render(next,1);
      book?.doc.destroy();book=next;
      $('pageNumber').replaceChildren();
      for(let i=1;i<=book.doc.numPages;i++)$('pageNumber').add(new Option(pageLabel(i),i));
      showPage(image,1);
    }catch(e){next?.doc.destroy();status(e.message)}
    finally{lock(false)}
  }
  async function turn(index){
    if(!book||position||active||loading||controller){if(book)$('pageNumber').value=book.index;status('请先完成当前落笔或框选。');return}
    snapshot();lock(true);status('正在读取第 '+index+' 页…');
    try{showPage(await Paper.render(book,index),index)}
    catch(e){$('pageNumber').value=book.index;status('此页读取失败。'+e.message)}
    finally{lock(false)}
  }
  window.addEventListener('beforeunload',e=>{
    if(done.length||undone.length||questions.length||$('transcript').value||book&&[...book.states.values()].some(s=>s.done.length||s.undone?.length||s.questions.length||s.scanText)){
      e.preventDefault();e.returnValue='';
    }
  });
  $('prev').onclick=()=>turn(book.index-1);
  $('next').onclick=()=>turn(book.index+1);
  $('pageNumber').onchange=e=>turn(Number(e.target.value));
  const draftControls=['manner','size','fontSet','freedom','formula','fixStyle'];
  $('openDraft').onclick=()=>openInput('draftFile');
  $('draftFile').onchange=importPhoto;
  async function readDraft(file){
    if(loading||controller)return;
    lock(true);++photoVersion;
    try{
      await Promise.all([globalThis.PersonalInk?.ready,MyHand.ready,...fontLoads]);
      const result=await Draft.read(file,(n,total)=>status('正在恢复第 '+n+' / '+total+' 页…'));
      book?.doc.destroy();book=result.book||null;
      $('pageNumber').replaceChildren();
      if(book)for(let i=1;i<=book.doc.numPages;i++)$('pageNumber').add(new Option(pageLabel(i),i));
      for(const id of draftControls){
        const v=result.settings?.[id],el=$(id);
        if(typeof v==='string'&&v.length<=80&&(!el.options||[...el.options].some(o=>o.value===v)))el.value=v;
      }
      showPage(result.image,book?.index||1,result.states.get(1));preview();
      status(result.legacy?'已打开 Windows 整卷草稿，答案已按跨端字形重排，请核对跨页题和答位。':'已恢复草稿，可继续修改答案或撤销笔迹。');
    }catch(e){status('草稿无法打开。'+e.message.slice(0,110))}
    finally{lock(false)}
  }
  $('wordSave').onclick=async()=>{
    if(!plate||position||loading||active||controller)return;
    lock(true);snapshot();
    try{
      const pages=book?[...book.states.entries()].sort((a,b)=>a[0]-b[0]):[[1,{done,questions,scanText:$('transcript').value}]];
      await Paper.download(Draft.wordFile(pages),'帮你写-题文与答案-'+Date.now()+'.docx','word');
      status(native?'请在系统窗口保存 Word 文档。':'已导出 Word 题文、答案和算式。原图及手绘笔迹请另存 PDF 或 PNG。');
    }catch(e){status(e.message)}
    finally{lock(false)}
  };
  $('draftSave').onclick=async()=>{
    if(!plate||position||loading||active||controller)return;
    lock(true);snapshot();
    try{
      await Draft.save(book,plate,{done,undone,group,revision,region,questions,scanText:$('transcript').value},
        Object.fromEntries(draftControls.map(id=>[id,$(id).value])),(n,total)=>status('正在保存草稿 '+n+' / '+total));
      status(native?'请在文件窗口保存 JSON 草稿。':'已生成可编辑 JSON 草稿，含试卷和答案，请妥善保管。');
    }catch(e){status('草稿保存失败。'+e.message)}
    finally{lock(false)}
  };
  $('pdfOpen').onclick=()=>openInput('pdfFile');
  $('pdfFile').onchange=importPhoto;
  $('allPages').onclick=()=>provider(true,true);
  $('pdfSave').onclick=async()=>{
    if(!book||loading||painting)return;
    if(position||active){status('请先完成当前落笔或框选。');return}
    lock(true);snapshot();
    try{
      status('正在准备 PDF…');
      const bytes=await Paper.exportPdf(book,i=>status('正在写入第 '+i+' 页…'));
      await Paper.download(bytes,book.file.name.replace(/\.pdf$/i,'')+'-帮你写.pdf');
      status(native?'请在系统窗口选择 PDF 保存位置。':'已生成整卷 PDF，共 '+book.doc.numPages+' 页。');
    }catch(e){status('导出失败，已保留笔迹。'+e.message)}
    finally{lock(false)}
  };
  async function solveBook(target){
    const job=controller=new AbortController();
    const total=book.doc.numPages;
    let count=0,failed=[],stopReason='',timer;
    waiting(true);snapshot();
    try{
      await Promise.all([globalThis.PersonalInk?.ready,MyHand.ready,...fontLoads]);
      for(let i=1;i<=total;i++){
        if(job.signal.aborted)break;
        $('requestMsg').textContent='整卷作答 · 第 '+i+' / '+total+' 页';
        const image=await Paper.render(book,i);
        const context=[];
        for(const n of (target.textOnly||target.device?[]:[i-1,i+1])){
          if(n<1||n>total)continue;
          const side=await Paper.render(book,n,1120);
          context.push([n<i?'上一页':'下一页',side.toDataURL('image/jpeg',.84)]);
          side.width=1;
        }
        if(job.signal.aborted)break;
        timer=setTimeout(()=>{stopReason='等待超时';job.abort()},deadline(target));
        let raw;
        try{raw=await answerPage(target,image,[0,0,1,1],i,job.signal,context)}
        catch(e){clearTimeout(timer);if(e.message.includes('未提取到文字')){failed.push(i);continue}throw e}
        clearTimeout(timer);
        if(job.signal.aborted)break;
        let next;
        try{next=Vision.parse(raw,[0,0,1,1])}catch(e){
          if(!e.message.includes('没有识别'))throw e;
          failed.push(i);continue;
        }
        snapshot();showPage(image,i);
        if(target.textOnly)$('transcript').value=target.extracted||'';
        else if(region.join(',')!=='0,0,1,1')clearText();
        if(target.textOnly)for(const q of next){q.box=q.prompt=null;q.trace={options:{}}}
        Anchors.refine(thumbnail,next,[0,0,1,1]);
        questions=next;group='0,0,1000,1000';revision=newMarkSeed();region=[0,0,1,1];
        $('editAnswers').hidden=false;
        if($('autoInk').checked&&!target.device)apply(true);
        snapshot();count++;
      }
    }catch(e){if(!job.signal.aborted)stopReason=e.message}
    finally{
      clearTimeout(timer);controller=null;waiting(false);$('provider').close();
      const summary=(stopReason||(job.signal.aborted?'已取消':'已完成'))+' · 识别 '+count+' / '+total+' 页。'+
        (failed.length?'未识别页 '+failed.join('、')+'。':'')+'请按页核对答案和位置。';
      status(summary);
      if(count&&(target.device||!$('autoInk').checked))review();
    }
  }


  function start(event) {
    if(!plate || active || !event.isPrimary || $('frame').classList.contains('pan'))return;
    if(position){canvas.setPointerCapture(event.pointerId);position.at=clientPoint(event);return}
    if(!$('advanced').open)return;
    if(done.length>=300){status('已写满 300 笔，请先保存或撤销。');return}
    let form;
    if(mode==='formula'){
      try{ form=Sheet.form($('formula').value,$('fontSet').value,sampleSeed); }
      catch(error){status(error.message);return}
    }
    canvas.setPointerCapture(event.pointerId);
    const letters=$('formula').value.trim().replace(/\s/g,'');
    active={id:event.pointerId,kind:mode,form,content:mode==='formula'?$('formula').value:'',font:$('fontSet').value,center:/^[A-E]$/i.test(letters),multi:/^[A-E]{2,5}$/i.test(letters),points:[clientPoint(event)],size:Number($('size').value),
      fix:$('fixStyle').value,manner:$('manner').value,freedom:Number($('freedom').value),seed:sampleSeed};
    sampleSeed=newMarkSeed();
    status('');
    requestPaint();
  }

  function move(event) {
    if(position?.at){position.drag=rectangle(position.at,clientPoint(event));requestPaint();return}
    if(!active || active.id!==event.pointerId || active.kind==='formula')return;
    const point=clientPoint(event);
    if(active.kind==='pen'){
      const previous=active.points.at(-1);
      if(active.points.length<3000 && Math.hypot(point[0]-previous[0],point[1]-previous[1])>.0012)active.points.push(point);
    }else active.points[1]=point;
    requestPaint();
  }

  canvas.addEventListener('pointerdown',start);
  canvas.addEventListener('pointermove',move);
  canvas.addEventListener('pointerup',event=>{
    if(position?.at){
      const box=rectangle(position.at,clientPoint(event));
      if(validBox(box)){position.target.box=box;position.target.issue='';position.target.pending=false;position.target.manual=true;position.target.enabled=true}
      else status('框选过小，原答位已保留。');
      finishBox();return;
    }
    if(active?.id!==event.pointerId)return;
    move(event);done.push(active);active=null;undone=[];historyChanged();if(mode==='formula')preview();
  });
  canvas.addEventListener('pointercancel',event=>{
    if(position)finishBox();
    if(active?.id===event.pointerId){active=null;requestPaint()}
  });

  function setMode(next) {
    if(position)finishBox(false);
    mode=next;
    $('fixRow').hidden=mode!=='scribble';
    $('typed').hidden=mode!=='formula';
    for(const element of document.querySelectorAll('[data-mode]')){
      element.setAttribute('aria-pressed',String(element.dataset.mode===mode));
    }
    if($('frame').classList.contains('pan')){
      $('frame').classList.remove('pan');$('zoom').textContent='还原视野';
    }
    status(mode==='pen' ? '在照片上划写，可随时撤销。' :
      mode==='formula' ? '单选点中间，多选点左括号内侧。' : '轻点落笔，拖动可设定范围。');
  }

  $('advanced').ontoggle=()=>{
    const manual=$('advanced').open;
    $('workspace').classList.toggle('manual',manual);
    if(!manual){setMode('formula');status('预览模式 · 点击卷面不会写字。')}
    else setMode(mode);
  };
  $('zoom').onclick=()=>{
    const frame=$('frame');
    if(!frame.classList.contains('zoom')){
      frame.classList.add('zoom','pan');
      $('zoom').textContent=$('advanced').open?'开始落笔':'还原视野';
      $('zoom').setAttribute('aria-pressed','true');
      status('滑动查看卷面。');
    }else if(frame.classList.contains('pan')&&$('advanced').open){
      frame.classList.remove('pan');
      $('zoom').textContent='还原视野';
      status('已放大，可以落笔。');
    }else{
      frame.classList.remove('zoom','pan');
      $('zoom').textContent='放大';
      $('zoom').setAttribute('aria-pressed','false');
      status('');
    }
  };

  function exportCanvas() {
    const out=document.createElement('canvas');
    out.width=plate.width;out.height=plate.height;
    const c=out.getContext('2d');
    if(!c)throw Error('内存不足，请改用较小照片。');
    c.drawImage(plate,0,0);
    Sheet.draw(c,done,out.width,out.height);
    return out;
  }

  async function exportPhoto(share) {
    if(!plate || painting)return;
    if(position){status("请先完成或取消框选。");return;}
    painting=true;$('save').disabled=$('share').disabled=true;
    const native=window.InkIsleNative;
    const name='HelpU2Write-'+Date.now()+'.png';
    try {
      const out=exportCanvas();
      if(share && typeof native?.sharePng==='function'){
        native.sharePng(out.toDataURL('image/png'));return;
      }
      if(typeof native?.savePng==='function'){
        status('请在系统文件窗口选择保存位置。');
        native.savePng(out.toDataURL('image/png'));return;
      }
      const blob=await new Promise(resolve=>out.toBlob(resolve,'image/png'));
      out.width=out.height=1;
      if(!blob)throw Error('无法生成图片，请改用较小照片。');
      const file=new File([blob],name,{type:'image/png'});
      if(share && navigator.canShare?.({files:[file]})){
        await navigator.share({files:[file],title:'帮你写 · 已写原图'});
        status('已打开系统分享。');return;
      }
      const link=document.createElement('a');
      link.href=URL.createObjectURL(blob);link.download=name;
      document.body.append(link);
      link.click();link.remove();
      setTimeout(()=>URL.revokeObjectURL(link.href),60_000);
      status('已生成 '+plate.width+' × '+plate.height+' PNG。');
    } catch(error) {
      if(error.name!=='AbortError')status(error.message || '导出失败，请重试。');
    } finally {
      painting=false;$('save').disabled=$('share').disabled=false;
    }
  }

  let questions=[],position=null,group=0,revision=0,controller=null,region=[0,0,1,1],dragStart=null;
  const native=!!window.InkIsleNative?.vision,linux=!!document.querySelector('meta[name=help-bridge]');
  const secure=location.protocol==='https:'||location.protocol==='file:'||Vision.local(location.hostname);
  const allowLocal=!native&&!linux&&secure;
  $('transport').textContent=native?'Android 直接连接服务商，无需电脑。':linux?'Linux 应用直接连接服务商，无需 Windows。':
    secure?'浏览器直接连接。请选择允许跨域（CORS）的服务商。':'当前是未加密的局域网页面。输入密钥请使用 HTTPS 网站、离线文件或安装包。';
  $('secret').disabled=!secure;
  const crop=$('crop'),hint=$('regionHint');
  const rectangle=([a,b],[x,y])=>[Math.min(a,x),Math.min(b,y),Math.max(a,x),Math.max(b,y)];
  const validBox=([l,t,r,b])=>r-l>.006&&b-t>.006;
  function outline(c,box){
    if(!box)return;
    const w=c.canvas.width,h=c.canvas.height;
    const [x,y,r,b]=box.map((v,i)=>v*(i%2?h:w));
    c.save();c.fillStyle='#111a3d75';c.beginPath();c.rect(0,0,w,h);c.rect(x,y,r-x,b-y);c.fill('evenodd');
    c.strokeStyle='#5868fa';c.lineWidth=Math.max(2,w/320);c.strokeRect(x,y,r-x,b-y);c.restore();
  }
  function cropDraw(area=region){
    const c=crop.getContext('2d');
    c.drawImage(thumbnail,0,0,crop.width,crop.height);
    if(area[0]||area[1]||area[2]<1||area[3]<1)outline(c,area);
    if(textRoute()){hint.textContent='拖框选择要提取的题目。只会使用文字，不会传图。';return}
    if(localRoute()){hint.textContent='仅在设备上读取所选图片，不上传。';return}
    hint.textContent=area[0]||area[1]||area[2]<1||area[3]<1?'只发送亮框内的题区，不含后加的笔迹。':'将发送整张原图的缩放副本。可拖框排除姓名和无关内容。';
  }
  function cropPoint(e){
    const r=crop.getBoundingClientRect(),clamp=n=>Math.min(1,Math.max(0,n));
    return [clamp((e.clientX-r.left)/r.width),clamp((e.clientY-r.top)/r.height)];
  }
  crop.onpointerdown=e=>{
    if(!e.isPrimary||controller)return;
    crop.setPointerCapture(e.pointerId);dragStart=cropPoint(e);
  };
  crop.onpointermove=e=>{if(dragStart)cropDraw(rectangle(dragStart,cropPoint(e)))};
  crop.onpointercancel=()=>{dragStart=null;cropDraw()};
  crop.onpointerup=e=>{
    if(!dragStart)return;
    const next=rectangle(dragStart,cropPoint(e));dragStart=null;
    if((next[2]-next[0])*plate.width>=40&&(next[3]-next[1])*plate.height>=40){
      region=next;clearText();$('requestMsg').textContent='';$('ask').disabled=false;
    }else{
      $('ask').disabled=true;$('requestMsg').textContent='选区太小，请重新拖框或恢复整图。';
    }
    cropDraw();
  };
  $('resetArea').onclick=()=>{region=[0,0,1,1];clearText();cropDraw();$('ask').disabled=false;$('requestMsg').textContent=''};
  function imageRegion(area){
    const [x,y,r,b]=area.map((v,i)=>v*(i%2?plate.height:plate.width));
    const image=document.createElement('canvas'),ratio=Math.min(1,2048/Math.max(r-x,b-y));
    image.width=Math.max(1,Math.round((r-x)*ratio));image.height=Math.max(1,Math.round((b-y)*ratio));
    const c=image.getContext('2d');c.fillStyle='white';c.fillRect(0,0,image.width,image.height);
    c.drawImage(plate,x,y,r-x,b-y,0,0,image.width,image.height);
    const uri=image.toDataURL('image/jpeg',.92);
    image.width=image.height=1;
    if(!uri.startsWith('data:image/jpeg;'))throw Error('生成图片失败，请缩小选区。');
    return uri;
  }
  function provider(showImage,all=false){
    if(controller||loading)return;
    batch=all;
    $('batchNotice').hidden=!all;
    $('batchNotice').textContent=all?'确认后依次发送全部 '+book.doc.numPages+' 页原卷图像，每页附相邻页作参考，最多 '+book.doc.numPages+' 次请求，可能产生费用。请先检查全部页面有无个人信息。可中途停止。':'';
    $('ask').textContent=all?'确认发送整卷':'确认发送并作答';
    for(const el of [crop,hint,$('resetArea'),$('resetArea').previousElementSibling])el.hidden=all;
    if(position)finishBox(false);
    dragStart=null;$('configure').hidden=showImage;
    $('rangePanel').hidden=$('ask').hidden=!showImage;
    $('ask').disabled=false;
    $('requestMsg').textContent='';
    if(showImage){
      crop.width=thumbnail.width;crop.height=thumbnail.height;
      cropDraw();
    }
    $('provider').showModal();routeUI();$('provider').scrollTop=0;
  }
  const route=()=>$('route').value;
  const textRoute=()=>['text','localText'].includes(route());
  const localRoute=()=>route().startsWith('local');
  function destination(){
    const field=$('destination');
    if(localRoute()){field.textContent='本机处理 · 不向模型服务发送题目';return}
    let host;
    try{host=new URL(Vision.endpoint($(textRoute()?'textBase':'base').value,allowLocal)).host}
    catch{field.textContent='请填写并核对服务商地址。';return}
    const content=textRoute()?(batch?'整卷文字，优先使用已核对的整页题文':'仅题文，不附图片'):
      batch?'整卷原图及相邻页':region.join(',')==='0,0,1,1'?'本页整张原图':'框选的原图区域';
    field.textContent='发给 '+host+' · '+content;
  }
  function routeUI(){
    destination();
    $('useVision').textContent=localRoute()?'改用本地读图':'改用视觉 API';
    const local=localRoute(),text=textRoute();
    $('autoInk').parentElement.hidden=local;
    $('localFields').hidden=!local;$('remoteFields').hidden=local;
    $('visionFields').hidden=text;$('textFields').hidden=!text;
    $('projectorField').hidden=text;
    $('extractPanel').hidden=!text||batch;
    $('textSecret').disabled=!secure;
    $('ask').textContent=local?'在本机作答':text?batch?'扫描并发送整卷文字':$('transcript').value.trim()?'仅发送上方文字':'扫描并发送文字':batch?'确认发送整卷':'确认发送并作答';
    if(batch)$('batchNotice').textContent=local?'逐页在设备上处理，模型和题目均不上传。':
      text?'按页提取整卷文字并直接发给文字 API，不发图片。共 '+book.doc.numPages+' 页，可能计费。请先检查个人信息，带图题可返回后单独框选使用视觉 API。':
      '发送全部 '+book.doc.numPages+' 页原卷图像，每页附相邻页作参考。请检查隐私和费用。';
    if(!batch&&!$('rangePanel').hidden){
      $('previewTitle').textContent=text?'本机提取范围':local?'本机读图范围':'发送预览';
      if(text)hint.textContent='拖框选择要提取的题目。只有文字会用于作答。公式、上下标和图表请核对。';
      else if(local)hint.textContent='仅在设备上读取所选图片，不上传。';
      else cropDraw();
    }
  }
  function clearText(){
    $('transcript').value='';$('ocrHint').textContent='';
    if($('provider').open)routeUI();
  }
  $('transcript').oninput=()=>{routeUI();snapshot()};
  $('route').onchange=()=>{$('requestMsg').textContent='';routeUI()};
  $('useVision').onclick=()=>{$('route').value=localRoute()?'localImage':'vision';routeUI();$('provider').scrollTop=0};
  $('copyText').onclick=async()=>{
    const t=$('transcript');if(!t.value)return;
    try{await navigator.clipboard.writeText(t.value);$('ocrHint').textContent='文字已复制。'}
    catch{t.focus();t.select();$('ocrHint').textContent='已选中文字，请使用系统复制。'}
  };
  $('unload').onclick=async()=>{await DeviceModel.unload();$('weights').value=$('projector').value='';$('requestMsg').textContent='已释放本机模型。'};
  $('scan').onclick=()=>{
    $('route').value=localRoute()?'localText':'text';provider(true);if(!$('transcript').value.trim())$('extract').click();
  };
  $('extract').onclick=async()=>{
    if(controller||!plate||batch)return;
    const job=controller=new AbortController();
    waiting(true);$('requestMsg').textContent='正在本机提取文字…';
    try{
      const result=await Scan.extract(plate,region,job.signal,book,book?.index,$('ocrHint').textContent.startsWith('PDF 文字层'));
      job.signal.throwIfAborted();
      $('transcript').value=result.text;
      $('ocrHint').textContent=result.source+' · 请核对数学符号与上下标。'+(result.source==='PDF 文字层'?'再次扫描可改用 OCR。':'');
      $('requestMsg').textContent='';routeUI();$('transcript').scrollIntoView({block:'center'});
    }catch(e){$('requestMsg').textContent=e.message}
    finally{controller=null;waiting(false)}
  };
  async function answerPage(target,image,area,index,signal,context){
    const notify=msg=>$('requestMsg').textContent=(batch?'第 '+index+' 页 · ':'')+msg;
    let text,uri;
    if(target.textOnly){
      const saved=batch?book.states.get(index):null;
      const reuse=saved?.region?.join(',')==='0,0,1,1';
      text=batch?(reuse?saved.scanText?.trim()||'':''):$('transcript').value.trim();
      if(batch)target.extracted=text;
      if(!text){
        notify('正在本机提取题目…');
        const result=await Scan.extract(image,area,signal,book,index);
        text=result.text;
        if(!batch){$('transcript').value=text;$('ocrHint').textContent=result.source;routeUI()}else target.extracted=text;
      }
      if(text.length>18000)throw Error('文字超过 18000 字，请框选较小范围。');
    }else uri=batch?image.toDataURL('image/jpeg',.92):imageRegion(area);
    signal.throwIfAborted();
    const request={...target,text,image:uri,context,signal,notify};
    if(target.device)return DeviceModel.run(request);
    notify(text?'仅发送提取文字，正在作答…':'正在识题和作答…');
    return Vision.send(request);
  }
  function readProvider(){
    const textOnly=textRoute();
    if(localRoute()){
      const files=[$('weights').files[0],textOnly?null:$('projector').files[0]];
      if(!files[0]||!textOnly&&!files[1])throw Error('请选择 GGUF 主模型，直接读图还需配套 mmproj 文件。');
      return {device:true,files,gpu:$('gpuMode').checked,textOnly};
    }
    if(!secure)throw Error('当前连接不安全，请用 HTTPS、安装包或本地文件。');
    const url=Vision.endpoint($(textOnly?'textBase':'base').value,allowLocal);
    const model=$(textOnly?'textModel':'model').value.trim(),key=$(textOnly?'textSecret':'secret').value.trim();
    if(!model||model.length>180||/[\r\n]/.test(model))throw Error('请填写模型 ID。');
    if(!key&&!Vision.local(new URL(url).hostname))throw Error('请填写当前服务商的 API 密钥。');
    if(key&&!/^[!-~]{1,4096}$/.test(key))throw Error('密钥有空格或无效字符，请重新粘贴。');
    return {url,key,model,textOnly};
  }
  const deadline=target=>target.device?900000:Vision.local(new URL(target.url).hostname)?300000:185000;

  $('apiSetup').onclick=()=>provider(false);
  $('solve').onclick=()=>provider(true);
  $('closeProvider').onclick=()=>$('provider').close();
  $('provider').onclose=()=>{dragStart=null;controller?.abort()};
  $('provider').addEventListener('cancel',()=>controller?.abort());
  $('configure').onclick=()=>{
    try{readProvider();$('provider').close();$('apiSetup').textContent=localRoute()?'本地模型':'API 设置';status(localRoute()?'已选本地模型，作答时加载。':'接口已设定。识题前请核对发送范围。')}
    catch(e){$('requestMsg').textContent=e.message}
  };
  $('forget').onclick=()=>{
    for(const name of ['base','model','secret','textBase','textModel','textSecret','weights','projector'])$(name).value='';
    DeviceModel.unload();$('apiSetup').textContent='模型与 API';$('requestMsg').textContent='已清空本次会话的接口设置。';
  };
  $('textBase').oninput=()=>{destination();$('textSecret').value=''};
  $('base').oninput=()=>{destination();if($('secret').value){$('secret').value='';$('requestMsg').textContent='接口已更改，请重新填写密钥。'}};
  $('stop').onclick=()=>controller?.abort();
  function waiting(on){
    if(!on&&$('provider').open)routeUI();
    $('stop').hidden=!on;$('ask').hidden=on||$('rangePanel').hidden;
    for(const k of ['configure','forget','resetArea','model','base','secret','autoInk','doMarks','textModel','textBase','textSecret','route','transcript','extract','useVision','gpuMode','weights','projector','unload'])$(k).disabled=on||(['secret','textSecret'].includes(k)&&!secure);
  }
  $('ask').onclick=async()=>{
    if(controller||!plate||dragStart)return;
    const version=photoVersion,area=region.slice();
    let timeout,expired=false;
    try{
      const target=readProvider();
      if(batch){await solveBook(target);return}
      const image=plate;
      const request=controller=new AbortController();
      timeout=setTimeout(()=>{expired=true;request.abort()},deadline(target));
      waiting(true);
      $('requestMsg').textContent='正在识题和作答，请保持页面打开…';
      const reply=await answerPage(target,image,area,book?.index,request.signal);
      if(request.signal.aborted||version!==photoVersion)return;
      const next=Vision.parse(reply,area);
      if(target.textOnly)for(const q of next){q.box=q.prompt=null;q.trace={options:{}}}
      Anchors.refine(thumbnail,next,area);
      await Promise.all([globalThis.PersonalInk?.ready,MyHand.ready,...fontLoads]);
      if(request.signal.aborted||version!==photoVersion)return;
      questions=next;group=area.map(n=>Math.round(n*1000)).join(',');revision=newMarkSeed();
      $('requestMsg').textContent='';
      $('apiSetup').textContent=localRoute()?'本地模型':'API 设置';$('editAnswers').hidden=false;
      $('provider').close();
      if($('autoInk').checked&&!target.device)apply();
      else review();
    }catch(error){
      $('requestMsg').textContent=controller?.signal.aborted&&!expired?'已取消。':expired?'等待超时。未自动重试，请检查服务商状态。':error.message;
    }finally{clearTimeout(timeout);controller=null;waiting(false)}
  };
  window.addEventListener('pagehide',()=>{controller?.abort();$('secret').value=$('textSecret').value='';Scan.release();DeviceModel.unload()});
  function finishBox(reopen=true){
    position=null;
    $('frame').classList.remove('selecting');$('editAnswers').textContent='核对答案';
    requestPaint();if(reopen)review();
  }
  function review(){
    const root=$('rows');root.replaceChildren();
    questions.forEach(q=>{
      const card=document.createElement('article');
      const label=document.createElement('label'),pick=document.createElement('input');
      pick.type='checkbox';pick.checked=q.enabled!==false;pick.onchange=()=>q.enabled=pick.checked;
      label.append(pick,' 第 '+q.number+' 题　'+q.stem);
      const field=document.createElement('textarea');field.maxLength=700;field.value=q.answer;
      field.rows=q.type==='choice'?1:3;
      field.setAttribute('aria-label','第 '+q.number+' 题答案');
      field.oninput=()=>{q.answer=field.value;q.pending=false;q.enabled=pick.checked=true};
      const row=document.createElement('div');row.className='topline';
      if(q.type==='choice'){
        const direction=document.createElement('select');direction.setAttribute('aria-label','设问方向');
        direction.add(new Option('正向 · 划线','yes'));direction.add(new Option('逆向 · 圈词','no'));
        direction.value=q.negative?'no':'yes';direction.onchange=()=>q.negative=direction.value==='no';
        row.append(direction);
      }
      const frame=document.createElement('button');frame.className='secondary';frame.textContent=q.box?'重框答位':'框选答位';
      frame.onclick=()=>{
        $('answers').close();position={target:q};
        $('frame').classList.remove('pan');$('frame').classList.add('selecting');$('editAnswers').textContent='取消框选';
        canvas.scrollIntoView({block:'center'});requestPaint();
        status('请拖框标出第 '+q.number+' 题的空白答位，多选从左括号内侧开始。');
      };
      row.append(frame);card.append(label,field,row);
      const issue=q.issue||(!q.box?'需要框选答位':q.pending?'结果待确认，请核对并编辑':'');
      if(issue){const note=document.createElement('p');note.textContent=issue;note.className='caution';card.append(note)}
      root.append(card);
    });
    if(!$('answers').open)$('answers').showModal();
  }
  function apply(silent=false){
    const items=[];
    let skipped=0;
    for(const q of questions){
      if(q.enabled===false)continue;
      try{
        const settings={freedom:Number($('freedom').value),manner:$('manner').value,font:$('fontSet').value,marks:$('doMarks').checked&&!q.manual,resize:Number($('size').value)/43};
        const item=Sheet.layout(q,settings,(revision+q.printed*17327)>>>0);
        if(!q.manual&&q.type!=='choice'){
          const [l,t,r,b]=q.box;
          const width=Math.max(...item.forms.map(f=>f.w)),height=item.forms.reduce((sum,f)=>sum+f.bottom-f.top+6,0)-6;
          if(Math.min((r-l)*canvas.width/width,(b-t)*canvas.height/height)*22<Math.max(7,canvas.width*.009))
            throw Error('答位过小，请框选较大的空白处');
        }
        items.push(item);q.issue='';
      }catch(e){skipped++;q.issue=e.message}
    }
    if(items.length||!skipped){
      done.push({kind:'sheet',group,items});undone=[];historyChanged();
    }
    if($('answers').open)$('answers').close();
    status('AI 练习稿 · 识别 '+questions.length+' 题，已写 '+items.length+' 题'+(skipped?'，待核对 '+skipped+' 题。':'，可点「核对答案」修改。'));
    snapshot();if(skipped&&!silent)review();
  }
  $('editAnswers').onclick=()=>position?finishBox():review();
  $('closeAnswers').onclick=()=>$('answers').close();
  $('newGesture').onclick=()=>{revision=newMarkSeed();apply()};
  $('applyAnswers').onclick=()=>apply();
  $('addFont').onclick=()=>$('fontFile').click();
  $('fontFile').onchange=async event=>{
    const f=event.target.files[0];event.target.value='';
    if(!f)return;
    try{
      const name=await Sheet.loadFont(f);
      $('fontSet').add(new Option(f.name,name));$('fontSet').value=name;preview();
    }catch(e){status(e.message||'字体无法载入。')}
  };
  if(!globalThis.PersonalInk)$('fontSet').remove(0);
  $('fontSet').onchange=preview;
  $('freedom').oninput=preview;
  $('reroll').onclick=()=>{sampleSeed=newMarkSeed();preview()};
  MyHand.onchange(preview);MyHand.ready.then(preview);
  const fontLoads=[];
  for(const [label,chars,b64] of globalThis.HandFaces||[]){
    const file=new File([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],label+'.woff2');
    fontLoads.push(Sheet.loadFont(file,chars).then(name=>new Option(label,name)).catch(()=>status(label+' 载入失败。')));
  }

  Promise.all(fontLoads).then(options=>{
    for(const option of options)if(option)$('fontSet').add(option);
    preview();
  });
  $('manner').onchange=preview;
  $('demoInk').onclick=()=>{
    if(!plate||book||loading||controller||$('demoInk').hidden)return;
    const sample={"questions": [{"number": "1", "type": "choice", "stem": "下列函数中属于奇函数的是", "answer": "B", "box": [684, 164, 764, 228], "options": {"A": [60, 170, 100, 199], "B": [340, 170, 380, 199], "C": [520, 170, 560, 199], "D": [700, 170, 740, 199]}}, {"number": "2", "type": "work", "stem": "解方程", "answer": "解：(x-2)(x-3)=0\n所以 x_1=2，x_2=3", "box": null}]};
    region=[0,0,1,1];
    questions=Vision.parse(JSON.stringify({choices:[{message:{content:JSON.stringify(sample)}}]}),region);
    Anchors.refine(thumbnail,questions,region);
    group='0,0,1000,1000';revision=newMarkSeed();$('editAnswers').hidden=false;
    apply();
    status('预设答案演示 · '+$('status').textContent);
  };
  $('trial').onclick=()=>{
    const page=document.createElement('canvas');page.width=1080;page.height=760;
    const c=page.getContext('2d');
    c.fillStyle='#fffef9';c.fillRect(0,0,page.width,page.height);
    c.fillStyle='#546788';c.font='26px sans-serif';c.fillText('随堂练习     /     数学',64,65);
    c.strokeStyle='#cbd2dc';for(const y of [92,290,686]){c.beginPath();c.moveTo(64,y);c.lineTo(1016,y);c.stroke()}
    c.fillStyle='#24314a';c.font='36px sans-serif';
    c.fillText('1.  下列函数中，属于奇函数的是',64,166,610);
    c.fillText('（',698,166);c.fillText('）',842,166);
    ['A.  y = x²','B.  y = x³','C.  y = |x|','D.  y = 1'].forEach((v,i)=>c.fillText(v,70+240*i,246));
    c.fillText('2.  解方程  x² − 5x + 6 = 0 。',64,365);
    $('formula').value='B';$('size').value='37';preview();
    page.toBlob(async blob=>{
      if(!blob)return;
      await importPhoto({target:{files:[blob]}});
      if(plate&&!book){$('demoInk').hidden=false;status('选择笔迹后点「演示自动落笔」，无需 API。')}
    });
  };
  let stream=null;
  const video=$('video'),cameraBox=$('photoDialog');
  function release(){
    stream?.getTracks().forEach(t=>t.stop());stream=null;video.srcObject=null;
    $('capture').disabled=true;
  }
  $('stopCamera').onclick=()=>cameraBox.close();
  $('otherFile').onclick=()=>{cameraBox.close();openInput('library')};
  cameraBox.onclose=release;
  window.addEventListener('pagehide',release);
  $('take').onclick=async()=>{
    if(native||!navigator.mediaDevices?.getUserMedia||/Android|iPhone|iPad/.test(navigator.userAgent))
      return openInput('camera');
    cameraBox.showModal();$('photoHint').textContent='正在启动摄像头…';
    try{
      const device=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:2560},height:{ideal:1920}},audio:false});
      if(!cameraBox.open){device.getTracks().forEach(t=>t.stop());return}
      stream=device;video.srcObject=device;await video.play();
      $('capture').disabled=false;$('photoHint').textContent='保留题目四角，尽量正对镜头，避开反光。';
    }catch{release();$('photoHint').textContent='摄像头不可用，请检查权限或选择本地图片。'}
  };
  $('capture').onclick=()=>{
    const snapshot=document.createElement('canvas');
    snapshot.width=video.videoWidth;snapshot.height=video.videoHeight;
    if(!snapshot.width||!snapshot.height)return;
    snapshot.getContext('2d').drawImage(video,0,0);
    cameraBox.close();
    snapshot.toBlob(blob=>{if(blob)importPhoto({target:{files:[blob]}})},'image/jpeg',.97);
  };
  $('choose').onclick=$('replace').onclick=()=>openInput('library');
  $('camera').onchange=$('library').onchange=importPhoto;
  $('undo').onclick=()=>{if(done.length){undone.push(done.pop());historyChanged()}};
  $('redo').onclick=()=>{if(undone.length){done.push(undone.pop());historyChanged()}};
  $('save').onclick=()=>exportPhoto(false);
  $('share').onclick=()=>exportPhoto(true);
  $('help').onclick=()=>$('guide').showModal();
  $('formula').oninput=()=>{status('');preview()};
  $('size').oninput=preview;
  for(const c of document.querySelectorAll('[data-mode]')) c.onclick=()=>setMode(c.dataset.mode);
  for(const c of document.querySelectorAll('[data-example]')) c.onclick=()=>{$('formula').value=c.dataset.example;status('');preview()};
  if(typeof window.InkIsleNative?.openDesktop==='function'){
    $('desktop').hidden=false;$('desktop').onclick=()=>window.InkIsleNative.openDesktop();
  }

  const demo=$('sample').getContext('2d');
  demo.translate(310,118);demo.rotate(-.064);demo.translate(-310,-118);
  demo.fillStyle='#ffffff';
  demo.shadowBlur=23;demo.shadowColor='#6370b34a';demo.shadowOffsetY=8;
  demo.fillRect(77,21,473,181);
  demo.shadowBlur=0;demo.shadowOffsetY=0;
  demo.strokeStyle='#dce5f9';demo.lineWidth=1;
  for(const y of [53,85,117,149,181]){
    demo.beginPath();demo.moveTo(106,y);demo.lineTo(520,y);demo.stroke();
  }
  demo.strokeStyle='#303867';demo.lineCap=demo.lineJoin='round';
  Ink.write(demo,Ink.formula('x_1^2+x_2^2=25'),115,54,1.6,16);
  Ink.write(demo,Ink.formula('SO_4^{2-}'),116,117,1.5,7);
  Ink.paint(demo,{kind:'tick',points:[[.69,.33]],size:152,seed:22},630,230);
  Ink.paint(demo,{kind:'scribble',points:[[.45,.58],[.65,.73]],size:99,seed:13},630,230);
  preview();
  globalThis.PersonalInk?.ready?.then(preview);
  if(location.protocol!=='file:' && 'serviceWorker' in navigator){
    navigator.serviceWorker.register('./sw.js').catch(()=>{});
  }
})();
