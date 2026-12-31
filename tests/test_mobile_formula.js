'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const test=require('node:test');
const vm=require('node:vm');

function editor(seed) {
  const dir=path.join(__dirname,'../mobile');
  const dependency=fs.readFileSync(path.join(dir,'paths.js'),'utf8');
  const source=fs.readFileSync(path.join(dir,'ink.js'),'utf8');
  const context=vm.createContext({PersonalInk:seed});
  return vm.runInContext(dependency+'\n'+source+'\nInk',context);
}

function coordinates(form) {
  return form.lines.map(line=>line.map(p=>p.map(value=>Math.round(value*1000)/1000)));
}

test('nested indexed roots and fractions expand with clear script space',()=>{
  const Ink=editor();
  const compact=Ink.formula('x2');
  const script=Ink.formula('x²₂');
  const formula=Ink.formula('\\sqrt[3]{\\frac{x^2+1}{a_1}}=4');
  assert(script.w<compact.w+3);
  assert(script.top<0 && script.bottom>22);
  assert(formula.top<-10 && formula.bottom>25);
  assert(formula.lines.every(line=>line.every(([x,y])=>{
    return x>=0&&x<=formula.w&&formula.top<=y&&y<=formula.bottom;
  })));
});

test('slash notation keeps the surrounding equals sign on the baseline',()=>{
  const Ink=editor();
  const short=Ink.formula('(x+1)/(2x)');
  const eq=Ink.formula('x=(x+1)/(2x)');
  assert(eq.w>short.w && eq.top===short.top && eq.bottom===short.bottom);
  assert.equal(eq.lines.length-short.lines.length,4);
  assert.deepEqual(coordinates(short),coordinates(Ink.formula('\\frac{x+1}{2x}')));
});

test('chemistry tracks multipliers, element subscripts, grouped ions and charges',()=>{
  const Ink=editor();
  const ce=Ink.formula('\\ce{Fe^3+ + SO4^2- -> Fe2(SO4)3}');
  const equivalent=Ink.formula('Fe^{3+} + SO_{4}^{2-} → Fe_{2}(SO_{4})_{3}');
  assert.deepEqual(coordinates(ce),coordinates(equivalent));
});

test('known commands and Unicode scripts preserve the content',()=>{
  const Ink=editor();
  for (const [original,shorthand] of [
    ['\\left|a+b\\right|\\ge0','|a+b|≥0'],
    ['\\delta_{\\rho}+\\sigma^\\prime','δ_{ρ}+σ^{′}'],
    ['xⁿ+xₐ','x^{n}+x_{a}'],
    ['$\\frac12$','1/2'],
    ['\\ce{Na+ + Cl- -> NaCl}','Na^{+} + Cl^{-} → NaCl']
  ]) assert.deepEqual(coordinates(Ink.formula(original)),coordinates(Ink.formula(shorthand)));
});

test('malformed commands, missing arguments and nested groups are rejected',()=>{
  const Ink=editor();
  assert.throws(()=>Ink.formula('\\frac{x}'),/分母/);
  assert.throws(()=>Ink.formula('\\sqrt[3]{x'),/闭合/);
  assert.throws(()=>Ink.formula('\\href{x}{y}'),/不支持公式命令/);
  assert.throws(()=>Ink.formula('x^2^3'),/花括号/);
  assert.throws(()=>Ink.formula('('.repeat(16)+'x'+')'.repeat(16)),/嵌套过深/);
  assert.throws(()=>Ink.formula('x'.repeat(2000)),/文字过长/);
});

test('personal atlas survives scaling in formulas, and pen-mode uses standard paths',()=>{
  const image={};
  const calls=[];
  const Ink=editor({
    glyph(ch,seed,personal) {
      calls.push([ch,seed,personal]);
      if (ch==='解'||ch==='2') {
        return {w:19,lines:[],stamps:[{image,sx:2,sy:3,sw:12,sh:15,x:1,y:3,w:16,h:18}]};
      }
    }
  });
  const normal=Ink.formula('2',{personal:false});
  assert.equal(normal.stamps.length,0);
  assert(normal.lines.length);
  const form=Ink.formula('x^{2}',{personal:true,seed:27});
  assert(calls.some(call=>call[0]==='2' && call[1]===27 && call[2]));
  assert.equal(form.stamps[0].image,image);
  assert(form.stamps[0].w<16);
  assert(Ink.plain('解：',{personal:false}).lines.length);
  const paints=[];
  const ctx=new Proxy({},{
    get(_,name) { return (...args)=>{ if(name==='drawImage')paints.push(args); }; },
    set() { return true; }
  });
  Ink.write(ctx,form,0,0,1,45);
  assert.equal(paints.length,1);
  assert.equal(paints[0][0],image);
});

test('missing characters remain blank in lenient mode and raise in manual mode',()=>{
  const Ink=editor();
  const missing=new Set();
  const result=Ink.plain('答🍀新',{missing});
  assert.deepEqual([...missing],['🍀','新']);
  assert(result.w>44 && result.lines.length);
  assert.throws(()=>Ink.formula('🍀'),/暂无「🍀」的笔形/);
});
