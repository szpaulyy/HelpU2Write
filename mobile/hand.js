'use strict';
// Single-row segmentation. The image stays in this closure. Persistence accepts
// only bounded transparent glyphs, never an uploaded photo or an API setting.
const MyHand=(()=>{
  const $=id=>document.getElementById(id),msg=s=>$('handMsg').textContent=s;
  const key='helpu2write.glyphs.1',mobile=window.InkIsleNative;
  const token=document.querySelector('meta[name=help-bridge]')?.content;
  const view=$('handView'),dialog=$('handDialog'),full=[0,0,1,1];
  const clamp=(n,l,r)=>Math.max(l,Math.min(r,n));
  const median=a=>a.length?a.sort((x,y)=>x-y)[a.length>>1]:1;
  let savedData='[]';
  let source=null,area=full,drag=null,selected=null,scan=null,tiles=[],records=[],stream=null,seq=0;
  let glyphs=new Map(),profile={},change=()=>{},saving=false,seed=113;
  async function storage(value){
    if(token){
      const response=await fetch('/handwriting',{method:value===undefined?'GET':'POST',headers:{'X-Help-Token':token,'Content-Type':'application/json'},
        body:value,cache:'no-store',credentials:'omit',redirect:'error'});
      if(!response.ok)throw Error('无法访问本机笔迹库。');
      return response.text();
    }
    if(mobile?.readInk){
      if(value===undefined)return mobile.readInk();
      if(!mobile.storeInk(value))throw Error('设备空间不足，笔迹未保存。');
      return;
    }
    if(value===undefined)return localStorage.getItem(key);
    if(value==='[]')localStorage.removeItem(key);else localStorage.setItem(key,value);
  }
  function install(list){
    records=list;glyphs=new Map();
    for(const row of records){
      if(!glyphs.has(row.ch))glyphs.set(row.ch,[]);
      glyphs.get(row.ch).push(row);
    }
    const han=records.filter(r=>/[一-鿿]/.test(r.ch)),pool=han.length>=3?han:records;
    const bias=Math.min(1,pool.length/6);
    profile={width:1+bias*clamp(median(pool.map(r=>r.image.naturalWidth/r.image.naturalHeight))-.96,-.16,.15),
      lean:bias*clamp(median(pool.map(r=>r.lean)),-.17,.17),
      weight:1+bias*clamp((median(pool.map(r=>r.thick))-.062)*3,-.18,.25)};
    let option=$('fontSet').querySelector('[value="mine"]');
    if(list.length&&!option){option=new Option('我的笔迹','mine');$('fontSet').add(option)}
    if(!list.length)option?.remove();
    $('handTry').hidden=!list.length;
    $('handInfo').textContent=list.length?'本机已收录 '+glyphs.size+' 个字，'+list.length+' 份写法。':'拍一行自己的字，建立本机笔迹库。';
    $('handList').replaceChildren();
    for(const [ch,rows] of glyphs){
      const button=document.createElement('button');
      button.append(rows[0].image.cloneNode(),ch+' ×'+rows.length+' 删除');
      button.onclick=()=>{if(confirm('删除「'+ch+'」的全部样本？'))commit(records.filter(r=>r.ch!==ch))};
      $('handList').append(button);
    }
    $('handText').value=[...glyphs.keys()].slice(0,10).join('');
    test();change();
  }
  async function commit(list){
    if(saving)return false;
    saving=true;$('handSave').disabled=true;
    try{
      const data=JSON.stringify(list.map(({ch,png,lean,thick})=>({ch,png,lean,thick})));
      if(data.length>3300000||list.length>800)throw Error('字库已满，请先删除不需要的样本。');
      if(savedData===null)throw Error('请检查本地存储权限。');
      if((await storage()||'[]')!==savedData)throw Error('字库已在其他窗口更改，请先保存试卷后刷新再操作。');
      await storage(data);savedData=data;install(list);return true;
    }catch(e){msg('保存失败，原字库未改动。'+e.message);return false}
    finally{saving=false;$('handSave').disabled=false}
  }
  function glyph(ch,n){
    const list=glyphs.get(ch);if(!list)return null;
    const {image}=list[(n>>>0)%list.length],sw=image.naturalWidth,sh=image.naturalHeight;
    const han=/[一-鿿]/.test(ch),small=/[aceimnorsuvwxz]/.test(ch);
    const k=Math.min((small?13:han?20:19)/sh,20/sw),w=sw*k,h=sh*k;
    return {w:w+2.5,lines:[],stamps:[{image,sw,sh,sx:0,sy:0,x:1,y:han?11-h/2:20-h+(/[gjpqy]/.test(ch)?4:0),w,h,own:true}]};
  }
  function test(){
    if(!records.length)return;
    const canvas=$('handSample'),c=canvas.getContext('2d'),value=$('handText').value;
    c.clearRect(0,0,canvas.width,canvas.height);
    try{
      const form=Sheet.form(value,'mine',seed),k=Math.min(4,828/form.w,118/(form.bottom-form.top));
      c.strokeStyle='#141521';c.lineCap=c.lineJoin='round';
      Ink.write(c,form,(880-form.w*k)/2,(145-(form.bottom-form.top)*k)/2,k,seed);
      const missing=[...new Set([...value].filter(ch=>/[一-鿿a-zA-Z0-9]/.test(ch)&&!glyphs.has(ch)))];
      $('handMatch').textContent=missing.length?'尚未采集「'+missing.join('')+'」，用内置字形按你的宽窄、倾角和粗细补写。':'已采集的字用你的单字样本。再次拍摄可增加写法。';
    }catch(e){$('handMatch').textContent=e.message}
  }
  function clearReview(){
    tiles=[];scan=null;$('handTiles').replaceChildren();$('handReview').hidden=true;
  }
  function stop(){
    stream?.getTracks().forEach(t=>t.stop());stream=null;
    $('handVideo').srcObject=null;$('cameraHand').hidden=true;
  }
  function release(){
    ++seq;stop();source=null;area=full;drag=null;clearReview();
    view.width=view.height=1;$('handInput').value='';$('handEdit').hidden=true;
    $('handCapture').value=$('handFile').value='';
  }
  function paint(){
    if(!source)return;
    const c=view.getContext('2d'),w=view.width,h=view.height;
    c.drawImage(source,0,0);
    const [x,y,r,b]=area.map((v,i)=>v*(i%2?h:w));
    c.fillStyle='#10184478';c.beginPath();c.rect(0,0,w,h);c.rect(x,y,r-x,b-y);c.fill('evenodd');
    c.strokeStyle='#3a5bdf';c.lineWidth=Math.max(2,w/330);c.strokeRect(x,y,r-x,b-y);
    if(scan)for(const cut of scan.cuts.slice(1,-1)){
      c.beginPath();c.moveTo(scan.x+cut,y);c.lineTo(scan.x+cut,b);c.stroke();
    }
  }
  function show(image,w,h){
    const k=Math.min(1,1900/Math.max(w,h));
    if(!w||!h||Math.min(w,h)<28)throw Error('图片太小，请靠近一点重拍。');
    const c=document.createElement('canvas');view.width=c.width=Math.round(w*k);view.height=c.height=Math.round(h*k);
    const g=c.getContext('2d',{willReadFrequently:true});g.fillStyle='#fff';g.fillRect(0,0,c.width,c.height);g.drawImage(image,0,0,c.width,c.height);
    source=c;area=full;clearReview();msg('');$('handEdit').hidden=false;paint();
    view.scrollIntoView({block:'center'});
  }
  async function pick(e){
    const file=e.target.files[0];e.target.value='';if(!file)return;
    const id=++seq;stop();
    try{
      if(file.size>32*1024*1024)throw Error('照片应小于 32 MB。');
      const image=await createImageBitmap(file);
      try{if(id===seq)show(image,image.width,image.height)}finally{image.close()}
    }catch(e){msg('请换一张清晰的照片。'+e.message)}
    finally{if(e.target.id==='handCapture'&&id===seq)mobile?.discardPhoto?.()}
  }
  function point(e){
    const rect=view.getBoundingClientRect();
    return [clamp((e.clientX-rect.left)/rect.width,0,1),clamp((e.clientY-rect.top)/rect.height,0,1)];
  }
  view.onpointerdown=e=>{
    if(!source||!e.isPrimary)return;
    view.setPointerCapture(e.pointerId);drag=point(e);selected=null;
    if(scan)for(let i=1;i<scan.cuts.length-1;i++){
      if(Math.abs((scan.x+scan.cuts[i])/view.width-drag[0])*view.getBoundingClientRect().width<9){selected=i;break}
    }
  };
  view.onpointermove=e=>{
    if(!drag)return;
    const [x,y]=point(e);
    if(selected!==null){
      const a=scan.cuts;a[selected]=clamp(Math.round(x*view.width-scan.x),a[selected-1]+3,a[selected+1]-3);
    }else{
      clearReview();area=[Math.min(x,drag[0]),Math.min(y,drag[1]),Math.max(x,drag[0]),Math.max(y,drag[1])];
    }
    paint();
  };
  view.onpointercancel=view.onpointerup=()=>{
    drag=null;if(selected!==null&&scan)review();selected=null;
    if((area[2]-area[0])*view.width<10||(area[3]-area[1])*view.height<14)area=full;
    paint();
  };
  // Local background subtraction handles uneven illumination. Projection minima
  // near the expected spacing keep the components of each Chinese glyph together.
  function split(){
    clearReview();paint();
    const letters=Array.from($('handInput').value.normalize('NFKC').replace(/\s/g,''));
    if(!letters.length||letters.length>24||letters.some(ch=>!/[一-鿿a-zA-Z0-9]/.test(ch)))
      return msg('输入 1 至 24 个汉字、字母或数字。请分开框选，避开标点。');
    const [x,y,r,b]=area.map((v,i)=>Math.round(v*(i%2?view.height:view.width)));
    const w=r-x,h=b-y;
    if(h<18||w<letters.length*7)return msg('选区分辨率不足，请放大重拍。');
    const pixels=source.getContext('2d').getImageData(x,y,w,h).data;
    const a=new Uint8Array(w*h),s=new Float64Array((w+1)*(h+1)),stride=w+1;
    for(let j=0;j<h;j++){
      let row=0;
      for(let i=0;i<w;i++){
        const p=j*w+i;
        a[p]=(.3*pixels[p*4]+.58*pixels[p*4+1]+.12*pixels[p*4+2])|0;
        row+=a[p];s[(j+1)*stride+i+1]=row+s[j*stride+i+1];
      }
    }
    const radius=clamp(Math.round(Math.min(h,w/letters.length)*.23),8,95),cut=+$('handCut').value;
    const projection=new Uint32Array(w);
    for(let j=0;j<h;j++)for(let i=0;i<w;i++){
      const l=Math.max(0,i-radius),t=Math.max(0,j-radius),rr=Math.min(w,i+radius),bb=Math.min(h,j+radius);
      const m=(s[bb*stride+rr]-s[t*stride+rr]-s[bb*stride+l]+s[t*stride+l])/((rr-l)*(bb-t));
      const p=j*w+i;a[p]=clamp((m-a[p]-cut+12)*8,0,255);if(a[p]>80)projection[i]++;
    }
    const minCount=Math.max(1,h*.005),first=projection.findIndex(n=>n>minCount),last=projection.findLastIndex(n=>n>minCount);
    if(first<0||last-first<letters.length*4)return msg('没有找到清楚的笔画，请调低去底强度或重新框选。');
    const step=(last+1-first)/letters.length,cuts=[0];
    for(let i=1;i<letters.length;i++){
      const center=first+step*i;
      let at=Math.round(center),best=Infinity;
      for(let n=Math.ceil(center-.35*step);n<center+.35*step;n++){
        const cost=projection[n]+.6*(projection[n-1]+projection[n+1])+Math.abs(n-center)/step*h*.23;
        if(cost<best){best=cost;at=n}
      }
      cuts.push(at);
    }
    cuts.push(w);scan={a,w,h,x,cuts,letters};review();paint();
  }
  function tile(i){
    const {a,w,h,cuts,letters}=scan;
    let left=w,top=h,right=0,bottom=0,count=0,sx=0,sy=0,xy=0,yy=0,edges=0;
    for(let y=0;y<h;y++)for(let x=cuts[i];x<cuts[i+1];x++){
      const p=y*w+x;
      if(a[p]<90)continue;
      if(!(a[p+1]>60||a[p-1]>60||a[p+w]>60||a[p-w]>60))continue;
      left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y);
      count++;sx+=x;sy+=y;xy+=x*y;yy+=y*y;
      for(const d of [-1,1,w,-w])if(!(a[p+d]>=90))edges++;
    }
    const width=right-left+1,height=bottom-top+1;
    if(count<18||height<6||width<2||count>width*height*.92)return null;
    const original=document.createElement('canvas');original.width=width;original.height=height;
    const c=original.getContext('2d'),out=c.createImageData(width,height);
    for(let j=0;j<height;j++)for(let k=0;k<width;k++){
      const p=(j*width+k)*4;out.data[p]=21;out.data[p+1]=22;out.data[p+2]=29;out.data[p+3]=a[(top+j)*w+left+k];
    }
    c.putImageData(out,0,0);
    const small=document.createElement('canvas'),scale=Math.min(1,96/Math.max(width,height));
    small.width=Math.max(1,Math.round(width*scale));small.height=Math.max(1,Math.round(height*scale));
    small.getContext('2d').drawImage(original,0,0,small.width,small.height);
    const png=small.toDataURL(),image=new Image();image.src=png;
    return {ch:letters[i],image,png,lean:clamp((xy-sx*sy/count)/Math.max(1,yy-sy*sy/count),-.26,.26),
      thick:clamp(2*count/Math.max(edges,1)/height,.015,.2)};
  }
  function review(){
    msg('');$('handTiles').replaceChildren();tiles=[];
    for(const [i,ch] of scan.letters.entries()){
      const entry=tile(i),label=document.createElement('label');
      if(entry){
        const check=document.createElement('input');check.type='checkbox';check.checked=true;
        tiles.push({entry,check});label.append(entry.image,check,ch);
      }else label.textContent=ch+' 未识别';
      $('handTiles').append(label);
    }
    $('handReview').hidden=false;$('handSave').disabled=!tiles.length;
  }
  $('handSave').onclick=async()=>{
    const rows=tiles.filter(t=>t.check.checked).map(t=>t.entry);
    if(!rows.length)return msg('至少勾选一个字。');
    await Promise.all(rows.map(r=>r.image.decode()));
    const next=records.slice();
    for(const row of rows){
      if(next.some(r=>r.ch===row.ch&&r.png===row.png))continue;
      if(next.filter(r=>r.ch===row.ch).length>=8)next.splice(next.findIndex(r=>r.ch===row.ch),1);
      next.push(row);
    }
    if(await commit(next)){
      $('handText').value=rows.map(r=>r.ch).join('');test();clearReview();paint();
      $('fontSet').value='mine';change();msg('已在本机保存。可再框选一行，或继续拍照。');
      $('handTry').scrollIntoView({block:'center'});
    }
  };
  $('handRotate').onclick=()=>{
    const c=document.createElement('canvas');c.width=source.height;c.height=source.width;
    const g=c.getContext('2d');g.translate(c.width,0);g.rotate(Math.PI/2);g.drawImage(source,0,0);
    show(c,c.width,c.height);
  };
  $('handWhole').onclick=()=>{area=full;clearReview();paint()};
  $('handInput').oninput=()=>{clearReview();paint()};
  $('handCut').onchange=()=>{if(scan)split()};
  $('handSplit').onclick=split;
  $('handPick').onclick=()=>$('handFile').click();
  $('handFile').onchange=$('handCapture').onchange=pick;
  $('handCamera').onclick=async()=>{
    if(mobile||!navigator.mediaDevices?.getUserMedia||/Android|iPhone|iPad/.test(navigator.userAgent))return $('handCapture').click();
    stop();const id=++seq;
    try{
      const s=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:1920}},audio:false});
      if(id!==seq||!dialog.open){s.getTracks().forEach(t=>t.stop());return}
      stream=s;$('cameraHand').hidden=false;$('handVideo').srcObject=s;await $('handVideo').play();
    }catch{stop();msg('无法使用相机，请改用选笔迹照片。')}
  };
  $('handSnap').onclick=()=>{const v=$('handVideo');if(v.videoWidth){show(v,v.videoWidth,v.videoHeight);stop()}};
  $('handStop').onclick=stop;
  $('handAgain').onclick=()=>{seed=(seed*1664525+1013904223)>>>0;test()};
  $('handText').oninput=test;
  $('handUse').onclick=()=>{$('fontSet').value='mine';change();dialog.close()};
  $('handDelete').onclick=async()=>{if(confirm('清除本机全部笔迹样本？原先导出的图片和 PDF 不会改变。')&&await commit([])){release();msg('已清除本机字库。')}};
  $('handClose').onclick=()=>dialog.close();
  dialog.onclose=release;window.addEventListener('pagehide',release);
  $('myHand').onclick=()=>{dialog.showModal();dialog.scrollTop=0;test()};
  $('myHand').disabled=true;
  const ready=(async()=>{
    try{
      savedData=await storage()||'[]';
      const list=JSON.parse(savedData);
      if(!Array.isArray(list)||list.length>800)throw Error();
      for(const r of list){
        if(!Number.isFinite(r.lean)||!Number.isFinite(r.thick)||!/^[一-鿿a-zA-Z0-9]$/.test(r.ch)||!r.png.startsWith('data:image/png;base64,iVBOR')||r.png.length>60000)throw Error();
        r.image=new Image();r.image.src=r.png;await r.image.decode();
        if(r.image.naturalWidth>96||r.image.naturalHeight>96)throw Error();
      }
      install(list);if(list.length)$('fontSet').value='mine';
    }catch{savedData=null;msg('无法读取设备字库，已暂停写入。请检查本地存储权限后重试。')}
  })();
  ready.finally(()=>{$('myHand').disabled=false});
  return {ready,glyph,profile:()=>profile,onchange:f=>change=f};
})();
