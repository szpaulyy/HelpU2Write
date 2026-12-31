'use strict';
// The book-1 pages are readable by the desktop studio. Portable metadata holds
// editable pen operations and the original PDF, never provider settings or keys.
const Draft=(()=>{
  const limit=64*1024*1024;
  const full=[0,0,1,1];
  const validBox=b=>Array.isArray(b)&&b.length===4&&b.every(n=>Number.isFinite(n)&&n>=0&&n<=1)&&b[0]<b[2]&&b[1]<b[3];
  const text=(v,n=800)=>typeof v==='string'?v.slice(0,n):'';
  const dataUrl=file=>new Promise((resolve,reject)=>{
    const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(Error('读取原卷失败'));r.readAsDataURL(file);
  });
  function pageCanvas(image,cap=1600){
    const c=document.createElement('canvas'),scale=Math.min(1,cap/Math.max(image.width,image.height));
    c.width=Math.round(image.width*scale);c.height=Math.round(image.height*scale);
    c.getContext('2d').drawImage(image,0,0,c.width,c.height);return c;
  }
  function overlay(canvas,ops){
    const c=document.createElement('canvas');c.width=canvas.width;c.height=canvas.height;
    Sheet.draw(c.getContext('2d'),ops,c.width,c.height);
    const url=c.toDataURL();c.width=c.height=1;return url;
  }
  function cleanQuestion(q){
    const options={};
    for(const letter of 'ABCDE'){
      const box=q.trace?.options?.[letter]?.box;
      if(validBox(box))options[letter]={page:1,box};
    }
    return {number:text(String(q.number||q.printed||1),16),printed:Number.isInteger(q.printed)?q.printed:1,
      stem:text(q.stem||q.text,1000),type:['work','fill','choice'].includes(q.type)?q.type:'work',
      answer:text(q.answer,1800),negative:!!q.negative,enabled:q.enabled!==false,pending:!!q.pending,manual:!!q.manual,
      issue:text(q.issue,180),box:validBox(q.box)?q.box:null,prompt:validBox(q.prompt)?q.prompt:null,trace:{options}};
  }
  function encodeOp(op){
    if(op.kind==='sheet')return {kind:'sheet',group:op.group,items:op.items.map(i=>({...cleanQuestion(i),
      seed:i.seed,manner:i.manner,marks:i.marks,resize:i.resize,font:i.font,freedom:i.freedom}))};
    const {kind,points,size,manner,seed,freedom,fix,content,font,center,multi}=op;
    return {kind,points,size,manner,seed,freedom,fix,content,font,center,multi};
  }
  function decodeOp(op){
    const attrs={seed:op.seed>>>0,manner:text(op.manner,25),freedom:Math.max(0,Math.min(150,Number(op.freedom??88)||0))};
    if(op.kind==='sheet'){
      if(!Array.isArray(op.items)||op.items.length>64)throw Error('答案图层无效。');
      return {kind:'sheet',group:String(op.group),items:op.items.map(i=>Sheet.layout(cleanQuestion(i),
        {manner:text(i.manner,25),font:text(i.font,40),freedom:Math.min(150,Math.max(0,Number(i.freedom)||0)),
          resize:Math.min(3,Math.max(.25,Number(i.resize)||1)),marks:!!i.marks},i.seed>>>0))};
    }
    if(!['formula','tick','cross','pen','strike','scribble'].includes(op.kind)||
      !Array.isArray(op.points)||!op.points.length||op.points.length>3000||
      !op.points.every(p=>Array.isArray(p)&&p.length===2&&p.every(n=>Number.isFinite(n)&&n>=0&&n<=1)))
      throw Error('草稿笔迹无效。');
    const content=text(op.content,1800),font=text(op.font,40);
    return {...attrs,kind:op.kind,points:op.points,size:Math.max(1,Math.min(150,Number(op.size)||43)),
      content,font,fix:text(op.fix,20),center:!!op.center,multi:!!op.multi,
      form:op.kind==='formula'?Sheet.form(content,font,attrs.seed):undefined};
  }
  async function save(book,plate,current,settings,progress){
    const count=book?.doc.numPages||1;
    const out={format:'dragonpaper/book-1',name:'帮你写练习稿',layoutOnly:true,style:'personal',
      pages:[],questions:[],portable:{version:1,current:book?.index||1,settings}};
    let size=0;
    if(book&&book.file.size*4/3>limit-1024)throw Error('原卷过大，请先导出整卷 PDF。');
    if(book){
      out.portable.pdf=await dataUrl(new Blob([book.file],{type:'application/pdf'}));
      size=out.portable.pdf.length;
    }
    for(let n=1;n<=count;n++){
      progress(n,count);
      const state=book?book.states.get(n):current;
      const c=book?await Paper.render(book,n,1280):pageCanvas(plate,4096);
      const page={number:n,image:c.toDataURL()};
      size+=page.image.length;
      if(state){
        const {done,undone,group,revision,region,questions}=state;
        if(done.length+undone.length>1500||questions.length>64)throw Error('本页操作过多，无法保存可恢复的草稿，请导出成品。');
        page.portable={done:done.map(encodeOp),undone:undone.map(encodeOp),questions:questions.map(cleanQuestion),group,revision,region,scanText:text(state.scanText,18000)};
        const manual=done.filter(op=>op.kind!=='sheet'&&!(op.kind==='formula'&&op.font==='mine'));
        if(manual.length)page.hand=overlay(c,manual);
        const layers=new Map(done.filter(op=>op.kind==='sheet').map(op=>[op.group,op.items]));
        const list=questions.map(q=>({q,item:layers.get(group)?.find(i=>i.printed===q.printed)}));
        for(const [key,items] of layers)if(key!==group)for(const item of items)list.push({q:item,item});
        for(const {q,item} of list){
          const box=q.box,kind=q.type==='choice'?'bracket':'blank';
          const row={printed:q.printed,stem:q.stem,text:q.stem,type:q.type,answer:q.answer,source:'user-api',
            startPage:n,endPage:n,parts:[{page:n,top:box?.[1]||0,bottom:box?.[3]||1,ocr:q.stem}],
            slots:box?[{page:n,kind,box}]:[],ink:[]};
          if(item&&item.font!=='mine')row.ink.push({kind,page:n,box:full,value:q.answer,image:overlay(c,[{kind:'sheet',group,items:[item]}])});
          size+=row.ink[0]?.image?.length||0;
          if(size>limit)throw Error('草稿超过 64 MB，请先导出整卷 PDF。');
          out.questions.push(row);
        }
      }
      size+=(page.hand?.length||0);
      if(out.questions.length>3000)throw Error('题目过多，无法保存可恢复的草稿，请导出成品。');
      c.width=c.height=1;out.pages.push(page);
      if(size>limit)throw Error('草稿超过 64 MB，请先导出整卷 PDF。');
    }
    const bytes=new TextEncoder().encode(JSON.stringify(out,null,2));
    if(bytes.length>limit)throw Error('草稿超过 64 MB，请先导出整卷 PDF。');
    await Paper.download(bytes,'帮你写-'+Date.now()+'.json',true);
  }
  function parsePng(uri){
    if(typeof uri!=='string'||!uri.startsWith('data:image/png;base64,iVBORw0KGgo'))throw Error('草稿原页格式错误。');
    const view=new DataView(Uint8Array.from(atob(uri.slice(22,54)),c=>c.charCodeAt(0)).buffer);
    const w=view.getUint32(16),h=view.getUint32(20);
    if(!w||!h||w*h>16000000||w>8192||h>8192)throw Error('草稿页面过大。');
    return uri;
  }
  async function read(file,progress){
    if(file.size>limit)throw Error('请选择不超过 64 MB 的草稿。');
    const doc=JSON.parse(await file.text());
    if(doc?.format!=='dragonpaper/book-1'||!Array.isArray(doc.pages)||!doc.pages.length||doc.pages.length>300||
        !Array.isArray(doc.questions)||doc.questions.length>3000)throw Error('请打开帮你写导出的 JSON 草稿或旧版 .dragon 文件。');
    const states=new Map(),pdf=doc.portable?.pdf;
    const output=!pdf&&doc.pages.length>1?await PDFLib.PDFDocument.create():null;
    let image=null;
    for(const [index,page] of doc.pages.entries()){
      const i=index+1;progress(i,doc.pages.length);
      const png=parsePng(page.image);
      if(output){
        const pic=await output.embedPng(png);
        output.addPage([pic.width*.5,pic.height*.5]).drawImage(pic,{x:0,y:0,width:pic.width*.5,height:pic.height*.5});
      }else if(!pdf){image=new Image();image.src=png;await image.decode()}
      const ext=page.portable;
      const rows=doc.questions.filter(q=>q.slots?.[0]?.page===page.number||!q.slots?.length&&q.startPage===page.number);
      const state={done:[],undone:[],group:'0,0,1000,1000',region:full,revision:17,questions:[]};
      if(ext){
        if(!Array.isArray(ext.done)||!Array.isArray(ext.undone)||ext.done.length+ext.undone.length>1500||
            !Array.isArray(ext.questions)||ext.questions.length>64)throw Error('草稿图层不完整。');
        state.done=ext.done.map(decodeOp);state.undone=ext.undone.map(decodeOp);
        state.group=String(ext.group);state.revision=ext.revision>>>0;
        state.region=validBox(ext.region)?ext.region:full;
        state.questions=ext.questions.map(cleanQuestion);state.scanText=text(ext.scanText,18000);
      }
      if(!ext||rows.some(q=>q.edited)){
        state.questions=rows.map(q=>cleanQuestion({...q,box:q.slots?.[0]?.box||q.ink?.find(m=>m.kind!=='note')?.box,manual:true}));
        state.done=state.done.filter(op=>op.kind!=='sheet');state.undone=[];
        const items=[];
        for(const q of state.questions){
          if(!q.answer||!q.box)continue;
          try{items.push(Sheet.layout(q,{font:'personal',manner:'daily',resize:1,marks:false,freedom:90},q.printed*73))}
          catch(e){q.issue=e.message}
        }
        if(items.length)state.done.push({kind:'sheet',group:state.group,items});
      }
      states.set(i,state);
    }
    let book;
    if(!image){
      if(pdf&&!/^data:application\/pdf;base64,/.test(pdf))throw Error('原卷不是 PDF。');
      const data=pdf?Uint8Array.from(atob(pdf.split(',')[1]),c=>c.charCodeAt(0)):await output.save();
      book=await Paper.open(new File([data],'练习稿.pdf',{type:'application/pdf'}));
      try{
        if(book.doc.numPages!==doc.pages.length)throw Error('草稿页数不一致。');
        book.states=states;book.index=Math.max(1,Math.min(doc.pages.length,doc.portable?.current|0));
        image=await Paper.render(book,book.index);
      }catch(e){await book.doc.destroy();throw e}
    }
    return {image,book,states,settings:doc.portable?.settings,legacy:!doc.portable};
  }
  // Native WordprocessingML with no macros, remote resources or embedded draft.
  function wordFile(pages){
    const esc=v=>String(v??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g,'')
      .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const paras=[];
    const add=(s,sz=23,color='182437',heading=false,level=null)=>{
      const parts=esc(s).replace(/\r\n?/g,'\n').split('\n');
      for(const t of parts)paras.push('<w:p><w:pPr>'+(heading?'<w:keepNext/>':'')+
        '<w:spacing w:before="'+(heading?190:0)+'" w:after="100" w:line="340" w:lineRule="auto"/>'+
        (level===null?'':'<w:outlineLvl w:val="'+level+'"/>')+'</w:pPr>'+
        '<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Microsoft YaHei"/>'+
        (heading?'<w:b/>':'')+'<w:color w:val="'+color+'"/><w:sz w:val="'+sz+'"/></w:rPr>'+
        '<w:t xml:space="preserve">'+t+'</w:t></w:r></w:p>');
    };
    add('练习题与答案',38,'163569',true);
    add('帮你写生成的练习稿，请核对识别文字和答案。',20,'53627A');
    let count=0;
    for(const [index,state] of pages){
      const q=state.questions.filter(v=>v.enabled!==false&&(v.stem||v.answer));
      const formulas=state.done.filter(v=>v.kind==='formula'&&v.content).map(v=>v.content);
      const scan=state.scanText?.trim();
      if(!q.length&&!formulas.length&&!scan)continue;
      count++;
      add('原卷第 '+index+' 页',29,'314CBC',true,0);
      if(scan){add('提取文字',23,'445675',true,1);add(scan)}
      for(const row of q){
        add('第 '+row.number+' 题　'+(row.stem||''),24,'172D54',true,1);
        add(row.pending?'待复核　'+(row.answer||'未作答'):'答案　'+(row.answer||'未作答'));
      }
      if(formulas.length){add('手动输入的算式',23,'445675',true,1);formulas.forEach(f=>add(f))}
    }
    if(!count)throw Error('还没有可编辑的文字。请先扫描、填写答案或输入算式。手绘笔迹请保存为 PNG 或 PDF。');
    const ns='http://schemas.openxmlformats.org/';
    const files=[
      ['[Content_Types].xml','<Types xmlns="'+ns+'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'],
      ['_rels/.rels','<Relationships xmlns="'+ns+'package/2006/relationships"><Relationship Id="rId1" Type="'+ns+'officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'],
      ['word/document.xml','<w:document xmlns:w="'+ns+'wordprocessingml/2006/main"><w:body>'+paras.join('')+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1240" w:bottom="1240" w:left="1340" w:right="1340" w:header="680" w:footer="680" w:gutter="0"/></w:sectPr></w:body></w:document>']
    ];
    const encoder=new TextEncoder(),records=[],directory=[];
    const u16=n=>[n&255,(n>>>8)&255],u32=n=>[...u16(n),...u16(n>>>16)];
    let offset=0;
    for(const [name,xml] of files){
      const path=encoder.encode(name),data=encoder.encode('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+xml);
      let crc=-1;
      for(const byte of data){
        crc^=byte;
        for(let b=0;b<8;b++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
      }
      const h=[20,0,0,0,0,0,0,0,33,0,...u32(~crc),...u32(data.length),...u32(data.length),...u16(path.length),0,0];
      const record=new Uint8Array([80,75,3,4,...h,...path]);
      records.push(record,data);
      directory.push(80,75,1,2,20,0,...h,0,0,0,0,0,0,0,0,0,0,...u32(offset),...path);
      offset+=record.length+data.length;
    }
    const tail=new Uint8Array([...directory,80,75,5,6,0,0,0,0,...u16(files.length),...u16(files.length),...u32(directory.length),...u32(offset),0,0]);
    const result=new Uint8Array(offset+tail.length);
    let p=0;for(const r of [...records,tail]){result.set(r,p);p+=r.length}
    return result;
  }

  return {save,read,wordFile};
})();
