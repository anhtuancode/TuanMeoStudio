import {cameras} from './cafeCamera';

export type Scene = {
  action:'hook'|'react'|'walk'|'offer'|'pay'|'receive'|'drink'|'finish';
  frames:number;
  camera?:number;
};
export const cafeStory:Scene[]=[
  {action:'hook',frames:46},
  {action:'react',frames:44},
  {action:'walk',frames:61},
  {action:'offer',frames:25,camera:1},
  {action:'offer',frames:28,camera:7},
  {action:'pay',frames:33},
  {action:'receive',frames:29},
  {action:'drink',frames:69},
  {action:'finish',frames:33},
  {action:'finish',frames:63},
  {action:'finish',frames:56},
];

export function checkStory(shots:Scene[]){
  let paid=false,received=false,drank=false;
  let total=0;
  for(const shot of shots){
    if(!Number.isInteger(shot.frames)||shot.frames<=0)throw Error('Số khung không hợp lệ');
    total+=shot.frames;
    switch(shot.action){
      case 'hook':case 'react':case 'walk':break;
      case 'offer':
        if(!cameras[shot.camera??-1])throw Error('Thiếu góc máy');
        break;
      case 'pay':
        if(paid)throw Error('Đã thanh toán');
        paid=true;
        break;
      case 'receive':
        if(!paid||received)throw Error('Sai thứ tự nhận khay');
        received=true;
        break;
      case 'drink':
        if(!received||drank)throw Error('Không còn ly để uống');
        drank=true;
        break;
      case 'finish':
        if(!drank)throw Error('Chưa uống');
        break;
      default:throw Error('Hành động không hợp lệ');
    }
  }
  if(!drank)throw Error('Thiếu cảnh uống');
  return total;
}

export function shotAt(frame:number,shots:Scene[]){
  let start=0;
  let finishStart=-1;
  for(const shot of shots){
    if(shot.action==='finish'&&finishStart===-1)finishStart=start;
    if(frame<start+shot.frames)return {shot,local:frame-start,finishFrame:frame-finishStart};
    start+=shot.frames;
  }
  throw Error('Vượt thời lượng');
}
