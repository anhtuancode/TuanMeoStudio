import React,{useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useCurrentFrame} from 'remotion';
import * as THREE from 'three';
import {paintCafe} from './CommercialCafe';
import {cafeCamera} from './cafeCamera';
import {shotAt,Scene} from './cafeStory';

function Layer({name,z,frame=0,invitation=false,voice,unitPrice}:{name:string;z:number;frame?:number;invitation?:boolean;voice?:number;unitPrice?:number}){
  const map=useMemo(()=>{
    const canvas=document.createElement('canvas');
    canvas.width=1080;
    canvas.height=1920;
    const ctx=canvas.getContext('2d')!;
    ctx.scale(2,2);
    paintCafe(ctx,1,name,frame,invitation,voice,unitPrice);
    const t=new THREE.CanvasTexture(canvas);
    t.colorSpace=THREE.SRGBColorSpace;
    return t;
  },[name,frame,invitation,voice,unitPrice]);
  React.useEffect(()=>()=>map.dispose(),[map]);
  const foreground=name==='customer';
  const y=name==='props' ? -.145 : foreground ? 1.65 : 0;
  const scale: [number,number,number] = name==='room' ? [1.25,1.16,1] : foreground ? [1.08,1.25,1] : [1,1,1];
  return <mesh position={[0,y,z]} scale={scale} castShadow={!foreground && name!=='room'} renderOrder={foreground ? 2 : 0}>
    <planeGeometry args={[5.4,9.6]}/>
    <meshBasicMaterial map={map} alphaTest={.5} toneMapped={false} depthTest={!foreground} transparent={foreground}/>
    <meshDepthMaterial attach="customDepthMaterial" map={map} alphaTest={.5} depthPacking={THREE.RGBADepthPacking}/>
  </mesh>;
}

function Counter({invitation}:{invitation:boolean}){
  const {wood,steps}=useMemo(()=>{
    const canvas=document.createElement('canvas');
    canvas.width=1024;
    canvas.height=384;
    const c=canvas.getContext('2d')!;
    c.fillStyle='#e69957';
    c.fillRect(0,0,1024,384);
    let seed=123;
    const rand=()=>{
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      return seed/4294967296;
    };
    for(let i=0;i<280;i++){
      const x=rand()*1024,y=rand()*384;
      c.strokeStyle=i%2?'#8c432536':'#fff09455';
      c.lineWidth=1+rand()*2;
      c.beginPath();
      c.moveTo(x,y);
      c.bezierCurveTo(x+55,y+rand()*13,x+90,y-12,x+180,y+3);
      c.stroke();
    }
    for(let i=0;i<6;i++){
      c.fillStyle='#633b2b';
      c.fillRect(0,i*64,1024,3);
      c.fillRect(i*172,i*64,3,64);
    }
    const wood=new THREE.CanvasTexture(canvas);
    wood.colorSpace=THREE.SRGBColorSpace;
    const steps=new THREE.DataTexture(new Uint8Array([72,72,72,255,165,165,165,255,255,255,255,255]),3,1);
    steps.needsUpdate=true;
    return {wood,steps};
  },[]);
  return <group position={[0,-1.81,.65]}>
    <mesh position={[0,-.81,2.45]} rotation={[-Math.PI/2,0,0]} receiveShadow>
      <planeGeometry args={[12,10]}/>
      <meshToonMaterial map={wood} gradientMap={steps} color="#b4998c"/>
    </mesh>
    <mesh position={[0,-.804,1.04]} rotation={[-Math.PI/2,0,0]}>
      <planeGeometry args={[8,.72]}/>
      <meshBasicMaterial transparent opacity={.21} color="#613428"/>
    </mesh>
    <mesh castShadow receiveShadow>
      <boxGeometry args={[6.6,1.6,1.3]}/>
      <meshToonMaterial map={wood} gradientMap={steps}/>
    </mesh>
    <mesh position={[0,.83,0]} castShadow receiveShadow>
      <boxGeometry args={[6.8,.12,1.45]}/>
      <meshToonMaterial map={wood} gradientMap={steps}/>
    </mesh>
    {(invitation?[-1.54,1.61,2.33]:[-1.54,1.74]).map((x,i)=><mesh key={x} position={[x,.893,-.08]} rotation={[-Math.PI/2,0,0]} scale={[i ? .35 : 1,.29,1]}>
      <circleGeometry args={[1,48]}/>
      <meshBasicMaterial color="#713c26" transparent opacity={.52}/>
    </mesh>)}
    <mesh position={[0,-.79,.66]}>
      <boxGeometry args={[6.6,.035,.025]}/>
      <meshBasicMaterial color="#291e25"/>
    </mesh>
    <mesh position={[0,.75,.725]}>
      <boxGeometry args={[6.8,.045,.025]}/>
      <meshBasicMaterial color="#291e25"/>
    </mesh>
  </group>;
}

