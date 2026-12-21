import test from "node:test";
import assert from "node:assert/strict";
import {followTarget,followIndex,type FollowSample} from "../src/queueFollow.ts";
const play:FollowSample={base:"a",cursor:5,state:"play",unlocked:false,entry:"e5"};
test("initial play, same-page natural advance, seek and repeated polling",()=>{
  assert.equal(followTarget(null,play),5);
  const next={...play,cursor:6,entry:"e6"};
  assert.equal(followTarget(play,next),6);
  assert.equal(followTarget(next,next),null);
  assert.equal(followTarget(play,{...play,entry:"replacement"}),5);
});
test("pause preserves scroll, resume follows, explicit stop resets once",()=>{
  const pause={...play,state:"pause"},stop={...play,state:"stop",cursor:0,unlocked:true};
  assert.equal(followTarget(play,pause),null);
  assert.equal(followTarget(pause,play),5);
  assert.equal(followTarget(play,stop),0);
  assert.equal(followTarget(stop,stop),null);
  assert.equal(followTarget(play,{...play,state:"stop"}),null);
  assert.equal(followTarget(play,{...play,base:"b"}),5);
});
test("page boundary, stale page, expanded queue and final row",()=>{
  const page=Array.from({length:30},(_,position)=>({position}));
  assert.equal(followIndex(6,0,page,32,false),6);
  assert.equal(followIndex(30,30,page,32,false),null);
  assert.equal(followIndex(31,30,[{position:30},{position:31}],32,false),1);
  assert.equal(followIndex(29,0,page,32,true),null);
  assert.equal(followIndex(31,0,[...page,{position:30},{position:31}],32,true),31);
  assert.equal(followIndex(0,0,[],0,false),0);
});
