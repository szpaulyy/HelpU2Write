'use strict';
// Only mounted after the loopback host and origin checks in server.js.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawn}=require('node:child_process');
let busy=false;
module.exports=function bookRoute(req,res,url,{PY,TOOL_DIR,readBody,sendJson,sseWrite,PUBLIC_API}){
  if(req.method==='GET'&&/^\/api\/practice\/(?:[NR]?[MPCB]|[OTU][MPCBJ]|[VWX][MPCBS])$/.test(url)){
    const key=url.split('/').pop();
    const set=key.length===1?'DragonM/delivery':({N:'DragonN/delivery',R:'DragonN/assisted',O:'DragonO/delivery',T:'DragonO/assisted',U:'DragonO/recheck',V:'DragonP/baseline',W:'DragonP/delivery',X:'DragonP/recheck'})[key[0]];
    const file=path.resolve(__dirname,'../../../outputs',set,key.slice(-1)+'.dragon');
    if(!fs.existsSync(file))return sendJson(res,404,{error:'本机未找到该练习稿'});
    res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});
    fs.createReadStream(file).pipe(res);return;
  }
  const ink=url==='/api/book-ink';
  const photo=PUBLIC_API&&url==='/api/book-photo';
  const layout=photo||url==='/api/book-layout';
  if(req.method==='POST'&&url==='/api/book-provider'){
    if(!PUBLIC_API||req.headers.origin!=='http://'+req.headers.host||!/^application\/json\b/i.test(req.headers['content-type']||''))
      return sendJson(res,403,{error:'请使用 API 版入口'});
    res.setHeader('Cache-Control','no-store');
    return (async()=>{
      try{
        const data=JSON.parse((await readBody(req,24*1024*1024)).toString('utf8'));
        const result=await require('./book_api')(data);
        sendJson(res,200,result);
      }catch{sendJson(res,400,{error:'无法调用接口，请检查地址、模型名、密钥和请求大小'})}
    })();
  }
  const quick=url==='/api/book-scan';
  if(req.method!=='POST'||(!ink&&!layout&&!quick&&url!=='/api/book-solve'))return sendJson(res,404,{error:'无此操作'});
  if(req.headers.origin!=='http://'+req.headers.host)return sendJson(res,403,{error:'仅支持本机页面'});
  if(!ink&&busy)return sendJson(res,429,{error:'正在处理另一份整卷'});
  if(!ink)busy=true;
  let tmp;
  (async()=>{
    const raw=await readBody(req,ink?64000:32*1024*1024);
    let args=['-B','-X','utf8','-u',path.join(TOOL_DIR,ink?'book_ink.py':'book_run.py')];
    if(ink){
      const row=JSON.parse(raw.toString('utf8'));
      if('workText' in row&&(typeof row.workText!=='string'||row.workText.length>10000))throw Error('无效题面');
      const valid=s=>s&&['line','bracket','margin'].includes(s.kind)&&Number.isInteger(s.page)&&
        Array.isArray(s.box)&&s.box.length===4&&s.box.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&s.box[0]<s.box[2]&&s.box[1]<s.box[3];
      if(typeof row.answer!=='string'||row.answer.length>1300||!Number.isSafeInteger(row.printed)||
         !Array.isArray(row.slots)||row.slots.length>24||!row.slots.every(valid))throw Error('答案或答位不合法');
    }else{
      if(photo){
        if(raw.subarray(0,8).toString('hex')!=='89504e470d0a1a0a')throw Error('照片解码失败，请重新选择');
      }else if(raw.subarray(0,5).toString()!=='%PDF-')throw Error('请选择有效的 PDF');
      tmp=fs.mkdtempSync(path.join(os.tmpdir(),'dragon-book-'));
      const pdf=path.join(tmp,photo?'photo.png':'paper.pdf');
      fs.writeFileSync(pdf,raw);
      args.push(pdf,path.join(tmp,'book.dragon'));
      if(quick)args.push('--rules-only');
      if(layout)args.push('--layout-only');
      if(photo)args.push('--photo');
      res.writeHead(200,{'Content-Type':'text/event-stream; charset=utf-8','Cache-Control':'no-store'});
      res.flushHeaders();
      sseWrite(res,{type:'log',text:'已接收试卷，全程本机处理'});
    }
    await new Promise((resolve,reject)=>{
      const child=spawn(PY,args,{windowsHide:true,env:{...process.env,DRAGON_SEND_PUBLIC:'0',PYTHONIOENCODING:'utf-8'}});
      let buf='';
      const timer=setTimeout(()=>child.kill(),ink?90000:3*3600000);
      child.stdout.setEncoding('utf8');
      child.stdout.on('data',s=>{
        buf+=s;
        if(!ink){
          const lines=buf.split('\n');buf=lines.pop();
          for(const l of lines)if(l.startsWith('BOOK '))sseWrite(res,{type:'log',text:l.slice(5).trim()});
        }
      });
      child.stderr.resume();
      child.stdin.on('error',()=>{});
      child.stdin.end(ink?raw:undefined);
      child.on('error',reject);
      child.on('close',code=>{
        clearTimeout(timer);
        try{
          if(code)throw Error(ink?'落笔失败，请检查输入长度或公式格式':photo?'照片识别失败，请检查清晰度、方向或只截取题面再试':'处理失败，请检查 PDF 是否加密、题号是否清晰或转页是否超过 56 MB');
          if(ink){
            const parsed=JSON.parse(buf.trim().split('\n').pop());
            sendJson(res,200,Array.isArray(parsed)?{ink:parsed}:parsed);
          }
          else{
            const book=fs.readFileSync(path.join(tmp,'book.dragon'),'utf8');
            res.end('data: {"type":"done","book":'+book+'}\n\n');
          }
          resolve();
        }catch(e){reject(e)}
      });
    });
  })().catch(e=>{
    if(res.headersSent){sseWrite(res,{type:'error',text:e.message});res.end()}
    else sendJson(res,400,{error:e.message});
  }).finally(()=>{
    if(!ink)busy=false;
    if(tmp){
      for(const f of ['paper.pdf','photo.png','book.dragon'])try{fs.unlinkSync(path.join(tmp,f))}catch{}
      try{fs.rmdirSync(tmp)}catch{}
    }
  });
};
