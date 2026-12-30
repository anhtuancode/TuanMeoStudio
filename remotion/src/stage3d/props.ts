import {painter,cream,ink} from './cast';

const groups=[
  ['Điện thoại','Laptop','Máy tính bảng','Tai nghe','Máy ảnh','Chuột','Bàn phím','Sạc','Pin dự phòng','USB','Loa','Màn hình'],
  ['Ví','Tiền mặt','Thẻ','Hóa đơn','Bảng QR','Sổ tiết kiệm','Thẻ ngân hàng','Vé','Phiếu giảm giá','Tờ khai','Séc','Thẻ khách hàng'],
  ['Ly cà phê','Chai nước','Bánh mì','Bánh ngọt','Bát phở','Ly trà','Lon nước','Cốc sứ','Đĩa cơm','Táo','Nước ép','Hộp sữa','Kem','Trà sữa','Tách trà'],
  ['Túi hàng','Hộp hàng','Giỏ hàng','Túi giấy','Túi vải','Gói quà','Hộp giày','Thùng hàng','Túi thực phẩm','Hộp quà','Túi siêu thị','Túi cói'],
  ['Bút','Giấy','Tài liệu','Máy in','Sổ tay','Hồ sơ','Bảng biểu','Lịch','Bìa kẹp','Báo cáo','Bảng tên','Sách'],
  ['Gối','Điều khiển','Cốc','Truyện','Đồng hồ báo thức','Đèn ngủ','Chậu cây','Khung ảnh','Hộp khăn giấy','Lọ hoa','Chăn','Tạp chí','Nến','Bình nước','Hộp thuốc'],
  ['Đồng hồ','Ba lô','Kính','Mũ','Khăn','Dây đeo','Túi xách','Vòng tay','Khẩu trang','Túi đeo chéo'],
  ['Chìa khóa','Vô lăng','Mũ bảo hiểm','Vé xe','Thẻ gửi xe','Bản đồ','Biển báo','Biển số','Vé máy bay','Hộ chiếu','Vé tàu','Giấy phép lái xe']
];
export const props=groups.flatMap((group,category)=>group.map((name,index)=>({name,category,index})));
export const vehicles=['Xe tay ga','Xe máy số','Xe đạp','Sedan','SUV','Taxi','Xe buýt','Xe giao hàng'];
export const propStates=['initial','open','used','empty','paid','alert','active'] as const;
export type PropState=typeof propStates[number];
export type Prop={id:number;state?:PropState;label?:string;opening?:number};

