import {attachEditor,openEditorExample} from './editor-host.js';
import {createHelpLibrary} from './help-library.js';
import {waitForWorkspace,parseHelpRoute,resolveHelpExample} from './startup.js';
import {installDownloadStatus,fetchWithProgress} from './download-status.js';
const boot=document.getElementById('boot');
installDownloadStatus();
try{
  if(!isSecureContext)throw Error('Use HTTPS or localhost for WebGPU and audio.');
  if(!navigator.gpu)throw Error('WebGPU is unavailable in this browser.');
  const route=parseHelpRoute(location.href);
  const manifest=await (await fetch('./library/manifest.json')).json();
  document.title=manifest.window_title??manifest.examples[0].title;
  const wasm=await import('./wasm/gpui_pd.js');
  await wasm.default({module_or_path:fetchWithProgress(new URL('./wasm/gpui_pd_bg.wasm',import.meta.url),{label:'Downloading editor'})});
  const release=await(await fetch(new URL('../help-release.json',import.meta.url))).json();
  const help=await createHelpLibrary({enabled:manifest.help_enabled!==false,release,onMetadata:metadata=>wasm.editor_command('help-metadata',JSON.stringify(metadata))});
  wasm.configure_library(JSON.stringify([...manifest.examples,...help.examples]),JSON.stringify(help.metadata));
  attachEditor(wasm,{help,mcpEnabled:manifest.mcp_enabled!==false});wasm.run();await waitForWorkspace(wasm);
  wasm.editor_command('chrome',JSON.stringify({menu_visible:manifest.menu_visible??false,sidebar_visible:manifest.sidebar_visible??false}));
  wasm.editor_command('chrome',JSON.stringify({fullwindow:manifest.fullwindow??false,fullwindow_controls:manifest.fullwindow_controls??true,fullscreen_controls:manifest.fullscreen_controls??false,document_header_visible:manifest.document_header_visible??true}));
  wasm.editor_command('assist',JSON.stringify({action:'configure',assists:manifest.assists??[]}));
  const all=JSON.parse(wasm.mcp_editor_command('editor','examples',''));
  const find=value=>{
    const exact=all.find(e=>e.id===value||e.path===value||e.path==='app/'+value);if(exact)return exact;
    const matches=all.filter(e=>e.path.split('/').at(-1)===value);
    if(matches.length!==1)throw Error(matches.length?'Use a complete patch path or catalog ID for this name.':'Unknown patch: '+value);
    return matches[0];
  };
  if(route.catalog||route.help){
    wasm.editor_command('help',JSON.stringify({action:'filter',...route.filters}));
    wasm.editor_command('help',JSON.stringify({action:'duration',seconds:route.duration}));
    if(route.play){
      const id=route.help?resolveHelpExample(help.examples,route.help).id:route.example?find(route.example).id:undefined;
      wasm.editor_command('help',JSON.stringify({action:'play',id}));
      if(route.paused)wasm.editor_command('help',JSON.stringify({action:'pause'}));
    }else if(route.help)await openEditorExample(resolveHelpExample(help.examples,route.help).id);
    else wasm.editor_command('help',JSON.stringify({action:'catalog'}));
  }else{
    const example=route.example?find(route.example):manifest.examples[0];
    await openEditorExample(example.id);
    if(example.id==='patch-app/main'&&manifest.onload_source)wasm.editor_command('javascript',JSON.stringify({source:manifest.onload_source,run:true}));
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
    wasm.editor_command('canvas-view',manifest.canvas_view??'home');
  }
  await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
  document.body.classList.add('ready');boot?.remove();
  globalThis.patchApp={wasm,command:(name,arg='')=>wasm.editor_command(name,arg)};
  globalThis.patchAppSuspend=()=>pd.stop();
}catch(error){document.body.classList.add('failed');boot.textContent='Patch app failed: '+(error.message??error);console.error(error);}
