import test from "node:test";
import assert from "node:assert/strict";
import {timedLines} from "../src/lyrics.ts";

test("Multiple LRC timestamps, offset, plain and invalid lines",()=>{
  assert.deepEqual(timedLines("[offset:+100]\n[00:03.10][00:01.1]A\n[00:99]B"),[{time:1,text:"A"},{time:3,text:"A"}]);
  assert.deepEqual(timedLines("plain"),[]);
});

import {activeLine,translatedLines} from "../src/lyrics.ts";
test("Translation only follows an explicit mapping or its own timestamps",()=>{
  const original=timedLines("[00:02]One\n[00:04]Two");
  const text="Jedna\nMezihra\nDva";
  assert.deepEqual(translatedLines(text,"",original),[]);
  assert.deepEqual(translatedLines(text,"1,0,9",original),[]);
  const lines=translatedLines(text,"1,0,2",original);
  assert.equal(activeLine(lines,1),-1);
  assert.equal(activeLine(lines,2),0);
  assert.equal(activeLine(lines,4),2);
  assert.equal(activeLine(lines,3),0);
  assert.equal(translatedLines("[00:08]Dva","1",original)[0].time,8);
});
