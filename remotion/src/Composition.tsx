import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import timelineJson from './generated/timeline.json';
import { TimelineData } from './types';
import { EnvironmentScene } from './components/EnvironmentScene';
import { BlockyCharacter } from './components/BlockyCharacter';
import { CameraRig } from './components/CameraRig';
import { SubtitleOverlay } from './components/SubtitleOverlay';
import { AudioMixer } from './components/AudioMixer';

const timeline = timelineJson as unknown as TimelineData;

export const RobloxStoryComposition: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();

  const currentScene =
    timeline.scenes.find(
      (s) => frame >= s.startFrame && frame < s.startFrame + s.durationFrames
    ) || timeline.scenes[timeline.scenes.length - 1];

  const localFrame = Math.max(0, frame - currentScene.startFrame);

  return (
    <AbsoluteFill style={{ backgroundColor: currentScene.palette.background }}>
      <ThreeCanvas
        width={width}
        height={height}
        shadows
        camera={{ fov: 46, near: 0.1, far: 100, position: [0, 2.0, 5.2] }}
      >
        <CameraRig
          angle={currentScene.camera.angle}
          motion={currentScene.camera.motion}
          localFrame={localFrame}
          durationFrames={currentScene.durationFrames}
          fps={fps}
        />

        <EnvironmentScene
          environment={currentScene.environment}
          lightingPreset={currentScene.lightingPreset}
          palette={currentScene.palette}
        />

        {currentScene.actors.map((actor, idx) => {
          const charDef = timeline.characters[actor.characterId];
          if (!charDef) return null;
          return (
            <BlockyCharacter
              key={`${currentScene.id}-${actor.characterId}-${idx}`}
              def={charDef}
              position={actor.position}
              rotationY={actor.rotationY ?? 0}
              pose={actor.pose}
              expression={actor.expression}
              localFrame={localFrame}
              fps={fps}
              overheadText={actor.overheadText}
              overheadColor={actor.overheadColor}
              showCheckpointFlag={actor.showCheckpointFlag}
            />
          );
        })}
      </ThreeCanvas>

      <SubtitleOverlay
        scene={currentScene}
        styleMode={timeline.meta.subtitleStyle || 'phrase'}
      />

      <AudioMixer timeline={timeline} />
    </AbsoluteFill>
  );
};
