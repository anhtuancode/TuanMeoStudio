import React,{useLayoutEffect,useRef} from 'react';
import {useCurrentFrame,useVideoConfig} from 'remotion';
import {WebGLRenderer,Group} from 'three';
import {buildStage,disposeStage,Scene} from './stage';

export type Clip=Scene & {frames:number;from?:number;to?:number};
export type StoryProps={clips:Clip[];voice?:number[]};
export function duration(clips:Clip[]){
  if(!clips.length||clips.some(clip=>!Number.isInteger(clip.frames)||clip.frames<1))throw Error('Thời lượng cảnh không hợp lệ');
  return clips.reduce((total,clip)=>total+clip.frames,0);
}
export function sceneAt({clips,voice}:StoryProps,frame:number):Scene{
  let local=frame;
  for(const clip of clips){
    if(local<clip.frames){
      const time=local/Math.max(1,clip.frames-1);
      const mix=(clip.from??0)+time*((clip.to??1)-(clip.from??0));
      const acting=clip.actors.map((_,i)=>{
        const act=clip.acting?.[i];
        return {...act,mix,frame,voice:act?.voice===1?voice?.[frame]??0:0};
      });
      const actions=clip.actions?.map(action=>({...action,progress:mix}));
      return {...clip,acting,actions,time};
    }
    local-=clip.frames;
  }
  throw Error('Khung hình vượt thời lượng');
}
export const Story:React.FC<StoryProps>=props=>{
  const canvas=useRef<HTMLCanvasElement>(null);
  const renderer=useRef<WebGLRenderer|null>(null);
  const {width,height}=useVideoConfig();
  const frame=useCurrentFrame();
  const background=useRef<{key:string;group:Group}|null>(null);
  useLayoutEffect(()=>{
    const instance=new WebGLRenderer({canvas:canvas.current!,antialias:true,preserveDrawingBuffer:true});
    instance.setSize(width,height);
    renderer.current=instance;
    return ()=>{
      if(background.current)disposeStage(background.current.group);
      background.current=null;
      instance.dispose();
      renderer.current=null;
    };
  },[width,height]);
  useLayoutEffect(()=>{
    const scene=sceneAt(props,frame);
    const key=JSON.stringify([scene.location,scene.light,scene.layout]);
    if(background.current?.key!==key&&background.current){
      disposeStage(background.current.group);
      background.current=null;
    }
    const {world,camera,background:group}=buildStage(scene,background.current?.group);
    background.current={key,group};
    renderer.current!.render(world,camera);
    world.remove(group);
    disposeStage(world);
  },[frame,props]);
  return <canvas ref={canvas}/>;
};
