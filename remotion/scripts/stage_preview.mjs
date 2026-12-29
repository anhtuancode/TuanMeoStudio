import {build} from 'esbuild';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';

const dir=process.argv[2];
if(!dir)throw Error('Cần thư mục kiểm thử');
mkdirSync(dir,{recursive:true});
const scenes=process.argv[3]?JSON.parse(readFileSync(process.argv[3],'utf8')):null;
const code=await build({stdin:{resolveDir:process.cwd(),contents:`
import {buildStage,disposeStage,sample} from './src/stage3d/stage';
import {WebGLRenderer} from 'three';
import {drawProp,props} from './src/stage3d/props';
import {drawVehicle} from './src/stage3d/vehicles';
const renderer=new WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setSize(540,960);
window.draw=scene=>{
  if(scene.sheet){
    const image=document.createElement('canvas');
    image.width=1600;
    image.height=1600;
    const c=image.getContext('2d');
    c.fillStyle='#fff4dd';
    c.fillRect(0,0,1600,1600);
    for(let i=0;i<props.length;i++){
      c.save();
      c.translate(80+i%10*160,80+Math.floor(i/10)*160);
      c.scale(.75,.75);
      drawProp(c,{id:i});
      c.restore();
    }
    return image.toDataURL('image/png');
  }
  const {world,camera}=buildStage(scene);
  renderer.render(world,camera);
  const data=renderer.domElement.toDataURL('image/png');
  disposeStage(world);
  return data;
};
window.scenes=${scenes?JSON.stringify(scenes):"[0,1,2].map(camera=>({...sample,camera}))"};
`},bundle:true,write:false});
const server=createServer((req,res)=>{
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.end('<!doctype html><script>'+code.outputFiles[0].text+'</script>');
});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const profile=mkdtempSync(join(tmpdir(),'que-stage-'));
const chrome=spawn(process.env.STAGE_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless','--no-first-run','--disable-background-networking','--enable-unsafe-swiftshader',
   '--use-angle=swiftshader','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank']);
let socket;
try{
  const port=await new Promise((resolve,reject)=>{
    chrome.on('error',reject);
    chrome.stderr.on('data',data=>{
      const match=data.toString().match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/);
      if(match)resolve(match[1]);
    });
    setTimeout(()=>reject(Error('Chrome timeout')),15000).unref();
  });
  const pages=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  socket=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
  await once(socket,'open');
  let id=0;
  async function send(method,params={}){
    const request=++id;
    socket.send(JSON.stringify({method,params,id:request}));
    for(;;){
      const response=JSON.parse((await once(socket,'message'))[0].data);
      if(response.id!==request)continue;
      if(response.error||response.result.exceptionDetails)throw Error(JSON.stringify(response.error??response.result.exceptionDetails));
      return response.result.result?.value;
    }
  }
  const evaluate=expression=>send('Runtime.evaluate',{expression,returnByValue:true});
  await send('Page.navigate',{url:'http://127.0.0.1:'+server.address().port});
  for(let tries=0;!await evaluate('!!window.draw');tries++){
    if(tries>60)throw Error('Không tải được bộ dựng');
    await new Promise(done=>setTimeout(done,100));
  }
  const count=await evaluate('scenes.length');
  for(let i=0;i<count;i++){
    const image=await evaluate('draw(scenes['+i+'])');
    writeFileSync(join(dir,i+'.png'),Buffer.from(image.split(',')[1],'base64'));
  }
  console.log(count+' frames');
}finally{
  socket?.close();
  chrome.kill();
  server.close();
}
