import {test} from "node:test";
import assert from "node:assert/strict";
import {api} from "../src/api.ts";

test("share concurrent catalog reads only until mutation or completion",async t=>{
  let count=0;
  t.mock.method(globalThis,"fetch",async()=>Response.json(++count));
  const path="/studio/catalog?view=albums";
  const a=api(path),b=api(path);
  assert.equal(a,b);
  const write=api("/manage/edit","POST");
  const fresh=api(path);
  assert.deepEqual(await Promise.all([a,b,write,fresh]),[1,1,2,3]);
  assert.equal(await api(path),4);
  assert.deepEqual(await Promise.all([api("/studio/album-tip"),api("/studio/album-tip")]),[5,6]);
});
test("failed requests never poison retries",async t=>{
  let calls=0;
  t.mock.method(globalThis,"fetch",async()=>++calls===1?Response.json({detail:"offline"},{status:503}):Response.json([]));
  await assert.rejects(api("/studio/jobs"),/offline/);
  assert.deepEqual(await api("/studio/jobs"),[]);
});
