import {test} from "node:test";
import assert from "node:assert/strict";
import {trackDuration} from "../src/audio.ts";
import {countLabel,displayError,providerText} from "../src/providerText.ts";
import type {Now,Track} from "../src/api.ts";

test("stopped/prepared track uses catalog duration, active transport uses decoder duration",()=>{
  const track={duration:140} as Track;
  const now={track,state:"stop",duration:0} as Now;
  assert.equal(trackDuration(now),140);
  assert.equal(trackDuration({...now,state:"play",duration:139.5}),139.5);
  assert.equal(trackDuration({...now,state:"pause",duration:0}),140);
  assert.equal(trackDuration({...now,track:null,duration:140}),0);
  assert.equal(trackDuration({...now,state:"play",queue_unlocked:true,duration:10}),140);
});
test("Czech plural and readable external candidate values",()=>{
  assert.equal(countLabel(1,"návrh","návrhy","návrhů"),"1 návrh");
  assert.equal(countLabel(2,"změnu","změny","změn"),"2 změny");
  assert.equal(countLabel(5,"změnu","změny","změn"),"5 změn");
  assert.equal(providerText("['File', 'AAC', 'Album']"),"File · AAC · Album");
  assert.equal(providerText("none"),"");
  assert.equal(displayError(new Error("Položka nebyla nalezena.")),"Položka nebyla nalezena.");
});
