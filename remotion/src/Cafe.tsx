import React, {useMemo} from 'react';
import {useCurrentFrame, useVideoConfig, interpolate} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';

type Point = [number, number, number];
const views: Record<string, [Point, Point]> = {
  wide: [[0, 2.7, 5.9], [0, 1.24, 0]],
  checkout: [[-1.15, 2.55, 4.3], [-.18, 1.42, -.12]],
  side: [[2.7, 2.15, 4.3], [-.16, 1.44, -.72]],
  shoulder: [[-1.15, 2.75, -1.95], [.08, 1.17, .45]],
  detail: [[.25, 2.65, 2.65], [.12, 1.28, .36]],
  front: [[0, 1.95, 2.75], [0, 1.78, -.3]],
  window: [[-2.4, 2.1, 4.7], [.34, 1.47, -.55]],
};
export type CafeShot = {
  frames: number;
  view?: string;
  action: 'offer'|'pay'|'drink'|'react'|'show'|'think';
  count: number;
  label?: string;
  empty?: boolean;
};
export type CafeProps = {shots: CafeShot[]; accent: string; light: string};
const ink = '#172432';
const cream = '#fff6df';
const wood = '#b9673b';
const green = '#157d70';
const cup: Point = [.08, .94, .32];

export function cafeDuration(shots: CafeShot[]) {
  if (!shots.length || shots.some(s => !['offer','pay','drink','react','show','think'].includes(s.action)
      || !Number.isInteger(s.frames) || s.frames < 1 ||
      !Number.isInteger(s.count) || s.count < 1 || s.count > 3 || (s.view && !Object.hasOwn(views, s.view)))) {
    throw new Error('Góc quay hoặc số ly không hợp lệ.');
  }
  return shots.reduce((sum, shot) => sum + shot.frames, 0);
}

function Box({p, size, color}: {p: Point; size: Point; color: string}) {
  return <mesh position={p} castShadow receiveShadow>
    <boxGeometry args={size}/><meshToonMaterial color={color}/>
  </mesh>;
}

function Ball({p, r, color}: {p: Point; r: number; color: string}) {
  return <mesh position={p} castShadow>
    <sphereGeometry args={[r, 24, 16]}/><meshToonMaterial color={color}/>
  </mesh>;
}

function Rod({a, b, r, color = ink}: {a: Point; b: Point; r: number; color?: string}) {
  const v = new THREE.Vector3(...a);
  const end = new THREE.Vector3(...b);
  const direction = end.clone().sub(v);
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.clone().normalize());
  return <mesh position={v.lerp(end, .5)} quaternion={q} castShadow>
    <cylinderGeometry args={[r, r, direction.length(), 12]}/><meshToonMaterial color={color}/>
  </mesh>;
}

function Cafe() {
  return <>
    <Box p={[0,-.08,0]} size={[9,.16,10]} color="#d79759"/>
    <Box p={[0,2,-2.8]} size={[9,4,.12]} color="#ffdb9c"/>
    <Box p={[3,2,0]} size={[.1,4,7]} color="#d3b493"/>
    <Box p={[-3,2,0]} size={[.1,4,7]} color="#e5bc89"/>
    <Box p={[-1.35,1.95,-2.68]} size={[2.6,2.4,.1]} color="#74cbd2"/>
    {[-2.65,-1.35,-.05].map(x => <Box key={x} p={[x,1.95,-2.59]} size={[.09,2.5,.1]} color={ink}/>)}
    <Box p={[-1.35,1.9,-2.59]} size={[2.64,.09,.09]} color={ink}/>
    <Box p={[2.03,1.1,-2.65]} size={[1.14,2.2,.2]} color={wood}/>
    <Ball p={[1.65,1.1,-2.46]} r={.06} color="#ffc652"/>
    {[1.6,2.28].map(y => <group key={y}>
      <Box p={[.77,y,-2.46]} size={[1.4,.08,.42]} color={wood}/>
      {[0,1,2,3].map(i => <Box key={i} p={[.32+i*.3,y+.22,-2.46]} size={[.2,.39,.21]}
        color={['#da5b35',green,cream,'#f59822'][i]}/>)}
    </group>)}
    {[-1.2,1.2].map(x => <group key={x}>
      <Rod a={[x,4,-.7]} b={[x,2.96,-.7]} r={.015}/>
      <mesh position={[x,2.84,-.7]}><cylinderGeometry args={[.09,.32,.26,24]}/><meshToonMaterial color="#f68c23"/></mesh>
      <Ball p={[x,2.69,-.7]} r={.11} color="#ffde76"/>
    </group>)}
    <Box p={[0,.88,.43]} size={[2.8,.12,1.1]} color={wood}/>
    <Box p={[0,.41,.52]} size={[2.62,.82,.75]} color="#81472d"/>
    <Box p={[0,.74,.93]} size={[2.7,.08,.09]} color="#f49e54"/>
    <Box p={[-1.9,.5,-1]} size={[.65,.1,.65]} color={wood}/>
    <Box p={[-1.9,.9,-1.3]} size={[.65,.8,.08]} color={wood}/>
    <Rod a={[-1.9,0,-1]} b={[-1.9,.5,-1]} r={.08}/>
  </>;
}

