import {painter,cream,ink} from './cast';

export const places=[
  ['cafe','Quán cà phê','cafe'],['living','Phòng khách','living'],['bedroom','Phòng ngủ','bedroom'],
  ['kitchen','Nhà bếp','kitchen'],['desk','Bàn làm việc','desk'],['balcony','Ban công','balcony'],
  ['office','Văn phòng','office'],['meeting','Phòng họp','meeting'],['boss','Phòng giám đốc','boss'],
  ['lift','Thang máy','lift'],['market','Siêu thị','market'],['shop','Cửa hàng tiện lợi','shop'],
  ['mall','Trung tâm thương mại','mall'],['checkout','Quầy thanh toán','checkout'],
  ['restaurant','Nhà hàng','restaurant'],['streetfood','Quán ăn vỉa hè','streetfood'],
  ['street','Đường phố','street'],['junction','Ngã tư','junction'],['parking','Bãi xe','parking'],
  ['fuel','Cây xăng','fuel'],['car','Ô tô','car'],['bus','Xe buýt','bus'],['taxi','Taxi','taxi'],
  ['bank','Ngân hàng','bank'],['atm','Cây ATM','atm'],['school','Lớp học','school'],
  ['library','Thư viện','library'],['park','Công viên','park'],['hospital','Bệnh viện','hospital'],
  ['airport','Sân bay','airport']
] as const;
export const lights=['day','sunset','night','rain'] as const;
export type Light=typeof lights[number];
export type Location=typeof places[number][0];

