import {build} from 'esbuild';
import assert from 'node:assert/strict';
const source=await build({stdin:{contents:`
export {cameras,cameraMoves,cameraPlan} from './src/stage3d/cameras';
export {interactions,interaction} from './src/stage3d/interactions';
export {motions,pose,joint,footAt} from './src/stage3d/motion';
export {expressions,expression} from './src/stage3d/expressions';
export {cast} from './src/stage3d/wardrobe';
export {props,vehicles} from './src/stage3d/props';
export {places} from './src/stage3d/locations';
`,resolveDir:import.meta.dirname+'/..'},bundle:true,format:'esm',write:false});
const stage=await import('data:text/javascript;base64,'+Buffer.from(source.outputFiles[0].contents).toString('base64'));
for(const [list,count] of [[stage.cast,16],[stage.expressions,30],[stage.places,30],[stage.props,100],[stage.vehicles,8],[stage.motions,60]]){
  assert.equal(list.length,count);
  assert.equal(new Set(list.map(entry=>typeof entry==='string'?entry:entry.name??entry[0])).size,count);
}
assert.equal(stage.cameras.length,15);
for(const move of stage.cameraMoves)for(let i=0;i<15;i++)
  assert.ok(Object.values(stage.cameraPlan(i,.5,move)).every(Number.isFinite));
assert.equal(stage.interactions.length,20);
for(const kind of stage.interactions){
  for(let i=0;i<=100;i++){
    const a=stage.interaction(kind,i/100);
    const b=stage.interaction(kind,i/100,1);
    assert.ok([...a.hand,...a.other,...a.at].every(Number.isFinite));
    if(['cash','delivery','handover'].includes(kind))assert.equal(Number(!!a.object)+Number(!!b.object),1);
    if(a.object)assert.ok(stage.props[a.object.id]);
  }
}
for(const motion of stage.motions){
  for(let frame=0;frame<=60;frame++){
    const p=stage.pose({motion,progress:frame/60});
    assert.ok(p.arms.flat().every(Number.isFinite));
    assert.ok(p.sit>=0&&p.sit<=1);
    assert.ok(Math.abs(p.shift)<=1.1);
    for(const [x,y] of p.arms)assert.ok(Math.hypot(Math.abs(x)-42,y-119)<150);
  }
}
for(let mood=0;mood<30;mood++)assert.ok(Object.values(stage.expression({mood})).every(Number.isFinite));
assert.deepEqual(stage.joint([0,0],[6,0],5,1),[3,4]);
for(const motion of ['walk','run','back','sneak']){
  for(const k of [-1,1]){
    let last;
    for(let frame=0;frame<=120;frame++){
      const p=stage.pose({motion,progress:frame/120});
      const foot=stage.footAt(p,k);
      const current=foot.planted?p.shift*100+foot.x:undefined;
      if(last!==undefined&&current!==undefined)assert.ok(Math.abs(last-current)<1e-6);
      last=current;
    }
  }
}
console.log('16 cast, 30 expressions, 30 places, 100 props, 8 vehicles, 60 motions × 61 frames');