function Sunlight(){
  const rays=useMemo(()=>{
    const canvas=document.createElement('canvas');
    canvas.width=540;
    canvas.height=960;
    const context=canvas.getContext('2d')!;
    const light=context.createLinearGradient(80,190,455,740);
    light.addColorStop(0,'#fff5ab66');
    light.addColorStop(1,'#ffe07700');
    context.fillStyle=light;
    for(const offset of [0,115]){
      context.fill(new Path2D('M'+offset+' 155l85 0 409 594 -126 0Z'));
    }
    const texture=new THREE.CanvasTexture(canvas);
    texture.colorSpace=THREE.SRGBColorSpace;
    return texture;
  },[]);
  return <mesh position={[0,0,1.5]}>
    <planeGeometry args={[5.9,9.6]}/>
    <meshBasicMaterial map={rays} transparent depthWrite={false} toneMapped={false}/>
  </mesh>;
}

export const InkCafe:React.FC<{interaction?:boolean;invitation?:boolean;cameraTest?:boolean;story?:Scene[];voice?:number[];unitPrice?:number}>=({interaction=false,invitation=false,cameraTest=false,story,voice,unitPrice})=>{
  const f=useCurrentFrame();
  const scene=story?shotAt(f,story):undefined;
  const action=scene?.shot.action;
  const progress=scene?scene.local/Math.max(1,scene.shot.frames-1):0;
  const keyframe=action==='pay'?35*progress:action==='receive'?36+29*progress:action==='drink'?66+65*progress:action==='finish'?140+(unitPrice?progress*151:scene!.finishFrame):f;
  const view=action==='walk'?'walk':action==='hook'?'hook':action==='react'?'react':'interaction';
  if(interaction||scene&&action!=='offer')return <ThreeCanvas width={1080} height={1920} orthographic camera={{position:[0,0,10],zoom:200}}>
    <Layer name="room" z={-1.15}/>
    <group position={[0,action==='finish'||action==='drink'?.5:0,0]} scale={action==='finish'?1.02+.035*Math.sin(f/32):1}>
      <Layer name={view} z={.5} voice={voice?.[f]} unitPrice={unitPrice} frame={action==='walk'?48*progress:action==='hook'||action==='react'?scene!.local:keyframe}/>
    </group>
    <Sunlight/>
  </ThreeCanvas>;
  const camera=cafeCamera(scene?.shot.camera??(cameraTest?f:[1,3,2][f]));
  const [x,y,z]=camera.focus;
  const offset=new THREE.Vector3(-x,-y,-z).applyEuler(new THREE.Euler(camera.pitch,camera.yaw,0));
  const foreground=camera.target==='counter';
  return <ThreeCanvas width={1080} height={1920} shadows orthographic camera={{position:[0,0,10],zoom:184,near:.01,far:40}}>
    <color attach="background" args={['#f9dba7']}/>
    <ambientLight intensity={.65}/>
    <directionalLight position={[-4,6,3]} intensity={1.65} castShadow shadow-mapSize={[1024,1024]}
      shadow-camera-left={-6} shadow-camera-right={6} shadow-camera-top={6} shadow-camera-bottom={-6}/>
    <group scale={camera.zoom/184}>
    <group rotation={[camera.pitch,camera.yaw,0]} position={[offset.x,offset.y-.25,offset.z]}>
      <Layer name="room" z={-1.15}/>
      {camera.target!=='cup' && <Layer name="staff" z={-.25}/>}
      <Counter invitation={invitation}/>
      <Layer name="props" z={.55} invitation={invitation}/>
      <Sunlight/>
      {foreground && <group position={[scene?-.65:0,scene?-1.16:0,0]} scale={scene?.73:1}>
        <Layer name="customer" z={2.7}/>
      </group>}
    </group>
    </group>
  </ThreeCanvas>;
};
