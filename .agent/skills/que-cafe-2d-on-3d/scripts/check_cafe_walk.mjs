// Run with Node 24. Compare world positions only while the foot is planted.
import assert from 'node:assert/strict';
import {cafeWalk} from '../src/cafeWalk.ts';

for (let frame = 0; frame <= 48; frame++) {
  const pose = cafeWalk(frame);
  const next = cafeWalk(frame+1);
  assert.ok(pose.legs.some(leg=>leg.lift===0));
  for (const [index,leg] of pose.legs.entries()) {
    const following = next.legs[index];
    if (leg.lift===0 && following.lift===0) {
      assert.equal(leg.foot,following.foot);
    }
    assert.ok(Math.abs(Math.hypot(leg.kneeX,leg.kneeY-206)-53)<.001);
    assert.ok(Math.abs(Math.hypot(leg.dx-leg.kneeX,pose.height-leg.lift-leg.kneeY)-53)<.001);
  }
}
assert.equal(cafeWalk(0).x,0);
assert.equal(cafeWalk(48).x,cafeWalk(49).x);
