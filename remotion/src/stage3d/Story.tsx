import React,{useLayoutEffect,useRef} from 'react';
import {useCurrentFrame,useVideoConfig} from 'remotion';
import {player,StoryProps} from './player';
export {duration,sceneAt} from './player';
export type {StoryProps,Clip} from './player';

export const Story:React.FC<StoryProps>=props=>{
  const canvas=useRef<HTMLCanvasElement>(null);
  const instance=useRef<ReturnType<typeof player>|null>(null);
  const {width,height}=useVideoConfig();
  const frame=useCurrentFrame();
  useLayoutEffect(()=>{
    instance.current=player(canvas.current!,width,height);
    return ()=>{instance.current?.dispose();instance.current=null;};
  },[width,height]);
  useLayoutEffect(()=>{instance.current!.render(props,frame);},[frame,props]);
  return <canvas ref={canvas}/>;
};
