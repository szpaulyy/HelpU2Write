'use strict';
const newMarkDefaults={markForm:'random',markSpread:76,markAngle:24,flourish:77,promptFlow:65,markMotion:3};
function penNumber(value,fallback,min,max){
  return Number.isFinite(value)?Math.min(max,Math.max(min,value)):fallback;
}
function newMarkSeed(){return crypto.getRandomValues(new Uint32Array(1))[0]}
function markRandom(seed){
  return ()=>{
    seed=(seed+0x6D2B79F5)|0;
    let t=Math.imul(seed^(seed>>>15),1|seed);
    t^=t+Math.imul(t^(t>>>7),61|t);
    return ((t^(t>>>14))>>>0)/4294967296;
  };
}
// Small changes in pressure, with a quicker lift at the end of the stroke.
function sweep(c,points,width,lift,pressure){
  const [a,b,d,e]=points;let last=a;
  for(let i=1;i<=20;i++){
    const t=i/20,s=1-t;
    const p=[0,1].map(k=>s**3*a[k]+3*s*s*t*b[k]+3*s*t*t*d[k]+t**3*e[k]);
    const form=.91+.13*Math.sin(Math.PI*t)-.19*s**8-lift*t**5;
    const pulse=pressure?1+pressure.range*Math.sin(1.8*Math.PI*t+pressure.phase):1;
    c.lineWidth=width*form*pulse;
    c.beginPath();c.moveTo(...last);c.lineTo(...p);c.stroke();last=p;
  }
}

