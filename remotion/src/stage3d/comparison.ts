import {painter,ink,cream} from './cast';

export type Comparison={title:string;left:string;right:string;note:string;prefer?:'left'|'right'|null;mode?:string};
export function comparison(c:CanvasRenderingContext2D,info:Comparison,progress:number){
  const {path,box,oval}=painter(c);
  const {left,right,prefer,note,title}=info;
  const text=(label:string,x:number,y:number,size:number,color=ink)=>{
    c.fillStyle=color;
    c.font='bold '+size+'px Arial';
    c.textAlign='center';
    c.fillText(label,x,y,462);
  };
  box(18,18,504,221,'#fff7e6',24,4);
  text(title,270,59,29);
  const mode=info.mode;
  const enter=Math.min(1,progress*5);
  if(mode==='difference'||mode==='saving'){
    const accent=mode==='saving'?'#217a68':'#b84436';
    text(left+' − '+right,270,106,32);
    box(64,125,412,84,accent,17,0);
    text(note,270,178,34,cream);
    return;
  }
  if(mode==='zero'||mode==='cart'||mode==='offer'){
    const offer=mode==='offer';
    const fill=offer?'#b35028':'#217a68';
    box(47,78,446,100,fill,16,0);
    if(mode==='zero'){
      text('0đ',270,151,68,cream);
    }else{
      const label=offer?'Mua thêm '+left:'Phí ship 0đ';
      text(label,270,140,38,cream);
      if(!offer){
        path('M77 116H119L112 140H83L75 107H63','',5,cream);
        oval(90,151,5,5,cream,0);oval(108,151,5,5,cream,0);
      }
    }
    text(note,270,213,25);
    return;
  }
  if(mode==='wallet'){
    box(56,81,106,80,'#a65339',12);
    box(61,88,95,63,'#d68545',9,0);
    box(116,105,53,28,'#86482e',6);
    oval(144,119,5,5,cream,0);
    text(right,324,138,45,'#325d7c');
    text(note,270,211,25);
    return;
  }
  for(const [i,value] of [left,right].entries()){
    const x=i?386:154;
    const preferred=prefer===(i?'right':'left');
    const fill=preferred?'#217a68':prefer?'#b84436':i?'#325d7c':'#b35028';
    c.save();
    c.translate(x,128);
    const scale=.94+.06*enter;
    c.scale(scale,scale);
    box(-105,-43,210,88,fill,15,0);
    if(i===0){
      path('M-74 -12H-47L-51 9H-70L-76 -20H-82','',4,cream);
      oval(-66,17,4,4,cream,0);oval(-53,17,4,4,cream,0);
    }else{
      box(-81,-11,27,23,cream,3,0);
      path('M-54 -6H-44L-39 5V12H-54Z',cream,0);
      oval(-72,13,5,5,ink,2);oval(-46,13,5,5,ink,2);
    }
    text(value,25,10,29,cream);
    c.restore();
  }
  text(note,270,210,25,ink);
}
