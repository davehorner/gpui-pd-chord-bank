import {attachEditor,openEditorExample} from './editor-host.js';
import {createHelpLibrary} from './help-library.js';
const boot=document.getElementById('boot');
try {
  if(!isSecureContext)throw new Error('Use HTTPS (or localhost) for WebGPU and audio.');
  if(!navigator.gpu)throw new Error('WebGPU is unavailable. On iPhone use Safari on iOS 26 or later.');
  const response=await fetch('./library/manifest.json');
  if(!response.ok)throw new Error('Patch manifest could not be loaded');
  const manifest=await response.json(), example=manifest.examples[0];
  document.title=example.title;
  const url=new URL(location.href);url.searchParams.set('example',example.path.split('/').pop());history.replaceState(history.state,'',url);
  const wasm=await import('./wasm/gpui_pd.js');await wasm.default();const release=await (await fetch(new URL('../help-release.json',import.meta.url))).json();const help=await createHelpLibrary({enabled:manifest.help_enabled!==false,release,onMetadata:metadata=>wasm.editor_command('help-metadata',JSON.stringify(metadata))});wasm.configure_library(JSON.stringify([...manifest.examples,...help.examples]),JSON.stringify(help.metadata));attachEditor(wasm,{help,mcpEnabled:manifest.mcp_enabled!==false});wasm.run();
  const deadline=performance.now()+20000;
  while(true){try{wasm.editor_command('chrome',JSON.stringify({menu_visible:manifest.menu_visible??false,sidebar_visible:manifest.sidebar_visible??false}));break;}catch(error){if(performance.now()>deadline)throw error;await new Promise(r=>setTimeout(r,30));}}
  await openEditorExample(example.id);
  if(manifest.onload_source){wasm.editor_command('javascript',JSON.stringify({source:manifest.onload_source,run:true}));await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));}
  // A hidden sidebar does not remove the margin saved in Pd coordinates.
  // Pan the viewport to the content, preserving the original patch positions.
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  wasm.editor_command('canvas-view','home');
  // Keep GPU drawing and layout active behind the loading surface until the
  // home offset has actually been painted, rather than exposing each boot stage.
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  document.body.classList.add('ready');
  globalThis.patchApp={wasm,command:(name,arg='')=>wasm.editor_command(name,arg)};
  boot.remove();
  let needsAudioGesture=true;
  // Unlock audio in the same real gesture that operates the patch control.
  window.addEventListener('pointerdown',event=>{
    if(!needsAudioGesture || (event.pointerType==='mouse' && event.button!==0))return;
    const rect=document.querySelector('canvas').getBoundingClientRect();
    if(!wasm.editor_control_hit(event.clientX-rect.left,event.clientY-rect.top))return;
    needsAudioGesture=false;
    pd.start();
  },{capture:true});
  globalThis.patchAppSuspend=()=>{pd.stop();needsAudioGesture=true;};
}catch(error){document.body.classList.add('failed');boot.textContent=`Patch app failed: ${error.stack??error}`;}