function gesturePaths(kind,form,random,amount,flare,dx,dy){
  const paths=[];
  const swing=()=>amount*(random()*2-1);
  const line=(points,lift,weight=1)=>paths.push({
    points:points.map(([x,y])=>[dx*x,dy*y]),lift,weight,
    pressure:{range:.07+.12*amount,phase:random()*Math.PI*2}
  });
  const short=form==='dash', arched=form==='arc', hook=form==='hook', spear=form==='spear';
  if(kind==='tick'){
    const start=[-.46+.09*swing(),.02+.23*swing()];
    const heel=[-.28+.20*swing(),.32+.14*swing()];
    const end=[.45+.17*swing()+flare*(short?-.06:.13),-.43+.15*swing()-flare*(spear?.24:.12)];
    if(arched){
      line([start,[heel[0]-.23,.65+.19*swing()],[.06+.17*swing(),.52+.16*swing()],end],.70);
    }else{
      line([start,[start[0]+(hook?-.015:.07),start[1]+.10],
        [heel[0]-(hook?.09:.04),heel[1]-.04],heel],.04,.92+.12*swing());
      line([heel,[heel[0]+(hook?-.01:.16),heel[1]+(hook?.14:.035)],
        [end[0]-(spear?.16:.27),end[1]+(short?.20:.48)+.17*swing()],end],.70);
    }
  }else{
    const tail=.49+.12*swing()+flare*(short?-.08:.13);
    const depth=.43+.14*swing();
    const bow=flare*(arched?.29:hook?-.24:spear?-.08:.08)+.15*swing();
    line([[-.48+.09*swing(),-.44+.17*swing()],[-.27+bow,-.30+.11*swing()],
      [.19-.6*bow,.14-bow], [tail,depth]],.61,.94+.15*swing());
    if(kind==='cross'){
      // The second pass is made with a fresh grip. The two diagonals often
      // differ in length and pressure, even when they cross near the centre.
      const high=.40+.20*swing();
      const left=.48+.11*swing();
      line([[.43+.11*swing(),-high],[.24+.13*swing(),-.17-bow*.27],
        [-.15+bow*.64,.11+.13*swing()],[-left,.35+.17*swing()]],.67,.83+.15*swing());
    }
  }
  return paths;
}
function promptMark(c,kind,q,n,x,y,w,h,pageWidth,sheet=doc){
  const z=pageWidth/1400,pen=sheet.pen||{};
  const flow=penNumber(pen.promptFlow,0,0,100)/100;
  const drift=1-Math.max(0,Math.min(100,pen.order??60))/100+flow*.43;
  const random=markRandom(((flow?q.markSeed:null)??sheet.markSeed??37)^Math.imul(1759,q.printed)^Math.imul(7879,n));
  const bend=()=>drift*(2*random()-1);
  const width=Math.max(2.35*z,h*.064)*Math.max(.7,Math.min(1.4,(pen.weight??100)/100));
  if(kind==='line'){
    const baseline=y+h+4*z,tail=flow*h;
    sweep(c,[[x-z*(3+bend()*4)-tail*.12,baseline+z*bend()],
      [x+w*.25,baseline+(3*bend()+1)*z+tail*.18],
      [x+w*.67,baseline+4*z*bend()],
      [x+w+z*(5+5*bend())+tail*.43,baseline+3*z*bend()-tail*.17]],width,.57);
    return;
  }
  const start=-Math.PI*(.25+.22*random());
  const span=(1.02+(.08+flow*.12)*random())*Math.PI*2;
  const tilt=.058*bend(),warp=bend(),lean=bend();
  let last;
  for(let i=0;i<=76;i++){
    const t=i/76,theta=start-span*t;
    const px=Math.cos(theta)*(w*.566+5*z)*(1+.048*warp*Math.sin(3*theta+1));
    const py=Math.sin(theta)*(h*.62+3*z)*(1+.13*lean*Math.cos(2*theta+.5));
    const lift=flow*h*t**16;
    const point=[x+w/2+px+py*lean*.25+lift*.33,y+h/2+py+tilt*px-lift*.22];
    if(last){
      c.lineWidth=width*(.93+.10*Math.sin(3*t+.4)-.34*(1-t)**12-.60*t**11);
      c.beginPath();c.moveTo(...last);c.lineTo(...point);c.stroke();
    }
    last=point;
  }
}
// Keep older saved drafts stable until the reader changes their settings.
function classicMark(c,q,kind,k,n,x,y,u,v,w,h,sheet=doc){
  const pen=sheet.pen||{},amount=Math.max(0,Math.min(1,(pen.freedom??82)/100));
  const random=markRandom((q.markSeed??sheet.markSeed??37)^Math.imul(1013,q.printed)^Math.imul(7927,k)^Math.imul(6199,n));
  const vary=()=>amount*(random()*2-1);
  const unit=Math.min(w*.038,Math.max(v*.9,u*.85,w*.010));
  const size=unit*Math.max(.65,Math.min(1.8,(pen.markSize??112)/100));
  const tick=kind==='tick',slash=kind==='slash';
  const dx=size*(tick?1.65:slash?1.28:1.19)*(1+.28*vary());
  const dy=size*(tick?1.26:1.17)*(1+.26*vary());
  const pin=q.markAt?.[String.fromCharCode(k)];
  const fixed=pin?.page===n&&Number.isFinite(pin.x)&&Number.isFinite(pin.y);
  // Collect the actual stroke paths before choosing a spot on the printed line.
  const angle=.28*vary(),paths=[];
  const line=(points,lift)=>paths.push({points:points.map(([px,py])=>[dx*px,dy*py]),lift});
  const width=Math.max(1,Math.max(w/1400*2.76,unit*.079)*(1+.07*vary())*Math.max(.7,Math.min(1.4,(pen.weight??100)/100)));
  if(tick){
    const corner=[-.27+.09*vary(),.38+.08*vary()];
    const start=[-.52,-.04+.17*vary()];
    line([start,[-.43,start[1]+.07],[-.32+.05*vary(),corner[1]-.10],corner],.01);
    line([corner,[corner[0]+.035,.49+.14*vary()],[.04+.22*vary(),-.16+.16*vary()],[.50+.11*vary(),-.52+.10*vary()]],.59);
  }else{
    line([[-.48,-.48+.09*vary()],[-.24+.15*vary(),-.32],[.18,.32+.17*vary()],[.51,.51+.07*vary()]],.43);
    if(!slash)line([[.45+.14*vary(),-.46+.1*vary()],[.18,-.17+.16*vary()],[-.18+.13*vary(),.21],[-.52,.43+.14*vary()]],.47);
  }
  const target=fixed?[pin.x*w,pin.y*h]:onPrint(c,q,n,x,y,u,v,w,h,dx,unit,angle,paths,random,amount,pen);
  if(!target)return;
  c.save();c.translate(...target);c.rotate(angle);
  for(const path of paths)sweep(c,path.points,width,path.lift);
  c.restore();
}

