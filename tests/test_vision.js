'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const vision=require('../mobile/vision.js');
const packet=questions=>JSON.stringify({choices:[{message:{content:JSON.stringify({questions})}}]});
test('accept compatible HTTPS endpoints, never join a key into a URL',()=>{
  assert.equal(vision.endpoint('https://a.test/'),'https://a.test/v1/chat/completions');
  assert.equal(vision.endpoint('https://a.test/custom/v2/'),'https://a.test/custom/v2/chat/completions');
  assert.equal(vision.endpoint('https://a.test/chat/completions'),'https://a.test/chat/completions');
  for(const bad of ['http://a.test','http://127.0.0.1','https://a.test/?key=test','https://user@a.test','file:///tmp/abc'])assert.throws(()=>vision.endpoint(bad));
  assert.match(vision.endpoint('http://localhost:3000',true),/^http:/);
});
test('map a crop back to the source photo without mixing answer and option boxes',()=>{
  const [q]=vision.parse(packet([{type:'choice',number:'3',answer:'a、c',stem:'不正确的是',box:[200,100,400,200],options:{A:[10,300,40,340],B:[90,60,-1,30]}}]),[.2,.3,.7,.8]);
  assert.equal(q.answer,'AC');assert(q.negative);
  assert(Math.abs(q.box[0]-.3)<1e-8&&Math.abs(q.box[3]-.4)<1e-8);
  assert.deepEqual(Object.keys(q.trace.options),['A']);
});
test('reject unrelated responses or invalid answer regions',()=>{
  for(const bad of ['not JSON',packet([]),packet([null]),packet(new Array(49).fill({}))])assert.throws(()=>vision.parse(bad));
  for(const box of [[0,0,1001,200],[0,0,0,0],[1,3,0,2],[0,0,900,900]])
    assert.equal(vision.parse(packet([{box,type:'choice'}]))[0].box,null);
});
test('send one source image without custom fonts, history or credentials in the body',()=>{
  const req=JSON.parse(vision.payload('test','data:image/jpeg;base64,AA'));
  assert.equal(req.messages.length,1);assert.equal(req.messages[0].content.length,2);
  assert.deepEqual(req.messages[0].content[0],{type:'image_url',image_url:{url:'data:image/jpeg;base64,AA'}});
  assert.deepEqual(Object.keys(req),['model','messages','stream']);
});
test('Android handles a reply only for the pending request ID and supports cancel',async()=>{
  let current=0,aborted=false;
  global.window={InkIsleNative:{vision(id){current=id},cancelVision(id){aborted=id===current}}};
  const cfg={url:'https://a.test/v1/chat/completions',model:'test',image:'local',key:''};
  try{
    const ctrl=new AbortController();
    const result=vision.send({...cfg,signal:ctrl.signal});
    window.helpVisionResult('wrong',200,'wrong');window.helpVisionResult(current,200,'ok');
    assert.equal(await result,'ok');
    const second=vision.send({...cfg,signal:ctrl.signal});ctrl.abort();
    await assert.rejects(second,/取消/);assert(aborted);
  }finally{delete global.window}
});
