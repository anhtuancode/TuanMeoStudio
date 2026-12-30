export const ink = '#302132';
export const cream = '#fff4da';
import {interaction} from './interactions';
import {drawProp} from './props';
import {pose,Action,joint,footAt} from './motion';
import {expression,Acting} from './expressions';
import {Character,complexions} from './wardrobe';
export {cast} from './wardrobe';
export function painter(c:CanvasRenderingContext2D) {
  c.lineCap = 'round';
  c.lineJoin = 'round';
  function draw(shape:Path2D, fill:string, width=4, stroke=ink){
    if(fill){ c.fillStyle=fill; c.fill(shape); }
    if(width){ c.strokeStyle=stroke; c.lineWidth=width; c.stroke(shape); }
  }
  function path(d:string,fill='',width=4,stroke=ink){ draw(new Path2D(d),fill,width,stroke); }
  function oval(x:number,y:number,w:number,h:number,fill:string,width=4){
    const p=new Path2D();
    p.ellipse(x,y,w,h,0,0,Math.PI*2);
    draw(p,fill,width);
  }
  function box(x:number,y:number,w:number,h:number,fill:string,r=5,width=4){
    const p=new Path2D();
    p.roundRect(x,y,w,h,r);
    draw(p,fill,width);
  }
  return {path,oval,box};
}

