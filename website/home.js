for(const [version,table] of Object.entries(historyLinks)){
 const row=document.createElement('div'),title=document.createElement('b');title.textContent=version;row.append(title);
 for(const [text,href] of Object.entries(table)){
  const a=document.createElement('a');a.href=href;a.download='';a.textContent=text;row.append(a);
 }
 document.querySelector('#history').append(row);
}
for(const button of document.querySelectorAll('[data-i]'))button.onclick=()=>{
 document.querySelector('#sample').src='ink'+button.dataset.i+'.png';
 for(const b of document.querySelectorAll('[data-i]'))b.setAttribute('aria-pressed',String(b===button));
};
