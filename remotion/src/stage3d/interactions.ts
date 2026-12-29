import {ease,Motion} from './motion';
import type {Prop,PropState} from './props';

export const interactions=[
  'drink','put_down','wallet','cash','card','scan','take_phone','scroll','call','typing',
  'delivery','unbox','door','chair','enter_car','drive','ride','handshake','handover','eat'
] as const;
export type Interaction=typeof interactions[number];
type Point=[number,number];
const range=(t:number,a:number,b:number)=>ease(Math.max(0,Math.min(1,(t-a)/(b-a))));
const move=(a:Point,b:Point,t:number):Point=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];

export function interaction(kind:Interaction,t:number,actor=0){
  let hand:Point=[70,201],other:Point=[-70,201];
  let object:Prop|undefined;
  let at:Point=[0,0],angle=0,scale=.53;
  let motion:Motion='idle';
  let seated=false;
  let owner=0;
  const lift=range(t,.2,.51);
  const lower=range(t,.68,.93);
  const pick=range(t,.01,.2);
  const grab=(id:number,start:Point,end:Point,state:PropState='initial')=>{
    object={id,state};
    at=move(start,end,lift-lower);
    hand=move(hand,[at[0]-18,at[1]+14],pick*(1-range(t,.93,1)));
  };
  switch(kind){
    case 'drink':
      grab(24,[116,188],[9,72],t>.69?'empty':t>.56?'used':'initial');
      angle=-.27*range(t,.46,.61)*(1-range(t,.65,.82));
      break;
    case 'put_down':
      object={id:24,state:'used'};
      at=move([79,132],[116,188],range(t,0,.75));
      hand=move([at[0]-18,at[1]+14],hand,range(t,.75,1));
      break;
    case 'wallet':grab(12,[81,196],[92,146],t>.4?'open':'initial');break;
    case 'card':grab(14,[89,194],[116,126],t>.5?'paid':'initial');break;
    case 'scan':case 'scroll':case 'call':case 'take_phone':
      grab(0,[74,196],kind==='call'?[104,56]:[94,119],t>.33?'active':'initial');
      if(kind==='scroll'||kind==='scan')other=move(other,[at[0]-17,at[1]+22+Math.sin(t*19)*5],range(t,.35,.5)*(1-range(t,.67,.85)));
      if(kind==='scan'&&object)object.label='Quét mã';
      if(kind==='call')angle=.18*lift;
      break;
    case 'typing':
      object={id:1,state:'active'};
      at=[0,191];scale=.94;motion='type';
      hand=[43,238+Math.sin(t*28)*5];other=[-43,238-Math.sin(t*28)*5];
      break;
    case 'unbox':
      object={id:40,state:t>.5?'open':'initial'};
      at=[0,177];scale=.85;
      hand=move(hand,[55,135],lift);other=move(other,[-55,135],lift);
      break;
    case 'door':motion='reach';hand=move(hand,[135,139],lift-lower);break;
    case 'chair':case 'enter_car':motion='sit';break;
    case 'ride':case 'drive':
      seated=true;
      if(kind==='drive'){object={id:89};at=[0,173];scale=.8;angle=.14*Math.sin(t*7);}
      else{hand=[86,158];other=[-86,158];}
      if(kind==='drive'){hand=[56,160];other=[-56,160];}
      break;
    case 'eat':grab(26,[117,181],[23,60],t>.6?'used':'initial');break;
    case 'cash':case 'delivery':case 'handover':case 'handshake':{
      const id=kind==='cash'?13:kind==='delivery'?40:0;
      const receive=actor===1;
      const arm=receive?other:hand;
      const meet:Point=[receive?-123:123,145+(kind==='handshake'?Math.sin(t*14)*6:0)];
      const phase=range(t,0,.29)*(1-range(t,.76,1));
      const dest=move(arm,meet,phase);
      if(receive)other=dest;
      else hand=dest;
      owner=t<.5?0:1;
      if(kind!=='handshake'&&actor===owner){
        object={id};
        at=dest;
        scale=kind==='delivery'?.74:.47;
      }
      break;
    }
  }
  return {hand,other,at,object,owner,motion,seated,scale,angle};
}