export function portrait(c:CanvasRenderingContext2D, person:Character, direction:number,acting:Acting={},action:Action={}){
  const contact=action.interaction?interaction(action.interaction,action.progress??0,action.actorIndex):undefined;
  const p=pose(action);
  if(contact)p.arms=[contact.other,contact.hand];
  const face=expression(acting);
  const {path,oval,box}=painter(c);
  const side=Math.abs(direction);
  const color=person.shirt;
  const skin=complexions[person.skin];
  const hair=person.hair;
  const coat=person.outfit;
  const dark=hair===7?'#b6aeb9':hair%2?'#593438':'#352a44';
  const cap=[1,10,12,15].includes(hair);
  const long=[3,5,13,17,18].includes(hair);
  const backHair=long&&side<3;
  const scale=1+(person.build-2)*.04;
  c.save();
  c.scale(direction<0?-1:1,1);
  const facing=side===2;
  const back=side>=3;
  const shift=facing?28:side===1?12:0;
  const lift=p.rise-p.sit*28;
  c.translate(0,-lift);
  const bodyScale=contact?1:scale*(facing?.66:side%2?.88:1);
  c.scale(bodyScale,1);

  for(const k of [-1,1]){
    c.save();
    c.scale(k,1);
    c.translate(facing?-12:0,0);
    const foot=footAt(p,k);
    const step=foot.x*k/(scale*(facing?.66:side%2?.88:1));
    const footX=30+step+p.sit*14;
    const footY=299-p.sit*28+(p.walking?p.rise:0)-foot.lift;
    const knee=joint([30,206],[footX,footY],48,-1);
    const bend=p.sit?Math.min(13,p.sit*13):p.walking?Math.max(0,knee[0]-30)*.45:0;
    const leg='M30 206L'+(30+(footX-30)*.5+bend)+' '+knee[1]+'L'+footX+' '+footY;
    path(leg,'',40);
    path(leg,'',32,['#47374e','#394973','#274360','#524061','#45363b','#223b4b','#784937','#3a4059','#4b4b54','#574040'][person.pants]);
    c.translate(footX-29,footY-299);

    path('M12 298Q31 284 48 296L64 304Q71 320 48 320H12Z',person.shoes?['#dcb694','#eef0ff','#f09a3c','#665578','#3f454a'][person.shoes%5]:cream);
    path('M15 312H60','',3,'#bc927c');
    c.restore();
  }
  c.translate(0,206);
  c.rotate(p.lean);
  c.translate(0,-206);
  if(backHair)oval(0,42,97,114,dark);
  if(hair===8||hair===17)oval(40,-82,45,42,dark);
  function arm(k:number){
    c.save();
    c.scale(k,1);
    const [x,y]=p.arms[k===1?1:0];
    const hand:[number,number]=[x*k+p.sway*45*k,y-Math.abs(p.sway)*14];
    const elbow=joint([42,119],hand,56,hand[1]<119?1:-1);
    const line='M42 119L'+elbow.join(' ')+'L'+hand.join(' ');
    path(line,'',34);
    path(line,'',26,color);
    c.translate(...hand);
    if(action.motion==='point'&&k===1)path('M5 -7H25Q34 0 25 4H6Z',skin);
    if(action.motion==='thumb'&&k===1)path('M-3 -9V-29Q6 -34 9 -11Z',skin);
    oval(0,0,15,18,skin);
    path('M-7 -2l3 9 M0 -3l3 9','',2);
    c.restore();
  }
  const inFront=!!contact||p.arms.some(([x,y])=>Math.abs(x)<57&&y<208);
  if(!inFront)for(const k of [-1,1])arm(k);
  path('M-44 86Q-67 104 -53 140L-51 211Q0 225 51 211L52 121Q66 98 44 86Z',color,5);
  path('M-48 158Q-4 213 47 161L47 207Q-3 216 -47 207Z','#361b4344',0);
  path('M-47 104Q-18 129 45 103L36 122Q-9 148 -47 104',color);
  if(!back){
    if(coat===1)box(-37,124,74,94,'#f2bf7f');
    else if(coat===0){
      path('M-22 125L-18 149 M20 125L20 145','',4,cream);
      path('M-29 175H29L37 197H-37Z','#ff9945',3);
    }
  }
  if(!back&&coat>1){
    if([2,3,5,7,18,19,22,24].includes(coat)){
      path('M-44 102L-14 132L0 116L16 132L43 102L15 94L0 106L-15 94Z','#f5ebcc');
      path('M0 130V210','',3);
      if([3,18,24].includes(coat))path('M-8 116H8L4 133L10 174L0 181L-10 174L-4 133Z','#b44d42');
    }else if([6,9,11,16,20,21].includes(coat)){
      path('M0 118V210','',4,cream);
      box(14,152,28,34,'#ffffff40');
      if(coat===21)path('M-48 138H48M-48 175H48','',12,'#e7e897');
    }else if([4,14,15,23].includes(coat)){
      for(let y=132;y<201;y+=17)path('M-46 '+y+'H46','',7,'#fff6d9');
    }else path('M-32 115Q0 139 32 115','',8,cream);
    if(coat===5||coat===21)box(-42,139,35,21,cream);
    if(coat===13)path('M-45 198Q2 213 44 198L66 257H-66Z',color);
    if(coat===17)path('M-46 122L45 195','',11,cream);
    if(coat>1&&coat!==13){
      const trim=['#ffcf86','#c9f7ef','#fff5db','#dfb5bf'][coat%4];
      path('M-44 203H44','',4,trim);
      if(coat===10)box(-29,94,58,29,color,7);
      if(coat===8||coat===12||coat===20)box(-38,174,28,18,trim,4,2);
      if(coat===9||coat===16||coat===19)path('M-39 127L-34 198M36 127L32 198','',3,trim);
      if(coat===22)for(let y=146;y<191;y+=20)oval(-18,y,4,4,cream,2);
    }
    if(person.accessory>0){
      const badge=person.accessory;
      const shade=badge%2?cream:'#ffc052';
      if(badge%3===0)box(12,137,24,16,shade,3,2);
      else if(badge%3===1)oval(29,145,5+badge%4,6,shade,2);
      else path('M21 135L32 140L31 157L21 148Z',shade,2);
    }
  }
  if(inFront)for(const k of [-1,1])arm(k);
  c.scale(1/bodyScale,1);
  c.scale(1-person.face*.022,1);
  c.rotate(.044*face.tilt+.016*Math.sin(face.frame/11)+p.tilt);
  oval(0,0,97,94,skin,5);
  path('M-93 10Q-50 102 55 55Q86 36 94 -12Q103 56 36 84Q-61 113 -93 10','#a45a362f',0);
  path('M-75 -44Q-60 -72 -24 -80','',6,'white');
  if(cap){
    path('M-95 8Q-112 -85 -46 -102Q42 -125 92 -62L95 4Q63 -11 49 -51Q-14 -18 -61 -49L-85 13Z',dark);
    path('M-86 -65Q-55 -125 34 -105Q83 -93 88 -60Q29 -74 -86 -65',color);
    path('M-86 -65Q48 -90 102 -56Q115 -43 68 -45Q-16 -63 -86 -65',color);
  }
  if(hair===12){
    path('M-98 11Q-110 -114 0 -114Q115 -110 99 13L83 6L74 -46H-73L-78 13Z',color);
    path('M-83 -52Q0 -75 86 -48','',9,cream);
    path('M-78 8L-54 57L-14 78','',5);
  }
  if(hair===15)path('M-93 -42Q-82 -115 0 -107Q81 -108 95 -42Z',color);
  if(hair&&!cap){
    const fringe=hair%3===0?'M-95 -19Q-105 -110 5 -107Q104 -97 94 -23L74 -48L50 -33L28 -52L-13 -31L-50 -51L-91 -35Z':
      hair%3===1?'M-94 4Q-100 -113 12 -107Q98 -97 92 -19Q59 -17 36 -72Q9 -28 -94 4Z':
      'M-95 -14Q-110 -107 8 -106Q100 -93 94 -9Q75 -40 45 -55Q12 -36 -5 -82Q-34 -28 -95 -14Z';
    path(fringe,dark);
    if(hair===6)for(let j=-2;j<=2;j++)oval(33*j,-78+5*j*j,24,27,dark);
    if(hair===11)path('M-76 -59L-56 -114L-41 -101L-11 -122L12 -104L49 -120L41 -70Z',dark);
    if(hair===4||hair===16)path('M-91 -49L-81 -98L-49 -81L-35 -114L-9 -79L33 -102L9 -48Z',dark);
    if(hair===9||hair===19)path('M-89 -57H80L72 -34L47 -45L17 -32L-5 -43L-36 -32L-65 -43L-78 -30Z',dark);
    if(hair===5||hair===3||hair===13)path('M-94 -45L-97 56Q-86 89 -61 75L-72 6L-55 -65Z',dark);
    if(hair===18)for(let j=0;j<6;j++)oval(-85,20+j*17,13,15,dark,2);
    if(hair===7)path('M-79 -63Q-35 -103 12 -83','',5,'#eee6d4');
  }
  if(back){
    if(person.hair)path('M-95 -48Q-4 -98 95 -48Q86 79 0 88Q-90 75 -95 -48','#593438');
    path('M-52 103Q0 138 51 103Q21 162 -41 145Z',color);
    if(side===3 && person.glasses){
      path('M33 -14L94 -5','',5);
      oval(91,-4,9,28,cream,4);
    }
    c.restore();
    return;
  }
  if(side!==0)oval(-80,17,12,19,skin,3);
  c.save();
  c.translate(shift,0);
  c.scale(facing?.78:side?.88:1,1);
  for(const k of facing?[1]:[-1,1]){
    c.save();
    c.scale(k,1);
    oval(61,31,14,7,'#fa9b80',0);
    if(person.glasses){
      if(person.glasses>=4)path('M8 -23L65 -31L66 19L12 20Z',person.glasses>=6?'#a1dce3':'#fffdf1',4);
      else if(person.glasses%2===0)box(8,-33,61,56,'#fffef7',11,5);
      else oval(37,-5,33,33,'#fffef7',5);
      path('M17 0Q16 -19 32 -22','',3,'#b6d9db');
      if(!facing && (!side || k<0))path('M70 -8L94 -17','',5);
    }
    const eyeX=39+k*(shift*.46+face.gaze*9);
    const eyeY=-3+Math.abs(face.gaze)*5+face.down*8;
    if(face.eye<.28)path('M24 0Q39 '+(face.mouth>0?-14:5)+' 53 0','',5);
    else{
      oval(eyeX,eyeY,7+person.eyes%3,(9+person.eyes%4)*face.eye,ink,0);
      oval(eyeX-2,eyeY-4*face.eye,2.5,2.5,'white',0);
    }
    const brow=-48-face.brows+face.asymmetry*k*10;
    path('M18 '+(brow-face.tilt*8)+'Q35 '+(brow-13)+' 54 '+(brow+face.tilt*7),'',5);
    c.restore();
  }
  if(facing)path('M46 14L59 20L45 24',skin,3);
  if(person.glasses)path(facing?'M-40 -17L5 -9':'M-5 -5Q0 -12 5 -5','',5);
  if(facing)c.translate(19,0);
  const m=face.mouth;
  const w=Math.max(8,18+Math.min(5,Math.abs(m)*2)-Math.max(0,m-2)*8);
  const lip=49+face.down*3;
  const bend=Math.max(-14,Math.min(14,m*8))*(1-Math.max(0,Math.min(1,m-2)));
  const gap=Math.max(0,Math.abs(m)-1)*9+Math.max(0,m-2)*9;
  const h=gap*(1-face.voice)+face.voice*34;
  const offset=face.asymmetry*7;
  const width=w*(1-face.voice)+14*face.voice;
  const y=lip-bend*.25;
  const top=y+bend-h*.5;
  const bottom=top+h;
  const left=y-offset,right=y+offset;
  path('M'+(-width)+' '+left+'Q0 '+top+' '+width+' '+right+'Q0 '+bottom+' '+(-width)+' '+left+'Z','#542735',3.5);
  if(h>12)oval(0,y+bend*.5+h*.14,Math.min(8,width*.4),Math.min(4,h*.12),'#fb846f',0);
  c.restore();
  if(action.interaction&&['drink','put_down','eat','unbox','typing'].includes(action.interaction)){
    const height=action.interaction==='typing'?254:action.interaction==='unbox'?234:226;
    const left=action.interaction==='typing'||action.interaction==='unbox'?-118:47;
    box(left,height,218-left,21,'#be7745',5);
    path('M'+left+' '+(height+5)+'H214','',4,'#f3c285');
    box(177,height+21,14,320-height-21,'#90583b',3);
  }
  if(action.interaction==='ride'){
    path('M-95 162H95M0 162V225','',13);
    for(const x of [-86,86])oval(x,162,18,15,skin);
  }
  if(contact?.object){
    c.save();
    c.translate(...contact.at);
    c.rotate(contact.angle);
    c.scale(contact.scale,contact.scale);
    if(action.label)contact.object.label=action.label;
    drawProp(c,action.empty?{...contact.object,state:'empty'}:
      action.opening?{...contact.object,opening:action.progress}:contact.object);
    c.restore();
    const [x,y]=contact.hand;
    if(Math.hypot(x-contact.at[0],y-contact.at[1])<36)oval(x,y,15,18,skin);
    if((action.interaction==='scan'||action.interaction==='scroll') && Math.abs(contact.other[0]-contact.at[0])<25 && Math.hypot(contact.other[0]-x,contact.other[1]-y)>32){
      const [a,b]=contact.other;
      oval(a,b,11,11,skin,3);
    }
    if(action.opening){
      oval(45,229-90*(action.progress??0),13,12,skin,3);
      oval(-46,235,13,12,skin,3);
    }else if(action.interaction==='typing'||action.interaction==='drive'){
      for(const [x,y] of p.arms)oval(x,y,13,12,skin,3);
    }
  }
  c.restore();
}
