export const motions=[
  'idle','breathe','blink','look','weight','nod','tilt','stretch',
  'walk','run','jump','back','turn','sidestep','sneak','skip','stop','step',
  'sit','stand','bend','crouch','kneel','lean',
  'point','wave','fold','scratch','reach','raise','shrug','clap','thumb','count',
  'startle','recoil','head_hold','sigh','laugh','cry','cheer','shiver','relax','think',
  'agree','disagree','explain','listen','greet','argue',
  'phone','drink','grab','release','type','scroll','pay','open','eat','carry'
] as const;
export type Motion=typeof motions[number];
import type {Interaction} from './interactions';
export type Action={label?:string;opening?:boolean;empty?:boolean;motion?:Motion;progress?:number;distance?:number;seated?:boolean;interaction?:Interaction;actorIndex?:number};
type Point=[number,number];
export const ease=(t:number)=>t*t*(3-2*t);
const blend=(a:number,b:number,t:number)=>a+(b-a)*t;
export function joint(a:Point,b:Point,length:number,side:number):Point{
  const x=b[0]-a[0],y=b[1]-a[1];
  const d=Math.max(.001,Math.hypot(x,y));
  const bend=Math.sqrt(Math.max(0,length*length-d*d/4))*side;
  return [(a[0]+b[0])/2-bend*y/d,(a[1]+b[1])/2+bend*x/d];
}

export function pose({motion='idle',progress=0,distance=1.1,seated=false}:Action){
  const t=Math.min(1,Math.max(0,progress));
  const u=ease(t),pulse=Math.sin(t*Math.PI),beat=Math.sin(t*Math.PI*4);
  let sit=seated?1:0;
  let rise=0,lean=0,tilt=0,shift=0,sway=0,stride=0;
  const arms:Point[]=[[-70,201],[70,201]];
  const hand=(index:number,x:number,y:number,w=pulse)=>{
    const [a,b]=arms[index];
    arms[index]=[blend(a,x,w),blend(b,y,w)];
  };
  const both=(x:number,y:number,w=pulse)=>{
    hand(0,-x,y,w);
    hand(1,x,y,w);
  };
  const walking=['walk','run','back','sidestep','skip','sneak','stop','step'].includes(motion);
  let step=0;
  if(walking){
    stride=motion==='run'?48:motion==='sneak'?22:34;
    const sign=motion==='back'?-1:1;
    const travel=motion==='stop'?2*t-t*t:motion==='step'?u:t;
    shift=sign*distance*travel;
    step=shift*100/stride;
    lean=sign*(motion==='run'?.22:motion==='sneak'?.15:.07)*pulse;
    sway=Math.sin(step*Math.PI)*.6;
    rise=Math.sin(step*Math.PI)**2*(motion==='run'?15:5);
    if(motion==='skip')rise+=Math.abs(beat)*12;
    if(motion==='sneak')sit=.22*pulse;
  }
  switch(motion){
    case 'breathe':rise=3*pulse;break;
    case 'look':tilt=.23*beat;break;
    case 'weight':lean=.12*beat;break;
    case 'nod':case 'agree':tilt=.16*beat;rise=-6*pulse;break;
    case 'tilt':tilt=.27*pulse;break;
    case 'stretch':both(75,25);rise=6*pulse;break;
    case 'jump':rise=95*pulse*pulse;both(110,45);break;
    case 'turn':lean=.08*beat;break;
    case 'sit':sit=u;lean=.13*pulse;break;
    case 'stand':sit=1-u;lean=.16*pulse;break;
    case 'bend':lean=.43*pulse;both(56,231);break;
    case 'crouch':sit=pulse;lean=.22*pulse;break;
    case 'kneel':sit=.83*pulse;break;
    case 'lean':lean=-.26*pulse;break;
    case 'point':hand(1,157,99);break;
    case 'wave':hand(1,128+15*beat,45);break;
    case 'fold':hand(0,19,152);hand(1,-19,170);break;
    case 'scratch':hand(1,106,26+12*beat);tilt=-.12*pulse;break;
    case 'reach':hand(1,143,152);lean=.18*pulse;break;
    case 'raise':hand(1,123,11);break;
    case 'shrug':both(116,107);rise=7*pulse;break;
    case 'clap':both(7+25*Math.abs(beat),147);break;
    case 'thumb':hand(1,92,115);break;
    case 'count':hand(1,87,101+10*beat);break;
    case 'startle':both(110,77);rise=19*pulse;break;
    case 'recoil':lean=-.18*pulse;shift=-.27*pulse;both(101,119);break;
    case 'head_hold':both(105,58);tilt=.1*beat;break;
    case 'sigh':rise=-8*pulse;tilt=.2*pulse;break;
    case 'laugh':tilt=.14*beat;rise=5*beat;hand(1,19,102);break;
    case 'cry':hand(1,33,42);tilt=.08*beat;break;
    case 'cheer':both(104,19);rise=10*beat;break;
    case 'shiver':lean=.03*beat;both(34,140);break;
    case 'relax':lean=-.14*pulse;tilt=-.16*pulse;break;
    case 'think':hand(1,30,83);tilt=.17*pulse;break;
    case 'disagree':tilt=.2*beat;break;
    case 'explain':hand(1,113,106+beat*13);hand(0,-86,127);break;
    case 'listen':tilt=-.11*pulse;break;
    case 'greet':hand(1,106,63);break;
    case 'argue':both(104,144+beat*19);lean=.12*pulse;break;
    case 'phone':hand(1,97,95,u);break;
    case 'drink':hand(1,45,102);tilt=-.13*pulse;break;
    case 'grab':hand(1,115,168,u);break;
    case 'release':hand(1,115,168,1-u);break;
    case 'type':both(52,155+beat*6);break;
    case 'scroll':hand(1,91,124);hand(0,49,120+beat*16);break;
    case 'pay':hand(1,143,128);break;
    case 'open':both(56,131-18*beat);break;
    case 'eat':hand(1,49,76);break;
    case 'carry':both(52,158,1);break;
  }
  return {arms,step,walking,shift,lean,tilt,sit,rise,sway,stride};
}

export function footAt(p:ReturnType<typeof pose>,k:number){
  const phase=((p.step+(k===1?0:1))%2+2)%2;
  const planted=p.walking&&phase>=1;
  const x=(phase<1?phase-.5:1.5-phase)*p.stride;
  return {x,planted,lift:p.walking&&!planted?Math.sin(phase*Math.PI)*26:0};
}
