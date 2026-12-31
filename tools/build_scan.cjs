const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const modules=path.resolve(process.argv[2]);
const data={};
for(const lang of ['chi_sim','eng']){
 data[lang]=fs.readFileSync(path.join(modules,'@tesseract.js-data',lang,'4.0.0_best_int',lang+'.traineddata.gz')).toString('base64');
}
const core=path.join(modules,'tesseract.js-core');
const wasm=fs.readFileSync(path.join(core,'tesseract-core-simd-lstm.wasm.js'));
const notice=fs.readFileSync(path.join(core,'LICENSE'),'utf8');
const source='/* Tesseract.js-core 6.1.2 and tessdata Chinese (simplified) + English, Apache 2.0\n'+notice+' */\nwindow.ScanAssets='+JSON.stringify({code:zlib.gzipSync(wasm).toString('base64'),data})+';\n';
fs.writeFileSync(path.join(__dirname,'../mobile/scan-data.js'),source);console.log(source.length);
