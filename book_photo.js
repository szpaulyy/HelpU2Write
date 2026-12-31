'use strict';
// A blank page stays local until the user reviews the exact outbound payload.
let nextPen={}, apiSession=null;
// Map the destination rectangle to the selected camera quadrilateral.
// Sampling from the original pixels avoids cracks along imaginary triangles.
function flattenPhoto(src,corners){
  if(corners.length!==4)throw Error('请按顺序点齐四角。');
  const points=corners.map(([x,y])=>[x*(src.width-1),y*(src.height-1)]);
  const lengths=points.map(([x,y],i)=>{
    const [a,b]=points[(i+1)%4],[c,d]=points[(i+2)%4];
    const len=Math.hypot(a-x,b-y),next=Math.hypot(c-a,d-b);
    if(len<79||((a-x)*(d-b)-(b-y)*(c-a))<.18*len*next)throw Error('角点过近或顺序有误，请从左上角开始顺时针选择。');
    return len;
  });
  const [[ax,ay],[bx,by],[cx,cy],[dx,dy]]=points;
  const w=Math.max(lengths[0],lengths[2]),h=Math.max(lengths[1],lengths[3]);
  const factor=Math.min(1,2600/Math.max(w,h)),flat=el('canvas');
  flat.width=Math.round(w*factor);flat.height=Math.round(h*factor);
  const x1=bx-cx,x2=dx-cx,y1=by-cy,y2=dy-cy;
  const x3=ax-bx+cx-dx,y3=ay-by+cy-dy,det=x1*y2-x2*y1;
  const g=(x3*y2-x2*y3)/det,k=(x1*y3-x3*y1)/det;
  const a=bx*(g+1)-ax,b=dx*(k+1)-ax,d=by*(g+1)-ay,e=dy*(k+1)-ay;
  const pixels=src.getContext('2d').getImageData(0,0,src.width,src.height).data;
  const ctx=flat.getContext('2d'),out=ctx.createImageData(flat.width,flat.height);
  for(let j=0,p=0;j<flat.height;j++){
    const v=j/(flat.height-1);
    for(let i=0;i<flat.width;i++,p+=4){
      const u=i/(flat.width-1),z=g*u+k*v+1;
      const x=Math.min(src.width-1,Math.max(0,(a*u+b*v+ax)/z)),y=Math.min(src.height-1,Math.max(0,(d*u+e*v+ay)/z));
      const l=Math.min(src.width-2,Math.floor(x)),t=Math.min(src.height-2,Math.floor(y));
      const s=x-l,r=y-t,at=(t*src.width+l)*4,below=at+src.width*4;
      for(let ch=0;ch<3;ch++){
        out.data[p+ch]=((1-s)*pixels[at+ch]+s*pixels[at+4+ch])*(1-r)+
                       ((1-s)*pixels[below+ch]+s*pixels[below+4+ch])*r;
      }
      out.data[p+3]=255;
    }
  }
  ctx.putImageData(out,0,0);
  flat.toSource=[a,b,ax,d,e,ay,g,k,1];
  return flat;
}
function setupPhotos(){
  const panel=$('#photoPanel'),video=$('#stream'),canvas=$('#snapshot'),frame=$('#frame');
  const info=t=>$('#photoInfo').textContent=t;
  let selection=null,start=null,live=null,serial=0;
  let corners=null,backup=null,handle=-1;
  let source=null,backupTransform=null;
  const guide=el('canvas'),manual=btn('手动四角',()=>{reset();corners=[];showCorners()});
  const undoPoint=btn('撤回一点',()=>{corners?.pop();showCorners()});
  const flatten=btn('拉正预览',()=>{
    try{
      const output=flattenPhoto(canvas,corners||[]);
      const copy=el('canvas');copy.width=canvas.width;copy.height=canvas.height;
      copy.getContext('2d').drawImage(canvas,0,0);
      backupTransform=source.map;
      const scale=[output.width-1,0,0,0,output.height-1,0,0,0,1];
      source.map=product3(scale,product3(inverse3(output.toSource),source.map));
      setImage(output,output.width,output.height,false,true);
      backup=copy;restore.hidden=false;
      info('已在本机拉正，可继续框选题区。若拉伸不合适，请还原重选。');
    }catch(err){info(err.message)}
  });
  const restore=btn('还原照片',()=>{if(backup){
    source.map=backupTransform;setImage(backup,backup.width,backup.height,false,true);
  }});
  const actions=[manual,undoPoint,flatten,restore];
  actions.forEach((b,i)=>{b.hidden=true;b.id=['corners','undoPoint','flatten','restorePhoto'][i]});
  $('#recognize').before(...actions);
  guide.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none;background:transparent;box-shadow:none';
  guide.hidden=true;frame.append(guide);
  function showCorners(){
    if(!corners)return;
    guide.width=Math.max(1,Math.round(canvas.clientWidth*2));
    guide.height=Math.max(1,Math.round(canvas.clientHeight*2));
    guide.hidden=false;manual.hidden=true;undoPoint.hidden=!corners.length;flatten.hidden=corners.length!==4;
    $('#recognize').hidden=true;
    const c=guide.getContext('2d'),points=corners.map(([x,y])=>[x*guide.width,y*guide.height]);
    c.strokeStyle='#087d61';c.lineWidth=5;c.beginPath();
    points.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
    if(points.length===4){c.closePath();c.fillStyle='#13a17b22';c.fill()}
    c.stroke();
    for(const [x,y] of points){
      c.beginPath();c.arc(x,y,14,0,Math.PI*2);c.fillStyle='#fff';c.fill();c.stroke();
    }
    info(corners.length===4?'可拖动角点微调，再点「拉正预览」。':'依次点左上、右上、右下、左下。下一点选'+['左上角','右上角','右下角','左下角'][corners.length]+'。');
  }
  function stop(){
    serial++;
    live?.getTracks().forEach(t=>t.stop());live=null;video.srcObject=null;
    video.hidden=$('#shoot').hidden=true;
  }
  function reset(){
    start=selection=null;$('#selection').hidden=true;
    corners=null;handle=-1;guide.hidden=undoPoint.hidden=flatten.hidden=true;
    manual.hidden=$('#recognize').hidden=frame.hidden;
  }
  function setImage(src,w,h,rotate=false,reuse=false){
    if(!reuse&&(w*h>32000000||Math.max(w,h)>16384))return info('请选用 3200 万像素以内、最长边不超过 16384 的图片。');
    reset();backup=null;restore.hidden=true;
    const scale=Math.min(1,2600/Math.max(w,h));
    canvas.width=Math.round((rotate?h:w)*scale);canvas.height=Math.round((rotate?w:h)*scale);
    const c=canvas.getContext('2d');c.fillStyle='white';c.fillRect(0,0,canvas.width,canvas.height);
    if(rotate){c.translate(canvas.width,0);c.rotate(Math.PI/2)}
    c.drawImage(src,0,0,rotate?canvas.height:canvas.width,rotate?canvas.width:canvas.height);
    if(!reuse){
      const raw=el('canvas');raw.width=w;raw.height=h;
      raw.getContext('2d').drawImage(src,0,0);
      const sx=canvas.width/w,sy=canvas.height/h;
      source={raw,map:[sx,0,(sx-1)/2,0,sy,(sy-1)/2,0,0,1]};
    }else if(rotate){
      source.map=product3([0,-1,h-1,1,0,0,0,0,1],source.map);
    }
    stop();
    for(const node of [frame,manual,$('#rotate'),$('#clearCrop'),$('#recognize')])node.hidden=false;
    info('整页斜拍时保留纸张四角，便于自动校正。也可拖动框选一道题。');
  }
  $('#rotate').onclick=async()=>{
    const copy=await createImageBitmap(canvas);
    setImage(copy,copy.width,copy.height,true,true);copy.close();
  };
  $('#clearCrop').onclick=()=>{reset();info('已选全图，可拖动框选或手动校正四角。')};
  function point(e){
    const r=canvas.getBoundingClientRect();
    return [Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),Math.min(1,Math.max(0,(e.clientY-r.top)/r.height))];
  }
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId);
    if(!corners){reset();start=point(e);return}
    const p=point(e);
    handle=corners.findIndex(([x,y])=>Math.hypot((x-p[0])*canvas.clientWidth,(y-p[1])*canvas.clientHeight)<19);
    if(handle<0&&corners.length<4){handle=corners.length;corners.push(p)}
    showCorners();
  };
  canvas.onpointermove=e=>{
    if(corners&&handle>=0){corners[handle]=point(e);showCorners();return}
    if(!start)return;
    const [x,y]=start,[r,b]=point(e),box=$('#selection');
    selection=[Math.min(x,r),Math.min(y,b),Math.abs(r-x),Math.abs(b-y)];
    box.hidden=false;
    ['left','top','width','height'].forEach((name,i)=>box.style[name]=100*selection[i]+'%');
  };
  canvas.onpointerup=e=>{canvas.onpointermove(e);start=null;handle=-1;if(selection&&(selection[2]<.01||selection[3]<.01))reset()};
  canvas.onpointercancel=()=>{if(corners)handle=-1;else reset()};
  $('#closePhoto').onclick=()=>panel.close();
  panel.onclose=()=>{stop();frame.hidden=true;reset();source=backupTransform=backup=null;restore.hidden=true;canvas.width=canvas.height=1};
  window.addEventListener('pagehide',stop);
  $('#filePhoto').onclick=()=>$('#photoFile').click();
  $('#photoFile').onchange=async e=>{
    const f=e.target.files[0];e.target.value='';if(!f)return;
    stop();const ticket=serial;
    if(f.size>32*1024*1024||!['image/jpeg','image/png','image/webp'].includes(f.type))return info('请选择 32 MB 以内的 JPG、PNG 或 WebP。');
    try{
      const im=await createImageBitmap(f,{imageOrientation:'from-image'});
      try{if(ticket===serial&&panel.open)setImage(im,im.width,im.height)}finally{im.close()}
    }catch{info('照片读取失败，请改用 JPG 或 PNG。')}
  };
  $('#shoot').onclick=()=>{
    if(video.videoWidth&&video.readyState>=2)setImage(video,video.videoWidth,video.videoHeight);
    else info('等待摄像头画面…');
  };
  async function openPhoto(camera,file=null){
    if(working||!guard())return;
    stop();reset();
    for(const node of [frame,...actions,$('#rotate'),$('#clearCrop'),$('#recognize')])node.hidden=true;
    panel.showModal();
    if(file)return $('#photoFile').onchange({target:{files:[file]}});
    if(!camera){info('支持 JPG、PNG 和 WebP。');$('#photoFile').click();return}
    const ticket=serial;info('正在请求摄像头权限…');
    try{
      const media=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:2560},height:{ideal:1920}},audio:false});
      if(!panel.open||ticket!==serial){media.getTracks().forEach(t=>t.stop());return}
      live=media;video.srcObject=media;video.hidden=$('#shoot').hidden=false;
      await video.play();info('将四角纳入画面，避开灯光倒影后拍下。');
    }catch{if(ticket===serial)info('摄像头不可用，可以选择已有图片。')}
  }
  $('#recognize').onclick=safe(async()=>{
    const [x,y,w,h]=(selection||[0,0,1,1]).map((v,i)=>Math.round(v*(i%2?canvas.height:canvas.width)));
    if(w<80||h<80){info('请扩大选区或使用更清晰的原图。');return}
    const c=el('canvas');c.width=w;c.height=h;c.getContext('2d').drawImage(canvas,x,y,w,h,0,0,w,h);
    const file=await new Promise(r=>c.toBlob(r,'image/png'));
    if(!file){info('无法读取截图，请重试。');return}
    const manualCorrection=!!backup;
    const photo={raw:source.raw,map:product3([1,0,-x,0,1,-y,0,0,1],source.map),w,h};
    panel.close();
    await importBook(file,'photo','拍照练习');
    if(doc?.layoutOnly&&doc.questions.some(q=>!q.hold)){
      if(manualCorrection)(doc.photoCorrection??={}).manual=true;
      if(doc.photoCorrection?.matrix?.length===9){
        photoSources.set(doc,photo);
        $('#downloadPhoto').hidden=false;
      }
      $('#provider').onclick();
    }
  });
  const camera=btn('拍照',()=>openPhoto(true),'solid'),file=btn('导入图片',()=>openPhoto(false));
  camera.id='camera';file.id='choosePhoto';$('#pdf').before(camera,file);
  file.importImage=f=>openPhoto(false,f);
}
function placementButtons(buttons,q){
  if(!doc.layoutOnly)return;
  function select(region){
    const run=safe(async()=>{
      const clone={...q,placement:region};
      const ink=q.answer?await writeInk(clone,q.answer,doc.style||'personal'):[];
      q.ink=ink;q.placement=region;changed=true;original=false;
      await go(doc.pages[page].number);notice(region?'已保存手动答位':'已恢复自动答位');
    });return run();
  }
  buttons.append(btn('框选答位',()=>{
    if(original)return notice('请先返回作答');
    anchor=select;anchor.answer=true;$('#paper').classList.add('aim');
    notice('在原题的空白处框出第 '+q.printed+' 题的答位，Esc 取消');
  }));
  if(q.placement)buttons.append(btn('恢复自动答位',()=>select(null)));
}
async function fitAnswer(m,region){
  const base=await image(doc.pages.find(p=>p.number===region.page).image),im=await image(m.image);
  const [x,y,r,b]=region.box;
  const scale=Math.min(base.width*(r-x)/im.width,base.height*(b-y)/im.height);
  const w=im.width*scale/base.width,h=im.height*scale/base.height;
  return {...m,kind:'line',page:region.page,box:[x,(b+y-h)/2,x+w,(b+y+h)/2]};
}
function configureProvider(){
  const baseUrl=$('#base').value.trim(),model=$('#model').value.trim(),apiKey=$('#secret').value.trim();
  if(!baseUrl||!model)return $('#apiError').textContent='请填写接口地址和模型名称';
  apiSession={baseUrl,model,apiKey};
  $('#settings').close();notice('API 已设定，密钥仅在本页内存保留。可拍照或导入试卷。');
}
function providerControls(){
  const save=btn('仅配置本次会话',configureProvider),clear=btn('清空配置',()=>{
    apiSession=null;for(const id of ['base','model','secret'])$('#'+id).value='';
    $('#apiError').textContent='配置已清空';
  });
  save.id='configure';clear.id='forget';
  $('#submitApi').before(save,clear);
  $('#base').oninput=()=>{$('#secret').value='';apiSession=null};
  $('#settings p').textContent='仅配置时，密钥保留在当前页面内存，刷新后清除。直接发送时密钥仅用于当前请求。密钥不会写入练习稿。';
}

