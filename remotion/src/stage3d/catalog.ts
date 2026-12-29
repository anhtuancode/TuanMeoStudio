import {cast,outfits} from './wardrobe';
import {expressions} from './expressions';
import {places} from './locations';
import {vehicles,props} from './props';
import {motions} from './motion';
import {interactions} from './interactions';
import {cameras} from './cameras';
import type {Scene} from './stage';

const movementNames='Đứng yên|Thở|Chớp mắt|Nhìn quanh|Đổi trọng tâm|Gật đầu|Nghiêng đầu|Duỗi người|Đi bộ|Chạy|Nhảy|Đi lùi|Quay người|Đi ngang|Rón rén|Nhảy bước|Dừng|Bước tới|Ngồi xuống|Đứng lên|Cúi|Ngồi xổm|Quỳ|Ngả người|Chỉ tay|Vẫy tay|Khoanh tay|Gãi đầu|Vươn tay|Giơ tay|Nhún vai|Vỗ tay|Giơ ngón cái|Đếm|Giật mình|Lùi lại|Ôm đầu|Thở dài|Cười|Khóc|Ăn mừng|Run|Thư giãn|Suy nghĩ|Đồng ý|Lắc đầu|Giải thích|Lắng nghe|Chào|Tranh luận|Dùng điện thoại|Uống|Cầm|Thả|Gõ phím|Lướt|Trả tiền|Mở|Ăn|Mang đồ'.split('|');
const interactionNames='Uống cà phê|Đặt ly|Mở ví|Trả tiền mặt|Thanh toán thẻ|Quét QR|Lấy điện thoại|Lướt điện thoại|Nghe điện thoại|Gõ máy tính|Nhận hàng|Mở hộp|Mở cửa|Ngồi ghế|Lên xe|Lái ô tô|Đi xe máy|Bắt tay|Trao đồ|Ăn'.split('|');
export const catalog={
  cast:cast.map(p=>p.name),outfits,expressions:expressions.map(e=>e[0]),
  locations:places.map(p=>p[1]),props:props.map(p=>p.name),
  vehicles,motions:movementNames,interactions:interactionNames,cameras:cameras.map(c=>c[0])
};
export type Group=keyof typeof catalog;
export function previewScene(group:Group,index:number,progress:number):Scene{
  const base:Scene={camera:0,actors:[0],location:'living',time:progress};
  switch(group){
    case 'cast':return {...base,actors:[index],directions:[Math.round(progress*7)%8-3]};
    case 'outfits':return {...base,outfits:[index]};
    case 'expressions':return {...base,close:true,acting:[{mood:index,frame:progress*90}]};
    case 'locations':return {...base,location:places[index][0],camera:Math.floor(progress*3)};
    case 'props':return {...base,actors:[],props:[{id:index}]};
    case 'vehicles':return {...base,actors:[],location:'street',vehicle:index};
    case 'motions':return {...base,actions:[{motion:motions[index],progress}]};
    case 'interactions':{
      const interaction=interactions[index];
      const pair=['delivery','handover','cash','handshake'].includes(interaction);
      const actors=pair?[0,1]:[0];
      return {...base,actors,camera:pair?12:3,actions:actors.map(()=>({interaction,progress}))};
    }
    case 'cameras':return {...base,camera:index,actors:index===4||index===12?[0,1]:[0]};
  }
}