function freeMark(c,q,kind,k,n,x,y,u,v,w,h,sheet=doc){
  const key=String.fromCharCode(k);
  const pen=sheet.pen?.markForm?sheet.pen:q.optionSeeds?.[key]?{...newMarkDefaults,...sheet.pen,markMotion:sheet.pen?.markMotion}:null;
  if(!pen)return classicMark(c,q,kind,k,n,x,y,u,v,w,h,sheet);
  const seed=(q.optionSeeds?.[key]??q.markSeed??sheet.markSeed??37)^Math.imul(3671,q.printed)^Math.imul(7919,k)^Math.imul(8167,n);
  const random=markRandom(seed),amount=penNumber(pen.freedom,82,0,100)/100;
  const swing=()=>random()*2-1, jitter=()=>amount*swing();
  const form=['flick','arc','dash','hook','spear'].includes(pen.markForm)?pen.markForm:
    ['flick','arc','dash','hook','spear'][Math.floor(random()*5)];
  const flare=penNumber(pen.flourish,77,0,100)/100;
  const spread=penNumber(pen.markSpread,76,0,100)/100;
  const unit=Math.min(w*.044,Math.max(v*.93,u*.85,w*.010));
  const size=unit*penNumber(pen.markSize,112,60,220)/100*(1+spread*(.1+.52*swing()));
  const tick=kind==='tick',slash=kind==='slash',long=form==='spear'||form==='flick';
  let angle=penNumber(pen.markAngle,24,0,40)*Math.PI/180*swing()*(tick?.84:slash?.89:.75);
  const dx=size*(tick?1.55:slash?1.23:1.14)*(1+.22*jitter())*(long?1+.48*flare:form==='dash'?.84:1.06);
  const dy=size*(tick?1.17:1.03)*(1+.21*jitter());
  const width=Math.max(1,Math.max(w/1400*2.85,unit*.082)*penNumber(pen.weight,100,70,140)/100*(1+.08*jitter()));
  const gestural=pen.markMotion===3;
  const paths=gestural?gesturePaths(kind,form,random,amount,flare,dx,dy):[];
  const line=(points,lift)=>paths.push({points:points.map(([a,b])=>[a*dx,b*dy]),lift});
  if(gestural){
    if(!tick){
      const [first,,,last]=paths[0].points;
      const slope=Math.atan2(last[1]-first[1],last[0]-first[0]);
      angle=Math.min(1.32-slope,Math.max(.35-slope,angle));
    }
  }else if(tick){
    const heel=[-.25+.097*jitter(),.32+.12*jitter()];
    const start=[-.51-.08*jitter(),-.08+.19*jitter()];
    const end=[.51+.106*jitter(),-.46+.13*jitter()-(long?.20:0)*flare];
    if(form==='arc'){
      line([start,[-.29,.78],[-.21,.53],end],.62);
    }else{
      const hook=form==='hook';
      line([start,[-.44,start[1]+(hook?.34:.09)], [heel[0]-.05,heel[1]-(hook?-.11:.08)],heel],.02);
      line([heel,[heel[0]+(hook?-.12:.07),heel[1]+(hook?.25:.04)],
            [form==='flick'?.28:-.09,(form==='spear'?-.35:.03)+.2*jitter()],end],.67);
    }
  }else{
    const bow=flare*({arc:.32,hook:-.29,flick:.19,dash:.03,spear:-.09}[form]+.07*jitter());
    const right=[.49+.09*jitter(),.47+.105*jitter()];
    line([[-.49+.07*jitter(),-.49+.11*jitter()],[-.26+bow,-.28],[.19-bow*.26,.21-bow],right],.51);
    // Even the longest elimination sweep must still run down to the right.
    const [first,,,last]=paths[0].points,slope=Math.atan2(last[1]-first[1],last[0]-first[0]);
    angle=Math.min(1.32-slope,Math.max(.35-slope,angle));
    if(!slash){
      const d=(form==='spear'?1.34:form==='dash'?.81:1)+.14*jitter();
      line([[.46*d,-.49*d],[.25-.13*jitter(),-.14+bow*.45],[-.18,.22-bow*.82],[-.51*d,.49*d]],.61);
    }
  }
  const pin=q.markAt?.[key],fixed=pin?.page===n&&Number.isFinite(pin.x)&&Number.isFinite(pin.y);
  // Fit the rotated Bezier hull between neighbouring option rows. Preserve
  // the horizontal sweep of the tip when only vertical space is tight.
  let above=y+.32*v,below=h-y-.68*v;
  if(!fixed){
    // A new question or formula may start immediately below a horizontal
    // option row. Look for the next printed band beyond a gap on each side.
    const left=Math.max(0,Math.floor(x)),top=Math.max(0,Math.floor(y-1.5*unit));
    const rw=Math.min(w-left,Math.ceil(u+6*unit)),rh=Math.min(h-top,Math.ceil(v+3*unit));
    if(rw>0&&rh>0){
      const px=(c.printSource||c).getImageData(left,top,rw,rh).data;
      const center=Math.round(y+.5*v)-top;
      const clear=sign=>{
        let gap=0;
        for(let i=Math.round(v*.24);i<unit*1.72;i++){
          const row=center+sign*i;
          if(row<0||row>=rh)break;
          let dark=0;
          for(let j=0;j<rw;j++)if(px[(row*rw+j)*4+1]<151)dark++;
          if(dark<Math.max(2,.014*rw))gap++;
          else if(gap>=Math.max(2,unit*.11))return i-.19*v-2;
          else gap=0;
        }
        return Infinity;
      };
      above=Math.min(above,clear(-1));below=Math.min(below,clear(1));
    }
  }
  for(const pos of Object.values(q.trace?.options||{})){
    if(pos?.page!==n||!pos.box)continue;
    const [l,t,,b]=pos.box;
    if(Math.abs(l*w-x)>unit*4)continue;
    if(b*h<y)above=Math.min(above,y+.32*v-b*h-1);
    if(t*h>y+v)below=Math.min(below,t*h-y-.68*v-1);
  }
  const ca=Math.cos(angle),sa=Math.sin(angle);
  let up=0,down=0;
  for(const path of paths)for(const [a,b] of path.points){
    const cy=sa*a+ca*b;up=Math.max(up,-cy);down=Math.max(down,cy);
  }
  const fit=Math.min(1,Math.max(.39*unit,above)/Math.max(up,1),Math.max(.39*unit,below)/Math.max(down,1),
                     unit*1.28/Math.max(1,up,down));
  for(const path of paths)for(const p of path.points){
    const a=(ca*p[0]-sa*p[1])*Math.sqrt(fit),b=(sa*p[0]+ca*p[1])*fit;
    p[0]=a*ca+b*sa;p[1]=b*ca-a*sa;
  }
  let target=fixed?[pin.x*w,pin.y*h]:null;
  for(let attempt=0;!target&&attempt<3;attempt++){
    target=onPrint(c,q,n,x,y,u,v,w,h,dx,unit,angle,paths,random,amount,pen);
    if(!target)for(const path of paths)for(const p of path.points){p[0]*=.72;p[1]*=.72}
  }
  if(!target)return;
  c.save();c.translate(...target);c.rotate(angle);
  for(const path of paths)sweep(c,path.points,width*(path.weight??1),path.lift,path.pressure);
  c.restore();
}

