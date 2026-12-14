// Smoke-test the actual packaged WASM engine and selected patch, without npm.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const site=resolve(process.argv[2]??'web-dist');
const createEngine=(await import(pathToFileURL(`${site}/web/engine/pd-engine.js`))).default;
const module=await WebAssembly.compile(await readFile(`${site}/web/engine/pd-engine.wasm`));
let prints='';
const e=await createEngine({instantiateWasm(imports,ready){const i=new WebAssembly.Instance(module,imports);ready(i,module);return i.exports;},onPdPrint:text=>prints+=text});
const wrap=(n,r,args)=>e.cwrap(n,r,args);
assert.equal(wrap('gpui_pd_init','number',['number'])(48000),0);
prints='';
const manifest=JSON.parse(await readFile(`${site}/library/manifest.json`));
const pack=await readFile(`${site}/library/assets.bin`);
for(const f of manifest.files){
  assert(f.offset+f.length<=pack.length);
  e.FS.mkdirTree(f.path.slice(0,f.path.lastIndexOf('/')));
  e.FS.writeFile(f.path,pack.subarray(f.offset,f.offset+f.length));
}
wrap('libpd_add_to_search_path',null,['string'])('/pd/extra');
for(const path of ['/pd/runtime-extensions','/pd/runtime-extensions/else','/pd/runtime-extensions/cyclone'])wrap('libpd_add_to_search_path',null,['string'])(path);
const entry='/pd/'+manifest.examples[0].path;
const directory=entry.slice(0,entry.lastIndexOf('/')), name=entry.slice(entry.lastIndexOf('/')+1);
// The engine bridge opens main.pd. Keep the selected patch in its original
// directory so relative abstractions/sample paths still resolve.
if(name!=='main.pd') {
  assert(!e.FS.analyzePath(directory+'/main.pd').exists,
    'Smoke-test bridge reserves main.pd; use main.pd as the configured entry');
  e.FS.writeFile(directory+'/main.pd',e.FS.readFile(entry));
}
assert.equal(wrap('gpui_pd_open_at','number',['string'])(directory),64,'Patch did not open');
let energy=0;
for(let block=0;block<750;block++){
  const output=e._gpui_pd_render();
  for(let i=0;i<128;i++){const v=e.HEAPF32[(output>>2)+i];assert(Number.isFinite(v),'Non-finite audio');energy+=v*v;}
}
assert(!prints.includes('error:')&&!prints.includes("couldn't create"),prints);
console.log(JSON.stringify({pass:true,entry,files:manifest.files.length,energy,
  sound:energy>0.01?'on load':'silent during smoke test; interaction may be required'}));
