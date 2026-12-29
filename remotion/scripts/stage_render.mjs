import {build} from 'esbuild';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createServer} from 'node:http';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';

const [propsPath,ffmpeg,taskPath]=process.argv.slice(2);
const props=JSON.parse(readFileSync(propsPath,'utf8'));
const tasks=JSON.parse(readFileSync(taskPath,'utf8'));
const token='/'+randomUUID();
const code=await build({stdin:{resolveDir:import.meta.dirname+'/..',contents:`
import {player,duration} from './src/stage3d/player';
const props=${JSON.stringify(props)};
const canvas=document.createElement('canvas');
const instance=player(canvas,1080,1920);
const context=canvas.getContext('webgl2');
const debug=context.getExtension('WEBGL_debug_renderer_info');
const backend=debug?context.getParameter(debug.UNMASKED_RENDERER_WEBGL):'WebGL';
async function draw(){
  for(const {start,end} of ${JSON.stringify(tasks.map(({start,end})=>({start,end})))}) {
    if(end>duration(props.clips))throw Error('Frame outside timeline');
    for(let frame=start;frame<end;frame++){
      instance.render(props,frame);
      const data=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.96));
      if(!data||context.isContextLost())throw Error('WebGL lost');
      const res=await fetch(location.pathname,{method:'POST',body:data,headers:{'X-Frame':String(frame),'X-Backend':encodeURIComponent(backend)}});
      if(!res.ok)throw Error('Frame rejected');
    }
  }
  instance.dispose();
}
draw().catch(error=>fetch(location.pathname,{method:'POST',body:String(error)}));
`},bundle:true,write:false});
const profile=mkdtempSync(join(tmpdir(),'que-stage-'));
let encoder,done,index=0,next=tasks[0].start;
let finish,fail;
const completed=new Promise((resolve,reject)=>{finish=resolve;fail=reject;});
const server=createServer(async(req,res)=>{
  if(req.url!==token){res.writeHead(404).end();return;}
  if(req.method==='GET'){
    res.setHeader('Content-Type','text/html; charset=utf-8');
    res.end('<!doctype html><script>'+code.outputFiles[0].text+'</script>');
    return;
  }
  try{
    if(req.method!=='POST'||req.headers['x-frame']!==String(next))throw Error('Invalid frame '+next);
    const task=tasks[index];
    if(!encoder){
      console.log('WebGL',decodeURIComponent(req.headers['x-backend']));
      encoder=spawn(ffmpeg,['-v','error','-y','-f','image2pipe','-framerate','30','-vcodec','mjpeg',
        '-i','pipe:0','-an','-vf',task.filter??'null','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',
        '-bf','0','-threads','4',task.path],{stdio:['pipe','ignore','inherit']});
      encoder.stdin.on('error',fail);
      done=once(encoder,'close');
    }
    if(req.headers['content-type']!=='image/jpeg')throw Error('Missing JPEG');
    for await(const chunk of req){
      if(!encoder.stdin.write(chunk))await once(encoder.stdin,'drain');
    }
    if(++next===task.end){
      encoder.stdin.end();
      const [exit]=await done;
      if(exit!==0)throw Error('Encoder failed '+exit);
      encoder=undefined;
      next=tasks[++index]?.start;
    }
    res.end();
    if(index===tasks.length)finish();
  }catch(error){res.writeHead(500).end();fail(error);}
});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const chrome=spawn(process.env.STAGE_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless','--no-first-run','--disable-background-networking','--enable-unsafe-swiftshader',
   '--user-data-dir='+profile,'http://127.0.0.1:'+server.address().port+token],{stdio:'ignore'});
chrome.on('error',fail);
chrome.on('exit',()=>fail(Error('Chrome closed early')));
const timeout=setTimeout(()=>fail(Error('Stage timeout')),Math.max(30000,tasks.reduce((n,t)=>n+t.end-t.start,0)*1500));
try{await completed;}finally{
  clearTimeout(timeout);
  encoder?.kill();
  chrome.kill();
  server.close();
  server.closeAllConnections();
  try{rmSync(profile,{recursive:true,force:true,maxRetries:2});}catch{}
}
