export const outfits=[
  'Áo hoodie','Tạp dề','Sơ mi','Vest','Áo len','Đồng phục','Áo khoác','Áo polo',
  'Áo thun','Áo mưa','Áo cổ lọ','Áo gió','Áo nỉ','Áo dài','Áo dệt kim','Áo kẻ',
  'Áo y tế','Áo thể thao','Áo công sở','Áo denim','Áo hai túi','Áo phản quang','Áo bếp','Áo họa tiết','Áo ghi lê'
];
export const hairStyles=[
  'Trọc','Mũ lưỡi trai','Rẽ ngôi','Tóc bob','Mái chéo','Tóc dài','Tóc xoăn','Tóc bạc',
  'Tóc búi','Mái ngang','Mũ giao hàng','Tóc vuốt','Mũ bảo hiểm','Tóc gợn','Tóc tém','Mũ len',
  'Tóc ngắn','Tóc đuôi ngựa','Tóc tết','Mái thưa'
];
export const complexions=['#fff4da','#ffdfb6','#edb996','#c78663','#a96648','#f5cd9f','#b97958','#e3a77c'];
export const accessories=['Huy hiệu','Nơ','Bút','Khăn','Đồng hồ','Kẹp áo','Bảng tên','Cà vạt','Dây đeo','Nút áo','Cúc vàng','Thẻ nhân viên','Dây kéo','Khuy bạc','Vòng cổ','Bông tai','Nút hoa','Ngôi sao','Túi ngực','Logo'];
export const cast=[
  ['Que Cam','#fa802a',0,0,1,0],
  ['Nhân viên quán','#238578',1,1,0,0],
  ['Nam văn phòng','#3978bf',2,2,2,1],
  ['Nữ văn phòng','#a74e6f',3,18,0,1],
  ['Sinh viên nam','#477c86',4,12,0,2],
  ['Sinh viên nữ','#d5604a',5,8,3,0],
  ['Chú Hùng','#77843b',6,7,0,3],
  ['Cô Mai','#8e4988',8,14,4,2],
  ['Bà Lan','#347580',7,10,5,1],
  ['Nhân viên bán hàng','#c44038',9,5,0,1],
  ['Shipper','#138463',10,21,0,2],
  ['Giám đốc','#414663',11,3,1,0],
  ['Tài xế','#406787',12,11,0,3],
  ['Doanh nhân','#794454',13,24,2,2],
  ['Khách hàng','#ea9042',14,19,0,1],
  ['Người đi đường','#507050',15,15,0,0]
].map(([name,shirt,hair,outfit,glasses,skin],id)=>({
  name:String(name),shirt:String(shirt),hair:Number(hair),outfit:Number(outfit),
  glasses:Number(glasses),skin:Number(skin),face:id%6,eyes:id%8,build:id%6,
  pants:id%10,shoes:id%10,accessory:id
}));
export type Character=typeof cast[number];
