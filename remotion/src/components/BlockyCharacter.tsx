import React, { useMemo } from 'react';
import * as THREE from 'three';
import { CharacterDef, CharacterPose, FacialExpression } from '../types';

function createFaceTexture(expression: FacialExpression): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d')!;
  ctx.clearRect(0, 0, 256, 256);

  ctx.strokeStyle = '#111111';
  ctx.fillStyle = '#111111';
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  if (expression === 'neutral') {
    // Simple Roblox eyes & gentle mouth
    ctx.beginPath();
    ctx.ellipse(86, 108, 11, 15, 0, 0, Math.PI * 2);
    ctx.ellipse(170, 108, 11, 15, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.arc(128, 148, 28, 0.2, Math.PI - 0.2);
    ctx.stroke();
  } else if (expression === 'happy') {
    // ^ ^ eyes + wide smile
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.arc(86, 115, 18, Math.PI + 0.3, -0.3);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(170, 115, 18, Math.PI + 0.3, -0.3);
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.arc(128, 146, 36, 0, Math.PI);
    ctx.closePath();
    ctx.fill();
    ctx.lineWidth = 7;
    ctx.stroke();
  } else if (expression === 'shock') {
    // Big white sclera + tiny pupils + open D mouth
    ctx.fillStyle = '#ffffff';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.ellipse(84, 104, 22, 26, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(172, 104, 22, 26, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#111111';
    ctx.beginPath();
    ctx.arc(84, 106, 6, 0, Math.PI * 2);
    ctx.arc(172, 106, 6, 0, Math.PI * 2);
    ctx.fill();

    // Raised brows
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.moveTo(64, 68);
    ctx.lineTo(100, 62);
    ctx.moveTo(192, 68);
    ctx.lineTo(156, 62);
    ctx.stroke();

    // Open mouth
    ctx.fillStyle = '#1a0808';
    ctx.beginPath();
    ctx.ellipse(128, 174, 28, 34, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(108, 190, 40, 10);
  } else if (expression === 'creepy') {
    // Deep V brows + staring eyes + eerie grin
    ctx.lineWidth = 10;
    ctx.beginPath();
    ctx.moveTo(56, 74);
    ctx.lineTo(112, 98);
    ctx.moveTo(200, 74);
    ctx.lineTo(144, 98);
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(84, 114, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(172, 114, 16, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#111111';
    ctx.beginPath();
    ctx.arc(84, 114, 5, 0, Math.PI * 2);
    ctx.arc(172, 114, 5, 0, Math.PI * 2);
    ctx.fill();

    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.arc(128, 158, 38, 0.15, Math.PI - 0.15);
    ctx.stroke();
  } else if (expression === 'sad') {
    // Droopy brows + downturned mouth + blue tear
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.moveTo(64, 90);
    ctx.lineTo(102, 78);
    ctx.moveTo(192, 90);
    ctx.lineTo(154, 78);
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(86, 114, 9, 0, Math.PI * 2);
    ctx.arc(170, 114, 9, 0, Math.PI * 2);
    ctx.fill();

    // Tear
    ctx.fillStyle = '#4fc3f7';
    ctx.beginPath();
    ctx.arc(86, 136, 7, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = '#111111';
    ctx.beginPath();
    ctx.arc(128, 184, 24, Math.PI + 0.3, -0.3);
    ctx.stroke();
  } else if (expression === 'dead_x') {
    ctx.lineWidth = 10;
    // Left X
    ctx.beginPath();
    ctx.moveTo(68, 92);
    ctx.lineTo(102, 126);
    ctx.moveTo(102, 92);
    ctx.lineTo(68, 126);
    // Right X
    ctx.moveTo(154, 92);
    ctx.lineTo(188, 126);
    ctx.moveTo(188, 92);
    ctx.lineTo(154, 126);
    ctx.stroke();

    // Flat mouth
    ctx.beginPath();
    ctx.moveTo(96, 172);
    ctx.lineTo(160, 172);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createOverheadTexture(text: string, color: string): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 128;
  const ctx = canvas.getContext('2d')!;
  ctx.clearRect(0, 0, 512, 128);
  ctx.font = '900 58px Arial, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineWidth = 14;
  ctx.strokeStyle = '#000000';
  ctx.strokeText(text, 256, 64);
  ctx.fillStyle = color;
  ctx.fillText(text, 256, 64);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

interface BlockyCharacterProps {
  def: CharacterDef;
  position: [number, number, number];
  rotationY?: number;
  pose: CharacterPose;
  expression: FacialExpression;
  localFrame: number;
  fps: number;
  overheadText?: string;
  overheadColor?: string;
  showCheckpointFlag?: boolean;
}

export const BlockyCharacter: React.FC<BlockyCharacterProps> = ({
  def,
  position,
  rotationY = 0,
  pose,
  expression,
  localFrame,
  fps,
  overheadText,
  overheadColor = '#30E030',
  showCheckpointFlag = false,
}) => {
  const t = localFrame / fps;
  const scale = def.scale ?? 1;

  const faceTexture = useMemo(() => createFaceTexture(expression), [expression]);
  const overheadTex = useMemo(
    () => (overheadText ? createOverheadTexture(overheadText, overheadColor) : null),
    [overheadText, overheadColor]
  );

  // Procedural animation angles
  const breathe = Math.sin(t * 3.2) * 0.03;
  let leftArmRotX = Math.sin(t * 2.5) * 0.08;
  let rightArmRotX = -Math.sin(t * 2.5) * 0.08;
  let leftArmRotZ = 0.08;
  let rightArmRotZ = -0.08;
  let leftLegRotX = 0;
  let rightLegRotX = 0;
  let bodyRotX = 0;
  let bodyPosY = 0;
  let headRotY = Math.sin(t * 1.4) * 0.08;

  if (pose === 'wave') {
    rightArmRotX = -2.6 + Math.sin(t * 8) * 0.35;
    rightArmRotZ = -0.35;
  } else if (pose === 'shock') {
    leftArmRotX = -2.5 + Math.sin(t * 10) * 0.15;
    rightArmRotX = -2.5 - Math.sin(t * 10) * 0.15;
    leftArmRotZ = 0.35;
    rightArmRotZ = -0.35;
  } else if (pose === 'sit') {
    leftLegRotX = -1.45;
    rightLegRotX = -1.45;
    bodyPosY = -0.45;
  } else if (pose === 'fall') {
    bodyRotX = -Math.PI / 2;
    bodyPosY = 0.35;
    leftArmRotZ = 0.6;
    rightArmRotZ = -0.6;
  } else if (pose === 'hug') {
    leftArmRotX = -1.3;
    rightArmRotX = -1.3;
    leftArmRotZ = -0.25;
    rightArmRotZ = 0.25;
  } else if (pose === 'peek') {
    headRotY = 0.3 + Math.sin(t * 2) * 0.05;
    bodyPosY = breathe * 0.5;
  }

  const hasGlasses = def.accessories?.includes('glasses');
  const hasBeard = def.accessories?.includes('beard') || def.hairStyle === 'bald_beard';

  return (
    <group position={position} rotation={[0, rotationY, 0]} scale={[scale, scale, scale]}>
      <group position={[0, bodyPosY, 0]} rotation={[bodyRotX, 0, 0]}>
        {/* Torso */}
        <mesh position={[0, 1.45, 0]} castShadow receiveShadow>
          <boxGeometry args={[0.92, 1.0, 0.48]} />
          <meshStandardMaterial color={def.shirtColor} roughness={0.6} />
        </mesh>

        {/* Head */}
        <group position={[0, 2.32 + breathe * 0.4, 0]} rotation={[0, headRotY, 0]}>
          <mesh castShadow receiveShadow>
            <boxGeometry args={[0.68, 0.68, 0.68]} />
            <meshStandardMaterial color={def.skinColor} roughness={0.55} />
          </mesh>

          {/* 2D Face Decal */}
          <mesh position={[0, 0, 0.345]}>
            <planeGeometry args={[0.62, 0.62]} />
            <meshBasicMaterial map={faceTexture} transparent />
          </mesh>

          {/* Hair Styles */}
          {def.hairStyle === 'short' && (
            <mesh position={[0, 0.32, -0.02]} castShadow>
              <boxGeometry args={[0.74, 0.22, 0.74]} />
              <meshStandardMaterial color={def.hairColor} roughness={0.7} />
            </mesh>
          )}
          {def.hairStyle === 'spiky' && (
            <group position={[0, 0.36, 0]}>
              <mesh castShadow>
                <boxGeometry args={[0.72, 0.2, 0.72]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.6} />
              </mesh>
              <mesh position={[0.15, 0.14, 0.1]} rotation={[0.2, 0, -0.3]} castShadow>
                <coneGeometry args={[0.18, 0.34, 4]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.6} />
              </mesh>
              <mesh position={[-0.15, 0.14, 0.05]} rotation={[-0.2, 0, 0.3]} castShadow>
                <coneGeometry args={[0.16, 0.3, 4]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.6} />
              </mesh>
            </group>
          )}
          {def.hairStyle === 'long' && (
            <group>
              <mesh position={[0, 0.32, -0.02]} castShadow>
                <boxGeometry args={[0.76, 0.2, 0.76]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.65} />
              </mesh>
              <mesh position={[0, -0.1, -0.32]} castShadow>
                <boxGeometry args={[0.78, 0.9, 0.18]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.65} />
              </mesh>
              <mesh position={[-0.35, -0.05, 0.05]} castShadow>
                <boxGeometry args={[0.12, 0.75, 0.55]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.65} />
              </mesh>
              <mesh position={[0.35, -0.05, 0.05]} castShadow>
                <boxGeometry args={[0.12, 0.75, 0.55]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.65} />
              </mesh>
            </group>
          )}
          {def.hairStyle === 'bun' && (
            <group>
              <mesh position={[0, 0.32, 0]} castShadow>
                <boxGeometry args={[0.72, 0.18, 0.72]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.7} />
              </mesh>
              <mesh position={[0, 0.52, -0.1]} castShadow>
                <sphereGeometry args={[0.24, 12, 12]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.7} />
              </mesh>
            </group>
          )}
          {def.hairStyle === 'bald_beard' && (
            <group>
              {/* Side hair only */}
              <mesh position={[-0.34, 0.06, -0.06]} castShadow>
                <boxGeometry args={[0.08, 0.24, 0.5]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.8} />
              </mesh>
              <mesh position={[0.34, 0.06, -0.06]} castShadow>
                <boxGeometry args={[0.08, 0.24, 0.5]} />
                <meshStandardMaterial color={def.hairColor} roughness={0.8} />
              </mesh>
            </group>
          )}

          {/* Beard */}
          {hasBeard && (
            <mesh position={[0, -0.22, 0.24]} castShadow>
              <boxGeometry args={[0.66, 0.38, 0.32]} />
              <meshStandardMaterial color={def.hairColor} roughness={0.85} />
            </mesh>
          )}

          {/* Glasses */}
          {hasGlasses && (
            <group position={[0, 0.04, 0.36]}>
              <mesh position={[-0.14, 0, 0]}>
                <boxGeometry args={[0.22, 0.16, 0.04]} />
                <meshStandardMaterial color="#111111" wireframe />
              </mesh>
              <mesh position={[0.14, 0, 0]}>
                <boxGeometry args={[0.22, 0.16, 0.04]} />
                <meshStandardMaterial color="#111111" wireframe />
              </mesh>
              <mesh position={[0, 0.02, 0]}>
                <boxGeometry args={[0.1, 0.03, 0.03]} />
                <meshStandardMaterial color="#111111" />
              </mesh>
            </group>
          )}
        </group>

        {/* Left Arm */}
        <group position={[-0.66, 1.88, 0]} rotation={[leftArmRotX, 0, leftArmRotZ]}>
          <mesh position={[0, -0.42, 0]} castShadow>
            <boxGeometry args={[0.36, 0.96, 0.36]} />
            <meshStandardMaterial color={def.skinColor} roughness={0.6} />
          </mesh>
          {/* Sleeve */}
          <mesh position={[0, -0.18, 0]} castShadow>
            <boxGeometry args={[0.38, 0.48, 0.38]} />
            <meshStandardMaterial color={def.shirtColor} roughness={0.6} />
          </mesh>
        </group>

        {/* Right Arm */}
        <group position={[0.66, 1.88, 0]} rotation={[rightArmRotX, 0, rightArmRotZ]}>
          <mesh position={[0, -0.42, 0]} castShadow>
            <boxGeometry args={[0.36, 0.96, 0.36]} />
            <meshStandardMaterial color={def.skinColor} roughness={0.6} />
          </mesh>
          <mesh position={[0, -0.18, 0]} castShadow>
            <boxGeometry args={[0.38, 0.48, 0.38]} />
            <meshStandardMaterial color={def.shirtColor} roughness={0.6} />
          </mesh>
        </group>

        {/* Left Leg */}
        <group position={[-0.24, 0.94, 0]} rotation={[leftLegRotX, 0, 0]}>
          <mesh position={[0, -0.47, 0]} castShadow>
            <boxGeometry args={[0.42, 0.94, 0.44]} />
            <meshStandardMaterial color={def.pantsColor} roughness={0.7} />
          </mesh>
        </group>

        {/* Right Leg */}
        <group position={[0.24, 0.94, 0]} rotation={[rightLegRotX, 0, 0]}>
          <mesh position={[0, -0.47, 0]} castShadow>
            <boxGeometry args={[0.42, 0.94, 0.44]} />
            <meshStandardMaterial color={def.pantsColor} roughness={0.7} />
          </mesh>
        </group>
      </group>

      {/* Overhead Floating Counter (e.g. "7305 days") */}
      {overheadTex && (
        <sprite position={[0, 3.25 + Math.sin(t * 2.5) * 0.06, 0]} scale={[2.4, 0.6, 1]}>
          <spriteMaterial map={overheadTex} transparent />
        </sprite>
      )}

      {/* Gold Checkpoint Flag */}
      {showCheckpointFlag && (
        <group position={[0.4, 2.8 + Math.sin(t * 3) * 0.08, 0]}>
          <mesh position={[0, 0.45, 0]}>
            <cylinderGeometry args={[0.03, 0.03, 0.9, 8]} />
            <meshStandardMaterial color="#FFE040" emissive="#FFA000" emissiveIntensity={0.8} />
          </mesh>
          <mesh position={[0.26, 0.72, 0]}>
            <boxGeometry args={[0.5, 0.34, 0.04]} />
            <meshStandardMaterial color="#FFEE30" emissive="#FFB000" emissiveIntensity={1.1} />
          </mesh>
        </group>
      )}
    </group>
  );
};
