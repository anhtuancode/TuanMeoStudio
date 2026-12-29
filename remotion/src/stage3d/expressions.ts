export const expressions=[
  ['Bình thản',0,1,0,0],['Tập trung',-5,.65,-1,-1],['Thư giãn',2,.65,1,0],
  ['Mỉm cười',4,1,1,0],['Cười lớn',7,.1,2,0],['Phấn khích',12,1.24,2,0],
  ['Thất vọng',-2,.7,-2,1],['Buồn',3,.8,-2,1],['Tiếc nuối',2,.45,-1,1],
  ['Bất ngờ',10,1.24,3,0],['Sốc',14,1.55,4,0],['Há hốc',8,1.4,5,0],
  ['Căng thẳng',-6,1.2,-3,1],['Sợ hãi',9,1.55,-3,1],['Hoang mang',6,1.1,3,1],
  ['Khó chịu',-7,.65,-1,-1],['Cáu gắt',-10,.8,-3,-1],['Tức tối',-11,1.05,-4,-1],
  ['Phân vân',4,.85,-1,1],['Nghi ngờ',-3,.55,0,-1],['Tính toán',-4,.72,1,-1],
  ['Buồn ngủ',-1,.22,3,0],['Kiệt sức',-5,.15,-2,1],['Chán nản',-4,.5,0,1],
  ['Cười gượng',3,.75,2,1],['Ngượng ngùng',4,.7,1,1],['Đắc ý',-2,.6,1,-1],
  ['Chợt hiểu',10,1.15,1,0],['Tỉnh ngộ',5,1.1,0,0],['Thở phào',3,.1,3,0]
] as const;
export type Acting={mood?:number; nextMood?:number; mix?:number; gaze?:number; voice?:number; frame?:number};
export function expression({mood=3,nextMood=mood,mix=0,gaze=0,voice=0,frame=0}:Acting){
  const a=expressions[mood],b=expressions[nextMood];
  const t=mix*mix*(3-2*mix);
  const blend=(x:number,y:number)=>x+(y-x)*t;
  const blink=Math.max(0,1-Math.abs(frame%97-55)/3);
  return {
    brows:blend(a[1],b[1]),eye:blend(a[2],b[2])*(1-blink),mouth:blend(a[3],b[3]),
    tilt:blend(a[4],b[4]),gaze,voice,frame,
    asymmetry:blend([14,18,19,24,26].includes(mood)?1:0,[14,18,19,24,26].includes(nextMood)?1:0),
    down:blend([6,7,8,21,22,23,25].includes(mood)?1:0,[6,7,8,21,22,23,25].includes(nextMood)?1:0)
  };
}
