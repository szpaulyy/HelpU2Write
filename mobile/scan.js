'use strict';
const Scan=(()=>{
  async function unzip(data){
    const buffer=Uint8Array.from(atob(data),c=>c.charCodeAt(0));
    return new Response(new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  }
  function workerMain(){
    let base,api;
    onmessage=async({data:{langs,bytes,mode}})=>{
      try{
        if(!api){
          base=await TesseractCore({TesseractProgress:()=>{}});
          for(const [name,data] of Object.entries(langs))
            base.FS.writeFile(name+'.traineddata',new Uint8Array(data));
          api=new base.TessBaseAPI();
          if(api.Init(null,'chi_sim+eng',1,null)!==0)throw Error('无法初始化字库');
        }
        base.FS.writeFile('/input',new Uint8Array(bytes));
        if(api.SetImageFile(1,0))throw Error('无法读取选区');
        api.SetVariable('tessedit_pageseg_mode',mode);
        api.SetVariable('preserve_interword_spaces','1');
        api.SetVariable('user_defined_dpi','250');
        api.Recognize(null);
        postMessage({text:api.GetUTF8Text(),tsv:api.GetTSVText()});
        api.Clear();base.FS.unlink('/input');
      }catch(e){postMessage({error:String(e.message||e).slice(0,150)})}
    };
  }
  let worker=null,waiting=false,idle;
  function release(){clearTimeout(idle);worker?.terminate();worker=null}
  async function ocr(canvas,signal){
    if(waiting)throw Error('请等待当前扫描结束。');
    waiting=true;clearTimeout(idle);
    try{
      const langs={};
      if(!worker){
        const code=await unzip(ScanAssets.code);
        const url=URL.createObjectURL(new Blob([code,'\n;('+workerMain.toString()+')()'],{type:'text/javascript'}));
        worker=new Worker(url);URL.revokeObjectURL(url);
        for(const [name,data] of Object.entries(ScanAssets.data))langs[name]=await unzip(data);
      }
      const blob=await new Promise(resolve=>canvas.toBlob(resolve));
      if(!blob)throw Error('扫描图片生成失败，请缩小选区。');
      const bytes=await blob.arrayBuffer();
      signal.throwIfAborted();
      return await new Promise((resolve,reject)=>{
        const close=()=>{clearTimeout(timer);signal.removeEventListener('abort',abort)};
        const fail=msg=>{close();release();reject(Error(msg))};
        const abort=()=>fail('已取消扫描。');
        const timer=setTimeout(()=>fail('扫描超时，请缩小选区。'),120000);
        signal.addEventListener('abort',abort,{once:true});
        worker.onerror=()=>fail('扫描引擎未启动，请更新浏览器或系统 WebView。');
        worker.onmessage=({data})=>{
          if(data.error)return fail(data.error);
          close();resolve(data);
        };
        worker.postMessage({langs,bytes,mode:canvas.width/canvas.height>6?'7':'6'},[bytes,...Object.values(langs)]);
      });
    }catch(e){release();throw e}
    finally{waiting=false;idle=setTimeout(release,90000)}
  }
  const clean=s=>s.replace(/([\u3400-\u9fff])[ \t]+(?=[\u3400-\u9fff])/g,'$1').trim();
  async function extract(image,area,signal,book,index,force=false){
    const [l,t,r,b]=area;
    if(book&&!force){
      const page=await book.doc.getPage(index);
      try{
        const v=page.getViewport({scale:1}),items=(await page.getTextContent()).items;
        const rows=[];
        for(const item of items){
          if(!item.str?.trim())continue;
          const [x,y]=v.convertToViewportPoint(item.transform[4],item.transform[5]);
          const a=x/v.width,c=y/v.height;
          if(a<l||a>r||c<t||c>b)continue;
          const last=rows.at(-1);
          if(last&&Math.abs(c-last.y)<.006)last.s+=' '+item.str;
          else rows.push({s:item.str,y:c});
        }
        const text=clean(rows.map(row=>row.s).join('\n'));
        if(text.length>=5&&!/[\uFFFD\u0000]/.test(text)&&area.join(',')==='0,0,1,1')
          return {text,source:'PDF 文字层'};
      }finally{page.cleanup()}
    }
    const canvas=document.createElement('canvas');
    const w=image.width*(r-l),h=image.height*(b-t);
    const scale=Math.min(w<750?2:1.18,2350/Math.max(w,h));
    canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale));
    const ctx=canvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.filter='grayscale(1) contrast(1.24)';
    ctx.drawImage(image,l*image.width,t*image.height,w,h,0,0,canvas.width,canvas.height);
    try{
      const result=await ocr(canvas,signal);
      const text=clean(result.text);
      if(!text)throw Error('未提取到文字，请缩小选区、手动录入或切换视觉模型。');
      return {text,source:'本机 OCR'};
    }finally{canvas.width=canvas.height=1}
  }
  return {extract,unzip,release};
})();
const DeviceModel=(()=>{
  let model=null,identity=[],loading=false;
  async function unload(){
    const current=model;model=null;identity=[];
    if(current)await current.exit().catch(()=>{});
  }
  async function load(files,gpu,signal){
    if(!files[0])throw Error('请先选择本机 GGUF 模型。');
    if(loading)throw Error('模型正在载入。');
    if(model&&identity[0]===files[0]&&identity[1]===files[1]&&identity[2]===gpu)return model;
    await unload();
    for(const file of files.filter(Boolean)){
      if(await file.slice(0,4).text()!=='GGUF')throw Error('请选择有效的 GGUF 文件。');
    }
    if(!globalThis.WebAssembly?.Suspending)throw Error('当前浏览器不支持本地推理，请更新浏览器或系统 WebView。');
    loading=true;let next;
    try{
      const wasm=await Scan.unzip(modelWasm);
      const url=await new Promise((resolve,reject)=>{
        const reader=new FileReader();reader.onload=()=>resolve(reader.result);
        reader.onerror=()=>reject(Error('运行库读取失败'));
        reader.readAsDataURL(new Blob([wasm],{type:'application/wasm'}));
      });
      signal.throwIfAborted();
      next=new LocalLlama.Wllama({default:url},{suppressNativeLog:true});
      await next.loadModel(files.filter(Boolean),{n_ctx:files[1]?4096:2048,n_batch:256,n_ubatch:128,n_threads:1,
        n_gpu_layers:gpu?999:0,mmproj_offload:gpu,image_max_tokens:768,image_min_tokens:128,
        default_template_kwargs:{enable_thinking:false}});
      const info=next.getLoadedContextInfo();
      if(!info.n_ctx||files[1]&&!info.has_image_input)throw Error('未能载入模型或视觉投影，请检查兼容性和可用内存。');
      signal.throwIfAborted();
      model=next;identity=[...files,gpu];return model;
    }catch(e){await next?.exit().catch(()=>{});throw Error('本机模型载入失败。请检查文件是否匹配，或改用较小的模型。'+String(e?.message||e).slice(0,130))}
    finally{loading=false}
  }
  async function run({files,gpu,signal,image,context,text,notify}){
    Scan.release();notify('正在准备本机模型，首次载入可能较慢…');
    const instance=await load(files,gpu,signal);
    notify('本机推理中，试卷不会发送到外部…');
    const request=JSON.parse(Vision.payload('local',image,context,text));
    if(!text)for(const item of request.messages[0].content){
      if(item.type!=='image_url')continue;
      item.type='image';item.data=Uint8Array.from(atob(item.image_url.url.split(',')[1]),c=>c.charCodeAt(0)).buffer;
      delete item.image_url;
    }
    signal.throwIfAborted();
    const response=await instance.createChatCompletion({messages:request.messages,temperature:.1,
      response_format:{type:'json_object'},max_tokens:1350,abortSignal:signal,chat_template_kwargs:{enable_thinking:false}});
    signal.throwIfAborted();return JSON.stringify(response);
  }
  return {unload,run,load};
})();
