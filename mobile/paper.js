'use strict';
// Only the current page is rasterized. Keep editable operations in normalized coordinates.
const Paper=(()=>{
  const asset=name=>{
    if(!Object.hasOwn(PaperAssets,name))throw Error('缺少 PDF 字体资源');
    return Uint8Array.from(atob(PaperAssets[name]),v=>v.charCodeAt(0));
  };
  class Maps {async fetch({name}){return {cMapData:asset(name+'.bcmap'),isCompressed:true,compressionType:1}}}
  class Fonts {async fetch({filename}){return asset(filename)}}
  async function open(file){
    if(file.size>48*1024*1024)throw Error('请选择 48 MB 以内的 PDF。');
    const job=pdfjsLib.getDocument({data:new Uint8Array(await file.arrayBuffer()),isEvalSupported:false,
      useWorkerFetch:false,useWasm:false,maxImageSize:48000000,CMapReaderFactory:Maps,StandardFontDataFactory:Fonts});
    try{
      const doc=await job.promise;
      if(doc.numPages>300)throw Error('单次最多打开 300 页。');
      if(doc.fingerprints[0]===null)throw Error('PDF 读取失败。');
      return {file,doc,states:new Map(),index:0};
    }catch(e){
      await job.destroy();
      if(e.name==='PasswordException')throw Error('请先在本地移除 PDF 密码再导入。');
      throw Error(e.message.includes('300')?e.message:'无法读取 PDF，请检查文件是否完整。');
    }
  }
  function dimensions(page,limit){
    const view=page.getViewport({scale:1});
    const scale=limit/Math.max(view.width,view.height);
    const viewport=page.getViewport({scale});
    const canvas=document.createElement('canvas');
    canvas.width=Math.round(viewport.width);canvas.height=Math.round(viewport.height);
    if(Math.min(canvas.width,canvas.height)<2)throw Error('PDF 页面的宽高比例异常。');
    return {canvas,viewport};
  }
  async function render(book,index,limit=2180){
    const page=await book.doc.getPage(index);
    try{
      const {canvas,viewport}=dimensions(page,limit);
      await page.render({canvas,viewport,background:'white'}).promise;
      return canvas;
    }finally{page.cleanup()}
  }
  async function exportPdf(book,progress){
    const out=await PDFLib.PDFDocument.load(await book.file.arrayBuffer(),{updateMetadata:false});
    if(out.getPageCount()!==book.doc.numPages)throw Error('PDF 页数校验失败。');
    for(const [index,state] of book.states){
      if(!state.done.length)continue;
      progress(index);
      const page=await book.doc.getPage(index);
      const {canvas,viewport}=dimensions(page,2560);
      Sheet.draw(canvas.getContext('2d'),state.done,canvas.width,canvas.height);
      const blob=await new Promise(r=>canvas.toBlob(r));
      canvas.width=canvas.height=1;
      if(!blob)throw Error('笔迹生成失败，请释放设备内存后重试。');
      const ink=await out.embedPng(await blob.arrayBuffer());
      // Invert the displayed page transform including CropBox origin, UserUnit and Rotate.
      const [x,y]=viewport.convertToPdfPoint(0,viewport.height);
      const [l,t,r,b]=page.view;
      const sideways=page.rotate%180!==0;
      out.getPage(index-1).drawImage(ink,{x,y,width:sideways?b-t:r-l,height:sideways?r-l:b-t,
        rotate:PDFLib.degrees(page.rotate)});
      page.cleanup();
    }
    return out.save({updateFieldAppearances:false});
  }
  async function download(bytes,name,draft=false){
    const bridge=window.InkIsleNative;
    if(bridge){
      if(bytes.length>64*1024*1024)throw Error('Android 单次保存上限为 64 MB，请减少页数后重试。');
      if(!bridge.beginPdf||!bridge.beginPdf(bytes.length))throw Error('无法开始保存，文件过大或系统正忙。');
      for(let i=0;i<bytes.length;i+=49152){
        if(!bridge.pdfChunk(btoa(String.fromCharCode(...bytes.subarray(i,i+49152)))))throw Error('PDF 写入中断。');
        if(i%786432===0)await new Promise(r=>setTimeout(r));
      }
      if(!(draft==='word'?bridge.endWord():draft?bridge.endDraft():bridge.endPdf()))throw Error('保存文件校验失败。');
      return;
    }
    const link=document.createElement('a');
    link.href=URL.createObjectURL(new Blob([bytes],{type:draft==='word'?'application/vnd.openxmlformats-officedocument.wordprocessingml.document':draft?'application/json':'application/pdf'}));
    link.download=name;document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(link.href),60000);
  }
  return {open,render,exportPdf,download};
})();
