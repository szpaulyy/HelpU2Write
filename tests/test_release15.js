'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const read=file=>fs.readFileSync(require('node:path').resolve(__dirname,'..',file),'utf8');
function load(name,globals={}){
 const scope={URL,...globals};
 vm.runInNewContext(read('mobile/'+name.toLowerCase()+'.js')+'\nthis.lib='+name,scope);
 return scope.lib;
}
test('text requests never attach images, including neighboring PDF pages',()=>{
 const v=load('Vision');
 const r=JSON.parse(v.payload('demo','PRIVATE_IMAGE',[['p','PRIVATE_CONTEXT']],'edited OCR'));
 assert.equal(r.messages[1].content,'edited OCR');
 assert(!JSON.stringify(r).includes('PRIVATE'));
 assert.throws(()=>v.endpoint('https://url.invalid?key=private'));
 assert.equal(v.endpoint('https://example.test/v1'),'https://example.test/v1/chat/completions');
});
test('a single page is not described as a multipage request',()=>{
 const v=load('Vision');
 assert.equal(v.payload('demo','img',[]),v.payload('demo','img'));
 assert.equal(JSON.parse(v.payload('demo','img',[['next','img2']])).messages[0].content.length,4);
});
test('mismatched draft images must not be decoded',async()=>{
 const d=load('Draft',{atob});
 const bad={format:'dragonpaper/book-1',pages:[{image:'data:text/plain,hello'}],questions:[]};
 await assert.rejects(d.read({size:100,text:async()=>JSON.stringify(bad)},()=>{}),/原页格式/);
 await assert.rejects(d.read({size:64*1024*1024+1}),/64 MB/);
});
test('release versions match the package names in CI',()=>{
 const version=read('android/AndroidManifest.xml').match(/versionName="([\d.]+)"/)[1];
 for(const path of ['tools/package_apps.py','desktop/InkIsle.cs','tools/build_site.py','.github/workflows/check.yml'])assert.ok(read(path).includes(version),path);
 const names=read('tools/release-files.txt').split(/\r?\n/);
 assert(!names.includes('mobile/personal.js'));
 for(const f of ['mobile/hand.js','mobile/scan.js','mobile/llama.js','mobile/draft.js','tools/build_site.py'])assert(names.includes(f));
});

test('Word output uses document parts, escapes text and omits private state',()=>{
 const d=load('Draft',{TextEncoder});
 const bytes=d.wordFile([[1,{scanText:'x < 1 & y > 3',questions:[{answer:'第二题',number:2}],done:[{kind:'formula',content:'x+2',form:{image:'PRIVATE'}}],key:'PRIVATE'}]]);
 const xml=new TextDecoder().decode(bytes);
 assert.equal(xml.slice(0,2),'PK');
 assert(xml.includes('word/document.xml')&&xml.includes('x &lt; 1 &amp; y &gt; 3')&&xml.includes('第二题')&&xml.includes('x+2'));
 assert(!xml.includes('PRIVATE'));
 assert.throws(()=>d.wordFile([[1,{questions:[],done:[]}]]),/扫描/);
});
test('current drafts use JSON and retain the legacy import choice',()=>{
 assert(read('mobile/draft.js').includes("Date.now()+'.json'"));
 assert(read('mobile/index.html').includes('.json,application/json,.dragon'));
 assert(read('android/src/app/inkisle/mobile/MainActivity.java').includes('draft ? ".json"'));
 assert(read('book.js').includes("'.json'"));
});
