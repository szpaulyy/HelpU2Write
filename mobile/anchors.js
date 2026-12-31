'use strict';
const Anchors=(()=>{
  const full=[0,0,1,1];
  const close=(a,b)=>Math.abs(a-b);
  function valid(rect) {
    return Array.isArray(rect)&&rect.length===4&&rect.every(n=>Number.isFinite(n)&&n>=0&&n<=1)&&
      rect[0]<rect[2]&&rect[1]<rect[3];
  }

  function raster(canvas,region) {
    const width=canvas.width, height=canvas.height;
    const left=Math.floor(region[0]*width), top=Math.floor(region[1]*height);
    const w=Math.ceil(region[2]*width)-left, h=Math.ceil(region[3]*height)-top;
    if (w<36||h<18||w*h>6000000) return null;
    const rgba=canvas.getContext('2d',{willReadFrequently:true}).getImageData(left,top,w,h).data;
    const binary=new Uint8Array(w*h), prefix=new Uint32Array((w+1)*(h+1));
    for (let y=0;y<h;y++) {
      let subtotal=0;
      for (let x=0;x<w;x++) {
        const i=y*w+x,o=i*4;
        const dark=rgba[o+3]>120&&(.21*rgba[o]+.72*rgba[o+1]+.07*rgba[o+2]<166);
        if (dark) {binary[i]=1;subtotal++;}
        const p=(y+1)*(w+1)+x+1;
        prefix[p]=prefix[p-w-1]+subtotal;
      }
    }
    function count(l,t,r,b) {
      l=Math.max(0,Math.min(w,Math.ceil(l)));
      r=Math.max(0,Math.min(w,Math.floor(r)));
      t=Math.max(0,Math.min(h,Math.ceil(t)));
      b=Math.max(0,Math.min(h,Math.floor(b)));
      if (l>=r||t>=b) return 0;
      return prefix[b*(w+1)+r]-prefix[t*(w+1)+r]-prefix[b*(w+1)+l]+prefix[t*(w+1)+l];
    }
    const from=(box)=>[box[0]*width-left,box[1]*height-top,box[2]*width-left,box[3]*height-top];
    const into=(box)=>[(box[0]+left)/width,(box[1]+top)/height,(box[2]+left)/width,(box[3]+top)/height];
    return {w,h,width,height,binary,count,from,into};
  }

  function arcs(image) {
    const {binary,w,h,count}=image;
    const visited=new Uint8Array(w*h), queue=new Int32Array(w*h);
    const minimum=Math.max(9,Math.min(w,image.width)*.011);
    const maximum=Math.min(130,image.height*.095,image.width*.10);
    const output=[];
    for (let i=0;i<binary.length;i++) {
      if (!binary[i]||visited[i]) continue;
      let tail=1, left=w, right=0, top=h, bottom=0;
      queue[0]=i;visited[i]=1;
      for (let head=0;head<tail;head++) {
        const p=queue[head], x=p%w,y=Math.floor(p/w);
        left=Math.min(left,x);right=Math.max(right,x);
        top=Math.min(top,y);bottom=Math.max(bottom,y);
        for (let dy=-1;dy<=1;dy++) for (let dx=-1;dx<=1;dx++) {
          if (!dx&&!dy) continue;
          const a=x+dx,b=y+dy,n=p+dy*w+dx;
          if (a>=0&&a<w&&b>=0&&b<h&&binary[n]&&!visited[n]) {
            visited[n]=1;queue[tail++]=n;
          }
        }
      }
      const tall=bottom+1-top, wide=right+1-left;
      if (tall<minimum||tall>maximum||wide<Math.max(3,tall*.14)||wide>tall*.68||
          tail/(wide*tall)>.82) continue;
      let topMean=0, middleMean=0, bottomMean=0, ends=0, middles=0, bottoms=0;
      let maxSpan=0, empty=0;
      for (let y=top;y<=bottom;y++) {
        let rowL=right+1,rowR=left-1,total=0,pixels=0;
        for (let x=left;x<=right;x++) if (binary[y*w+x]) {
          rowL=Math.min(rowL,x);rowR=Math.max(rowR,x);
          total+=x;pixels++;
        }
        if (!pixels) {empty++;continue;}
        maxSpan=Math.max(maxSpan,(rowR-rowL+1)/wide);
        const ratio=(y-top+.5)/tall;
        if (ratio<.23) {topMean+=total/pixels;ends++;}
        if (ratio>.36&&ratio<.64) {middleMean+=total/pixels;middles++;}
        if (ratio>.77) {bottomMean+=total/pixels;bottoms++;}
      }
      if (empty||!ends||!middles||!bottoms||
          (wide>7 && maxSpan>.91 && tail>wide*tall*.48)) continue;
      const a=topMean/ends-middleMean/middles,b=bottomMean/bottoms-middleMean/middles;
      const direction=Math.sign(a+b);
      if (a*b<=0||Math.min(Math.abs(a),Math.abs(b))<Math.max(.85,.135*wide)||
          Math.max(Math.abs(a),Math.abs(b))>3.2*Math.min(Math.abs(a),Math.abs(b))) continue;
      if (count(left,top,right+1,bottom+1)>tail*1.2) continue;
      output.push({l:left,r:right+1,t:top,b:bottom+1,cy:(top+bottom+1)/2,h:tall,direction});
    }
    return output;
  }

  function vacant(image,box,threshold=.008) {
    const [l,t,r,b]=box;
    if (l<0||t<0||r>image.w||b>image.h||r-l<4||b-t<7) return false;
    return image.count(l,t,r,b)<=Math.max(1,(r-l)*(b-t)*threshold);
  }

  function candidates(image) {
    const result=[];
    const curves=arcs(image).sort((a,b)=>a.l-b.l);
    for (let i=0;i<curves.length;i++) {
      const l=curves[i];
      if (l.direction!==1) continue;
      for (let j=i+1;j<curves.length;j++) {
        const r=curves[j], em=Math.max(l.h,r.h);
        const gap=r.l-l.r;
        if (gap>7*l.h) break;
        if (r.direction!==-1||gap<em*.58||gap>em*6.3||
            close(l.cy,r.cy)>.30*em||Math.min(l.h,r.h)<.72*em) continue;
        const cy=(l.cy+r.cy)/2;
        const between=[l.r,cy-em*.53,r.l,cy+em*.53];
        if (!vacant(image,between,.0035)) continue;
        // A question bracket usually follows a printed line. Keeping this
        // evidence separate allows for bracket-only crops selected by hand.
        const context=image.count(l.l-7*em,cy-em*.5,l.l-em*.12,cy+em*.5)>em*em*.32;
        const inset=Math.max(1.2,em*.045);
        const box=[l.r+inset,Math.max(0,cy-.62*em),r.l-inset,Math.min(image.h,cy+.62*em)];
        if (!vacant(image,box,.004)) continue;
        result.push({x:(l.l+r.r)/2,y:cy,em,box,context});
      }
    }
    return result.sort((a,b)=>a.y-b.y||a.x-b.x);
  }

  function center(rect) {
    return [(rect[0]+rect[2])/2,(rect[1]+rect[3])/2];
  }

  function match(image,q,candidate) {
    let best=Infinity;
    if (valid(q.box)) {
      const [x,y]=center(image.from(q.box));
      const dy=close(y,candidate.y)/candidate.em,dx=close(x,candidate.x)/candidate.em;
      if (dy<=2.2&&dx<=8) best=dy*1.8+dx*.31;
    }
    if (valid(q.prompt)) {
      const prompt=image.from(q.prompt);
      const dy=close(center(prompt)[1],candidate.y)/candidate.em;
      const dx=(candidate.box[0]-prompt[2])/candidate.em;
      if (prompt[3]-prompt[1]<=4*candidate.em&&dy<=1.8&&dx>=-.9&&dx<=12) {
        best=Math.min(best,dy*1.65+Math.max(0,dx)*.16+.35);
      }
    }
    return best;
  }

  function stemEnd(image,q) {
    if (!valid(q.prompt)||!/(?:的是|的有|的是下列|选项是|为|属于|，|。|：|[:?？])\s*$/.test(q.stem||'')) return null;
    const [l,t,r,b]=image.from(q.prompt), cy=(t+b)/2;
    const guess=b-t;
    if (guess<8||guess>image.width*.058||r-l>image.width*.25) return null;
    const option=q.trace?.options?.A?.box;
    if (valid(option)&&image.from(option)[1]<cy+guess*.37) return null;
    const left=Math.max(0,l-guess*2.5),right=Math.min(image.w,r+guess*3);
    const bands=[];
    let first=null;
    for (let y=Math.floor(cy-guess);y<=Math.ceil(cy+guess);y++) {
      if (image.count(left,y,right,y+1)>=Math.max(2,guess*.12)) {
        first??=y;
      } else if (first!==null) {
        if (y-first>=guess*.5) bands.push([first,y]);
        first=null;
      }
    }
    const row=bands.filter(([top,bottom])=>bottom-top<=guess*1.6&&close((top+bottom)/2,cy)<guess*.5);
    if (row.length!==1) return null;
    const [top,bottom]=row[0], lineHeight=bottom-top;
    let end=Math.min(image.w-1,Math.max(0,Math.round(r)));
    if (!image.count(end-guess*.65,top,end+guess*.25,bottom)) return null;
    let stop=end;
    for (let x=end+1;x<Math.min(image.w,end+4*guess);x++) {
      if (image.count(x,top,x+1,bottom)) stop=x;
      else if (x-stop>guess*.46) break;
    }
    if (stop===end && !image.count(end-guess*.42,top,end+1,bottom)) return null;
    const width=lineHeight*Math.min(5.4,1.1+.67*(q.answer||'').length);
    const start=stop+Math.max(3,Math.round(guess*.26));
    const box=[start,top-lineHeight*.12,start+width,bottom+lineHeight*.17];
    return vacant(image,box,.001) ? box : null;
  }

  function clearChoice(q) {
    q.box=null;
    q.issue='请重新框选答位';
  }

  function alignMarks(image,q,pair){
    if(!q.trace?.options)return;
    const {w,h,count,into}=image,{em,y}=pair;
    // For a terminal bracket, the question phrase ends at the last ink
    // before the opening arc. Exclude the arc itself.
    let end=Math.floor(pair.box[0]-em*.55);
    while(end>0&&!count(end,y-em*.52,end+1,y+em*.45))end--;
    if(end>em*3&&pair.box[0]-end<6*em){
      const phrase=(q.stem||'').match(/(?:不正确|不符合|不属于|不合理|错误|正确|符合|属于|不能|奇函数|偶函数)[^，。？（(]{0,5}$/);
      const n=phrase?phrase[0].length:(q.negative?4:3);
      q.prompt=into([Math.max(0,end-n*em),Math.max(0,y-em*.57),end,Math.min(h,y+em*.41)]);
    }else if(q.prompt&&Math.abs(center(image.from(q.prompt))[1]-y)>em)q.prompt=null;
    const keys=Object.keys(q.trace.options);
    if(keys.length<2)return;
    let top=Math.ceil(y+em*.76),bottom=top;
    const limit=Math.min(h-1,y+em*4.5);
    while(top<limit&&count(0,top,w,top+1)<em*.4)top++;
    bottom=top;
    while(bottom<limit&&count(0,bottom,w,bottom+1)>=em*.22)bottom++;
    const spans=[];
    if(bottom-top>=.55*em&&bottom-top<em*1.65){
      for(let x=0;x<w;x++)if(count(x,top,x+1,bottom)){
        const last=spans.at(-1);
        if(!last||x-last[1]>em*1.45)spans.push([x,x+1]);
        else last[1]=x+1;
      }
    }
    if(spans.length===keys.length&&spans.every(([a,b])=>b-a>em*1.1)){
      keys.forEach((key,i)=>{
        const start=spans[i][0];
        q.trace.options[key].box=into([start,top,Math.min(w,start+em*.79),bottom]);
      });
    }else{
      for(const key of keys){
        const box=image.from(q.trace.options[key].box);
        if(box[1]<y+.43*em||!count(...box))delete q.trace.options[key];
      }
    }
  }

  function refine(canvas,questions,region=full) {
    const choices=questions.filter(q=>q.type==='choice');
    const image=valid(region)?raster(canvas,region):null;
    if (!image) {
      questions.forEach(clearChoice);
      return questions;
    }
    for(const q of questions){
      if(q.type==='choice'||!valid(q.box))continue;
      const [l,t,r,b]=image.from(q.box);
      if(vacant(image,[l,t,r,b],.002))continue;
      // Keep away from printed formulae and diagrams. Allow a thin underline.
      let best=null,first=t;
      for(let y=Math.floor(t);y<=Math.ceil(b);y++){
        if(y<b&&image.count(l,y,r,y+1)<=Math.max(2,(r-l)*.008))continue;
        if((!best||y-first>best[3]-best[1])&&y-first>=(b-t)*.34&&y-first>=8)
          best=[l,first,r,Math.min(y,b)];
        first=y+1;
      }
      if(best)q.box=image.into(best);
      else clearChoice(q);
    }
    for(const q of questions){
      if(!q.box||q.type!=='work')continue;
      const [l,t,r,b]=image.from(q.box);
      const lines=(q.answer||'').split(/\n/);
      const em=Math.max(8,image.w*.014);
      if(b-t<em*lines.length||r-l<em*Math.min(18,Math.max(...lines.map(s=>s.length)))*.53)clearChoice(q);
    }
    // One last open-ended question can use a clear trailing answer area.
    const last=questions.at(-1);
    if(last?.type==='work'&&!last.box&&questions.filter(q=>q.type==='work'&&!q.box).length===1){
      const {w,h,count}=image;
      const l=Math.round(.065*w),r=w-l,b=Math.floor(.90*h);
      let t=b;
      while(t>1&&count(l,t-1,r,t)<Math.max(2,w*.004))t--;
      const pad=Math.max(5,.025*h);
      if(t>h*.18&&b-t>Math.max(.15*h,42)&&count(l,t+pad,r,b)<(r-l)*(b-t)*.001){
        last.box=image.into([l,t+pad,r,b]);delete last.issue;
      }
    }
    for(const q of questions){
      if(q.type!=='work'||!q.box)continue;
      const [l,t,r,b]=image.from(q.box);
      if(r-l>image.w*.68&&l<image.w*.045){
        const inset=Math.min((b-t)*.16,image.w*.018);
        q.box=image.into([image.w*.07,t+inset,Math.min(image.w*.95,r),b]);
      }
    }
    if(!choices.length)return questions;
    const pairs=candidates(image);
    const used=new Set(), assigned=new Map();
    const associations=choices.flatMap(q=>pairs.map(pair=>({q,pair,score:match(image,q,pair)+(pair.context?0:1.2)})))
      .filter(item=>Number.isFinite(item.score)).sort((a,b)=>a.score-b.score);
    for (const {q,pair} of associations) {
      if (!used.has(pair)&&!assigned.has(q)) {
        assigned.set(q,pair);
        used.add(pair);
      }
    }
    const remaining=choices.filter(q=>!assigned.has(q));
    const free=pairs.filter(pair=>!used.has(pair)&&pair.context);
    if (remaining.length===1&&free.length===1&&choices.length===1) assigned.set(remaining[0],free[0]);
    for (const q of choices) {
      const pair=assigned.get(q);
      if (pair) {
        q.box=image.into(pair.box);
        alignMarks(image,q,pair);
        delete q.issue;
        continue;
      }
      const original=valid(q.box)?image.from(q.box):null;
      if (original&&original[3]-original[1]<=image.width*.07&&vacant(image,original,.003)) {
        delete q.issue;
        continue;
      }
      const after=stemEnd(image,q);
      if (after) {
        q.box=image.into(after);
        delete q.issue;
      } else clearChoice(q);
    }
    return questions;
  }

  return {refine};
})();