export function drawProp(c:CanvasRenderingContext2D,{id,state='initial',label,opening}:Prop){
  const {category,index:i,name}=props[id];
  const {path,box,oval}=painter(c);
  const color=['#ef8a39','#44a392','#edcc8e','#e8705e','#8098bf','#c095c6'][i%6];
  const active=state!=='initial';
  const text=(s:string,y:number,size=19,fill=ink)=>{
    c.fillStyle=fill;
    c.textAlign='center';
    c.font='bold '+size+'px Arial';
    c.fillText(s,0,y,145);
  };
  const card=(w:number,h:number,fill=color)=>{
    box(-w/2,-h/2,w,h,fill,8);
    box(-w/2+9,-h/2+10,w-18,12,cream,3,0);
    for(let j=0;j<3;j++)box(-w/2+10,-h/2+32+12*j,(w-20)*(1-.16*j),5,ink,1,0);
  };
  if(category===0){
    if(i===0||i===2||i===8){
      const w=i===2?122:82;
      box(-w/2,-74,w,148,'#283749',12);
      box(-w/2+7,-64,w-14,124,active?'#d3f1ec':'#405169',7,0);
      box(-13,-69,26,4,cream,2,0);
      if(i===8){box(-22,16,44,11,cream);text('⚡',0,32,cream);}
      if(active){
        oval(0,-28,16,16,state==='alert'?'#e75943':'#369978',0);
        text(state==='alert'?'!':'✓',-22,19,cream);
        text(label??(state==='paid'?'Đã trả':'Tin mới'),7,14);
        box(-26,20,52,15,'#3d857b',4,0);
      }
    }else if(i===1||i===11){
      c.save();
      if(opening!==undefined){c.translate(0,44);c.scale(1,.08+.92*opening);c.translate(0,-44);}
      box(-78,-58,156,102,ink,7);
      box(-68,-48,136,80,active?'#83c8ce':'#48607b',3,0);
      c.restore();
      if(i===1)path('M-76 45L-92 64H92L76 45Z','#b3c3d3');
      else{box(-11,44,22,27,ink);box(-44,69,88,7,ink);}
    }else if(i===3){
      path('M-53 23Q-62 -93 0 -70Q63 -93 53 23','',13);
      for(const x of [-53,53])box(x-19,-7,38,69,color,14);
    }else if(i===4){
      box(-73,-41,146,90,color);
      box(-54,-58,35,19,ink);
      oval(0,6,37,37,ink);oval(0,6,25,25,'#71a2bd');oval(9,-2,9,10,cream,0);
    }else if(i===5){
      oval(0,0,47,70,'#d9e2ec');path('M0 -67V-14M-43 -13H43');box(-5,-42,10,21,ink);
    }else if(i===6){
      box(-87,-40,174,82,'#527283');
      for(let y=0;y<4;y++)for(let x=0;x<9;x++)box(-78+x*18,-32+y*18,14,14,cream,2,0);
    }else if(i===10){
      box(-46,-76,92,152,'#394967',12);
      for(const y of [-30,36]){oval(0,y,31,31,'#586e8c');oval(0,y,18,18,ink);}
    }else{
      box(-32,-45,64,99,color,10);
      box(-20,-72,40,27,'#b9c1cf');
      if(i===7)path('M0 58Q32 77 59 59','',6);
      else text('USB',8,16);
    }
  }else if(category===1){
    if(i===0){
      box(-72,-45,144,93,'#995337',11);
      if(state==='open'&&label==='Hóa đơn'){
        box(-44,-112,88,84,cream,4);
        text('Hóa đơn',-88,16);
        for(const y of [-74,-60,-46])path('M-31 '+y+'H31','',3,'#777');
      }else if(state==='open')box(-63,-75,126,51,'#abdfbd');
      if(state==='empty'){
        box(-72,-79,144,43,'#ac6241');
        box(-58,-67,116,31,'#472e2c');
      }
      box(-65,-30,130,69,'#c47b47');
      box(22,-9,53,24,'#824f3b');
      oval(50,3,5,5,cream,0);
    }else if(i===4){
      box(-67,-70,134,146,cream);
      for(let y=0;y<11;y++)for(let x=0;x<11;x++){
        const a=x>7?10-x:x,b=y>7?10-y:y;
        if((a<3&&b<3&&(a===0||b===0||a===2||b===2))||(x*y+x+y*3)%5<2)
          box(x*10-55,y*10-59,10,10,ink,0,0);
      }
      text('QR',67,13);
    }else if(i===1){
      box(-79,-36,158,72,'#84c99e');oval(0,0,28,28,'#e8f8c7');text(label??'₫',7,26);
      box(-70,-24,31,14,cream);box(37,7,31,14,cream);
    }else{
      card(i===3?85:155,i===3?149:96,i===3?cream:color);
      text(label??name,30,15);
    }
  }else if(category===2){
    if([0,5,7,9,10,13,14].includes(i)){
      if(i===9){
        oval(-23,6,39,44,'#e65540');oval(23,6,39,44,'#e65540');
        path('M0 -28L7 -60','',7);oval(26,-53,21,11,'#388456');
      }else{
        if(i===7||i===14)oval(55,10,24,27,cream,9);
        path('M-49 -47L-33 61Q0 74 33 61L49 -47Z',i===0?cream:color);
        box(-41,-10,82,28,'#327a66',4,0);
        oval(0,-47,49,13,cream);
        oval(0,-47,40,8,state==='empty'?'#ecd6ab':i===0?'#6f3827':'#f78837',0);
        if(i===13||i===10)path('M11 -48L31 -84','',6,'#eb5342');
        if(state==='used')oval(0,-47,21,5,'#ecd6ab',0);
      }
    }else if([1,6,11].includes(i)){
      box(-35,-53,70,123,i===1?'#b6dfe3':color,13);
      box(-23,-70,46,19,ink);
      box(-35,-15,70,42,cream);text(i===1?'H₂O':i===6?'SODA':'SỮA',13,16);
    }else if(i===12){
      path('M-43 -5H43L0 78Z','#c78239');oval(0,-29,48,43,'#fdafc1');
    }else if(i===2){
      oval(0,0,82,32,'#db903d');
      for(let x=-45;x<=45;x+=30)path('M'+x+' -23l-13 28','',6,cream);
    }else if(i===3){
      path('M-55 -14L-33 65H33L55 -14Z','#ffb476');
      oval(0,-18,58,24,'#f29abc');
      oval(0,-53,13,14,'#e95340');
    }else{
      oval(0,32,80,22,cream);
      oval(0,7,65,31,color);
      for(let j=0;j<4;j++)oval(-39+j*25,-4,14,10,j%2?'#6b9c4d':'#f4d7a1');
      if(i===4)path('M-62 9Q-29 96 62 9Z','#ebf5fc');
    }
  }else if(category===3){
    if([0,2,3,4,8,10,11].includes(i)){
      path('M-36 -32Q-37 -84 0 -75Q40 -83 36 -32','',8);
      path('M-66 -33H66L54 64H-54Z',color);
      if(i===2)for(let j=-40;j<=40;j+=20)box(j,-15,8,51,cream,2,0);
      else text(name,25,15);
    }else{
      box(-68,-41,136,105,'#cb8b4d');
      path('M-68 -41L-29 -70H69L67 -41Z','#efb875');
      if(active)path('M-68 -41L-83 -79L-6 -72L0 -41L10 -81L83 -64L68 -41Z','#ffcb86');
      else box(-11,-42,22,106,'#ffdf8b');
      if(i===5||i===9)box(-67,-8,134,21,'#cf584c');
      box(21,26,32,23,cream);
      if(i===6)box(-69,-44,139,23,'#a64f36');
      if(i===7)path('M-50 36V3M-38 36V3M-25 36V3','',5);
      if(i===5)for(const x of [-19,19])oval(x,-53,18,14,'#d95751');
    }
  }else if(category===4&&[4,5,6,7,8,9,10,11].includes(i)){
    if(i===6||i===9){
      box(-74,-59,147,118,cream);
      for(let x=0;x<4;x++)box(-53+27*x,39-x*19,18,9+x*19,color,0,1);
      path('M-66 48H60','',3);
      if(i===9)path('M-44 9L-17 -8L5 3L51 -41','',5,'#bb433f');
    }else if(i===7){
      box(-65,-60,130,120,cream);box(-65,-60,130,35,'#d55249');
      text('25',37,58);
    }else if(i===10){
      box(-70,-33,140,66,color);text('NAM',9,28);
    }else{
      box(-54,-67,108,135,color);
      box(-41,-68,10,136,ink);
      if(i===5)box(-50,-78,50,23,color);
      if(i===8)box(-24,-76,48,26,ink);
      if(i===4)for(let j=-55;j<60;j+=20)oval(-55,j,7,5,cream);
      if(i===11)box(-21,-34,55,48,cream);
    }
  }else if(category===4&&i===0){
    c.rotate(.66);box(-11,-69,22,122,color);path('M-11 53L0 79L11 53Z',cream);
  }else if(category===4&&i===3){
    box(-72,-39,144,83,'#8da4b9');card(78,72,cream);box(-54,16,108,58,cream);
  }else if(category===5&&i===1){
    box(-33,-76,66,152,ink,15);
    oval(0,-53,11,11,'#e6564d',0);
    for(let j=0;j<5;j++)for(let k=-1;k<=1;k++)oval(k*17,-23+j*19,6,6,cream,0);
  }else if(category===5&&i===2){
    oval(47,3,28,30,cream,9);box(-60,-54,106,106,'#6fbdb5',18);oval(-7,-50,52,14,cream);
  }else if(category===5&&i===5){
    box(-9,-22,18,84,ink);oval(0,68,39,9,color);
    path('M-33 -76H33L65 -8H-65Z','#fdb347');
  }else if(category===5&&i===7){
    box(-75,-52,150,104,'#b8753b');box(-62,-40,125,80,'#acdbeb');
    path('M-62 39L-21 -25L17 14L47 -5L61 39Z','#55857a',0);
  }else if(category===5&&i===8){
    box(-73,-15,146,76,color);
    path('M-40 -16L-18 -72L39 -45L23 -17Z',cream);
  }else if(category===5&&i===9){
    path('M-30 -35H30L48 62Q0 73 -48 62Z','#70b1ce');
    for(const x of [-28,0,28]){path('M0 -30L'+x+' -60','',4,'#4f874e');oval(x,-60,14,15,'#fb876d');}
  }else if(category===5&&i===12){
    box(-38,-32,76,101,cream);path('M0 -79Q-36 -34 0 -39Q26 -36 0 -79Z','#fca83e');
  }else if(category===5&&i===13){
    box(-41,-53,82,122,color,17);box(-29,-74,58,22,ink);box(-42,30,84,15,cream);
  }else if(category===5&&[0,10].includes(i)){
    box(-75,-53,150,106,color,25);box(-57,-37,114,74,'#ffffff55',21);
    if(i===10)for(const x of [-41,0,41])path('M'+x+' -51V50','',9,cream);
  }else if(category===5&&i===4||category===6&&i===0){
    oval(0,0,63,63,color);oval(0,0,52,52,cream);path('M0 -33V0L32 17','',7);
  }else if(category===5&&i===6){
    box(-39,8,78,57,'#de905c');for(let j=-2;j<=2;j++)oval(j*21,-21,16,38,'#429c72');
  }else if(category===6&&[4,5,7,8].includes(i)){
    if(i===8){
      for(const x of [-55,55])oval(x,0,29,28,cream);
      box(-59,-38,118,75,'#a5d9e3',12);
      for(const y of [-16,0,16])path('M-48 '+y+'H48','',3,cream);
    }else if(i===7){
      oval(0,0,58,58,color,13);oval(0,0,46,46,cream);
    }else if(i===5)path('M-46 -66L-14 -61L12 68H-12Z M46 -66L16 -62L-12 68H12Z',color);
    else{
      path('M-65 -30L35 -60L67 -23L-25 1L-12 69H-53Z',color);
      path('M-39 9L-30 62','',5,cream);
    }
  }else if(category===6&&i===2){
    for(const x of [-40,40])oval(x,0,31,31,'#a9d6ef');path('M-9 0H9');
  }else if(category===6&&i===3||category===7&&i===2){
    path('M-72 30Q-78 -70 0 -70Q76 -67 70 30Z',color);
    box(-79,22,156,13,ink);
    if(category===7)path('M-72 -6H72L56 23H-35Z','#bbd3dd');
  }else if(category===6&&[1,6,9].includes(i)){
    box(-54,-51,108,121,color,20);box(-43,2,86,52,cream,12);path('M-29 -49Q0 -90 29 -49');
  }else if(category===7&&[5,6,7,9].includes(i)){
    if(i===5){
      path('M-72 -55L-23 -33L23 -53L72 -34V57L23 40L-23 62L-72 41Z','#acd8ac');
      path('M-61 -37L-22 2L24 -15L53 26','',8,cream);
    }else if(i===6){
      oval(0,0,61,61,'#d74839');oval(0,0,48,48,cream,0);text('60',15,42);
    }else if(i===7){
      box(-82,-31,164,63,cream);text('51A  234',9,23);
    }else{
      box(-57,-73,114,146,'#883537');oval(0,-3,26,26,'#f0b663');text('PASSPORT',46,14,cream);
    }
  }else if(category===7&&i===0){
    oval(0,-40,29,29,'#f1b740');oval(0,-40,12,12,cream);box(-8,-12,16,80,'#a9bbbd');box(5,39,18,12,ink);
  }else if(category===7&&i===1){
    oval(0,0,72,72,ink);oval(0,0,55,55,cream);path('M-55 0H55M0 0V53','',12);oval(0,0,20,20,ink);
  }else{
    card(i%2?104:141,i%2?146:105,category===4?cream:color);
    text(name,35,16);
  }
}
