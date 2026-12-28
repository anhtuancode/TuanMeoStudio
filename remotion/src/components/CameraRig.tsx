import React from 'react';
import { useThree } from '@react-three/fiber';
import { interpolate, Easing } from 'remotion';
import { CameraAngle, CameraMotion } from '../types';

interface CameraRigProps {
  angle: CameraAngle;
  motion: CameraMotion;
  localFrame: number;
  durationFrames: number;
  fps: number;
}

export const CameraRig: React.FC<CameraRigProps> = ({
  angle,
  motion,
  localFrame,
  durationFrames,
  fps,
}) => {
  const { camera } = useThree();
  const progress = Math.min(1, Math.max(0, localFrame / Math.max(1, durationFrames - 1)));
  const t = localFrame / fps;

  let basePos: [number, number, number] = [0, 2.0, 5.2];
  let lookAt: [number, number, number] = [0, 1.7, 0];

  if (angle === 'low_angle') {
    basePos = [0, 0.9, 4.2];
    lookAt = [0, 2.2, 0];
  } else if (angle === 'high_angle') {
    basePos = [0, 5.5, 6.2];
    lookAt = [0, 1.2, 0];
  } else if (angle === 'close_up') {
    basePos = [0, 2.2, 2.6];
    lookAt = [0, 2.15, 0];
  } else if (angle === 'over_shoulder') {
    basePos = [1.4, 2.3, 3.8];
    lookAt = [-0.2, 1.9, -0.5];
  }

  let dx = 0;
  let dy = 0;
  let dz = 0;

  if (motion === 'push_in') {
    dz = interpolate(progress, [0, 1], [0, -0.75]);
  } else if (motion === 'whip_zoom') {
    dz = interpolate(progress, [0, 0.22, 1], [2.2, -0.4, -0.7], {
      easing: Easing.out(Easing.cubic),
    });
  } else if (motion === 'shake_subtle') {
    dx = Math.sin(t * 14) * 0.03;
    dy = Math.cos(t * 17) * 0.03;
  } else if (motion === 'shake_impact') {
    const decay = Math.max(0, 1 - t * 2.5);
    dx = Math.sin(t * 45) * 0.14 * decay;
    dy = Math.cos(t * 52) * 0.14 * decay;
  } else if (motion === 'pan_left') {
    dx = interpolate(progress, [0, 1], [0.8, -0.8]);
  }

  camera.position.set(basePos[0] + dx, basePos[1] + dy, basePos[2] + dz);
  camera.lookAt(lookAt[0], lookAt[1], lookAt[2]);

  return null;
};
