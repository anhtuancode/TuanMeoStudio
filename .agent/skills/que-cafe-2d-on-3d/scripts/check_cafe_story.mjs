import assert from 'node:assert/strict';
import {build} from 'esbuild';
import {fileURLToPath} from 'node:url';

const output = await build({
  entryPoints:[fileURLToPath(new URL('../src/cafeStory.ts',import.meta.url))],
  bundle:true, write:false, format:'esm'
});
const data = Buffer.from(output.outputFiles[0].contents).toString('base64');
const {checkStory,cafeStory,shotAt} = await import('data:text/javascript;base64,'+data);
assert.equal(checkStory(cafeStory),487);
for(let frame=0;frame<487;frame++){
  const {local,shot}=shotAt(frame,cafeStory);
  assert.ok(local>=0 && local<shot.frames);
}
for(const shots of [
  cafeStory.filter(s=>s.action!=='pay'),
  cafeStory.filter(s=>s.action!=='receive'),
  cafeStory.concat({action:'drink',frames:2}),
  [{action:'offer',frames:2,camera:20},...cafeStory]
])assert.throws(()=>checkStory(shots));
