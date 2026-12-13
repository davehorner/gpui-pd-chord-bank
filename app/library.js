import { readFile } from 'fs/promises';

import { helpFiles, helpExamples, helpMetadataFile } from './help.generated.js';
import { config, patchFiles } from './patches.generated.js';

export async function patchLibrary() {
  const files = [], bytes = [];
  for (const name of patchFiles) {
    let content = await readFile(name);

    files.push({ path: `/pd/app/${name}`, offset: bytes.length, length: content.length });
    for (const byte of content) bytes.push(byte);
  }
  for(const file of helpFiles){
    const content=await readFile(file.source);
    files.push({path:'/pd/'+file.path,offset:bytes.length,length:content.length});
    for(const byte of content)bytes.push(byte);
  }
  let help_metadata;
  if(helpMetadataFile){
    const data=await readFile(helpMetadataFile);help_metadata='';
    for(let offset=0;offset<data.length;offset+=8192)help_metadata+=String.fromCharCode(...data.slice(offset,offset+8192));
  }
  return { manifest: {help_metadata,
    onload_source: config.onload ? String.fromCharCode(...await readFile(config.onload)) : undefined, window_title: config.name, menu_visible: config.menu_visible ?? false, sidebar_visible: config.sidebar_visible ?? false, canvas_view: config.canvas_view ?? "home", files,
    examples: [{ id: 'patch-app/main', title: config.name, category: config.name,
      path: `app/${config.entry}`, description: config.description ?? '', startup: [] }, ...helpExamples],
  }, bytes };
}
