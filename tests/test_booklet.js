'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Vision=require('../mobile/vision.js');
const read=name=>fs.readFileSync(path.join(__dirname,'../mobile',name+'.js'),'utf8');
test('whole paper uses current page first and explicit neighbours only',()=>{
  const uri='data:image/jpeg;base64,QQ==';
  const parts=context=>JSON.parse(Vision.payload('vision',uri,context)).messages[0].content;
  assert.equal(parts().length,2);
  const range=parts([['上一页','prev'],['下一页','next']]);
  assert.deepEqual(range.filter(x=>x.image_url).map(x=>x.image_url.url),[uri,'prev','next']);
  assert.match(range[1].text,/第一张图/);
});
test('ink stays deterministic and varies with the seed without altering layout',()=>{
  const Ink=vm.runInNewContext(read('paths')+'\n'+read('ink')+'\nInk');
  const form=Ink.formula('x_1^2+x_2^2=25'),before=JSON.stringify(form);
  const trace=seed=>{
    const calls=[];
    const ctx=new Proxy({},{get:(_,name)=>(...args)=>calls.push([name,...args])});
    Ink.write(ctx,form,1,2,3,seed,'daily',100);
    assert(calls.flat().filter(n=>typeof n==='number').every(Number.isFinite));
    return calls;
  };
  assert.deepEqual(trace(18),trace(18));assert.notDeepEqual(trace(18),trace(19));
  assert.equal(JSON.stringify(form),before);
});
test('PDF import enforces bounds and releases an oversized document',async()=>{
  let destroyed=false;
  const Paper=vm.runInNewContext(read('paper')+'\nPaper',{pdfjsLib:{getDocument:()=>({
    promise:Promise.resolve({numPages:301}),destroy(){destroyed=true}
  })}});
  await assert.rejects(Paper.open({size:49*1024*1024}),/48 MB/);
  await assert.rejects(Paper.open({size:10,arrayBuffer:async()=>new ArrayBuffer(10)}),/300/);
  assert(destroyed);
});
