import React from "react";
import {registerRoot,Composition} from "remotion";
import {CommercialCafe} from './CommercialCafe';
import {InkCafe} from './InkCafe';
import {cameras} from './cafeCamera';
import {cafeStory,checkStory} from './cafeStory';


export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Composition id="CafeStory" component={InkCafe} width={1080} height={1920} fps={30}
      durationInFrames={487} defaultProps={{story:cafeStory}}
      calculateMetadata={({props})=>({durationInFrames:checkStory(props.story as typeof cafeStory)})}/>
    <Composition id="CafeCameras" component={InkCafe} width={1080} height={1920}
      fps={30} durationInFrames={cameras.length} defaultProps={{cameraTest:true}}/>
    <Composition id="CafeInteraction" component={InkCafe} width={1080} height={1920}
      fps={30} durationInFrames={140} defaultProps={{interaction:true}}/>
    <Composition id="CafeWalk" component={CommercialCafe} width={1080} height={1920}
      fps={30} durationInFrames={49} defaultProps={{walk:true}}/>
    <Composition id="CafeCast" component={CommercialCafe} width={1080} height={1920}
      fps={30} durationInFrames={12} defaultProps={{poses:true}}/>
    <Composition id="InkCafe" component={InkCafe} width={1080} height={1920} fps={30} durationInFrames={3}/>
    <Composition id="CommercialCafe" component={CommercialCafe} width={1080} height={1920}
      fps={30} durationInFrames={3}/>
</>);};
registerRoot(RemotionRoot);
