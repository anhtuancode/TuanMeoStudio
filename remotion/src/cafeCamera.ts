// Targets in the counter's local coordinates, measured from the center of the drawing.
const targets = {
  counter: [0,0,0],
  barista: [.9,.91,-.25],
  sign: [-1.54,.08,.55],
  cup: [1.74,-.45,.55],
  customer: [-1.25,-1.18,2.7],
} as const;

export const cameras = [
  ['wide','counter',182,0,.32],
  ['counter','counter',184,0,.38],
  ['left','counter',184,-.11,.38],
  ['right','counter',184,.11,.38],
  ['face','barista',370,0,.08],
  ['reaction','barista',325,-.14,.09],
  ['medium','barista',245,.11,.18],
  ['offer','sign',350,0,.14],
  ['insert','sign',410,-.12,.12],
  ['cup','cup',630,.1,.3],
  ['top','cup',550,-.14,.48],
  ['shoulder','counter',197,0,.34],
  ['staff','barista',269,.2,.16],
  ['reveal','counter',192,.09,.31],
  ['push','counter',201,-.07,.33],
] as const;

export function cafeCamera(index:number){
  const [name,target,zoom,yaw,pitch]=cameras[index];
  const [x,y,z]=targets[target];
  const headroom=0.5-zoom*(.95*Math.cos(pitch)+.25)/1920;
  if(target==='barista' && headroom<.12)throw new Error('Thiếu khoảng trống trên đầu');
  return {name,target,zoom,yaw,pitch,focus:[x,y,z] as const};
}