// Keep the uncropped camera frame only in this tab. It never enters a
// worksheet, provider payload, or saved pen profile.
const photoSources=new WeakMap();
function product3(a,b){
  return a.map((_,i)=>{
    const r=i-i%3,k=i%3;
    return a[r]*b[k]+a[r+1]*b[k+3]+a[r+2]*b[k+6];
  });
}
function inverse3([a,b,c,d,e,f,g,h,i]){
  const m=[e*i-f*h,c*h-b*i,b*f-c*e,f*g-d*i,a*i-c*g,c*d-a*f,d*h-e*g,b*g-a*h,a*e-b*d];
  const det=a*m[0]+b*m[3]+c*m[6];
  if(Math.abs(det)<1e-10)throw Error('四角区域太小，请重新选择。');
  return m.map(n=>n/det);
}
function setupPhotoFlow(){
  const blank=$('#blank'),start=el('span','','row');
  start.append(btn('拍一张',()=>$('#camera').click(),'solid'),btn('从相册选',()=>$('#choosePhoto').click()));
  blank.replaceChildren(el('strong','把答案写回照片'),el('span','拍照识题　→　挑笔迹　→　接 API 自动下载'),start);
  const save=btn('下载已写原图',safe(downloadOriginal),'solid');
  save.hidden=true;save.id='downloadPhoto';$('#export').before(save);
  const step=el('div','','row');step.id='photoStep';
  const pen=btn('挑字试写',()=>$('#editPen').click());
  pen.id='pickPen';
  step.append(el('b','① 选笔迹'),pen,el('span'));
  $('#settings h2').after(step);
  const label=el('label'),auto=el('input');
  label.id='photoSave';auto.id='autoPhoto';auto.type='checkbox';auto.checked=true;
  label.append(auto,' ③ 自动下载已写原图（包含框选以外的照片区域）');
  $('#apiError').before(label);
  auto.onchange=()=>$('#submitApi').textContent=auto.checked&&!label.hidden?'确认发送并下载':'确认发送所选题目';
  $('#penPanel').addEventListener('close',showChosenPen);
}
function showChosenPen(){
  const pen=doc?.pen||nextPen;
  $('#photoStep span').textContent=[pen.han||doc?.style||$('#hand').value,pen.letters,pen.digits,pen.rare].filter(Boolean).map(k=>k.startsWith('local_')||!catalog[k]?styles[k]||k:k).join(' · ')+(pen.weight?'　粗细 '+pen.weight+'%':'');
}
function showPhotoFlow(hasQuestions){
  const use=hasQuestions&&photoSources.has(doc);
  $('#photoStep').hidden=!hasQuestions;$('#photoSave').hidden=!use;
  $('#settings h2').textContent=hasQuestions?'② 连接 API 并核对题目':'连接你的 API';
  $('#settings h2').before($('#photoStep'));
  if(hasQuestions)showChosenPen();
  $('#autoPhoto').onchange();
  $('#settings').scrollTop=0;
}
async function photoInk(){
  const pg=doc.pages[0],base=await image(pg.image),w=base.width,h=base.height;
  const ink=el('canvas'),reference=el('canvas');
  reference.width=ink.width=w;reference.height=ink.height=h;
  const c=ink.getContext('2d',{willReadFrequently:true});
  c.printSource=reference.getContext('2d',{willReadFrequently:true});
  c.printSource.drawImage(base,0,0);
  if(doc.showTraces!==false)for(const q of doc.questions)paintTrace(c,q,pg.number,w,h);
  for(const q of doc.questions)for(const m of q.ink){
    if(m.page!==pg.number||m.kind==='note')continue;
    const [x,t,r,b]=m.box.map((v,j)=>Math.round(v*(j%2?h:w)));
    c.drawImage(await image(m.image),x,t,r-x,b-t);
  }
  drawEdits(c,pg.number,w,h);
  return c.getImageData(0,0,w,h);
}
// Bilinear interpolation in premultiplied alpha keeps white correction
// tape opaque and black strokes clean even on a dark, uncorrected photo.
function projectInk(out,ink,photo,H,offset=0){
  const {width:w,height:h,data:rgba}=ink;
  const [a,b,c,d,e,f,g,k,l]=photo.map;
  const [A,B,C,D,E,F,G,K,L]=product3(H,photo.map);
  const dst=out.data;
  for(let y=offset,p=0;y<offset+out.height;y++){
    for(let x=0;x<out.width;x++,p+=4){
      const z=g*x+k*y+l,px=(a*x+b*y+c)/z,py=(d*x+e*y+f)/z;
      if(!(px>=-.5&&py>=-.5&&px<photo.w-.5&&py<photo.h-.5))continue;
      const s=G*x+K*y+L,u=(A*x+B*y+C)/s,v=(D*x+E*y+F)/s;
      if(!(u>=0&&v>=0&&u<=w-1&&v<=h-1))continue;
      const i=Math.min(w-2,Math.floor(u)),j=Math.min(h-2,Math.floor(v));
      const n=4*(j*w+i),m=n+4*w,dx=u-i,dy=v-j;
      const tl=rgba[n+3]*(1-dx)*(1-dy),tr=rgba[n+7]*dx*(1-dy);
      const bl=rgba[m+3]*(1-dx)*dy,br=rgba[m+7]*dx*dy;
      const alpha=tl+tr+bl+br;
      if(!alpha)continue;
      const behind=dst[p+3]*(1-alpha/255),total=behind+alpha;
      for(let ch=0;ch<3;ch++)dst[p+ch]=(dst[p+ch]*behind+rgba[n+ch]*tl+rgba[n+4+ch]*tr+rgba[m+ch]*bl+rgba[m+4+ch]*br)/total;
      dst[p+3]=total;
    }
  }
}
async function downloadOriginal(){
  const photo=photoSources.get(doc);
  if(!photo||original||pending.size)return notice('请返回作答并完成重新落笔');
  const notes=doc.questions.filter(q=>q.ink.some(m=>m.kind==='note'));
  if(notes.length)return notice('第 '+notes.map(q=>q.printed).join('、')+' 题在页外。请先框选答位，再下载原图，或用「导出本页」保留页外答案。');
  if(!doc.questions.some(q=>q.ink.length)&&!doc.edits?.length)return notice('请先填写答案或添加涂改。');
  notice('正在将笔迹写回拍摄原图…');
  const ink=await photoInk(),out=el('canvas');
  out.width=photo.raw.width;out.height=photo.raw.height;
  const ctx=out.getContext('2d',{willReadFrequently:true});
  ctx.drawImage(photo.raw,0,0);
  // Work in strips to bound peak memory for high resolution phone photos.
  for(let y=0;y<out.height;y+=256){
    const pixels=ctx.getImageData(0,y,out.width,Math.min(256,out.height-y));
    projectInk(pixels,ink,photo,doc.photoCorrection.matrix,y);
    ctx.putImageData(pixels,0,y);
  }
  const data=await new Promise(resolve=>out.toBlob(resolve,'image/png'));
  if(!data)throw Error('原图导出失败，请用「导出本页」保存。');
  download(data,doc.name+'-已写原图.png');
  notice('已生成 '+out.width+' × '+out.height+' 原图。修改后可再次点「下载已写原图」。');
}

if(typeof module==='object'&&module.exports)module.exports={product3,inverse3,projectInk};
