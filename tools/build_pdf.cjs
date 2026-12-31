// Run with the build environment's node_modules as argv[2].
const fs=require('node:fs'),path=require('node:path');
const mods=path.resolve(process.argv[2]), pdf=path.join(mods,'pdfjs-dist');
const read=(...p)=>fs.readFileSync(path.join(...p),'utf8');
const es=require(path.join(mods,'esbuild'));
const assets={},licenses=[read(pdf,'LICENSE'),read(mods,'pdf-lib','LICENSE.md')];
for(const dir of ['cmaps','standard_fonts']){
 for(const file of fs.readdirSync(path.join(pdf,dir))){
   if(file.startsWith('LICENSE'))licenses.push(read(pdf,dir,file));
   else assets[file]=fs.readFileSync(path.join(pdf,dir,file)).toString('base64');
 }
}
let output='/* PDF.js 5.4.624 / pdf-lib 1.17.1\n'+licenses.join('\n').replaceAll('*/','* /')+'*/\n';
for(const name of ['pdf.worker','pdf']){
 const src=read(pdf,'legacy','build',name+'.mjs').replace(/^export \{.*$/m,'').replaceAll('import.meta.url','location.href');
 const code=es.transformSync(src,{minify:true,legalComments:'inline',target:'es2022'}).code;
 output+='(async()=>{'+code+'\n})();\n';
}
output+=read(mods,'pdf-lib','dist','pdf-lib.min.js').replace(/^\/\/# sourceMappingURL=.*$/gm,'')+'\n';
output+='window.PaperAssets='+JSON.stringify(assets)+';\n';
fs.writeFileSync(path.resolve(__dirname,'../mobile/pdf-runtime.js'),output.replace(/<\/script/gi,'<\\/script'));
console.log(output.length)
