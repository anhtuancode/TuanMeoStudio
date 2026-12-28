import React from 'react';
import { Composition } from 'remotion';
import { RobloxStoryComposition } from './Composition';
import timelineJson from './generated/timeline.json';
import {MediaSubtitleComposition, MediaTimeline} from './MediaSubtitleComposition';
import { TimelineData } from './types';

const timeline = timelineJson as unknown as TimelineData;

export const RemotionRoot: React.FC = () => {
  return (
    <>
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
