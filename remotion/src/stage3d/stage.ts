import {comparison,Comparison} from './comparison';
import {Location,Light,placeWall} from './locations';
import {cameraPlan,Move} from './cameras';
import type {Acting} from './expressions';
import {interaction} from './interactions';
import {Action,pose} from './motion';
import {drawProp,Prop} from './props';
import {drawVehicle} from './vehicles';
import * as THREE from 'three';
export {WebGLRenderer} from 'three';
import {cast,portrait,painter,cream,ink} from './cast';

export type Scene = {director?:{shot_sec:number;wide:boolean;reaction:boolean};shot_cameras?:Record<string,number>;comparison?:Comparison; camera:number; camera_locked?:boolean; move?:Move; time?:number; actors:number[]; actions?:Action[]; props?:Prop[]; vehicle?:number; acting?:Acting[]; close?:boolean; directions?:number[]; location?:Location; light?:Light; layout?:number; outfits?:number[]; styles?:Partial<(typeof cast)[number]>[]};
export const sample:Scene={camera:0,actors:[0,1],directions:[1,-1]};

function texture(w:number,h:number,paint:(c:CanvasRenderingContext2D)=>void){
  const canvas=document.createElement('canvas');
  canvas.width=w*2;
  canvas.height=h*2;
  const c=canvas.getContext('2d')!;
  c.scale(2,2);
  paint(c);
  const map=new THREE.CanvasTexture(canvas);
  map.colorSpace=THREE.SRGBColorSpace;
  return map;
}

function wall(c:CanvasRenderingContext2D){
  const {box,oval,path}=painter(c);
  box(0,0,800,650,'#f5d39c',0,0);
  for(let y=0;y<650;y+=45){
    path('M0 '+y+'H800','',2,'#dfa970');
    for(let x=y%2?0:78;x<800;x+=156)path('M'+x+' '+y+'v45','',2,'#dfa970');
  }
  box(120,155,330,350,'#914c31',7);
  box(134,170,301,317,'#89ccd9',3);
  oval(185,229,28,28,'#ffecad',0);
  path('M135 350L210 288L297 351L360 275L435 324V486H135Z','#558c85',0);
  for(let x=159;x<435;x+=39)oval(x,395+Math.cos(x)*18,45,60,'#326b62',0);
  box(270,170,12,317,'#a25b38');
  box(135,289,300,12,'#a25b38');
  box(103,494,365,21,'#da8c44');
  for(const y of [275,400]){
    box(488,y,225,20,'#94512e');
    for(let i=0;i<4;i++){
      const x=505+i*48;
      box(x,y-68,35,68,['#d56f45','#409989','#b35b48','#ae8651'][i]);
      box(x-2,y-71,39,12,'#653932');
      box(x+4,y-47,27,23,cream,3,0);
      oval(x+17,y-36,6,8,'#7b4737',0);
    }
  }
  for(const x of [225,574]){
    path('M'+x+' 0v130','',5);
    oval(x,166,22,24,'#fff7b0');
    path('M'+(x-51)+' 156q50 -96 102 0Z','#f7a336');
  }
  path('M135 171L437 171L761 598L492 598Z','#fff3cc28',0);
}

