// Units match the character drawing. Each planted foot stays fixed in world space.
export function cafeWalk(frame:number){
  const stride=56;
  const t0=Math.min(1,Math.max(0,frame/48));
  const step=4*t0*t0*(3-2*t0);
  const index=Math.floor(step);
  const t=step-index;
  const ease=t*t*(3-2*t);
  const swing=Math.sin(Math.PI*t);
  const x=step*stride;
  const height=300-7*swing*swing;
  const energy=Math.sin(Math.PI*t0);
  const legs=[0,1].map(side=>{
    const moving=side===index%2;
    const foot=moving?(index-.5+2*ease)*stride:(index+.5)*stride;
    const lift=moving?24*swing:0;
    const dx=foot-x;
    const dy=height-206-lift;
    const length=Math.hypot(dx,dy);
    const bend=Math.sqrt(Math.max(0,53*53-length*length/4));
    return {foot,dx,lift,tilt:moving?Math.sin(2*Math.PI*t)*swing*.5:0,
      kneeX:dx/2+bend*dy/length,kneeY:206+dy/2-bend*dx/length};
  });
  return {x,height,legs,lean:energy*.08,sway:Math.cos(Math.PI*step)*.43*energy};
}
