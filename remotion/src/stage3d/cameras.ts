export const cameras=[
  ['Toàn cảnh',0,.96,0,2.22],['Chéo trái',-.28,1.04,0,2.22],
  ['Chéo phải',.28,1.04,0,2.22],['Trung cảnh',.12,1.4,0,2.22],
  ['Qua vai',.42,1.35,.39,2.8],['Cận mặt',.02,2.18,0,3.14],
  ['Đặc tả',.01,3.2,1.07,2.34],['Góc nhìn nhân vật',-.1,1.73,1.29,2.31],
  ['Từ trên xuống',.15,1.14,0,2.18],['Góc thấp',-.15,1.12,0,2.18],
  ['Góc cao',.18,1.16,0,2.02],['Nghiêng',.52,1.14,0,2.22],
  ['Hai người',0,1.04,0,2.26],['Phản ứng',-.12,2.05,0,3.07],
  ['Giới thiệu địa điểm',-.24,.88,0,2.48]
] as const;
export const cameraMoves=['still','dolly_in','dolly_out','pan','tilt','tracking','orbit','push','focus','shake'] as const;
export type Move=typeof cameraMoves[number];

export function cameraPlan(index:number,t:number,move:Move='still',follow=0){
  const [,yaw,zoom,x,y]=cameras[index];
  const result={yaw:Number(yaw),zoom:Number(zoom),x:Number(x),y:Number(y),height:index===8?21:index===9?1.45:index===10?9.5:6.85};
  switch(move){
    case 'dolly_in':result.zoom*=1+.16*t;break;
    case 'dolly_out':result.zoom*=1.16-.16*t;break;
    case 'pan':result.x+=(t-.5)*.55;break;
    case 'tilt':result.y+=(t-.5)*.6;break;
    case 'tracking':result.x+=follow;break;
    case 'orbit':result.yaw+=(t-.5)*.34;break;
    case 'push':result.zoom*=1+.24*t*t;break;
    case 'focus':result.zoom*=1+.06*t;break;
    case 'shake':result.x+=.03*Math.sin(t*37);result.y+=.02*Math.sin(t*45);break;
  }
  return result;
}