function Coffee({p, empty, tilt = 0}: {p: Point; empty: boolean; tilt?: number}) {
  return <group position={p} rotation={[-tilt,0,0]}>
    <mesh position={[0,.2,0]} castShadow><cylinderGeometry args={[.17,.12,.4,32]}/><meshToonMaterial color={cream}/></mesh>
    <mesh position={[0,.18,0]}><cylinderGeometry args={[.153,.142,.13,32]}/><meshToonMaterial color={green}/></mesh>
    <mesh position={[0,.405,0]}><cylinderGeometry args={[.148,.148,.01,32]}/><meshToonMaterial color={empty ? '#efc591' : '#562619'}/></mesh>
    <mesh position={[0,.4,0]} rotation={[Math.PI/2,0,0]}><torusGeometry args={[.16,.015,8,32]}/><meshToonMaterial color={cream}/></mesh>
  </group>;
}

function Sign({text}: {text: string}) {
  const map = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 768;
    canvas.height = 256;
    const ctx = canvas.getContext('2d')!;
    ctx.fillStyle = cream;
    ctx.fillRect(0,0,768,256);
    ctx.fillStyle = ink;
    ctx.font = 'bold 100px Arial';
    ctx.textAlign = 'center';
    ctx.fillText(text,384,164,710);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  }, [text]);
  React.useEffect(() => () => map.dispose(), [map]);
  return <mesh position={[0,2.6,-1.34]}><planeGeometry args={[1.58,.54]}/><meshBasicMaterial map={map}/></mesh>;
}

function Checkout({phone, paid}: {phone: Point; paid: boolean}) {
  return <>
    <Box p={[-.56,1.01,.39]} size={[.36,.14,.4]} color={ink}/>
    <Box p={[-.56,1.14,.52]} size={[.35,.25,.1]} color={ink}/>
    <Box p={[-.56,1.15,.575]} size={[.3,.19,.015]} color={paid ? '#13bc75' : '#70cfe9'}/>
    {paid && <>
      <Rod a={[-.66,1.15,.59]} b={[-.59,1.1,.59]} r={.016} color={cream}/>
      <Rod a={[-.59,1.1,.59]} b={[-.46,1.21,.59]} r={.016} color={cream}/>
    </>}
    <group position={phone} rotation={[-.17,0,-.15]}>
      <Box p={[0,0,0]} size={[.195,.34,.04]} color={ink}/>
      <Box p={[0,0,.022]} size={[.16,.29,.01]} color="#93dbe9"/>
      <Box p={[0,.088,.03]} size={[.1,.035,.01]} color={green}/>
      <Ball p={[-.07,-.055,.045]} r={.033} color={cream}/>
    </group>
  </>;
}

