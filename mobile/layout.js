'use strict';
// A solved sheet is a reversible editor layer, stored in original-photo fractions.
const Sheet=(()=>{
  const faces=new Map(),builtins=[];
  let faceIndex=0;
  async function loadFont(file,chars){
    if(!/\.(ttf|otf|woff2?)$/i.test(file.name)||file.size>32*1024*1024)
      throw Error('请选择 32 MB 以内的 TTF、OTF、WOFF 或 WOFF2 字体。');
    if(faces.size>=(8+(globalThis.HandFaces?.length||0)))throw Error('当前会话最多导入 8 款字体。');
    const name='UserInk'+faceIndex++, face=new FontFace(name,await file.arrayBuffer());
    await face.load();document.fonts.add(face);
    const cache=new Map();
    faces.set(name,ch=>{
      if(chars&&(!chars.includes(ch)||!/[一-鿿a-zA-Z0-9]/.test(ch)))return null;
      if(cache.has(ch))return cache.get(ch);
      const tile=document.createElement('canvas');tile.width=128;tile.height=120;
      const c=tile.getContext('2d',{willReadFrequently:true});
      // Compare fallback families before accepting a user-supplied glyph.
      c.font='72px '+name+',monospace';const a=c.measureText(ch);
      c.font='72px '+name+',serif';const b=c.measureText(ch);
      if(a.width!==b.width||!a.width)return null;
      c.fillStyle='#101012';c.fillText(ch,14,86);
      // Fit actual ink, not the font's em square, to the formula baseline.
      const sx=Math.max(0,Math.floor(14-b.actualBoundingBoxLeft)-1);
      const sy=Math.max(0,Math.floor(86-b.actualBoundingBoxAscent)-1);
      const sw=Math.min(128-sx,Math.ceil(14+b.actualBoundingBoxRight)+1-sx);
      const sh=Math.min(120-sy,Math.ceil(86+b.actualBoundingBoxDescent)+1-sy);
      if(sw<2||sh<2)return null;
      const han=/[一-鿿]/.test(ch),small=/[aceimnorsuvwxz]/.test(ch);
      const scale=han?19.8/Math.max(sw,sh):Math.min((small?12.8:18.8)/sh,19/sw);
      const w=sw*scale,h=sh*scale;
      const stamp={image:tile,sx,sy,sw,sh,x:.9,y:han?11.4-h/2:20-h+(/[gjpqy]/.test(ch)?4:0),w,h};
      const g={w:w+2.5,stamps:[stamp],lines:[]};
      if(cache.size>350)cache.clear();
      cache.set(ch,g);return g;
    });
    if(chars)builtins[Number(name.slice(7))]=faces.get(name);
    return name;
  }
  function form(text,font,seed=0){
    const opt={personal:font==='personal',custom:faces.get(font),seed,
      fallback:ch=>builtins[0]?.(ch)||builtins[1]?.(ch)||builtins[2]?.(ch)};
    if(font==='personal')opt.preferHand=true;
    if(font==='mine'&&typeof MyHand!=='undefined'){
      let index=0;
      opt.custom=ch=>MyHand.glyph(ch,(seed+index++)>>>0)||(/[一-鿿]/.test(ch)?opt.fallback(ch):null);
      const run=Ink.formula(text,opt);
      run.writer={...MyHand.profile()};
      return run;
    }
    return Ink.formula(text,opt);
  }
  function layout(q,settings,seed){
    const text=q.answer.trim();
    if(!text)throw Error('需要补充答案');
    if(!q.box)throw Error('需要框选答位');
    if(q.type==='choice'&&(!/^[A-E]{1,5}$/i.test(text)||new Set(text.toUpperCase()).size!==text.length))
      throw Error('请填入不重复的选项字母');
    if(q.pending)throw Error('模型标记为不确定，请核对后重写');
    const lines=text.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
    if(lines.length>14)throw Error('请精简到 14 行以内');
    const forms=lines.map((v,i)=>form(q.type==='choice'?v.toUpperCase():v,settings.font,seed+i));
    return {...q,seed,forms,font:settings.font,manner:settings.manner,freedom:settings.freedom,marks:settings.marks,resize:settings.resize};
  }
  function paint(c,item,w,h){
    const [x,y,r,b]=item.box.map((p,i)=>p*(i%2?h:w));
    const width=r-x,height=b-y;
    if(width<1||height<1)return;
    c.save();c.lineJoin=c.lineCap='round';c.strokeStyle='#101015';
    const single=item.type==='choice'&&item.answer.trim().length===1;
    const multi=item.type==='choice'&&!single;
    const sheet={markSeed:item.seed,pen:{...newMarkDefaults,bodyBias:92,order:75,freedom:89}};
    if(item.marks&&item.type==='choice'){
      if(item.prompt){
        const [l,t,right,bottom]=item.prompt.map((p,i)=>p*(i%2?h:w));
        if(bottom-t<w*.08&&right-l<w*.5)
          promptMark(c,item.negative?'circle':'line',item,1,l,t,right-l,bottom-t,w,sheet);
      }
      for(const [letter,pos] of Object.entries(item.trace.options)){
        const [l,t,right,bottom]=pos.box.map((p,i)=>p*(i%2?h:w));
        if(bottom-t>w*.073)continue;
        const hit=item.answer.toUpperCase().includes(letter);
        freeMark(c,item,item.negative?(hit?'cross':'tick'):(hit?'tick':'slash'),
          letter.charCodeAt(0),1,l,t,right-l,bottom-t,w,h,sheet);
      }
    }
    const list=item.forms,span=Math.max(...list.map(f=>f.w)),
          total=list.reduce((v,f)=>v+f.bottom-f.top,0)+(list.length-1)*6;
    let scale=Math.min(width*.96/span,height*.94/total,w*.036*item.resize/22);
    if(single)scale=Math.min(.85*width/span,.94*height/total,item.resize*w*.055/22);
    if(multi)scale=Math.min((w-x-.06*width)/(span+2),height*1.13*item.resize/total,w*.067*item.resize/22);
    let top=y+(height-total*scale)*(item.type==='work'?.08:.5);
    top=Math.max(0,Math.min(h-total*scale,top));
    for(const [i,f] of list.entries()){
      const left=single?x+(width-f.w*scale)/2:multi?x+Math.min(width*.045,scale*1.4):x+width*.015;
      Ink.write(c,f,left,top,scale,item.seed+i,item.manner,item.freedom);
      top+=(f.bottom-f.top+6)*scale;
    }
    c.restore();
  }
  function draw(c,ops,w,h){
    const seen=new Map();
    for(const op of ops)if(op.kind==='sheet')seen.set(op.group,op);
    if([...seen.values()].some(layer=>layer.items.length)){
      c.save();c.font=Math.max(10,Math.round(w*.012))+'px sans-serif';
      c.fillStyle='#545878';c.textAlign='right';c.fillText('AI 练习稿',w*.988,h*.988);c.restore();
    }
    for(const op of ops){
      if(op.kind==='sheet'){
        if(seen.get(op.group)===op)for(const row of op.items)paint(c,row,w,h);
      }else if(op.kind==='scribble'){
        const [a,b]=op.points[0],[x,y]=op.points.at(-1);
        const unit=op.size*Math.min(w,h)/760;
        const box=op.points.length===1?[a-unit*.75/w,b-unit*.36/h,a+unit*.75/w,b+unit*.36/h]:
          [Math.min(a,x),Math.min(b,y),Math.max(a,x)+.002,Math.max(b,y)+.003];
        drawEdits(c,1,w,h,{edits:[makeCorrection({page:1,box},{correction:op.fix||'rush',order:55},op.seed)]});
      }else Ink.paint(c,op,w,h);
    }
  }
  return {form,loadFont,layout,draw};
})();
