import {readFile} from 'fs/promises';
import {config,patchFiles,manifestConfig} from './patches.generated.js';
export async function patchLibrary(){
  let bytes=[];const files=[];
  for(const name of patchFiles){const content=await readFile(name);files.push({path:'/pd/app/'+name,offset:bytes.length,length:content.length});bytes=bytes.concat(Array.from(content));}
  for(const [alias,target] of Object.entries(config.companion_aliases??{})){const file=files.find(f=>f.path==='/pd/app/'+target);if(!file)throw Error('Missing companion alias source: '+target);files.push({...file,path:'/pd/app/'+alias});}
  return {manifest:{...manifestConfig,files},bytes};
}