function Stage({shot, progress, accent, light}: {shot: CafeShot; progress: number; accent: string; light: string}) {
  const {camera} = useThree();
  const frame = useCurrentFrame();
  const view = shot.view ?? ({offer:'wide',pay:'detail',drink:'side',react:'front',think:'front',show:'wide'}[shot.action]);
  const [eye,target] = views[view];
  camera.position.set(...eye);
  camera.position.lerp(new THREE.Vector3(...target), .08*progress);
  camera.lookAt(...target);
  const smooth = (start: number, end: number) => THREE.MathUtils.smoothstep(progress,start,end);
  const drinking = shot.action === 'drink';
  const paying = shot.action === 'pay';
  const surprised = shot.action === 'react';
  const thinking = shot.action === 'think';
  const lift = drinking ? smooth(.14,.39) * (1-smooth(.55,.8)) : 0;
  const reach = drinking ? smooth(0,.14) * (1-smooth(.8,1)) : 0;
  const tilt = drinking ? .58 * smooth(.32,.48) * (1-smooth(.51,.68)) : 0;
  const tap = paying ? smooth(.06,.43) * (1-smooth(.59,.94)) : 0;
  const phone = new THREE.Vector3(-.39,1.38,-.02).lerp(new THREE.Vector3(-.56,1.34,.29),tap);
  const pulse = Math.sin(Math.PI * progress);
  const breath = .017 * Math.sin(frame / 9);
  const reaction = surprised ? smooth(0,.23) * (1-.26*smooth(.5,1)) : 0;
  const lookDown = drinking ? .13 * (1-lift) : paying ? .19 * tap : thinking ? .12*pulse : .07*pulse;
  const headX = drinking ? .04*lift : paying ? -.11*tap : .045*Math.sin(frame/12);
  const headY = 1.74 + breath + .095*reaction + .045*lift;
  const nod = lookDown - .15*lift;
  const yaw = paying ? -.28*tap : drinking ? -.2*smooth(.8,1) : .16*Math.sin(frame/14);
  const lean = thinking ? -.16*pulse : .07*Math.sin(frame/11);
  const blink = 1 - .94 * Math.max(0,1-Math.abs(frame % 81 - 37)/3);
  const eyes = (1-.8*lift)*blink;
  const gaze = .032*Math.sin(frame/10) - .04*tap;
  const smile = shot.action === 'offer' || shot.action === 'show';
  const lip = new THREE.Vector3(0,-.16,.4).applyEuler(new THREE.Euler(nod,yaw,lean))
    .add(new THREE.Vector3(headX,headY,-.38));
  const rim = new THREE.Vector3(0,.4,-.16).applyAxisAngle(new THREE.Vector3(1,0,0),-tilt);
  const pos = new THREE.Vector3(...cup).lerp(lip.sub(rim),lift);
  const grip = new THREE.Vector3(.15,.18,0).applyAxisAngle(new THREE.Vector3(1,0,0),-tilt).add(pos);
  const gesture = surprised ? reaction : shot.action === 'offer' ? .72*pulse : .28*pulse;
  const hand: Point = new THREE.Vector3(.42+.1*gesture,1.07+.49*gesture,.03).lerp(grip,reach).toArray();
  return <>
    <color attach="background" args={['#fbd991']}/>
    <hemisphereLight intensity={1.65} color="#fff6de" groundColor="#cfb19a"/>
    <directionalLight intensity={2.1} color={light} position={[-3,5,3]} castShadow shadow-mapSize={[1024,1024]}/>
    <Cafe/>
    {paying && <Checkout phone={phone.toArray()} paid={progress > .48}/>}
    {shot.label && view !== 'shoulder' && <Sign text={shot.label}/>}
    <group position={[0,0,-.38]}>
      {[-1,1].map(k => <Rod key={k} a={[k*.1,.05,0]} b={[k*.1,.8,0]} r={.035}/>)}
      <mesh position={[headX*.4,1.04+breath,0]} rotation={[0,0,-headX*.35]} castShadow><cylinderGeometry args={[.19,.235,.58,24]}/><meshToonMaterial color={accent}/></mesh>
      <group position={[headX,headY,0]} rotation={[nod,yaw,lean]}>
      <Ball p={[0,0,0]} r={.41} color={cream}/>
      {[-1,1].map(k => <group key={k}>
        <mesh position={[k*.16,.03,.43]}><torusGeometry args={[.13,.017,8,24]}/><meshBasicMaterial color={ink}/></mesh>
        <mesh position={[k*.16+gaze,.03-.028*lookDown/.19,.429]} scale={[1,eyes,1]}>
          <sphereGeometry args={[.034+.015*reaction,16,12]}/><meshBasicMaterial color={ink}/>
        </mesh>
        <Rod a={[k*.07,.208+.04*reaction,.4]} b={[k*.25,.18+.08*reaction+.035*pulse,.34]} r={.014}/>
      </group>)}
      <Rod a={[-.04,.03,.43]} b={[.04,.03,.43]} r={.017}/>
      {smile ? <mesh position={[0,-.13,.398]} rotation={[0,0,Math.PI]}>
        <torusGeometry args={[.07,.012,8,20,Math.PI]}/><meshBasicMaterial color={ink}/>
      </mesh> : <mesh position={[0,-.16,.392]} scale={[1,.33+.9*reaction+.15*pulse,1]}>
        <sphereGeometry args={[.063,16,12]}/><meshBasicMaterial color={ink}/>
      </mesh>}
      </group>
    </group>
    {[-1,1].map(k => {
      const end: Point = k === 1 ? hand : paying ? [phone.x-.1,phone.y-.055,phone.z+.02] :
        thinking ? [-.29,1.52+.09*pulse,-.04] : [-.44-.13*gesture,1.07+.66*gesture,.08];
      const elbow: Point = [k*.34+headX*.4,1.02+.13*lift+.18*gesture,(end[2]-.38)/2];
      return <group key={k}>
        <Rod a={[k*.16+headX*.4,1.23+breath,-.38]} b={elbow} r={.045} color={accent}/>
        <Rod a={elbow} b={end} r={.033}/>
        <Ball p={end} r={.07} color={cream}/>
      </group>;
    })}
    <Coffee p={pos.toArray()} tilt={tilt} empty={!!shot.empty || (drinking && progress > .51)}/>
    {shot.count > 1 && <Coffee p={[-.41,.94,.4]} empty={false}/>}
    {shot.count > 2 && <Coffee p={[.56,.94,.4]} empty={false}/>}
  </>;
}

export const CafeShort: React.FC<CafeProps> = ({shots, accent, light}) => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  let offset = 0;
  const shot = shots.find(s => {
    if (frame < offset + s.frames) return true;
    offset += s.frames;
    return false;
  });
  if (!shot) throw new Error('Thiếu góc máy.');
  return <ThreeCanvas width={width} height={height} shadows camera={{fov: 42,near:.05,far:30}}>
    <Stage shot={shot} progress={(frame-offset)/Math.max(1,shot.frames-1)} accent={accent} light={light}/>
  </ThreeCanvas>;
};
