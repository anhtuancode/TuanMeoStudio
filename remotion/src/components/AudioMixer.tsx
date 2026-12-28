import React from 'react';
import { Audio, Sequence, staticFile } from 'remotion';
import { TimelineData } from '../types';

interface AudioMixerProps {
  timeline: TimelineData;
}

export const AudioMixer: React.FC<AudioMixerProps> = ({ timeline }) => {
  const { scenes, audio, meta } = timeline;
  const fps = meta.fps;

  const findScene = (id: string) => scenes.find((s) => s.id === id);

  return (
    <>
      {/* Main Voiceover */}
      <Audio src={staticFile('audio/voiceover.mp3')} volume={1.0} />

      {/* BGM Segments */}
      {(audio.bgmSegments || []).map((seg, idx) => {
        const startScene = findScene(seg.startScene) || scenes[0];
        const endScene = findScene(seg.endScene) || scenes[scenes.length - 1];
        if (!startScene || !endScene) return null;

        const from = startScene.startFrame;
        const durationInFrames = Math.max(
          1,
          endScene.startFrame + endScene.durationFrames - startScene.startFrame
        );

        return (
          <Sequence key={`bgm-${idx}`} from={from} durationInFrames={durationInFrames}>
            <Audio src={staticFile(`audio/bgm/${seg.track}`)} volume={seg.volume ?? 0.16} loop />
          </Sequence>
        );
      })}

      {/* SFX Events */}
      {(audio.sfxEvents || []).map((ev, idx) => {
        const targetScene = findScene(ev.sceneId);
        if (!targetScene) return null;

        const offsetFrames = Math.round((ev.atOffsetSec ?? 0) * fps);
        const from = Math.max(0, targetScene.startFrame + offsetFrames);

        return (
          <Sequence key={`sfx-${idx}`} from={from} durationInFrames={Math.round(fps * 2)}>
            <Audio src={staticFile(`audio/sfx/${ev.file}`)} volume={ev.volume ?? 0.75} />
          </Sequence>
        );
      })}
    </>
  );
};
