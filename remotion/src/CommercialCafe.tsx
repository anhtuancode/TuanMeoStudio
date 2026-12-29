import React,{useLayoutEffect,useRef} from 'react';
import {useCurrentFrame} from 'remotion';
import {cafeWalk} from './cafeWalk';

const ink='#291e25', cream='#fff8e8', teal='#26776c', orange='#f87924';
type Mood='happy'|'surprised'|'sip'|'worry';

export function paintCafe(c:CanvasRenderingContext2D, shot:number, layer='all',direction=0, invitation=false,voice?:number,unitPrice=30000){
  c.lineCap='round';
  c.lineJoin='round';
  function draw(p:Path2D,fill:string,weight=3,stroke=ink){
    if(fill){c.fillStyle=fill;c.fill(p)}
    if(weight){c.lineWidth=weight;c.strokeStyle=stroke;c.stroke(p)}
  }
  function path(d:string,fill='',w=3,color=ink){draw(new Path2D(d),fill,w,color)}
  function oval(x:number,y:number,r:number,h:number,fill:string,w=3,color=ink){
    const p=new Path2D();
    p.ellipse(x,y,r,h,0,0,Math.PI*2);
    draw(p,fill,w,color);
  }
  function box(x:number,y:number,w:number,h:number,fill:string,edge=3,r=0){
    const p=new Path2D();
    p.roundRect(x,y,w,h,r);
    draw(p,fill,edge);
  }
  function place(x:number,y:number,s:number,fn:()=>void){
    c.save();
    c.translate(x,y);
    c.scale(s,s);
    fn();
    c.restore();
  }
  function text(label:string,x:number,y:number,size:number,color=cream){
    c.font='900 '+size+'px Arial';
    c.textAlign='center';
    c.fillStyle=color;
    c.fillText(label,x,y);
  }
  function head(mood:Mood,staff=false,angle=0){
    const sip=mood==='sip', surprise=mood==='surprised', worry=mood==='worry';
    oval(0,0,100,96,cream,5);
    path('M-96 12 Q-52 105 57 55 Q92 38 96 -15 Q108 66 36 88 Q-70 120 -96 12','#eac9ab',0);
    path('M-77 -43 Q-59 -76 -22 -82','',6,'white');
    if(Math.abs(angle)===2){
      c.save();
      c.scale(Math.sign(angle),1);
      path('M-20 -15L47 -7','',6);
      oval(59,-6,27,34,'#fffdf4',5);
      path('M41 -47Q54 -63 75 -47','',6);
      if(sip)path('M44 0Q56 -16 72 0','',5);
      else oval(62,0,7,10,ink,0);
      oval(29,31,14,7,'#f79d80',0);
      path('M67 47Q77 53 83 46','',4);
      c.restore();
      return;
    }
    if(Math.abs(angle)>=3){
      if(Math.abs(angle)===3){
        c.save();
        c.scale(Math.sign(angle),1);
        path('M24 -17L97 -9','',6);
        oval(90,-5,15,32,'#fffdf4',5);
        c.restore();
      }
      return;
    }
    c.save();
    if(angle){
      c.translate(angle*26,0);
      c.scale(.82,1);
    }
    if(staff){
      path('M-99 -30 Q-88 -115 0 -108 Q86 -108 100 -30 L83 -9 Q69 -33 45 -50 Q-54 -29 -79 -53 L-93 12Z','#593438',4);
      path('M-83 -64 Q-45 -134 56 -102 Q95 -89 91 -50 Q15 -78 -83 -64',teal,4);
      path('M-83 -64 Q31 -85 105 -53 Q112 -39 73 -42 Q-12 -58 -83 -64','#429886');
    }
    for(const k of [-1,1]){
      c.save();
      c.scale(k,1);
      oval(65,32,14,7,'#f79d80',0);
      path('M59 33l4 -5 M66 35l4 -5','',2,'#ce6250');
      if(!staff){
        oval(38,-4,34,34,'#fffdf4',5);
        path('M21 0 Q20 -19 34 -22','',3,'#c0dadd');
        if(!angle || k!==Math.sign(angle))path('M72 -7 L99 -17','',5);
      }
      if(sip||(staff&&mood==='happy')) path('M23 0 Q37 -19 53 0','',5);
      else {
        const eyeX=38+k*(worry?8:4);
        oval(eyeX,surprise?-5:0,8,surprise?14:10,ink,0);
        oval(eyeX-2,-5,2.8,3,'white',0);
      }
      path(worry?'M19 -58 Q38 -33 59 -42':surprise?'M13 -55 Q34 -76 60 -56':'M19 -45 Q37 -60 56 -43','',6);
      c.restore();
    }
    if(!staff)path('M-5 -5Q0 -11 5 -5','',5);
    if(sip)path('M-10 54 Q1 46 12 54','',4);
    else if(!staff && voice!==undefined && voice>.12){
      oval(0,51,12+voice*7,3+voice*13,'#4f2429',3);
      if(voice>.55)oval(0,57,8,3,'#fa836e',0);
    }
    else if(worry)path('M-16 55 Q-2 41 19 55','',5);
    else if(surprise)oval(0,52,13,18,'#592e35',4);
    else {
      path('M-27 40 Q1 47 27 36 Q23 71 -2 69 Q-22 68 -27 40','#4f2429',4);
      path('M-13 61 Q-3 51 13 61 Q-1 71 -13 61','#fa836e',0);
    }
    c.restore();
  }
  function actor(mood:Mood,staff=false,angle=0){
    const cloth=staff?teal:orange;
    path('M-57 89 Q-78 107 -54 130 L-54 211 Q-13 225 54 210 L55 123 Q75 103 48 87Z',cloth,5);
    path('M-51 156 Q-13 206 51 164 L51 208 Q-6 220 -51 208',staff?'#155554':'#cf4920',0);
    path('M-54 110 Q-10 143 52 105 L44 122 Q-5 148 -54 110',staff?'#155554':'#cd4525',3);
    if(staff)box(-39,119,78,99,'#f5cc89',3,8);
    else if(Math.abs(angle)<3){
      path('M-29 125l5 35 M28 123l-4 26','',4,cream);
      path('M-31 179 L31 179 L41 201 L-41 201Z','#fc9543');
    }
    head(mood,staff,angle);
  }
  function cup(x:number,y:number,s:number,empty=false){
    place(x,y,s,()=>{
      path('M-43 0 L-32 101 Q0 116 32 101 L43 0Z',cream,4);
      path('M-38 34 Q0 47 38 34 L33 75 Q0 88 -33 75Z',teal);
      path('M18 12 L39 5 L29 98 L14 102Z','#5e392736',0);
      oval(0,0,43,12,cream,4);
      oval(0,0,35,7,empty?'#dcbb99':'#602f21',0);
      if(!empty)path('M-19 -1 Q-12 -6 -3 -2','',2,'#f9ca88');
      oval(0,58,12,15,'#edd293',2);
      path('M3 46 Q-9 58 -2 69','',2);
    });
  }
  function plant(x:number,y:number,s:number){
    place(x,y,s,()=>{
      for(let n=-2;n<=2;n++){
        c.save();
        c.rotate(n*.52);
        path('M0 0 Q-42 -57 1 -102 Q44 -57 0 0',n%2?'#78ad77':'#388672',2);
        path('M0 -8L2 -80','',2,'#b3d383');
        c.restore();
      }
      path('M-42 0L-30 57Q0 69 30 57L42 0Z','#ca6840');
      box(-45,-4,90,14,'#efab6b',3,4);
    });
  }
  if(layer==='hook'||layer==='react'){
    const t=Math.min(1,direction/15);
    const bounce=Math.sin(t*Math.PI)*(1-t);
    place(270,326-30*bounce,1.3,()=>actor('surprised'));
    box(-10,550,560,410,'#b55c33',5);
    box(-10,538,560,53,'#efb16b',4);
    for(const x of [110,270,430]){
      const drop=Math.max(0,1-direction/10);
      cup(x,432-44*drop*drop+20*bounce,1.1);
    }
    const extra=layer==='react';
    const amount=(unitPrice/1000)+'K';
    text((extra?'CHI THÊM ':'TIẾT KIỆM ')+amount,270,675+15*bounce,49,extra?'#ffe294':cream);
    return;
  }
  if(layer==='interaction'){
    const frame=direction;
    const ease=(start:number,end:number)=>{
      const t=Math.min(1,Math.max(0,(frame-start)/(end-start)));
      return t*t*(3-2*t);
    };
    if(frame<36){
      place(351,296,.92,()=>actor('happy',true));
      box(-5,560,550,400,'#af6138',4);
      box(-5,535,550,60,'#edb572',4);
      box(237,424,178,139,ink,4,14);
      const paid=frame>=18;
      box(250,440,153,100,paid?teal:'#fff4d9',2,7);
      text((unitPrice*2).toLocaleString('vi-VN')+'đ',327,477,27,paid?cream:ink);
      text(paid?'✓ ĐÃ TRẢ':'CHẠM ĐỂ TRẢ',327,517,17,paid?cream:ink);
      const tap=ease(0,16)-ease(23,35);
      const x=90+105*tap,y=622-126*tap;
      const arm='M0 738Q66 701 '+x+' '+(y+35);
      path(arm,'',53,ink);
      path(arm,'',44,orange);
      box(x-42,y-74,84,148,ink,4,10);
      box(x-33,y-60,66,112,'#b6e8df',2,5);
      text(')))',x,y+9,30,teal);
      oval(x-32,y+33,20,23,cream,4);
      path('M'+(x-38)+' '+(y+28)+'l15 5','',3);
      return;
    }
    if(frame<66){
      place(270,298,.95,()=>actor('happy',true));
      box(-5,560,550,400,'#ae643c',4);
      box(-5,535,550,74,'#efb36e',4);
      const tray=572+88*ease(36,56);
      const withdraw=ease(55,65);
      const handY=tray-16-190*withdraw;
      for(const k of [-1,1]){
        const handX=270+k*(216-142*withdraw);
        const hand='M'+(270+k*42)+' 410Q'+(270+k*122)+' 436 '+handX+' '+handY;
        path(hand,'',36,ink);
        path(hand,'',27,teal);
      }
      oval(270,tray+38,223,41,'#68322f55',0);
      oval(270,tray,222,49,'#703b32',4);
      oval(270,tray-9,218,45,'#f1bb6a',3);
      for(const k of [-1,1]){
        const handX=270+k*(216-142*withdraw);
        oval(handX,handY,18,20,cream,4);
        path('M'+(handX-9)+' '+(handY-4)+'l16 3','',2);
      }
      for(const x of [132,270,408])cup(x,tray-114,1);
      for(const x of [75,465]){
        const end=tray+143-129*ease(46,55);
        const edge=x<270?-35:575;
        const reach='M'+edge+' 893Q'+(x+(edge-x)*.65)+' '+(end+60)+' '+x+' '+end;
        path(reach,'',47,ink);
        path(reach,'',38,orange);
        oval(x,end,24,25,cream,4);
      }
      return;
    }
    if(frame>=147&&frame<171){
      oval(270,520,380,367,'#efae68',5);
      for(const x of [100,270,440]){
        oval(x,555,68,22,'#8d452b55',0);
        cup(x,388,1.45,x===270);
      }
      for(const x of [100,440]){
        const dx=10*Math.sin(frame/3);
        place(x,299+dx,1,()=>{
          path('M-22 5L-7 5V-29H7V5H22L0 31Z','#ffdb60',4);
        });
      }
      return;
    }
    const lift=ease(76,97)-ease(113,130);
    const tilt=ease(94,103)-ease(109,118);
    const sit=ease(66,79);
    const bend=Math.sin(sit*Math.PI);
    const glance=ease(140,156)-ease(158,173);
    const question=ease(174,191)-ease(203,226);
    const pause=ease(226,237)-ease(246,259);
    const final=ease(259,273);
    const x=270+12*lift+22*bend+21*glance-17*question,y=309+81*sit-8*lift+23*glance-15*question+8*pause;
    box(90,551,357,220,'#b35c35',4,31);
    place(x,y,1.29,()=>{
      const knee=306-55*sit;
      path('M-43 200L-50 '+knee+'H-12L0 242L12 '+knee+'H50L43 200Z','#573d41',4);
      c.rotate(.1*bend+.08*glance-.09*question);
      actor(frame>128?(final>.5?'surprised':'worry'):lift>.8?'sip':'happy');
    });
    box(242,854,56,110,'#9c5133',4);
    oval(270,746,355,141,'#b56842',4);
    oval(270,730,355,141,'#f4b874',4);
    for(const other of [92,433]){
      oval(other,767,64,14,'#813d314d',0);
      cup(other,644,1.12);
    }
    const cx=266+(x-266)*lift,cy=642+(y+64-642)*lift-22*Math.sin(lift*Math.PI);
    const angle=-.53*tilt;
    const release=ease(130,139);
    const hx=cx+1.12*(40*Math.cos(angle)-49*Math.sin(angle))+55*release+64*(1-ease(66,76))+46*question-18*pause+40*final;
    const hy=cy+1.12*(40*Math.sin(angle)+49*Math.cos(angle))-43*release-83*(1-ease(66,76))-155*question-133*pause-191*final;
    const arm='M'+(x+63)+' '+(y+148)+'Q'+(x+121)+' '+(hy+55)+' '+hx+' '+hy;
    path(arm,'',43,ink);
    path(arm,'',34,orange);
    oval(cx,764,58,11,'#8d452b44',0);
    place(cx,cy,1.12,()=>{
      c.rotate(angle);
      cup(0,0,1,frame>=109);
    });
    oval(hx,hy,21,21,cream,4);
    path('M'+(hx-12)+' '+(hy-8)+'l18 0 M'+(hx-12)+' '+(hy+3)+'l18 0','',2);
    if(frame>=140){
      const leftX=192-67*question-52*final;
      const leftY=566-96*question-118*final;
      const left='M'+(x-59)+' '+(y+140)+'Q'+(x-125)+' '+(leftY+95)+' '+leftX+' '+leftY;
      path(left,'',43,ink);
      path(left,'',34,orange);
      oval(leftX,leftY,21,21,cream,4);
      path('M'+(leftX-10)+' '+(leftY-8)+'l17 0 M'+(leftX-10)+' '+(leftY+3)+'l17 0','',2);
    }
    return;
  }
  if(layer==='walk'){
    const pose=cafeWalk(direction);
    paintCafe(c,1,'room');
    box(0,0,540,960,'#fff1d4a0',0);
    box(464,476,102,190,'#9e5031',4);
    box(449,458,110,25,'#f2b06e',4,4);
    cup(505,380,.7);
    box(0,665,540,295,'#dfab74',0);
    for(let i=0;i<540;i+=65)path('M'+i+' 665v295','',2,'#ac714f');
    oval(125+pose.x,665,76,10,'#72382844',0);
    place(125+pose.x,650-pose.height,1,()=>{
      for(const [i,leg] of pose.legs.entries()){
        const y=pose.height-leg.lift;
        const line='M0 206L'+leg.kneeX+' '+leg.kneeY+'L'+leg.dx+' '+y;
        path(line,'',33,ink);
        path(line,'',25,i?'#584052':'#3d293a');
        place(leg.dx,y,1,()=>{
          c.rotate(leg.tilt);
          path('M-16 -7Q2 -14 18 -4Q42 -1 36 15H-16Z',cream,4);
          path('M-13 9H33','',2,'#b69578');
        });
      }
      c.translate(0,206);
      c.rotate(pose.lean);
      c.translate(0,-206);
      for(const k of [-1,1]){
        c.save();
        c.translate(k*14,118);
        c.rotate(k*pose.sway-.14*k);
        path('M0 0Q-15 41 17 94','',34,ink);
        path('M0 0Q-15 41 17 94','',26,orange);
        oval(17,99,15,17,cream,4);
        c.restore();
        if(k===-1){
          path('M-31 91Q-48 115 -47 205L36 211L46 115L22 86Z',orange,5);
          path('M-43 113Q-76 136 -46 163Q-9 145 -11 106Z','#e86520',4);
          path('M24 117L30 145','',4,cream);
          c.save();
          c.rotate(-pose.lean*.7);
          head('happy',false,2);
          c.restore();
        }
      }
    });
    return;
  }
  if(layer==='actor'){
    const moods:Mood[]=['surprised','happy','sip','worry'];
    const staff=direction>=10;
    const a=direction>=8?0:direction>4?direction-8:direction;
    box(0,0,540,960,'#ffedcc',0);
    place(270,330,1.61,()=>{
      const side=Math.abs(a)===2;
      const sign=Math.sign(a);
      c.save();
      c.scale(sign||1,1);
      if(side){
        path('M-32 198L-43 295L-12 301L4 252L14 301H48L33 201Z','#493344',4);
        for(const x of [-39,12])place(x,298,1,()=>{
          path('M0 0Q24 -8 30 1Q62 4 51 20H0Z',cream,4);
        });
        path('M-31 91Q-48 115 -47 205L36 211L46 115L22 86Z',orange,5);
        path('M-43 113Q-76 136 -46 163Q-9 145 -11 106Z','#e86520',4);
        path('M24 117L30 145','',4,cream);
        path('M-9 132Q-28 184 13 210','',37,ink);
        path('M-9 132Q-28 184 13 210','',28,orange);
        oval(17,215,15,17,cream,4);
        path('M10 209l3 11 M17 209l3 11','',2);
        head('sip',false,2);
        c.restore();
        return;
      }
      c.scale(Math.abs(a)===1||Math.abs(a)===3?.88:1,1);
      path('M-51 202L-47 300L-11 300L0 244L11 300L47 300L51 202Z','#493344',4);
      for(const k of [-1,1]){
        c.save();
        c.scale(k,1);
        const raised=k===1&&a===1;
        const arm=raised?'M42 121Q99 183 112 92':'M42 121Q80 140 73 190';
        path(arm,'',33,ink);
        path(arm,'',24,staff?teal:orange);
        if(raised)c.translate(39,-103);
        if(k===1 && a===1){
          path('M60 196Q46 178 57 174L65 183L65 159Q73 150 76 161L77 183Q99 181 87 209Q69 222 60 196Z',cream,4);
          path('M76 187L83 190 M75 196L84 199','',2);
        }else if(k===1 && a===0 && !staff){
          path('M61 194Q46 166 59 170L66 180L63 156Q70 149 74 172L78 151Q88 149 84 177L94 163Q104 166 91 193Q96 214 78 217Q59 216 61 194Z',cream,4);
        }else{
          oval(73,201,14,17,cream,4);
          path('M67 198l4 9 M74 197l4 9','',2);
        }
        if(raised)c.translate(-39,103);
        path(Math.abs(a)>=3?'M14 300Q31 286 52 301L53 319H13Z':'M16 294Q39 284 49 293L69 306Q73 320 47 320H12Z',cream,4);
        path('M14 313L49 313','',2,'#b69578');
        c.restore();
      }
      const mood=direction===8?'happy':direction===9?'worry':direction===10?'happy':direction===11?'surprised':a===-1?'worry':moods[direction%4];
      actor(mood,staff,Math.abs(a));
      if(staff){
        box(-46,201,92,40,'#f5cc89',3,4);
        if(direction===10){
          place(76,158,.54,()=>cup(0,0,1));
          oval(64,189,12,14,cream,3);
          path('M58 184l12 3 M58 191l12 3','',2);
        }
      }
      if(a===-1){
        place(79,162,.48,()=>cup(0,0,1));
        oval(69,189,12,14,cream,3);
        path('M62 184l12 3 M62 191l12 3','',2);
      }
      if(Math.abs(a)>=3)path('M-52 105Q-5 151 52 105Q36 181 -41 157Z',orange,4);
      c.restore();
    });
    return;
  }
  if(layer==='all'||layer==='room'){
  box(0,0,540,960,'#f9dba7',0);
  for(let y=0;y<960;y+=63){
    path('M0 '+y+'H540','',2,'#e1b985');
    for(let x=y%2?0:92;x<540;x+=184)path('M'+x+' '+y+'v63','',2,'#e1b985');
  }
  box(-12,105,337,482,'#894c36',4,8);
  box(-10,121,318,448,'#8fd7e6',4);
  path('M0 265Q42 202 93 242Q127 203 151 263 M192 196Q240 152 303 196','#fff8dc',0);
  path('M0 360L63 300L132 377L220 302L307 378V567H0Z','#6ab7a9',0);
  for(let x=0;x<310;x+=34)oval(x,421+Math.sin(x)*21,43,69,'#4f9884',0);
  box(123,121,15,448,'#a96a45');
  box(-9,310,317,13,'#a96a45');
  box(-10,559,343,30,'#cc8550',4,4);
  path('M0 123L306 123L540 440V744L0 426Z','#fffad133',0);
  for(const y of [214,375]){
    box(357,y,204,18,'#995336',3);
    for(let i=0;i<4;i++){
      const x=370+i*46;
      box(x,y-70,36,70,['#df8d55','#689e8b','#da7558','#a67248'][i],2,6);
      box(x-2,y-72,40,10,'#81503b',2,3);
      box(x+4,y-49,28,23,cream,1,3);
      oval(x+18,y-37,5,7,'#73432d',0);
    }
  }
  for(const x of [75,420]){
    path('M'+x+' 0v74','',4);
    oval(x,106,18,23,'#fff6b0');
    place(x,75,1,()=>path('M-49 23Q-30 -19 0 -17Q31 -17 49 23Z','#e99c37'));
  }
  if(layer==='room')return;
  }
  if(shot===0){
    box(0,0,540,960,'#fff3d594',0);
    place(270,446,2.02,()=>{
      path('M-55 199L-56 282H56L54 199Z','#563d43',5);
      for(const k of [-1,1]){
        c.save();
        c.scale(k,1);
        path('M42 113Q81 131 74 198','',33,ink);
        path('M42 113Q81 131 74 198','',25,orange);
        oval(74,207,14,17,cream,4);
        c.restore();
      }
      actor('surprised');
    });
    path('M82 276l-24 -27 M110 243l-12 -34 M453 266l23 -30','',8,ink);
    return;
  }
  if(shot===1){
    if(layer==='staff'||layer==='all'){
    oval(335,569,156,15,'#60342444',0);
    place(360,389,.95,()=>actor('happy',true));
    path('M310 510 Q276 526 252 467','',29,ink);
    path('M310 510 Q276 526 252 467','',21,teal);
    oval(251,464,15,16,cream);
    path('M242 461L218 434','',14,ink);
    path('M242 461L218 434','',8,cream);
    if(layer==='staff')return;
    box(-10,585,560,230,'#a85533',5);
    for(let x=0;x<540;x+=58)box(x,615,52,210,'#c87d47',2);
    box(-10,565,560,46,'#efad65',4);
    }
    if(layer==='props'||layer==='all'){
    path('M59 561L119 393L201 561Z','#9b5734',4);
    box(25,380,183,183,'#a95b3a',4,8);
    box(35,390,163,162,'#234e48',2,4);
    text(invitation?'MỜI BẠN':'MUA 2',116,439,invitation?29:37);
    text(invitation?'CÀ PHÊ':'TẶNG 1',116,487,35,'#ffda68');
    text('★  ★  ★',117,531,21);
    cup(invitation?431:444,484,.72);
    if(invitation)cup(503,484,.72);
    if(layer==='props')return;
    }
    place(145,752,1.12,()=>{
      path('M-75 113 Q-90 173 -100 256H100L75 113Z',orange,5);
      oval(0,0,100,96,cream,5);
      path('M-85 109 Q0 56 84 105 Q43 173 -80 136Z',orange,5);
      path('M-65 117Q0 89 65 114','',9,'#cc4921');
      path('M66 -24L97 -14 Q118 -12 102 24','',6);
      path('M-74 -34Q-36 -80 14 -78','',6,'white');
      path('M-84 32 Q-42 91 57 56 Q-15 120 -84 32','#e7bea1',0);
    });
    return;
  }
  plant(85,495,.94);
  box(93,557,358,240,'#bd6b45',4,35);
  place(282,390,1.34,()=>actor('sip'));
  oval(270,744,354,148,'#be7044',5);
  oval(270,726,354,148,'#edaf6d',4);
  for(const x of [98,426]){
    oval(x,756,70,17,'#9b4e3655',0);
    cup(x,627,1.14);
  }
  path('M347 550 Q394 580 362 616 Q345 637 329 607 L314 580 L338 560Z',orange,4);
  path('M348 609 Q386 599 368 523 L350 504 L329 519 Q345 561 348 609',orange,4);
  path('M342 562 Q351 555 371 551','',4);
  path('M351 592 Q365 583 369 558 L373 573 Q369 596 351 603Z','#d94a20',0);
  place(281,462,1.12,()=>{
    c.rotate(-.46);
    cup(0,0,1);
    oval(40,49,19,19,cream,4);
    path('M31 41l16 5 M30 52l15 4','',2);
  });
}

export const CommercialCafe:React.FC<{poses?:boolean;walk?:boolean}>=({poses=false,walk=false})=>{
  const ref=useRef<HTMLCanvasElement>(null);
  const shot=useCurrentFrame();
  useLayoutEffect(()=>{
    const c=ref.current!.getContext('2d')!;
    c.setTransform(2,0,0,2,0,0);
    paintCafe(c,shot,walk?'walk':poses?'actor':'all',shot);
  },[shot,poses,walk]);
  return <canvas ref={ref} width={1080} height={1920}/>;
};