export function placeWall(c:CanvasRenderingContext2D,id:Location,light:Light,layout:number){
  const {box,path,oval}=painter(c);
  const type=places.find(p=>p[0]===id)?.[2];
  if(!type)throw Error('Bối cảnh chưa hỗ trợ');
  const outside=['street','junction','parking','park','balcony','streetfood','fuel'].includes(type);
  const sky=light==='night'?'#263656':light==='sunset'?'#ffac71':light==='rain'?'#7c97a6':'#91d2e3';
  const neutral=['#f1dcb7','#d5e6e1','#f3ceae','#d8dae6'][layout%4];
  const accent=['#317a77','#4474a3','#ad594d','#75436f'][layout%4];
  function label(x:number,y:number,text:string,size=27,fill=cream){
    c.fillStyle=fill;
    c.font='bold '+size+'px Arial';
    c.textAlign='center';
    c.fillText(text,x,y);
  }
  function city(x:number,y:number,w:number,h:number){
    box(x,y,w,h,sky,0,0);
    if(light!=='rain')oval(x+w*.27,y+h*.23,27,27,light==='night'?'#fffbed':'#ffe8a0',0);
    for(let i=0;i<11;i++){
      const a=x+i*w/11;
      const b=y+h*(.35+.22*Math.sin(i*1.8));
      box(a,b,w/11,h+y-b,['#779fae','#5d8797','#98b5be'][i%3],0,0);
      for(let j=b+15;j<y+h-20;j+=26)
        box(a+8,j,w/11-16,13,light==='night'?'#f1cb72':'#c5e2df',0,0);
    }
    if(light==='rain')for(let i=0;i<100;i++){
      const a=x+(i*71)%w,b=y+(i*37)%h;
      path('M'+a+' '+b+'l-6 13','',2,'#e9f9ff88');
    }
  }
  function windowAt(x:number,y:number,w:number,h:number){
    box(x-10,y-10,w+20,h+20,'#a2704e');
    city(x,y,w,h);
    box(x+w/2-5,y,10,h,cream,1,2);
    box(x,y+h*.54,w,9,cream,1,2);
  }
  function shelf(x:number,y:number,w:number,books=false){
    for(let i=0;i<3;i++){
      box(x,y+i*77,w,13,'#865032');
      for(let j=0;j<Math.floor(w/32);j++){
        const a=x+7+j*32,b=y+i*77;
        box(a,b-53,books?23:27,53,['#e5a745','#cd624d','#32766d','#5985a9'][j%4],books?1:6,2);
        box(a+4,b-36,15,11,cream,0,0);
      }
    }
  }
  function tree(x:number,y:number){
    box(x-13,y-155,26,155,'#875434');
    for(let i=0;i<5;i++)oval(x+58*Math.cos(i*1.25),y-180+40*Math.sin(i*1.25),53,59,i%2?'#6c9d57':'#3a805e');
  }
  box(0,0,800,650,neutral,0,0);
  if(outside){
    city(0,0,800,590);
    box(0,480,800,170,'#9aa6a5',0,0);
    for(let i=0;i<8;i++)box(i*100,529,80,14,cream,0,0);
  }else{
    box(0,560,800,90,'#ad7b53',0,0);
    box(0,552,800,16,'#d7a575',0,0);
    if(!['lift','market','shop','library','atm','school','car','taxi','bus'].includes(type))
      windowAt(layout%2?438:115,120,264,285);
  }
  switch(type){
    case 'living':case 'bedroom':case 'desk':
      box(465,153,193,151,'#ab714b');
      box(474,162,174,130,'#204064');
      path('M475 270L550 195L635 268Z','#77b9aa',0);
      if(type==='bedroom'){
        box(550,172,115,80,'#f7c76a');
        label(608,223,'22:30',28,ink);
        for(let i=0;i<3;i++)box(107+i*30,97,19,319,'#a54b4a',7,2);
      }
      if(type==='living'){
        box(423,125,248,181,ink);
        box(434,136,226,158,'#30637b');
        path('M461 263L543 183L613 268Z','#95c4a0',0);
        oval(600,172,21,21,'#f7b261',0);
      }
      if(type==='desk')shelf(459,338,215,true);
      break;
    case 'kitchen':
      for(let i=0;i<4;i++){
        box(108+i*146,130,136,135,'#eed9ae');
        box(125+i*146,209,15,30,accent);
      }
      box(395,325,266,205,'#bdd0ce');
      for(let i=0;i<4;i++)oval(443+i*56,428,22,15,'#28435b');
      break;
    case 'office':case 'boss':case 'meeting':
      if(type==='office')windowAt(400,110,297,303);
      else{
        box(366,132,305,239,type==='boss'?'#5a4037':'#274964');
        if(type==='meeting'){
          for(let i=0;i<5;i++)box(392+47*i,337-i*32,28,14+i*32,'#60cfaf');
          path('M385 286L440 230L494 275L610 177','',7,'#ffcb6c');
        }else shelf(401,224,219,true);
      }
      break;
    case 'lift':
      box(120,112,560,535,'#87959e');
      box(138,132,490,510,'#c9d3d8');
      path('M384 132V637','',7);
      box(655,252,55,152,ink);
      label(682,292,'8');
      for(let i=0;i<3;i++)oval(682,317+i*33,12,12,i===1?'#fbb648':cream);
      break;
    case 'shop':case 'market':case 'library':
      for(let i=0;i<3;i++)shelf(101+216*i,218,194,type==='library');
      box(98,100,635,60,accent);
      label(412,142,type==='shop'?'24/7':type==='market'?'SIÊU THỊ':'THƯ VIỆN');
      if(type==='shop')box(539,170,194,343,'#abe9ff54');
      break;
    case 'mall':case 'checkout':case 'bank':case 'hospital':case 'airport':
      box(120,117,587,93,accent);
      label(409,176,({mall:'TRUNG TÂM',checkout:'THANH TOÁN',bank:'NGÂN HÀNG',hospital:'BỆNH VIỆN',airport:'CỬA RA MÁY BAY'})[type]);
      if(type==='hospital'){
        box(545,259,111,44,'#d95748');
        box(579,224,43,115,'#d95748');
      }else if(type==='airport'){
        box(421,238,294,189,'#223248');
        for(let i=0;i<4;i++)label(566,276+i*38,'VN 0'+i+'  •  '+(9+i)+':15',24,'#f9c862');
      }else if(type==='mall'){
        path('M89 527L545 223L686 226L227 534Z','#6b8394');
        path('M90 461L539 174','',12,ink);
      }else if(type==='bank'){
        for(let i=0;i<3;i++)box(318+i*126,215,54,310,'#fff1d8');
      }else shelf(488,293,193);
      break;
    case 'restaurant':
      for(const x of [185,515,661]){
        path('M'+x+' 0v179','',5);
        oval(x,209,35,33,'#fff6b1');
        box(x-57,150,114,57,'#bf4239',30);
      }
      break;
    case 'streetfood':case 'fuel':
      box(95,115,629,69,type==='fuel'?'#156b8b':'#be4e38');
      label(409,163,type==='fuel'?'XĂNG  •  24H':'BÚN  •  PHỞ');
      for(const x of [115,660])box(x,187,25,350,cream);
      if(type==='fuel'){box(526,275,112,246,'#245b85');box(539,294,87,57,cream);}
      else for(let i=0;i<10;i++)box(108+i*61,182,60,50,i%2?cream:'#cb5c36',10);
      break;
    case 'street':case 'junction':case 'parking':
      if(type==='junction'){
        box(572,231,18,305,ink);
        box(539,146,81,195,ink);
        for(let i=0;i<3;i++)oval(579,181+59*i,23,23,['#ef584c','#ffc358','#29c57b'][i]);
      }else if(type==='parking'){
        box(492,151,133,128,'#28599b');
        label(560,247,'P',92);
      }else{tree(126,547);tree(658,547);}
      break;
    case 'park':case 'balcony':
      if(type==='park'){
        box(0,463,800,187,'#86bb6d',0,0);
        tree(143,540);tree(649,522);
      }else{
        for(let i=0;i<9;i++)box(45+i*88,384,13,210,cream);
        box(0,369,800,22,cream);
      }
      break;
    case 'car':case 'taxi':case 'bus':
      windowAt(66,95,665,287);
      box(0,382,800,268,'#344861',0,0);
      if(type==='bus')for(const x of [156,336,541,680]){
        box(x,47,11,540,'#f5bc3f');
        oval(x,190,24,27,'#ffcc65');
      }else{
        oval(570,474,91,90,'#23364e');
        oval(570,474,71,70,'#78869c');
        box(416,431,75,54,'#182736');
        if(type==='taxi')label(465,471,'TAXI',23);
      }
      break;
    case 'atm':
      box(148,117,494,510,'#305777');
      box(197,177,403,212,'#b8e0dd');
      label(396,310,'ATM',86,accent);
      box(302,424,168,30,ink);
      break;
    case 'school':
      box(105,106,605,314,'#956343');
      box(118,120,579,288,'#286a58');
      label(406,256,'a² + b² = c²',51);
      path('M190 349L192 285L319 349Z','',4,cream);
      break;
  }
  if(light==='night'||light==='sunset'||light==='rain'){
    box(0,0,800,650,light==='night'?'#1723518c':light==='rain'?'#1c587942':'#f9672f32',0,0);
  }
}
