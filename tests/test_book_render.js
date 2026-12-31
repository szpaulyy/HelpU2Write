'use strict';

// No browser, API key, sample archives or private exam paper required.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {product3, inverse3, projectInk} = require('../book_photo');
const {makeCorrection, drawEdits, freeMark} = require('../book_marks');

const I = [1,0,0, 0,1,0, 0,0,1];
const rgba = (width,height,pixel) => ({
  width,height,data:Uint8ClampedArray.from(Array(width*height).fill(pixel).flat())
});
const at = (im,x,y) => {
  const i = 4*(y*im.width+x);
  return Array.from(im.data.slice(i,i+4));
};
const paper = [186,183,170,255];

test('perspective inverse composes in camera coordinates and rejects collapsed corners', () => {
  const H = [2587.4,-45.2,67.2, 125,1880.8,183, 0.12,-0.23,1];
  product3(inverse3(H),H).forEach((v,i) => assert(Math.abs(v-I[i])<1e-9));
  assert.throws(() => inverse3(Array(9).fill(0)), /四角/);
});

test('rotation followed by crop clips all ink outside the selection', () => {
  const output = rgba(5,4,paper);
  const ink = rgba(2,2,[14,14,14,255]);
  const rotate = [0,-1,3, 1,0,0, 0,0,1];
  const crop = [1,0,-1, 0,1,-2, 0,0,1];
  projectInk(output,ink,{map:product3(crop,rotate),w:2,h:2},I);
  for(let y=0;y<4;y++)for(let x=0;x<5;x++){
    const inside = x>=2 && x<=3 && y>=1 && y<=2;
    assert.deepEqual(at(output,x,y),inside?[14,14,14,255]:paper);
  }
});

test('transparent pixels leave the photo intact, partially covered ink has no white halo', () => {
  const ink = rgba(2,2,[255,255,255,0]);
  ink.data.set([14,14,14,255]);
  const out = rgba(2,2,paper);
  projectInk(out,ink,{map:I,w:2,h:2},[1,0,.5, 0,1,.5, 0,0,1]);
  assert.deepEqual(at(out,0,0),[143,141,131,255]);
  assert.deepEqual(at(out,1,1),paper);
});

test('opaque correction tape and ink match across export strips', () => {
  const tape = [255,254,243,255];
  const ink = rgba(4,7,tape);
  const photo = {map:I,w:4,h:7};
  const full = rgba(4,7,paper);
  const a = rgba(4,3,paper), b = rgba(4,4,paper);
  ink.data.set([0,0,0,255],4*(4*3+1));
  projectInk(full,ink,photo,I);
  projectInk(a,ink,photo,I,0);
  projectInk(b,ink,photo,I,3);
  assert.deepEqual([...a.data,...b.data],[...full.data]);
  assert.deepEqual(at(full,0,0),tape);
  assert.deepEqual(at(full,1,3),[0,0,0,255]);
});

const region = {page:1,box:[.2,.4,.5,.45]};
function strokes(edit){
  const result=[];
  const c={save(){},restore(){},beginPath(){},rect(){},clip(){},stroke(){},
    moveTo(){},lineTo(x,y){result.push([x,y,this.lineWidth])}};
  drawEdits(c,1,1200,1600,{edits:[edit]});
  return result;
}

test('a hurried correction survives JSON round trips but changes with each seed', () => {
  const edit=makeCorrection(region,{},95);
  assert.equal(edit.kind,'rush');
  const first=strokes(edit);
  assert(first.length>10);
  assert(first.flat().every(Number.isFinite));
  assert.deepEqual(strokes(JSON.parse(JSON.stringify(edit))),first);
  assert.notDeepEqual(strokes(makeCorrection(region,{},96)),first);
  assert(strokes(makeCorrection(region,{density:9},95)).length>
         strokes(makeCorrection(region,{density:2},95)).length);
});

test('random corrections favour hurried scribbles and exclude ruled strokes', () => {
  const counts={};
  for(let seed=0;seed<1500;seed++){
    const {kind}=makeCorrection(region,{correction:'random'},seed);
    counts[kind]=(counts[kind]||0)+1;
  }
  assert.deepEqual(Object.keys(counts).sort(),['bar','blot','rush','tape']);
  assert(counts.rush>750);
  for(const kind of ['double','wave','cross']){
    assert.equal(makeCorrection(region,{correction:kind},20).kind,kind);
  }
});

function optionStroke(kind, seed, motion, printed, fixed=false){
  const segments=[];
  const c={save(){},restore(){},rotate(){},beginPath(){},stroke(){},moveTo(){},
    translate(x,y){segments.push([x,y])},lineTo(x,y){segments.push([x,y,this.lineWidth])},
    getImageData(left,top,w,h){
      const data=new Uint8Array(w*h*4).fill(255);
      if(printed)for(let y=0;y<h;y++)for(let x=0;x<w;x++){
        const a=left+x,b=top+y;
        if(a>104&&a<292&&b>109&&b<127&&a%13<8)data[(y*w+x)*4+1]=21;
      }
      return {data};
    }};
  const q={printed:1,optionSeeds:{A:seed},trace:{options:{A:{page:1,box:[.125,.25,.15,.325]}}}};
  if(fixed)q.markAt={A:{page:1,x:.21,y:.29}};
  const sheet={pen:{markMotion:motion,markForm:'random',freedom:100,flourish:100,markSpread:100}};
  freeMark(c,q,kind,65,1,100,100,20,30,800,400,sheet);
  return segments;
}

test('versioned marks remain deterministic and avoid empty option rows',()=>{
  for(const kind of ['tick','cross','slash']){
    assert.deepEqual(optionStroke(kind,4,3,false),[]);
    const samples=Array.from({length:16},(_,i)=>optionStroke(kind,i,3,true));
    assert(samples.filter(points=>points.length>3).length>=14);
    assert.deepEqual(optionStroke(kind,4,3,true),samples[4]);
    assert.notDeepEqual(samples[4],samples[5]);
    assert.notDeepEqual(optionStroke(kind,4,3,true,true),optionStroke(kind,4,undefined,true,true));
  }
});

test('hurried and blot strokes carry their renderer version in the saved edit',()=>{
  for(const kind of ['rush','blot']){
    const edit=makeCorrection(region,{correction:kind},95);
    assert.equal(edit.motion,3);
    assert.notDeepEqual(strokes(edit),strokes({...edit,motion:undefined}));
    assert.deepEqual(strokes(edit),strokes(JSON.parse(JSON.stringify(edit))));
  }
});
