'use strict';
const Ink = (() => {
  function random(seed) {
    return () => {
      seed = (Math.imul(seed, 1664525)+1013904223) >>> 0;
      return seed/4294967296;
    };
  }

  function move(lines, x, y, scale=1) {
    return lines.map(line=>line.map(([a,b])=>[a*scale+x,b*scale+y]));
  }

  const more={
    '°':[[[3,4],[5,3],[7,5],[6,7],[3,7],[2,5],[3,4]]],
    '∑':[[[18,2],[4,3],[11,11],[4,21],[18,20]]],
    '∏':[[[1,3],[9,3],[19,2]],[[4,3],[4,11],[3,21]],[[15,3],[15,12],[14,21]]],
    '∂':[[[3,4],[7,2],[12,4],[15,9],[14,15],[11,20],[5,21],[2,18],[3,14],[7,11],[12,12],[14,15]]],
    '∇':[[[2,3],[10,4],[20,3],[11,21],[2,3]]],
    'σ':[[[14,9],[8,9],[3,12],[2,17],[5,20],[9,19],[12,15],[12,11],[8,9]],[[11,9],[16,9]]],
    'ρ':[[[1,25],[4,13],[6,10],[11,8],[15,9],[16,13],[13,17],[9,19],[4,18]]],
    'ε':[[[15,10],[10,8],[5,10],[6,13],[11,14],[6,14],[2,17],[4,20],[10,20],[15,18]]],
    'δ':[[[13,3],[9,2],[5,4],[6,7],[12,10],[14,15],[11,20],[5,21],[2,18],[3,14],[7,11],[11,11]]],
    'φ':[[[8,9],[4,10],[2,15],[3,19],[8,21],[15,19],[18,14],[17,10],[12,10],[8,13]],[[13,4],[11,14],[8,26]]],
    'η':[[[2,9],[3,11],[2,20],[4,14],[8,10],[12,9],[14,11],[11,26]]],
    'ν':[[[1,9],[3,10],[5,20],[10,15],[15,9]]],
    'τ':[[[1,10],[7,9],[16,9]],[[9,10],[7,17],[8,20],[11,19]]],
    'χ':[[[2,9],[6,10],[10,19],[13,25],[16,25]],[[15,9],[10,14],[1,25]]],
    'ζ':[[[6,4],[5,1]],[[13,4],[8,7],[3,12],[2,16],[5,18],[11,19],[13,22],[11,25],[6,26]]],
    'κ':[[[3,10],[2,15],[1,20]],[[15,9],[11,10],[3,15],[9,14],[12,20],[16,20]]],
    'ξ':[[[15,2],[11,1],[7,4],[9,7],[14,7],[8,7],[4,10],[5,13],[12,13],[6,14],[2,17],[5,20],[11,21],[13,23],[10,26]]],
    'ψ':[[[2,9],[3,12],[2,17],[4,20],[9,20],[15,16],[17,9]],[[11,4],[9,15],[7,25]]],
    'υ':[[[1,10],[3,10],[4,12],[3,17],[5,20],[9,20],[13,16],[14,11],[12,9]]],
    'ι':[[[4,9],[2,15],[2,19],[5,20],[8,18]]],
    'Ω':[[[4,20],[10,20],[6,16],[4,10],[6,5],[11,2],[18,4],[21,8],[21,13],[17,18],[15,20],[22,20]]],
    'Θ':[[[10,2],[4,6],[2,13],[5,19],[11,21],[17,17],[19,10],[16,4],[10,2]],[[5,12],[15,11]]],
    'Φ':[[[11,5],[5,7],[2,12],[4,16],[10,18],[16,16],[20,11],[17,7],[11,5]],[[11,1],[10,12],[10,22]]],
    'Π':[[[3,21],[4,3],[16,2],[15,21]]],
    'Γ':[[[3,20],[4,3],[18,3]]],
    'Λ':[[[2,20],[9,4],[11,3],[19,20]]],
    'Ξ':[[[2,4],[10,3],[19,3]],[[5,12],[10,11],[16,11]],[[2,20],[11,19],[20,19]]],
    'Ψ':[[[2,4],[4,5],[4,13],[7,16],[12,16],[17,12],[18,4]],[[11,2],[11,12],[10,22]]],
    '≡':[[[1,7],[8,7],[15,6]],[[1,12],[8,12],[15,11]],[[1,17],[8,16],[15,16]]],
    '≅':[[[2,7],[6,5],[11,8],[16,7]],[[2,12],[9,12],[16,11]],[[2,17],[9,16],[16,16]]],
    '∝':[[[14,8],[11,9],[7,16],[3,17],[1,15],[2,10],[5,9],[9,11],[13,16],[16,17]]],
    '⊂':[[[17,6],[11,5],[5,7],[2,11],[3,16],[8,19],[15,19]]],
    '⊆':[[[17,4],[11,4],[5,6],[2,10],[4,14],[10,16],[16,15]],[[2,21],[16,20]]],
    '∪':[[[2,5],[2,12],[4,17],[8,20],[13,19],[17,15],[18,5]]],
    '∩':[[[2,20],[3,11],[6,6],[11,5],[16,8],[18,13],[18,20]]],
    '∅':[[[9,5],[4,8],[2,14],[4,18],[9,19],[14,16],[17,11],[15,6],[9,5]],[[16,3],[3,22]]],
    '∀':[[[1,4],[8,20],[10,20],[17,3]],[[4,12],[13,11]]],
    '∃':[[[2,4],[9,4],[16,3],[15,20],[2,20]],[[4,12],[14,11]]],
    '∧':[[[2,20],[10,6],[18,20]]],
    '∨':[[[2,6],[10,19],[18,6]]],
    '¬':[[[2,10],[15,9],[15,17]]],
    '⇒':[[[1,9],[8,9],[16,8]],[[1,15],[8,14],[16,14]],[[14,4],[22,11],[15,19]]],
    '↔':[[[1,12],[9,12],[21,11]],[[7,6],[1,12],[7,18]],[[15,5],[21,11],[15,17]]],
    '↑':[[[9,21],[9,4]],[[4,9],[9,3],[14,9]]],
    '↓':[[[9,3],[9,20]],[[4,15],[9,21],[14,15]]],
    '!':[[[5,3],[4,9],[4,16]],[[4,20],[4.4,20.7]]],
    '?':[[[2,6],[4,3],[9,3],[12,6],[11,9],[8,11],[6,13],[6,15]],[[6,20],[6.2,20.5]]],
    ';':[[[4,10],[4.3,10.5]],[[4,17],[4,20],[2,23]]],
    '′':[[[5,2],[3,8]]],
    '″':[[[4,2],[2,8]],[[8,2],[6,8]]],
    '|':[[[2,1],[2,12],[1.6,23]]],
    '‖':[[[2,1],[2,12],[1.6,23]],[[6,1],[6,12],[5.6,23]]],
    '∴':[[[9,6],[9.4,6.3]],[[4,16],[4.3,16.4]],[[15,16],[15.3,16.3]]],
    '∵':[[[4,6],[4.4,6.3]],[[15,6],[15.3,6.3]],[[9,16],[9.3,16.4]]],
    '…':[[[2,19],[2.3,19.3]],[[8,19],[8.3,19.4]],[[14,18.8],[14.4,19.1]]],
    '√':[[[0,13],[3,11],[6,20],[10,3],[17,3]]],
    '△':[[[10,3],[2,20],[18,20],[10,3]]],
    '□':[[[2,4],[16,4],[16,20],[2,20],[2,4]]],
    '✓':[[[1,12],[5,17],[7,18],[15,6]]]
  };
  const aliases={'、':',','，':',','；':';','！':'!','？':'?','【':'[','】':']',
    '《':'<','》':'>','“':'"','”':'"','‘':'′','’':'′','"':'″',"'":'′','—':'−','–':'−',
    '⋅':'·','∙':'·','﹣':'−','∆':'Δ','∣':'|','∥':'‖','ϕ':'φ','ϑ':'θ','ϖ':'π','ϵ':'ε'};

  function empty(w=0) {
    return {w,lines:[],stamps:[]};
  }

  function place(target, item, x, y, scale=1) {
    target.lines.push(...move(item.lines||[],x,y,scale));
    for (const stamp of item.stamps||[]) {
      target.stamps.push({...stamp,x:x+stamp.x*scale,y:y+stamp.y*scale,w:stamp.w*scale,h:stamp.h*scale});
    }
  }

  function extent(form) {
    let top=Infinity, bottom=-Infinity;
    for (const line of form.lines) {
      for (const [,y] of line) {
        top=Math.min(top,y);
        bottom=Math.max(bottom,y);
      }
    }
    for (const stamp of form.stamps||[]) {
      top=Math.min(top,stamp.y);
      bottom=Math.max(bottom,stamp.y+stamp.h);
    }
    return top===Infinity ? {top:0,bottom:20} : {top,bottom};
  }

  // Use alternate ductus for recurrent handwritten answers. Keep operators
  // and delimiters on the layout engine's existing mathematical axis.
  const alternates={
    A:[[[1,21],[4,13],[10,3],[11,1],[12,6],[15,21]],[[2,15],[8,13],[16,12]]],
    B:[[[3,4],[2,13],[1,21]],[[1,5],[8,1],[14,3],[13,7],[7,11],[4,11],[11,10],[16,13],[14,18],[6,21],[2,20]]],
    C:[[[15,6],[14,3],[10,2],[5,5],[2,12],[2,18],[5,21],[11,20],[16,16]]],
    D:[[[4,4],[3,9],[2,20]],[[1,4],[8,2],[14,6],[16,13],[13,18],[7,20],[1,20]]],
    '1':[[[2,8],[6,4],[7,3],[5,16],[5,21]]],
    '2':[[[2,8],[4,4],[8,2],[12,4],[12,8],[9,13],[1,20],[7,19],[14,20]]],
    '3':[[[1,6],[6,3],[12,3],[11,6],[6,11],[10,10],[14,13],[11,19],[5,21],[1,18]]],
    '7':[[[1,4],[8,3],[14,3],[8,13],[5,21]],[[4,12],[12,11]]],
    x:[[[2,9],[4,8],[7,11],[10,18],[14,20]],[[14,8],[12,9],[4,19],[1,20]]]
  };
  function glyph(ch, options) {
    if (/\s/.test(ch)) return empty(7);
    const custom=options.custom?.(ch);
    if(custom)return custom;
    const personal=globalThis.PersonalInk?.glyph?.(ch,options.seed||0,options.personal!==false);
    if(options.preferHand&&/[一-鿿]/.test(ch)){
      const common=globalThis.PersonalInk?.glyph?.(ch,0,false);
      if(!personal||common&&personal.stamps[0].image===common.stamps[0].image&&
         personal.stamps[0].sx===common.stamps[0].sx&&personal.stamps[0].sy===common.stamps[0].sy){
        const alternative=options.fallback?.(ch);
        if(alternative)return alternative;
      }
    }
    if (options.personal&&personal) return personal;
    const symbol=aliases[ch]||ch;
    const count=options.ordinal||0;
    if(options.seed)options.ordinal=count+1;
    const variant=options.seed&&random((options.seed^(count*2654435761)^ch.charCodeAt(0)*733)>>>0)()<.42;
    const paths=variant&&Object.hasOwn(alternates,symbol)?alternates[symbol]:Object.hasOwn(more,symbol) ? more[symbol] :
      Object.hasOwn(inkPaths,symbol) ? inkPaths[symbol] : null;
    if (!paths) {
      if (personal) return personal;
      const supplement=options.fallback?.(ch);
      if(supplement)return supplement;
      if (options.missing) {
        options.missing.add(ch);
        return empty(22);
      }
      throw Error('暂无「'+ch+'」的笔形，可用手写工具补写。');
    }
    const xs=paths.flat().map(point=>point[0]);
    const lo=Math.min(...xs),hi=Math.max(...xs);
    return {w:Math.max(hi-lo+4,6),lines:move(paths,1-lo,0),stamps:[]};
  }

  const symbols={
    alpha:'α',beta:'β',gamma:'γ',delta:'δ',epsilon:'ε',varepsilon:'ε',zeta:'ζ',
    eta:'η',theta:'θ',vartheta:'θ',iota:'ι',kappa:'κ',lambda:'λ',mu:'μ',nu:'ν',
    xi:'ξ',pi:'π',rho:'ρ',sigma:'σ',tau:'τ',upsilon:'υ',phi:'φ',varphi:'φ',
    chi:'χ',psi:'ψ',omega:'ω',Delta:'Δ',Theta:'Θ',Gamma:'Γ',Lambda:'Λ',Xi:'Ξ',
    Sigma:'Σ',Pi:'Π',Phi:'Φ',Psi:'Ψ',Omega:'Ω',
    times:'×',cdot:'·',div:'÷',pm:'±',ne:'≠',neq:'≠',le:'≤',leq:'≤',ge:'≥',geq:'≥',
    approx:'≈',cong:'≅',equiv:'≡',propto:'∝',infty:'∞',partial:'∂',nabla:'∇',int:'∫',sum:'∑',
    prod:'∏',angle:'∠',triangle:'△',perp:'⊥',parallel:'‖',in:'∈',notin:'∉',
    subset:'⊂',subseteq:'⊆',cup:'∪',cap:'∩',emptyset:'∅',forall:'∀',exists:'∃',
    land:'∧',lor:'∨',neg:'¬',to:'→',rightarrow:'→',leftarrow:'←',Rightarrow:'⇒',
    implies:'⇒',leftrightarrow:'↔',rightleftharpoons:'⇌',uparrow:'↑',downarrow:'↓',
    therefore:'∴',because:'∵',ldots:'…',cdots:'…',dots:'…',prime:'′',circ:'°',
    vert:'|',lvert:'|',rvert:'|',Vert:'‖',lVert:'‖',rVert:'‖',lbrace:'{',rbrace:'}',
    quad:' ',qquad:' ',langle:'<',rangle:'>'
  };
  const closers={'(':')','[':']','{':'}'};

  function normalize(text) {
    const upper='⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ';
    const lower='₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ';
    const indices='0123456789+-';
    return text
      .replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ]+/g,
        run=>'^{'+Array.from(run,c=>(indices+'abcdefghijklmnoprstuvwxyz')[upper.indexOf(c)]).join('')+'}')
      .replace(/[₀₁₂₃₄₅₆₇₈₉₊₋ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ]+/g,
        run=>'_{'+Array.from(run,c=>(indices+'aehijklmnoprstuvx')[lower.indexOf(c)]).join('')+'}')
      .replace(/[！-～]/g,c=>c.normalize('NFKC'))
      .replace(/\\left(?![A-Za-z])|\\right(?![A-Za-z])/g,'')
      .replace(/<=>|<->|->|<-/g,arrow=>({'<=>':'⇌','<->':'↔','->':'→','<-':'←'})[arrow]);
  }

  function fraction(numerator, denominator) {
    const scale=.80;
    const w=Math.max(numerator.w,denominator.w)*scale+7;
    const form=empty(w);
    const a=extent(numerator), b=extent(denominator);
    place(form,numerator,(w-numerator.w*scale)/2,8-a.bottom*scale,scale);
    form.lines.push([[1,12.2],[w*.48,11.8],[w-2,12]]);
    place(form,denominator,(w-denominator.w*scale)/2,16-b.top*scale,scale);
    return form;
  }

  function radical(body, index) {
    const e=extent(body);
    const roof=Math.min(1,e.top)-3, foot=Math.max(20,e.bottom);
    const inset=index?Math.max(0,index.w*.48-6):0;
    const form=empty(inset+body.w+17);
    if (index) place(form,index,0,roof-2-extent(index).top*.48,.48);
    const bar=form.w-2;
    form.lines.push([[inset,Math.min(13,foot-6)],[inset+3,Math.min(11,foot-8)],
      [inset+7,foot],[inset+12,roof],[inset+body.w*.48+13,roof-.4],[bar,roof+.1]]);
    place(form,body,inset+14,0);
    return form;
  }

  function framed(body, opening, closing, options) {
    const e=extent(body);
    const top=Math.min(1,e.top-2.4), bottom=Math.max(24,e.bottom+2.3);
    const form=empty();
    for (const node of [glyph(opening,options),body,glyph(closing,options)]) {
      if (node===body) place(form,node,form.w,0);
      else {
        const span=extent(node);
        const stretch=(bottom-top)/Math.max(1,span.bottom-span.top);
        if (span.bottom>span.top && node.lines?.length) {
          const lines=node.lines.map(path=>path.map(([x,y])=>[x,top+(y-span.top)*stretch]));
          place(form,{lines},form.w,0);
        } else place(form,node,form.w,0);
      }
      form.w+=node.w;
    }
    return form;
  }

  function singleLine(items, useBareGroup=false) {
    const first=items.findIndex(item=>item.token!==' ');
    let end=items.length;
    while (end>0 && items[end-1].token===' ') end--;
    const trimmed=items.slice(Math.max(0,first),end);
    if (useBareGroup && trimmed.length===1 && trimmed[0].bare) return trimmed[0].bare;
    const form=empty();
    for (const item of items) {
      place(form,item.form,form.w,0);
      form.w+=item.form.w;
    }
    return form;
  }

  function layoutRow(items) {
    // A slash becomes a fraction within a term. Keep surrounding equalities,
    // magnitude signs, and neighbouring terms on their original baseline.
    const form=empty();
    function append(item) {
      place(form,item,form.w,0);
      form.w+=item.w;
    }
    function appendTerm(term) {
      const cuts=term.reduce((result,item,i)=>item.token==='/'?result.concat(i):result,[]);
      const at=cuts[0];
      if (cuts.length===1 && at>0 && at<term.length-1) {
        const numerator=singleLine(term.slice(0,at),true);
        const denominator=singleLine(term.slice(at+1),true);
        if (numerator.lines.length+numerator.stamps.length && denominator.lines.length+denominator.stamps.length) {
          append(fraction(numerator,denominator));
          return;
        }
      }
      append(singleLine(term));
    }
    let start=0;
    items.forEach((item,i)=>{
      if (/[+=<>≤≥≠≈≡→←⇌⇒,;，；±×÷∈∉∝|]/.test(item.token||'')||
          (i>start&&/[−-]/.test(item.token||'')&&items[i-1].token!=='/')) {
        appendTerm(items.slice(start,i));
        append(item.form);
        start=i+1;
      }
    });
    appendTerm(items.slice(start));
    return form;
  }

  function chemical(raw) {
    return raw.replace(/\^(\d*[+-])(?=\s|$|[→←⇌])/g,'^{$1}')
      .replace(/([A-Z][a-z]?|\)|\])([0-9]+)(?![0-9}])/g,(_m,atom,count)=>atom+'_{'+count+'}')
      .replace(/([A-Za-z0-9)\]}])([+-])(?=\s|$|[→←⇌])/g,'$1^{$2}');
  }

  function layout(source, options, offset=0) {
    let pos=0;
    function group(depth, closing) {
      if (depth+offset>12) throw Error('算式嵌套过深，请分开写。');
      const items=[];
      while (pos<source.length && source[pos]!==closing) {
        const node=atom(depth);
        if (node.token===' ') {
          items.push(node);
          continue;
        }
        const scripts={};
        while (pos<source.length) {
          const scriptAt=pos+source.slice(pos).match(/^\s*/)[0].length;
          const direction=source[scriptAt];
          if (direction!=='^'&&direction!=='_') break;
          if (scripts[direction]) throw Error('同一字的角标请用花括号分组。');
          pos=scriptAt+1;
          scripts[direction]=argument(depth,'角标');
        }
        if (Object.keys(scripts).length) {
          const base=node.form, e=extent(base);
          const form=empty();
          place(form,base,0,0);
          const x=Math.max(base.w-1,0), scale=.60;
          let scriptWidth=0;
          for (const [direction,script] of Object.entries(scripts)) {
            const bound=extent(script);
            const y=direction==='^' ? Math.min(6,e.top+6)-bound.bottom*scale :
              Math.max(14,e.bottom-4)-bound.top*scale;
            place(form,script,x,y,scale);
            scriptWidth=Math.max(scriptWidth,script.w*scale);
          }
          form.w=x+scriptWidth+1;
          node.form=form;
          node.bare=null;
        }
        items.push(node);
      }
      if (closing) {
        if (source[pos]!==closing) throw Error('算式中的括号还没有闭合。');
        pos++;
      }
      return layoutRow(items);
    }

    function argument(depth, name) {
      const next=source.slice(pos).match(/^\s*/)[0].length;
      pos+=next;
      if (!source[pos] || '^_)}]'.includes(source[pos])) {
        throw Error('请补全'+name+'内容。');
      }
      const result=atom(depth+1).form;
      if (!result.w) throw Error('请补全'+name+'内容。');
      return result;
    }

    function bracedSource(name) {
      pos+=source.slice(pos).match(/^\s*/)[0].length;
      if (source[pos++]!=='{') throw Error(name+'请写在花括号内。');
      let end=pos, braces=1;
      while (end<source.length && braces) {
        if (source[end]==='{') braces++;
        if (source[end]==='}') braces--;
        end++;
      }
      if (braces) throw Error(name+'的花括号还没有闭合。');
      const raw=source.slice(pos,end-1);
      pos=end;
      return raw;
    }

    function atom(depth) {
      if (depth+offset>12) throw Error('算式嵌套过深，请分开写。');
      let token=source[pos++];
      if (token==='\\') return command(depth);
      if (token==='√') {
        // The shorthand root consumes one atom, or all the text inside a
        // paired group. The Latex form can additionally specify the index.
        const ch=source[pos];
        if (ch==='('||ch==='{') {
          pos++;
          const inside=group(depth+1,closers[ch]);
          return {form:radical(inside,null)};
        }
        return {form:radical(argument(depth,'根号'),null)};
      }
      if (Object.hasOwn(closers,token)) {
        const closing=closers[token], body=group(depth+1,closing);
        if (token==='{') return {form:body};
        return {form:framed(body,token,closing,options),bare:body};
      }
      if ('^_)}]'.includes(token)) throw Error('请核对分组括号或角标位置。');
      if (/\s/.test(token)) token=' ';
      if (/[\uD800-\uDBFF]/.test(token) && /[\uDC00-\uDFFF]/.test(source[pos]||'')) token+=source[pos++];
      return {form:glyph(token,options),token};
    }

    function command(depth) {
      const name=source.slice(pos).match(/^[a-z]+|^[A-Z][A-Za-z]*/)?.[0];
      if (!name) {
        const ch=source[pos++];
        if (!ch) throw Error('请补全反斜杠后面的公式命令。');
        if (' ,;!:'.includes(ch)) return {form:empty(ch==='!'?0:4),token:' '};
        if ('{}|_%$#&'.includes(ch)) return {form:glyph(ch,options)};
        throw Error('暂不支持公式命令 \\'+ch+'。');
      }
      pos+=name.length;
      if (Object.hasOwn(symbols,name)) {
        const token=symbols[name];
        pos+=source.slice(pos).match(/^\s*/)[0].length;
        return {form:glyph(token,options),token};
      }
      if (['frac','dfrac','tfrac'].includes(name)) {
        return {form:fraction(argument(depth,'分子'),argument(depth,'分母'))};
      }
      if (name==='sqrt') {
        pos+=source.slice(pos).match(/^\s*/)[0].length;
        let index=null;
        if (source[pos]==='[') {
          pos++;
          index=group(depth+1,']');
          if (!index.w) throw Error('请补全根指数。');
        }
        return {form:radical(argument(depth,'被开方数'),index)};
      }
      if (['displaystyle','textstyle','scriptstyle','scriptscriptstyle','limits','nolimits'].includes(name)) {
        return {form:empty(),token:' '};
      }
      if (name==='text'||name==='operatorname') return {form:plain(bracedSource('文字'),options)};
      if (['mathrm','mathit','mathbf','mathsf','mathbb'].includes(name)) {
        return {form:argument(depth,'分组')};
      }
      if (name==='ce') {
        return {form:layout(chemical(bracedSource('化学式')),options,offset+depth+1)};
      }
      if (['vec','overrightarrow','overline','bar','hat','dot','ddot'].includes(name)) {
        const form=argument(depth,'修饰符');
        const top=extent(form).top-3, w=form.w;
        if (name==='hat') form.lines.push([[w*.18,top],[w*.50,top-3],[w*.81,top]]);
        else if (name==='dot'||name==='ddot') {
          for (const x of name==='dot'?[.5]:[.35,.65]) form.lines.push([[w*x,top],[w*x+.3,top+.4]]);
        } else {
          form.lines.push([[1,top+.3],[w*.49,top],[w-1,top-.2]]);
          if (name==='vec'||name==='overrightarrow') {
            form.lines.push([[w-5,top-2.7],[w-1,top-.2],[w-4.5,top+2.2]]);
          }
        }
        return {form};
      }
      if (['sin','cos','tan','ln','lg','log','lim','max','min','exp'].includes(name)) {
        return {form:plain(name,options)};
      }
      throw Error('暂不支持公式命令 \\'+name+'。');
    }

    return group(0,undefined);
  }

  function input(text) {
    const source=String(text).trim();
    if (!source) throw Error('请先输入要写的内容。');
    if (source.length>1800) throw Error('文字过长，请分段落笔。');
    return source;
  }

  function bounded(form) {
    const {top,bottom}=extent(form);
    return {...form,top:Math.min(0,top),bottom:Math.max(22,bottom)};
  }

  function plain(text, options={}) {
    const form=empty();
    for (const ch of input(text)) {
      const g=glyph(/[！-～]/.test(ch)?ch.normalize('NFKC'):ch,options);
      place(form,g,form.w,0);
      form.w+=g.w;
    }
    return bounded(form);
  }

  function formula(text, options={}) {
    const raw=input(text);
    const source=normalize(raw
      .replace(/^\$\$([\s\S]*?)\$\$$|^\$([\s\S]*?)\$$|^\\\[([\s\S]*?)\\\]$|^\\\(([\s\S]*?)\\\)$/g,
        (whole,display,inline,bracket,paren)=>display??inline??bracket??paren??whole));
    const form=layout(input(source),{...options,ordinal:0});
    if (!form.w) throw Error('算式中没有可写内容。');
    return bounded(form);
  }

  function penLine(ctx, points, width, keepCorners=false) {
    if (!points.length) return;
    ctx.lineWidth=width;
    ctx.beginPath();
    ctx.moveTo(...points[0]);
    if(points.length===1) ctx.lineTo(points[0][0]+.1,points[0][1]);
    for(let i=1;i<points.length-1;i++){
      const [px,py]=points[i-1], [x,y]=points[i], [nx,ny]=points[i+1];
      const angle=(x-px)*(nx-x)+(y-py)*(ny-y);
      if (keepCorners && angle < -.28*Math.hypot(x-px,y-py)*Math.hypot(nx-x,ny-y)) {
        ctx.lineTo(x,y);
        continue;
      }
      ctx.quadraticCurveTo(x,y,(x+nx)/2,(y+ny)/2);
    }
    if(points.length>1) ctx.lineTo(...points.at(-1));
    ctx.stroke();
  }

  // Trace a continuous nib ribbon. The pressure profile follows arc length,
  // so a long straight stroke tapers even when its path has only two points.
  function ribbon(ctx,pts,width,rnd,strength){
    if(pts.length<2||!strength){penLine(ctx,pts,width,true);return}
    const path=[pts[0]],dist=[0];
    let length=0;
    function append(x,y){
      const [a,b]=path.at(-1),step=Math.hypot(x-a,y-b);
      if(step<.001)return;
      length+=step;dist.push(length);path.push([x,y]);
    }
    for(let i=1;i<pts.length;i++){
      const [x,y]=pts[i],[a,b]=path.at(-1),[u,v]=pts[i+1]||pts[i];
      const corner=(x-a)*(u-x)+(y-b)*(v-y)<-.24*Math.hypot(x-a,y-b)*Math.hypot(u-x,v-y);
      const ex=corner?x:(x+u)/2,ey=corner?y:(y+v)/2;
      for(let j=1;j<=8;j++){
        const t=j/8,k=1-t;
        append(k*k*a+2*k*t*x+t*t*ex,k*k*b+2*k*t*y+t*t*ey);
      }
    }
    if(length<width*1.6){penLine(ctx,pts,width,true);return}
    const left=[],right=[],phase=rnd()*3,tail=.28+rnd()*.38;
    for(let i=0;i<path.length;i++){
      const [x,y]=path[i],[a,b]=path[i-1]||path[i],[u,v]=path[i+1]||path[i];
      const t=dist[i]/length;
      const pressure=.11*Math.sin(5*t+phase)+.12*Math.sin(Math.PI*t)-.29*Math.exp(-t*14)-tail*Math.pow(t,5);
      const radius=width*.5*Math.max(.26,1+strength*pressure);
      const k=radius/(Math.hypot(u-a,v-b)||1),dx=(b-v)*k,dy=(u-a)*k;
      left.push([x+dx,y+dy]);right.push([x-dx,y-dy]);
    }
    ctx.beginPath();ctx.moveTo(...left[0]);
    for(const pt of left)ctx.lineTo(...pt);
    for(const pt of right.reverse())ctx.lineTo(...pt);
    ctx.closePath();ctx.fillStyle=ctx.strokeStyle;ctx.fill();
  }

  function write(ctx,form,x,y,scale,seed,manner='daily',freedom=88){
    const rnd=random(seed),amount=freedom/100;
    const writer=form.writer||{};
    const [lean,baseWeight]=({fine:[.015,.86],swift:[-.146,1.09],bold:[-.025,1.42]})[manner]||[-.047,1.08];
    const weight=baseWeight*(writer.weight||1);
    const slant=lean+(writer.lean||0)+(rnd()-.5)*.083*amount,phase=rnd()*6.28;
    const rise=a=>amount*(.86*Math.sin(a*.079+phase)+.31*Math.sin(a*.187+2*phase));
    ctx.save();
    ctx.translate(x-slant*scale*(form.top+form.bottom)/2,y-form.top*scale);
    ctx.scale(scale,scale);ctx.transform(1,0,slant,1,0,0);
    for(const s of form.stamps||[]){
      const cx=s.x+s.w/2,cy=s.y+s.h/2;
      ctx.save();ctx.translate(cx+(rnd()-.5)*1.35*amount,cy+rise(cx));
      ctx.rotate((rnd()-.5)*.132*amount);
      ctx.transform((s.own?1:writer.width||1)*(1+(rnd()-.5)*.124*amount),0,(rnd()-.5)*.09*amount-(s.own?(writer.lean||0):0),1+(rnd()-.5)*.104*amount,0,0);
      ctx.globalAlpha=Math.min(1,(manner==='fine'?.83:.99)-rnd()*.09*amount);
      ctx.drawImage(s.image,s.sx,s.sy,s.sw,s.sh,-s.w/2,-s.h/2,s.w,s.h);
      if(manner==='bold'||(!s.own&&writer.weight>1.1))ctx.drawImage(s.image,s.sx,s.sy,s.sw,s.sh,.32-s.w/2,-s.h/2,s.w,s.h);
      ctx.restore();
    }
    for(const line of form.lines){
      const shift=(rnd()-.5)*.36*amount;
      const pts=line.map(([a,b])=>[a+amount*(.36*Math.sin(a*.13+b*.18+phase)+.023*(b-11)*Math.cos(a*.09+phase)),
        b+rise(a)+shift+.21*amount*Math.sin(b*.27+a*.14+phase)]);
      ribbon(ctx,pts,weight*(1+(rnd()-.5)*.21*amount),rnd,amount);
    }
    ctx.restore();
  }

  function paint(ctx, op, w, h) {
    const zoom=Math.min(w,h)/760;
    const [x,y]=op.points[0].map((p,i)=>p*(i?h:w));
    const [u,v]=op.points.at(-1).map((p,i)=>p*(i?h:w));
    const rnd=random(op.seed);
    const size=op.size*zoom;
    ctx.save();
    ctx.strokeStyle='#191923';
    ctx.lineJoin=ctx.lineCap='round';
    if(op.kind==='formula') {
      const f=op.form;
      const available=op.multi?Math.max(1,w-x-zoom)/(f.w+3.5):Infinity;
      const scale=Math.min(size/(op.multi?19:23),(w*.94)/f.w,(h*.94)/(f.bottom-f.top),available);
      const cx=op.center ? x-f.w*scale/2 : x;
      const cy=op.center||op.multi ? y-(f.bottom-f.top)*scale/2 : y;
      const pad=scale*(.1*(f.bottom-f.top)+1);
      write(ctx,f,Math.max(pad,Math.min(cx,w-f.w*scale-pad)),Math.max(0,Math.min(cy,h-(f.bottom-f.top)*scale-3*zoom)),scale,op.seed,op.manner,op.freedom);
    } else if(op.kind==='pen') {
      // Smooth small input noise without rounding corners or moving endpoints.
      const raw=op.points.map(([a,b])=>[a*w,b*h]);
      const pts=raw.map(([a,b],i)=>{
        if(!i||i===raw.length-1)return [a,b];
        const [x0,y0]=raw[i-1],[x1,y1]=raw[i+1];
        if((a-x0)*(x1-a)+(b-y0)*(y1-b)<0)return [a,b];
        return [.5*a+.25*(x0+x1),.5*b+.25*(y0+y1)];
      });
      penLine(ctx,pts,Math.max(zoom,size/13));
    } else {
      const dragged=Math.hypot(u-x,v-y)>size*.34;
      const width=dragged ? Math.max(Math.abs(x-u),size*.44) : size*(.85+rnd()*.53);
      const height=dragged ? Math.max(Math.abs(y-v),size*.33) : size*(.67+rnd()*.38);
      const a=dragged ? Math.min(x,u) : x-width*.5, b=dragged ? Math.min(y,v) : y-height*.5;
      const p=(m,n)=>[a+m*width,b+n*height];
      const weight=Math.max(zoom,Math.min(size*.077,height*.16));
      if(op.kind==='tick') {
        penLine(ctx,[p(.06,.53+rnd()*.12),p(.29,.79),p(.41,.78),p(.66,.36),p(.99,.05)],weight);
      } else if(op.kind==='cross') {
        penLine(ctx,[p(.14,.13),p(.54,.48),p(.89,.88+rnd()*.11)],weight);
        penLine(ctx,[p(.83,.08),p(.52,.49),p(.12,.77+rnd()*.19)],weight*.87);
      } else if(op.kind==='strike') {
        const from=dragged ? [x,y] : p(.02,.18);
        const to=dragged ? [u,v] : p(.99,.84);
        penLine(ctx,[from,[(from[0]+to[0])/2,(from[1]+to[1])/2-height*.05],to],weight);
      } else {
        const strokes=[p(.04,.65+rnd()*.22),p(.95,.1+rnd()*.24)];
        for(let i=0;i<3+Math.floor(rnd()*3);i++){
          strokes.push(p(i%2 ? .71+rnd()*.28 : rnd()*.29,.09+rnd()*.85));
        }
        penLine(ctx,strokes,weight*.88);
        if(rnd()>.38) penLine(ctx,[p(.08,.37),p(.51,.28+rnd()*.36),p(.91,.59+rnd()*.22)],weight*.78);
      }
    }
    ctx.restore();
  }

  return {formula,plain,paint,write};
})();
