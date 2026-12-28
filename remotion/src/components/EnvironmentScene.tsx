import React from 'react';
import { EnvironmentType, LightingPreset } from '../types';

interface EnvironmentSceneProps {
  environment: EnvironmentType;
  lightingPreset: LightingPreset;
  palette: {
    background: string;
    wall: string;
    floor: string;
    accent: string;
  };
}

export const EnvironmentScene: React.FC<EnvironmentSceneProps> = ({
  environment,
  lightingPreset,
  palette,
}) => {
  // Lighting configurations derived from analysis_report.md
  let dirIntensity = 1.8;
  let dirColor = '#fff8e8';
  let hemiSky = '#b8dcff';
  let hemiGround = '#55483a';
  let hemiIntensity = 0.75;
  let fogColor = palette.background;
  let fogDensity = 0;

  if (lightingPreset === 'horror_red') {
    dirIntensity = 1.2;
    dirColor = '#ff4020';
    hemiSky = '#ff2200';
    hemiGround = '#1a0000';
    hemiIntensity = 0.6;
  } else if (lightingPreset === 'somber_dark') {
    dirIntensity = 0.35;
    dirColor = '#8899aa';
    hemiSky = '#202830';
    hemiGround = '#080808';
    hemiIntensity = 0.35;
    fogColor = '#101418';
    fogDensity = 0.075;
  } else if (lightingPreset === 'warm_twist') {
    dirIntensity = 2.0;
    dirColor = '#ffd890';
    hemiSky = '#fff0d0';
    hemiGround = '#604020';
    hemiIntensity = 0.9;
  } else if (lightingPreset === 'sepia_flashback') {
    dirIntensity = 1.0;
    dirColor = '#d8c8a8';
    hemiSky = '#b0a898';
    hemiGround = '#484038';
    hemiIntensity = 0.7;
  } else if (lightingPreset === 'night_glow') {
    dirIntensity = 0.25;
    dirColor = '#4060b0';
    hemiSky = '#101830';
    hemiGround = '#080c18';
    hemiIntensity = 0.3;
  }

  return (
    <>
      <color attach="background" args={[palette.background]} />
      {fogDensity > 0 && <fogExp2 attach="fog" args={[fogColor, fogDensity]} />}

      <hemisphereLight args={[hemiSky, hemiGround, hemiIntensity]} />
      <directionalLight
        position={[5, 9, 6]}
        intensity={dirIntensity}
        color={dirColor}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />

      {lightingPreset === 'horror_red' && (
        <pointLight position={[0, 0.8, 2.2]} intensity={3.5} color="#ff2a00" distance={10} />
      )}
      {lightingPreset === 'night_glow' && (
        <pointLight position={[0, 2.5, 1.5]} intensity={6} color="#ffd040" distance={12} />
      )}

      {/* Ground / Floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 40]} />
        <meshStandardMaterial color={palette.floor} roughness={0.85} />
      </mesh>

      {/* Modular Environments */}
      {(environment === 'living_room' || environment === 'bedroom' || environment === 'hallway_door') && (
        <group>
          {/* Back wall */}
          <mesh position={[0, 3.5, -3.5]} receiveShadow>
            <boxGeometry args={[16, 7, 0.3]} />
            <meshStandardMaterial color={palette.wall} roughness={0.8} />
          </mesh>
          {/* Left wall */}
          <mesh position={[-5.5, 3.5, 0]} rotation={[0, Math.PI / 2, 0]} receiveShadow>
            <boxGeometry args={[12, 7, 0.3]} />
            <meshStandardMaterial color={palette.wall} roughness={0.8} />
          </mesh>
          {/* Doorway / Frame */}
          <mesh position={[0, 2.1, -3.32]}>
            <boxGeometry args={[2.0, 4.2, 0.14]} />
            <meshStandardMaterial color="#5c3a1e" roughness={0.7} />
          </mesh>
          <mesh position={[0, 2.05, -3.26]}>
            <boxGeometry args={[1.7, 3.9, 0.12]} />
            <meshStandardMaterial color={palette.accent} roughness={0.6} />
          </mesh>
          {environment === 'living_room' && (
            <>
              {/* Sofa */}
              <mesh position={[0, 0.45, -2.1]} castShadow receiveShadow>
                <boxGeometry args={[3.4, 0.9, 1.2]} />
                <meshStandardMaterial color="#6d4c41" roughness={0.9} />
              </mesh>
              <mesh position={[0, 1.0, -2.55]} castShadow>
                <boxGeometry args={[3.4, 0.9, 0.3]} />
                <meshStandardMaterial color="#5d4037" roughness={0.9} />
              </mesh>
              {/* Potted plant */}
              <mesh position={[2.2, 0.35, -2.0]} castShadow>
                <boxGeometry args={[0.7, 0.7, 0.7]} />
                <meshStandardMaterial color="#2b2b2b" />
              </mesh>
              <mesh position={[2.2, 0.95, -2.0]} castShadow>
                <sphereGeometry args={[0.55, 12, 12]} />
                <meshStandardMaterial color="#4caf50" roughness={0.8} />
              </mesh>
            </>
          )}
          {environment === 'bedroom' && (
            <group position={[0, 0, -1.8]}>
              <mesh position={[0, 0.35, 0]} castShadow receiveShadow>
                <boxGeometry args={[2.2, 0.7, 3.2]} />
                <meshStandardMaterial color="#6d4c41" />
              </mesh>
              <mesh position={[0, 0.75, 0.2]} castShadow>
                <boxGeometry args={[2.0, 0.25, 2.6]} />
                <meshStandardMaterial color={palette.accent} />
              </mesh>
              <mesh position={[0, 0.9, -1.1]} castShadow>
                <boxGeometry args={[1.4, 0.22, 0.55]} />
                <meshStandardMaterial color="#ffffff" />
              </mesh>
            </group>
          )}
        </group>
      )}

      {(environment === 'town_street' || environment === 'park') && (
        <group>
          {/* Road */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 2.2]} receiveShadow>
            <planeGeometry args={[40, 3.2]} />
            <meshStandardMaterial color="#4a4e57" roughness={0.9} />
          </mesh>
          {/* Yellow dashes */}
          {[-6, -3, 0, 3, 6].map((x) => (
            <mesh key={x} rotation={[-Math.PI / 2, 0, 0]} position={[x, 0.02, 2.2]}>
              <planeGeometry args={[1.4, 0.16]} />
              <meshStandardMaterial color="#ffd600" />
            </mesh>
          ))}
          {/* Colorful Roblox Houses in Background */}
          {[
            { x: -3.8, wall: '#f0d020', roof: '#e65100' },
            { x: 0.2, wall: '#2196f3', roof: '#c62828' },
            { x: 4.2, wall: '#4caf50', roof: '#ff8f00' },
          ].map((h, i) => (
            <group key={i} position={[h.x, 0, -4.5]}>
              <mesh position={[0, 1.8, 0]} castShadow receiveShadow>
                <boxGeometry args={[3.2, 3.6, 3.0]} />
                <meshStandardMaterial color={h.wall} roughness={0.6} />
              </mesh>
              <mesh position={[0, 4.3, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
                <coneGeometry args={[2.6, 1.8, 4]} />
                <meshStandardMaterial color={h.roof} roughness={0.7} />
              </mesh>
              {/* Door */}
              <mesh position={[0, 1.0, 1.52]}>
                <boxGeometry args={[0.9, 2.0, 0.08]} />
                <meshStandardMaterial color={lightingPreset === 'night_glow' ? '#fff176' : '#ffffff'} emissive={lightingPreset === 'night_glow' ? '#ffd54f' : '#000000'} emissiveIntensity={lightingPreset === 'night_glow' ? 1.5 : 0} />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {environment === 'cemetery_night' && (
        <group>
          {[-2.8, -0.8, 1.4, 3.2].map((x, i) => (
            <group key={i} position={[x, 0, -3 - (i % 2)]}>
              <mesh position={[0, 0.7, 0]} castShadow>
                <boxGeometry args={[0.9, 1.4, 0.25]} />
                <meshStandardMaterial color="#37474f" roughness={0.95} />
              </mesh>
            </group>
          ))}
        </group>
      )}

      {environment === 'news_desk' && (
        <group>
          <mesh position={[0, 3.0, -3.5]} receiveShadow>
            <boxGeometry args={[14, 6, 0.3]} />
            <meshStandardMaterial color="#1565c0" roughness={0.5} />
          </mesh>
          <mesh position={[0, 0.65, -0.6]} castShadow receiveShadow>
            <boxGeometry args={[4.8, 1.3, 1.1]} />
            <meshStandardMaterial color="#263238" roughness={0.4} />
          </mesh>
        </group>
      )}
    </>
  );
};
