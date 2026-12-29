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

export function player(canvas:HTMLCanvasElement,width:number,height:number){
  const renderer=new WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});
  renderer.setSize(width,height);
  let background:{key:string;group:Group}|undefined;
  return {
    render(props:StoryProps,frame:number){
      const scene=sceneAt(props,frame);
      const key=JSON.stringify([scene.location,scene.light,scene.layout,scene.move==='focus']);
      if(background&&background.key!==key){
        disposeStage(background.group);
        background=undefined;
      }
      const {world,camera,background:group}=buildStage(scene,background?.group);
      background={key,group};
      renderer.render(world,camera);
      world.remove(group);
      disposeStage(world);
    },
    dispose(){
      if(background)disposeStage(background.group);
      renderer.dispose();
    }
  };
}
