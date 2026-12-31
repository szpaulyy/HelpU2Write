'use strict';
const CACHE='helpu2write-mobile-v12';
const files=['./index.html','./style.css','./paths.js','./ink.js','./marks.js','./vision.js','./layout.js','./anchors.js','./app.js','./scan-data.js','./llama.js','./draft.js','./hand.js','./scan.js','./faces.js','./pdf-runtime.js','./paper.js',
  './manifest.webmanifest','./icon-192.png','./icon-512.png'];
const urls=new Set(files.map(name=>new URL(name,self.registration.scope).href));
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE).then(async cache=>{await cache.addAll(files);await cache.add('./personal.js').catch(()=>{})}).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys
    .filter(key=>(key.startsWith('inkisle-mobile-')||key.startsWith('helpu2write-mobile-')) && key!==CACHE).map(key=>caches.delete(key))))
    .then(()=>self.clients.claim()));
});
self.addEventListener('fetch',event=>{
  const req=event.request;
  if(req.method!=='GET')return;
  if(req.mode==='navigate'){
    event.respondWith(fetch(req).catch(()=>caches.match('./index.html')));return;
  }
  if(urls.has(req.url)||req.url===new URL('./personal.js',self.registration.scope).href)event.respondWith(caches.match(req).then(hit=>hit||fetch(req)));
});
