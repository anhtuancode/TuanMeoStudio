import {painter,ink,cream} from './cast';

export function drawVehicle(c:CanvasRenderingContext2D,id:number,progress=0){
  const {box,path,oval}=painter(c);
  const color=['#b74837','#489584','#eba643','#526fba','#288378','#efb935','#c74b36','#389075'][id];
  const wheel=(x:number,y:number,r:number)=>{
    oval(x,y,r,r,ink);
    oval(x,y,r*.75,r*.75,'#ccc9b7');
    for(let k=0;k<6;k++){
      const a=k*Math.PI/3+progress*8;
      path('M'+x+' '+y+'l'+Math.cos(a)*r*.68+' '+Math.sin(a)*r*.68,'',3,'#565266');
    }
    oval(x,y,9,9,cream);
  };
  if(id<3){
    wheel(-112,40,48);
    wheel(112,40,48);
    path('M-112 40L-42 -45L35 46L-112 40M35 46L87 -53L112 40M-42 -45L87 -53','',10,color);
    path('M87 -53L77 -91H115','',8);
    box(-78,-59,66,18,ink);
    if(id!==2){
      path('M-154 -25Q-151 -58 -73 -40L-28 -22L10 31L54 28L60 -71L95 -68L111 -8Q45 56 -33 45L-73 9L-149 7Z',color);
      box(-161,-30,27,17,'#ee5544');
      oval(102,-56,16,13,cream);
      if(id===1)box(-84,-37,98,49,'#8598aa');
    }
  }else{
    const bus=id===6;
    const van=id===7;
    const top=bus||van?-100:id===4?-76:-53;
    if(bus||van)box(-190,top,380,149,color,12);
    else{
      path('M-189 25L-184 -22L-105 -38L-60 '+top+'H55L112 -31L174 -20L191 27L180 54H-178Z',color);
      path('M-91 -28L-53 '+(top+8)+'H46L96 -28Z','#ace3ec');
      path('M-12 '+(top+9)+'V-29');
      if(id===5)box(-32,top-19,60,18,'#ffedab');
    }
    if(bus)for(let x=-174;x<155;x+=70)box(x,-85,58,61,'#b6d9df');
    if(van){
      box(80,-82,94,69,'#b6d9df');
      box(-175,-84,230,112,'#fff0cf');
      box(-115,-43,110,54,color);
    }
    box(-183,10,366,17,'#fff6d580');
    box(160,-7,29,23,cream);
    box(-189,-9,23,25,'#ff8672');
    wheel(-117,53,35);wheel(116,53,35);
  }
}