function onPrint(c,q,n,x,y,u,v,w,h,dx,em,angle,paths,random,amount,pen){
  // Restrict candidates to the option prefix, stopping before the next column.
  let stop=w,end=Math.min(w,x+u+em*(4.8+amount*1.2));
  for(const pos of Object.values(q.trace.options||{})){
    if(pos.page!==n||!pos.box)continue;
    const [l,t,,b]=pos.box;
    if(l*w>x+u && b*h>y && t*h<y+v){stop=Math.min(stop,l*w-.4*em);end=Math.min(end,stop)}
  }
  const left=Math.max(0,Math.floor(x)),top=Math.max(0,Math.floor(y-v*.17));
  const rw=Math.min(w-left,Math.ceil(end-left)),rh=Math.min(h-top,Math.ceil(v*1.34));
  if(rw<2||rh<2)return;
  const pixels=(c.printSource||c).getImageData(left,top,rw,rh).data,mask=new Uint8Array(rw*rh);
  let white=0;
  for(let i=1;i<pixels.length;i+=4)white=Math.max(white,pixels[i]);
  const threshold=Math.min(172,white*.73);
  for(let i=0;i<mask.length;i++)mask[i]=Number(pixels[i*4+1]<threshold);
  const dark=(a,b)=>a>=0&&a<rw&&b>=0&&b<rh&&mask[b*rw+a];
  const ca=Math.cos(angle),sa=Math.sin(angle),samples=[];
  for(const {points:[a,b,d,e]} of paths){
    for(let j=2;j<=22;j++){
      const t=j/24,s=1-t;
      const [px,py]=[0,1].map(k=>s**3*a[k]+3*s*s*t*b[k]+3*s*t*t*d[k]+t**3*e[k]);
      samples.push([Math.round(px*ca-py*sa),Math.round(px*sa+py*ca)]);
    }
  }
  const targets=[[],[]];
  const leftTip=Math.min(...samples.map(p=>p[0])),rightTip=Math.max(...samples.map(p=>p[0]));
  // Ignore long white gaps after the label (e.g. diagram-only choices).
  let gap=0;
  for(let i=0;i<rw;i++){
    let column=0;
    for(let j=0;j<rh;j++)column+=mask[j*rw+i];
    gap=column?0:gap+1;
    // Typeset options often leave a full em after "A.". Allow that gap
    // once while looking for the body, never use the gap as a target.
    if(gap>em*(i-gap<u+em*.7?1.72:.92)&&i>u)break;
    if(!column)continue;
    const cx=left+i;
    if(cx<x+u*.45)continue;
    if(pen.markForm){
      if(cx+leftTip<Math.max(0,x-em*.64)||cx+rightTip>=stop)continue;
    }else if(cx>end-.34*dx)continue;
    const j=Math.round(y-top+v*(.48+amount*(random()-.5)*.36));
    let hits=0;
    for(const [ox,oy] of samples)if(dark(i+ox,j+oy))hits++;
    if(hits)targets[Number(cx>x+u+.24*em)].push([cx,top+j,hits]);
  }
  // Randomize among positions whose actual pen trajectory intersects the print.
  const preferText=random()<Math.max(0,Math.min(1,(pen.bodyBias??(8+92*amount))/100));
  const pool=targets[+preferText].length?targets[+preferText]:targets[+!preferText];
  if(!pool.length)return;
  const strong=pool.filter(p=>p[2]>=3);
  const candidates=strong.length?strong:pool;
  const hit=candidates[Math.floor(random()*candidates.length)];
  return hit.slice(0,2);
}
function reroll(q){
  if(!doc||working)return;
  doc.pen={...newMarkDefaults,...doc.pen,markMotion:3};
  if(q){q.markSeed=newMarkSeed();delete q.optionSeeds}
  else {doc.markSeed=newMarkSeed();for(const item of doc.questions){delete item.markSeed;delete item.optionSeeds}}
  changed=true;doc.showTraces=true;$('#traces').checked=true;original=false;
  $('#orig').textContent='对照原图';painting=draw();
  notice('已换一组勾叉 · 保存后保留本次落笔');
}
function markPositions(panel,q,t){
  const details=el('details'),row=el('div','','row');
  const change=el('div','','row');change.append(el('span','单独换笔形'));
  for(const key of Object.keys(t.options||{}).filter(k=>/^[A-E]$/.test(k)).sort()){
    change.append(btn(key,()=>{
      if(working||!q.answer||original||t.polarity==='unknown')return notice('请先开启圈点并返回作答');
      (q.optionSeeds??={})[key]=newMarkSeed();
      changed=true;painting=draw();notice('已更换第 '+q.printed+' 题 '+key+' 的笔形');
    }));
  }
  panel.append(change);
  details.append(el('summary','移动单个勾叉'),el('p','选字母后在对应选项的文字上点一下。位置会固定，换组时仍会改变笔形。'));
  for(const k of (q.alphabet==='ABCDE'?'ABCDE':'ABCD'))row.append(btn(k,()=>{
    const pos=t.options?.[k];
    if(!pos)return notice('请先在圈点设置中框选 '+k+' 的字母位置');
    if(pos.page!==doc.pages[page].number)return notice('请先切换到第 '+pos.page+' 页');
    if(original||!q.answer||!$('#traces').checked||t.polarity==='unknown')return notice('请先落笔并开启圈点，确认设问方向');
    anchor=r=>{
      (q.markAt??={})[k]={page:r.page,x:r.box[0],y:r.box[1]};
      changed=true;painting=draw();
    };
    anchor.point=true;$('#paper').classList.add('aim');notice('点选第 '+q.printed+' 题 '+k+' 标记的新位置');
  }));
  row.append(btn('恢复随机位置',()=>{delete q.markAt;changed=true;painting=draw()}));
  details.append(row);panel.append(details);
}

