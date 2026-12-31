'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const test=require('node:test');
const vm=require('node:vm');

const source=fs.readFileSync(path.join(__dirname,'../mobile/anchors.js'),'utf8');
const Anchors=vm.runInNewContext(source+'\nAnchors');

function page(width=700,height=470) {
  const pixels=new Uint8ClampedArray(width*height*4).fill(255);
  function put(x,y) {
    if (x<0||y<0||x>=width||y>=height)return;
    const offset=(y*width+x)*4;
    pixels.fill(31,offset,offset+3);
  }
  function block(left,top,right,bottom) {
    for (let y=top;y<bottom;y++) for (let x=left;x<right;x++)put(x,y);
  }
  function stem(l,t,letters=16) {
    for(let i=0;i<letters;i++){
      const left=l+19*i;
      block(left,t+4,left+3,t+24);
      block(left,t+7,left+12,t+10);
      block(left+9,t+11,left+13,t+21);
      block(left+3,t+18,left+10,t+21);
    }
  }
  function paren(x,y,side) {
    for (let i=0;i<28;i++){
      const a=x+side*Math.round(7*((i-13.5)/13.5)**2);
      block(a,y+i,a+2,y+i+1);
    }
  }
  function getImageData(left,top,w,h) {
    const data=new Uint8ClampedArray(w*h*4);
    for (let y=0;y<h;y++) {
      const start=((top+y)*width+left)*4;
      data.set(pixels.subarray(start,start+w*4),y*w*4);
    }
    return {data};
  }
  const canvas={width,height,getContext:()=>({getImageData})};
  return {canvas,block,stem,paren,rel:(x,y,r,b)=>[x/width,y/height,r/width,b/height]};
}

test('find the two empty printed arcs even if the model pointed into the question',()=>{
  const p=page();
  p.stem(40,102);
  p.paren(362,101,1);
  p.paren(469,101,-1);
  const q={type:'choice',box:p.rel(175,107,220,124),answer:'B'};
  Anchors.refine(p.canvas,[q]);
  assert(q.box[0]>362/700 && q.box[0]<375/700);
  assert(q.box[2]<469/700 && q.box[2]>455/700);
  assert.equal(q.issue,undefined);
});

test('use original photo coordinates when only a region is read',()=>{
  const p=page();
  p.stem(45,270);
  p.paren(365,270,1);
  p.paren(469,270,-1);
  p.stem(45,120);
  p.paren(365,120,1);
  p.paren(469,120,-1);
  const q={type:'choice',box:p.rel(380,271,445,300),answer:'AC'};
  Anchors.refine(p.canvas,[q],p.rel(25,240,540,350));
  assert(q.box[1]>250/470 && q.box[1]<275/470);
  assert(q.box[0]>365/700 && q.box[0]<380/700);
});

test('avoid occupied answer boxes and circles with ink between the arcs',()=>{
  const p=page();
  p.stem(35,102);
  p.paren(355,102,1);
  p.paren(455,102,-1);
  p.stem(372,102,4);
  const q={type:'choice',box:p.rel(372,105,430,128),answer:'B'};
  Anchors.refine(p.canvas,[q]);
  assert.equal(q.box,null);
  assert.equal(q.issue,'请重新框选答位');
});

test('keep clean answer boxes and do not alter open-ended answer geometry',()=>{
  const p=page();
  p.stem(25,120);
  const choice={type:'choice',box:p.rel(410,118,475,151),answer:'AC'};
  const work={type:'work',box:p.rel(404,218,478,251),answer:'x=1'};
  const originals=[choice.box,work.box];
  Anchors.refine(p.canvas,[choice,work]);
  assert.deepEqual([choice.box,work.box],originals);
});

test('use actual blank paper after a reliable question-tail hint',()=>{
  const p=page();
  p.stem(60,96,12);
  p.stem(60,151,11);
  const q={type:'choice',stem:'其中正确的说法的是',answer:'A',
    prompt:p.rel(231,99,281,123),box:p.rel(66,152,240,177),
    trace:{options:{A:{box:p.rel(60,151,77,175)}}}};
  Anchors.refine(p.canvas,[q]);
  assert(q.box[0]>281/700 && q.box[0]<302/700);
  assert(q.box[1]>91/470 && q.box[1]<110/470);
});

test('separate two nearby answer rows instead of reusing a parenthesis pair',()=>{
  const p=page();
  p.stem(35,128);p.stem(35,196);
  p.paren(368,128,1);p.paren(475,128,-1);
  p.paren(368,196,1);p.paren(475,196,-1);
  const first={type:'choice',box:p.rel(385,125,440,154),answer:'A'};
  const second={type:'choice',box:p.rel(380,195,425,224),answer:'CD'};
  Anchors.refine(p.canvas,[first,second]);
  assert(first.box[0]>368/700&&second.box[0]>368/700);
  assert(first.box[3]<second.box[1]);
});
