// node tools/build_llama.cjs <node_modules containing @wllama/wllama 3.13.0> <esbuild node_modules>
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const root=path.resolve(process.argv[2],'@wllama/wllama');
const es=require(path.resolve(process.argv[3]||process.argv[2],'esbuild'));
const bundled=es.transformSync(fs.readFileSync(path.join(root,'esm/index.js'),'utf8').replace('new Worker(workerURL, { type: "module" })','new Worker(workerURL)'),{globalName:'LocalLlama',format:'iife',minify:true});
const notice=fs.readFileSync(path.join(root,'LICENCE'),'utf8');
const binary=zlib.gzipSync(fs.readFileSync(path.join(root,'esm/wasm/wllama.wasm')),{level:9}).toString('base64');
const source='/* @wllama/wllama 3.13.0\n'+notice+' */\n'+bundled.code+'\nwindow.modelWasm="'+binary+'";\n';
fs.writeFileSync(path.resolve(__dirname,'../mobile/llama.js'),source.replace(/<\/script/gi,'<\\/script'));
console.log(source.length);