const correctionStyles={rush:'急笔乱涂',random:'随机涂改',blot:'黑墨坨',bar:'单杠',tape:'涂改带',double:'平行划线',wave:'往返涂改',cross:'交叉划除'};
function makeCorrection(region,pen={},seed=newMarkSeed()){
  const choices=['rush','rush','rush','rush','rush','blot','blot','bar','tape'];
  const selected=pen.correction;
  const kind=selected==='random'?choices[Math.floor(markRandom(seed)()*choices.length)]:
    Object.hasOwn(correctionStyles,selected)?selected:'rush';
  return {...region,kind,seed,v2:true,motion:3,count:pen.density||4,weight:pen.weight??100,order:pen.order??60};
}

function rapidCorrection(c,x,y,u,v,count,random,drift,blot){
  const span=(lo,hi)=>lo+(hi-lo)*random();
  const width=Math.min(v*.13,Math.max(c.lineWidth,Math.min(v,u)*.038));
  const side=random()<.22?-1:1,lean=span(-.22,.18)*(.7+drift*.5);
  const point=([a,b])=>[x+u*(.5+.90*side*(a-.5)),y+v*(.5+.85*(b-.5)+lean*(a-.5))];
  const draw=(stops,weight)=>{
    const pts=stops.map(point);
    for(let i=1;i<pts.length;i++){
      const a=pts[i-1],b=pts[i],prev=pts[i-2]||a,next=pts[i+1]||b;
      const reach=span(.06,.29),returning=span(.06,.25),drag=v*span(-.085,.10);
      sweep(c,[a,[a[0]+reach*(b[0]-prev[0]),a[1]+reach*(b[1]-prev[1])+drag],
        [b[0]-returning*(next[0]-a[0]),b[1]-returning*(next[1]-a[1])+drag],b],
        width*weight*span(.78,1.21),i===pts.length-1?.66:.09,
        {range:span(.07,.21),phase:span(0,6.28)});
    }
  };
  const focus=span(.27,.73),mid=span(.35,.65),start=span(.17,.83);
  // First pass is long. Later passes dart back to a particular character.
  const finish=Math.max(.12,Math.min(.89,1-start+span(-.13,.13)));
  const main=[[span(0,.14),start],[span(.83,1),finish]];
  for(let i=0;i<count-1;i++){
    const left=i%2===0;
    const long=i<2||random()<.43;
    const end=left?span(.03,long ? .28 : focus):span(long ? .71 : focus,.97);
    if(i>0&&random()<.52)main.push([span(.21,.76),span(.10,.90)]);
    main.push([end,span(.12,.88)]);
  }
  draw(main,1);
  if(count<=3&&!blot)return;
  const radius=Math.min(.36,Math.max(.14,1.6*v/u));
  const center=blot?focus:span(.24,.76),circuits=blot?count+2:Math.floor(count*.55);
  const knot=[[Math.max(.04,center-radius),mid]];
  for(let i=0;i<circuits;i++){
    const sign=random()<.24?-1:1;
    const t=center+span(-.22,.22)*radius;
    knot.push([Math.min(.99,t+radius*span(.32,1)),mid+sign*span(.09,.31)],
      [Math.max(.01,t-radius*span(.37,1)),mid-sign*span(.12,.36)]);
  }
  knot.push([Math.min(.99,center+radius*span(.75,1.5)),span(.13,.78)]);
  draw(knot,blot?1.72:.95);
  if(blot)draw([[span(.06,.29),span(.40,.60)],[focus,mid+.06],[span(.80,.97),span(.35,.69)]],1.19);
}
// A quick change of direction carries a little momentum past the turn.
// Short repairs revisit part of the word. Longer sweeps break up the loops.
function scribble(c,x,y,u,v,count,random,drift,blot){
  const width=Math.min(v*.11,Math.max(c.lineWidth,Math.min(v,u)*.041));
  const flip=random()<.2,tilt=(random()-.62)*.39,skew=(random()-.7)*.36;
  const point=(a,b)=>{
    const s=flip?1-a:a;
    const taper=blot?1-.48*Math.pow(Math.abs(a-.5)*2,2):1;
    return [x+u*(.06+.88*s)+Math.min(u*.16,v)*skew*(b-.5),y+v*(.5+(b-.5)*.84*taper+tilt*(s-.5))];
  };
  const span=(lo,hi)=>lo+(hi-lo)*random();
  const line=(points,mult)=>{
    const pts=points.map(([a,b])=>point(a,b));
    const base=width*mult;
    for(let i=1;i<pts.length;i++){
      const a=pts[i-1],b=pts[i],before=pts[i-2]||a,after=pts[i+1]||b;
      const t=span(.075,.29),k=span(.09,.31),bow=v*span(-.1,.1);
      sweep(c,[a,[a[0]+(b[0]-before[0])*t,a[1]+(b[1]-before[1])*t+bow],
        [b[0]-(after[0]-a[0])*k,b[1]-(after[1]-a[1])*k+bow],b],
        base*span(.87,1.19),i===pts.length-1?.62:.03);
    }
  };
  const band=()=>span(.05,.35)-.035*drift;
  const focus=span(.28,.72);
  if(!blot&&(count===2||count<=4&&random()<.24)){
    const run=[[span(0,.14),1-band()],[span(.8,1),band()],[span(.05,.38),span(.14,.74)]];
    if(random()<.78)run.push([span(.68,1),span(.45,.95)]);
    if(count>2)run.push([span(.06,.49),1-band()],[span(.71,1),span(.01,.42)]);
    line(run,span(.9,1.19));return;
  }
  const loops=random()<.61;
  const turns=count+(blot?5:1);
  if(loops||blot){
    // Uneven diagonal loops advance across the word, occasionally doubling back.
    const knots=[[0,span(.22,.76)]];
    const step=Math.min(.36,span(.31,.64)*v/u);
    for(let i=0;i<turns;i++){
      const t=(i+random()*.74)/turns;
      knots.push([Math.min(1,t+step*span(.4,1.45)),band()],
                 [Math.max(.01,t-step*span(.14,1)),1-band()]);
    }
    knots.push([1,span(.14,.7)]);line(knots,1.05);
  }
  const cuts=[[span(0,.18),span(.14,.87)]];
  for(let i=0;i<(loops?2:turns);i++){
    const end=i%2?span(.01,.26):span(.77,1);
    cuts.push([end,i===1?1-band():span(.09,.89)]);
    if(random()<.48)cuts.push([span(.23,.72),span(.17,.86)]);
  }
  line(cuts,1.05);
  for(let i=0;i<(blot?count+2:1);i++){
    const radius=blot?span(.14,.44):span(.12,.31);
    const mid=blot ? .53*focus+.47*random() : focus;
    const left=Math.max(.01,mid-radius),right=Math.min(.99,mid+radius);
    const patch=[[left,band()],[right,1-band()],[left+span(0,.15),span(.44,.84)],
      [right-span(0,.11),band()],[left,1-band()],[blot?right:span(.57,1),span(.13,.68)]];
    if(blot&&random()<.5)for(const p of patch)p[1]=1-p[1];
    line(patch,blot?span(1.25,2.3):.99);
  }
}
function drawEdits(c,n,w,h,sheet=doc){
  c.save();c.strokeStyle='#0e0e0e';c.lineCap='round';c.lineJoin='round';
  for(const m of sheet.edits||[]){
    if(m.page!==n||!Array.isArray(m.box)||m.box.length!==4||!m.box.every(Number.isFinite))continue;
    const [x,y,b,d]=m.box.map((coord,i)=>coord*(i%2?h:w)),v=d-y,u=b-x;
    if(u<=0||v<=0)continue;
    c.save();
    if(Number.isFinite(m.seed)){
      c.beginPath();c.rect(x,y,u,v);c.clip();
    }
    c.lineWidth=2.25*w/1400*penNumber(m.weight??sheet.pen?.weight,100,70,140)/100;
    const drift=1-penNumber(m.order??sheet.pen?.order,60,0,100)/100;
    const count=Math.round(Math.min(10,Math.max(2,m.count||4)));
    const random=markRandom(m.seed??37);
    const phase=n*.873+x*.217+y*.163+(Number.isFinite(m.seed)?random()*6.28:0);
    const wiggle=i=>Math.sin(phase+i*2.31)*drift;
    c.beginPath();
    if(m.motion===3&&(m.kind==='rush'||m.kind==='blot')){
      rapidCorrection(c,x,y,u,v,count,random,drift,m.kind==='blot');
    }else if(m.kind==='rush'||(m.kind==='blot'&&m.v2)){
      scribble(c,x,y,u,v,count,random,drift,m.kind==='blot');
    }else if(m.kind==='tape'){
      const tilt=v*(random()-.5)*.17, edge=Math.min(u*.05,v*.11);
      c.moveTo(x+edge,y+v*.19);
      c.lineTo(b-edge,y+v*.13+tilt);c.lineTo(b,y+v*.83+tilt);
      c.lineTo(x,y+v*.87);c.closePath();
      c.fillStyle='#fffef3';c.fill();
      c.strokeStyle='#d8d5c9';c.lineWidth=Math.max(1,w/1500);c.stroke();
    }else if(m.kind==='bar'){
      const tilt=v*(random()-.5)*.27;
      sweep(c,[[x,y+v*.51-tilt],[x+u*.33,y+v*.48],[x+u*.72,y+v*.58],[b,y+v*.52+tilt]],
        Math.min(v*.38,c.lineWidth*2),.66);
    }else if(m.kind==='blot'){
      for(let i=0;i<count+4;i++){
        const a=.23+random()*.49,bend=.19+random()*.36;
        const start=i%2===0?[x+u*.09,y+v*a]:[b-u*.06,y+v*a];
        const end=i%2===0?[b-u*.06,y+v*(1-a)]:[x+u*.09,y+v*(1-a)];
        const direction=i%2===0?1:-1;
        sweep(c,[start,[start[0]+direction*u*.28,y+v*bend],[end[0]-direction*u*.29,y+v*(1-bend)],end],
          Math.min(v*.41,c.lineWidth*(2.6+random()*1.6)),.28);
      }
    }else if(m.kind==='wave'){
      const gap=v/(count+1),margin=Math.min(u*.08,c.lineWidth*3);
      c.moveTo(x,y+gap);
      for(let i=0;i<count;i++){
        const right=i%2===0,t=y+gap*(i+1+wiggle(i)*.24);
        const end=right?b-margin:x+margin;
        c.bezierCurveTo(right?x+u*.26:b-u*.26,t+gap*wiggle(i+2),
          right?b-u*.21:x+u*.21,t+gap*wiggle(i+4),end,t);
        if(i+1<count){
          const turn=end+(right?margin:-margin);
          const next=y+gap*(i+2+wiggle(i+1)*.24);
          c.bezierCurveTo(turn,t,turn,next,end,next);
        }
      }
    }else for(let i=0;i<count;i++){
      const gap=v/(count+1),t=y+gap*(i+1+wiggle(i)*.23);
      const end=(m.kind==='cross'?d-(t-y):t)+gap*wiggle(i+1)*.28;
      c.moveTo(x+wiggle(i+2)*c.lineWidth,t);
      c.bezierCurveTo(x+u*.29,t+gap*wiggle(i+3)*.37,
        b-u*.27,end+gap*wiggle(i+4)*.5,b+wiggle(i+5)*c.lineWidth,end);
    }
    if(!['tape','bar','blot','rush'].includes(m.kind))c.stroke();
    c.restore();
  }
  c.restore();
}

if(typeof module==='object'&&module.exports)module.exports={makeCorrection,drawEdits,markRandom,freeMark};