export function buildStage(scene:Scene,background?:THREE.Group){
  const world=new THREE.Scene();
  world.background=new THREE.Color('#f5d39c');
  const crowd=scene.actors.length>2;
  const camera=new THREE.OrthographicCamera(-2.7,2.7,4.8,-4.8,.1,60);
  const offset=scene.location?1.42:0;
  const plan=cameraPlan(scene.close?5:scene.camera,scene.time??0,scene.move,pose(scene.actions?.[0]??{}).shift);
  const {yaw,zoom}=plan;
  const targetX=plan.x;
  const targetY=scene.comparison?2.31:scene.director?plan.y-(scene.camera===6?.48:.35):plan.y;
  const focusZ=offset-.64;
  camera.position.set(targetX+Math.sin(yaw)*12,plan.height,Math.cos(yaw)*12+focusZ);
  camera.lookAt(targetX,targetY,focusZ);
  camera.zoom=scene.comparison?1.13*Math.min(1.06,zoom/1.4):crowd?.79:scene.director?zoom*.89:zoom;
  camera.updateProjectionMatrix();
  function panel(map:THREE.Texture,w:number,h:number,x:number,y:number,z:number){
    const plane=new THREE.Mesh(new THREE.PlaneGeometry(w,h),
      new THREE.MeshBasicMaterial({map,transparent:true,alphaTest:.01,toneMapped:false}));
    plane.position.set(x,y,z);
    world.add(plane);
    return plane;
  }
  if(!background){
    background=new THREE.Group();
    const loc=scene.location??'cafe';
    const light=scene.light??'day';
    const layout=scene.layout??0;
    const outdoor=['balcony','street','junction','parking','park','fuel','streetfood'].includes(loc);
    const paint=(c:CanvasRenderingContext2D)=>{
      if(loc==='cafe')wall(c);
      else placeWall(c,loc,light,layout);
    };
    background.add(panel(texture(800,650,paint),10.5,8.53,0,4.265,-1.6));
    const wood=['#da9863','#bcb7ae','#a78462','#d0ac88'][layout%4];
    function furniture(x:number,y:number,z:number,w:number,h:number,d:number,color:string){
      const mesh=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),new THREE.MeshLambertMaterial({color}));
      mesh.position.set(x,y,z);
      background!.add(mesh);
    }
    const accent=['#357471','#345d8b','#ab5c4f','#9c784b'][layout%4];
    const side=layout%2?-1:1;
    if(!outdoor&&loc!=='lift'&&loc!=='atm'){
      const x=-side*2.65;
      furniture(x,.28,-.84,.56,.56,.53,'#b15a40');
      for(let i=0;i<7;i++){
        const leaf=new THREE.Mesh(new THREE.SphereGeometry(1,12,8),
          new THREE.MeshLambertMaterial({color:i%2?'#297763':'#4c976b'}));
        leaf.position.set(x+Math.sin(i*2)*.25,.78+Math.cos(i*2)*.19,-.85+Math.cos(i)*.22);
        leaf.scale.set(.14,.42,.08);
        leaf.rotation.z=Math.sin(i*2)*.78;
        background.add(leaf);
      }
    }
    if(['living','bedroom','car','bus','taxi','airport','hospital','park'].includes(loc)){
      const bed=loc==='bedroom';
      const w=bed?3.4:2.5;
      const x=side*1.6;
      furniture(x,.38,-.59,w,.75,1,accent);
      furniture(x,1.05,-1.1,w,1.15,.25,accent);
      furniture(x,.82,-.47,w,.23,1,bed?'#f7dfdb':'#9fc1ae');
      for(const k of [-1,1])furniture(x+k*(w/2-.15),.71,-.56,.24,.85,1.05,accent);
      if(bed){
        furniture(x+side*.76,1,-.6,1,.23,.86,cream);
        furniture(x-side*.5,1,-.43,1.45,.18,.98,'#dfa17b');
        furniture(x-side*.5,1.12,-.42,1.41,.05,.99,'#e8c3aa');
      }
      if(['car','taxi','bus'].includes(loc)){
        furniture(x,1.62,-1.05,.64,.48,.24,'#274259');
        furniture(x,1.36,-1.04,.13,.37,.1,ink);
        furniture(x,1.17,-.87,1.34,.12,.08,'#5b7c88');
      }
    }else if(['office','boss','desk','meeting','cafe','school','bank','checkout','restaurant','streetfood','kitchen'].includes(loc)){
      const x=side*1.7;
      const desk=['office','boss','desk','meeting'].includes(loc);
      const w=loc==='meeting'?3.6:2.5;
      furniture(x,.95,-.58,w,.16,1.25,wood);
      for(const k of [-1,1])furniture(x+k*(w/2-.18),.44,-.55,.14,.88,.95,'#6f4a3a');
      if(desk){
        furniture(x,1.5,-.97,1.24,.83,.11,ink);
        furniture(x,1.5,-.9,1.13,.75,.06,'#81c9c6');
      }else if(['checkout','bank','cafe','kitchen'].includes(loc))
        furniture(x,.45,-.52,w-.1,.86,1,accent);
    }
    background.add(new THREE.AmbientLight(0xfff5ec,1.7));
    const sun=new THREE.DirectionalLight(0xffeddf,2.3);
    sun.position.set(-4,5,3);
    background.add(sun);
  const floor=new THREE.Mesh(new THREE.PlaneGeometry(14,22),new THREE.MeshBasicMaterial({
    map:texture(1400,1400,c=>{
      const {box}=painter(c);
      box(0,0,1400,1400,outdoor?'#8b9796':'#bc7047',0,0);
      for(let y=0;y<1400;y+=42)for(let x=y%84?0:-110;x<1400;x+=220)
        box(x,y,220,42,outdoor?'#a2b2b2':wood,0,0);
      for(let y=0;y<1400;y+=42)painter(c).path('M0 '+y+'H1400','',2,outdoor?'#778b8c':'#aa633e');
    })
  }));
  floor.position.z=5;
  floor.rotation.x=-Math.PI/2;
    background.add(floor);
  }
  world.add(background);
  scene.actors.forEach((id,i)=>{
    const row=crowd&&i%2===1;
    if(scene.camera===4&&i===0&&scene.actors.length===2)return;
    const action={...scene.actions?.[i],actorIndex:i};
    const contact=action.interaction?interaction(action.interaction,action.progress??0,i):undefined;
    if(contact){
      action.motion=contact.motion;
      action.seated=action.seated||contact.seated;
    }
    const p=pose(action);
    const x=p.shift+(crowd?(i-2)*1.1:(i-(scene.actors.length-1)/2)*2.46);
    const z=(row?1.45:-.78)+offset;
    const size=crowd?.68:1;
    if(action.interaction==='door'){
      const door=new THREE.Mesh(new THREE.BoxGeometry(1.55,4,.15),new THREE.MeshLambertMaterial({color:'#aa6e48'}));
      door.position.set(x+1.77,2,z-.45);
      door.rotation.y=-1.2*Math.max(0,(action.progress??0)-.42);
      world.add(door);
    }
    if(action.motion==='sit'||action.motion==='stand'||action.seated){
      const seat=new THREE.Mesh(new THREE.BoxGeometry(1.65,.88,.86),new THREE.MeshLambertMaterial({color:'#755442'}));
      seat.position.set(x,.44,z-.26);
      world.add(seat);
      const pad=new THREE.Mesh(new THREE.BoxGeometry(1.7,.16,.95),new THREE.MeshLambertMaterial({color:'#edac5a'}));
      pad.position.set(x,.93,z-.26);
      world.add(pad);
    }
    const shadow=panel(texture(200,60,c=>painter(c).oval(100,30,92,23,'#49223960',0)),1.95*size,.6*size,x,.01,z+.78*size);
    shadow.rotation.x=-Math.PI/2;
    if(action.interaction==='scan'){
      const qr=panel(texture(200,200,c=>{c.translate(100,100);drawProp(c,{id:16});}),.86,.86,x+1.58,2.23,z-.24);
      qr.quaternion.copy(camera.quaternion);
    }
    const actor=panel(texture(440,570,c=>{
      c.translate(220,230);
      const person={...cast[id],...scene.styles?.[i]};
      portrait(c,{...person,outfit:scene.outfits?.[i]??person.outfit},scene.directions?.[i]??0,scene.acting?.[i],action);
    }),4.4*size,5.7*size,x,2.3*size,z);
    actor.quaternion.copy(camera.quaternion);
    actor.position.y=2.49*size;
    actor.position.z=z+.09*size;
    if(action.motion==='turn')actor.rotation.y+=Math.sin((action.progress??0)*Math.PI)*.35;
  });
  if(scene.vehicle!==undefined){
    const vehicle=panel(texture(420,240,c=>{
      c.translate(210,120);
      drawVehicle(c,scene.vehicle!);
    }),4.2,2.4,0,1.2,scene.actors.length?1.35:.35);
    vehicle.quaternion.copy(camera.quaternion);
  }
  scene.props?.forEach((prop,i)=>{
    const size=scene.actors.length?1.25:4.9;
    const item=panel(texture(200,200,c=>{
      c.translate(100,100);
      drawProp(c,prop);
    }),size,size,(i-(scene.props!.length-1)/2)*1.2,scene.actors.length?1.35:2.7,2);
    item.quaternion.copy(camera.quaternion);
  });
  if(scene.comparison){
    const card=panel(texture(540,260,c=>comparison(c,scene.comparison!,scene.time??0)),4.46,2.15,0,0,0);
    card.position.copy(camera.position).add(camera.getWorldDirection(new THREE.Vector3()).multiplyScalar(1));
    card.position.add(new THREE.Vector3(0,3.04,0).applyQuaternion(camera.quaternion));
    card.quaternion.copy(camera.quaternion);
    card.material.depthTest=false;
    card.material.depthWrite=false;
    card.renderOrder=10;
  }
  if(scene.move==='focus'){
    const strength=(scene.time??0)*.7;
    background.traverse(node=>{
      if(node instanceof THREE.Mesh&&node.material.map){
        node.material.map.generateMipmaps=true;
        node.material.map.minFilter=THREE.LinearMipmapLinearFilter;
        node.material.color.setScalar(1-strength*.16);
        node.material.map.anisotropy=1;
        node.material.map.generateMipmaps=true;
      }
    });
  }
  if(scene.camera===4&&scene.actors.length===2){
    const foreground=panel(texture(260,460,c=>{
      c.translate(130,130);
      portrait(c,cast[scene.actors[0]],3,scene.acting?.[0]);
    }),3.8,6.72,-1.46,1.84,3);
    foreground.quaternion.copy(camera.quaternion);
  }
  if(scene.light&&scene.light!=='day'){
    const tint=scene.light==='night'?'#192459':scene.light==='rain'?'#13435d':'#ed692d';
    const filter=panel(texture(2,2,c=>painter(c).box(0,0,2,2,tint,0,0)),20,20,0,0,0);
    filter.position.copy(camera.position).add(camera.getWorldDirection(new THREE.Vector3()).multiplyScalar(1));
    filter.quaternion.copy(camera.quaternion);
    filter.material.opacity=scene.light==='night'?.27:.14;
    filter.material.depthWrite=false;
    filter.renderOrder=9;
  }
  return {world,camera,background};
}

export function disposeStage(world:THREE.Object3D){
  world.traverse(object=>{
    if(object instanceof THREE.Mesh){
      object.geometry.dispose();
      object.material.map?.dispose();
      object.material.dispose();
    }
  });
}
