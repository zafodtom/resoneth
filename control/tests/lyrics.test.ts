import test from "node:test";
import assert from "node:assert/strict";
import {timedLines} from "../src/lyrics.ts";

test("Multiple LRC timestamps, offset, plain and invalid lines",()=>{
  assert.deepEqual(timedLines("[offset:+100]\n[00:03.10][00:01.1]A\n[00:99]B"),[{time:1,text:"A"},{time:3,text:"A"}]);
  assert.deepEqual(timedLines("plain"),[]);
});
