import React from 'react';
import { Composition } from 'remotion';
import { RobloxStoryComposition } from './Composition';
import timelineJson from './generated/timeline.json';
import {MediaSubtitleComposition, MediaTimeline} from './MediaSubtitleComposition';
import { TimelineData } from './types';
import {CafeShort, cafeDuration, CafeProps} from './Cafe';
import {CommercialCafe} from './CommercialCafe';
import {InkCafe} from './InkCafe';
import {Story,duration,StoryProps} from './stage3d/Story';
import {sample} from './stage3d/stage';
import {cameras} from './cafeCamera';
import {cafeStory,checkStory} from './cafeStory';

const timeline = timelineJson as unknown as TimelineData;

export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Composition id="MultiTopic" component={Story} width={1080} height={1920} fps={30}
      durationInFrames={90} defaultProps={{clips:[{...sample,frames:90}]} as StoryProps}
      calculateMetadata={({props})=>({durationInFrames:duration(props.clips)})}/>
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
    <Composition id="CafeShort" component={CafeShort} width={1080} height={1920} fps={30}
      durationInFrames={90} defaultProps={{shots:[{frames:90,action:'drink',count:3}],accent:'#ff8026',light:'#ffedd0'} as CafeProps}
      calculateMetadata={({props}) => ({durationInFrames:cafeDuration(props.shots)})}/>
    <Composition
      id="RobloxShort"
      component={RobloxStoryComposition}
      durationInFrames={timeline.meta.totalFrames || 900}
      fps={timeline.meta.fps || 30}
      width={timeline.meta.width || 1080}
      height={timeline.meta.height || 1920}
    />
    <Composition id="MediaSubtitles" component={MediaSubtitleComposition} width={1080} height={1920}
      fps={30} durationInFrames={1} defaultProps={{timeline:{fps:30,total_frames:1,scenes:[]} as MediaTimeline}}
      calculateMetadata={({props}) => ({fps:props.timeline.fps,durationInFrames:props.timeline.total_frames})} />
    </>
  );
};
