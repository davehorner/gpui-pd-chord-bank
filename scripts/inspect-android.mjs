import {writeFile} from 'node:fs/promises';
const port=process.argv[2];
const pages=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
if(!pages.length)throw new Error('No debug WebView page found');
const page=pages.find(p=>p.url.startsWith('http://127.0.0.1:'))??pages[0];
const socket=new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
let sequence=0;const pending=new Map();
socket.onmessage=event=>{const result=JSON.parse(event.data);if(result.id&&pending.has(result.id)){const {resolve,reject,timer}=pending.get(result.id);clearTimeout(timer);pending.delete(result.id);result.error?reject(result.error):resolve(result.result);}};
function call(method,params={}){return new Promise((resolve,reject)=>{const id=++sequence,timer=setTimeout(()=>{pending.delete(id);reject(new Error(`Timeout: ${method}`));},20000);pending.set(id,{resolve,reject,timer});socket.send(JSON.stringify({id,method,params}));});}
const evaluate=async expression=>{const result=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(result.exceptionDetails)throw new Error(JSON.stringify(result.exceptionDetails));return result.result.value;};
try {
  const info=await evaluate(`({title:document.title,secure:isSecureContext,gpu:!!navigator.gpu,
    boot:document.getElementById('boot')?.textContent,ready:!!globalThis.patchApp,
    levels:globalThis.pdHost?.levels(),enableHidden:document.getElementById('enable-audio')?.hidden,
    canvas:[...document.querySelectorAll('canvas')].map(c=>[c.width,c.height]),
    console:globalThis.patchApp?JSON.parse(patchApp.command('console')):null})`);
  console.log(JSON.stringify(info));
  if(process.argv.includes('--play')){
    const button=await evaluate(`(()=>{const b=document.getElementById('enable-audio'),r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
    await call('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[button]});
    await call('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await evaluate(`new Promise(resolve=>setTimeout(resolve,700))`);
    const playback=await evaluate(`(async()=>{
      const controls=JSON.parse(patchApp.command('controls'));
      const toggle=controls.find(c=>c.path.length===0&&c.text.startsWith('tgl '));
      if(toggle)patchApp.command('interact',JSON.stringify({id:toggle.id,action:'value',value:1}));
      let peak=-100;
      for(let n=0;n<30;n++){await new Promise(r=>setTimeout(r,100));const l=pdHost.levels();peak=Math.max(peak,l[4],l[5]);}
      patchApp.command('volume','0.5');
      const volume=pdHost.levels()[6];
      patchApp.command('mute','true');
      const muted=pdHost.levels()[1];
      patchApp.command('mute','false');patchApp.command('volume','1');
      return {peak,volume,muted,view:JSON.parse(patchApp.command('canvas-view')),
        console:JSON.parse(patchApp.command('console'))};
    })()`);
    console.log('playback',JSON.stringify(playback));
    if(playback.peak<=-80)throw new Error('No audio signal detected');
    if(playback.volume!==0.5||!playback.muted)throw new Error('Volume/mute state did not update');
  }
  const screenshotArg=process.argv.find(a=>a.startsWith('--screenshot='));
  if(screenshotArg){const shot=await call('Page.captureScreenshot',{format:'png'});await writeFile(screenshotArg.slice(13),Buffer.from(shot.data,'base64'));}
} finally {socket.close();}
