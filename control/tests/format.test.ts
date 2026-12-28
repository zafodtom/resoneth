import test from "node:test";
import assert from "node:assert/strict";
import {tracks,decimal,filesCount,albumTime,reason} from "../src/format.ts";
import {api,clock} from "../src/api.ts";

test("Czech units distinguish zero and missing data",()=>{
  assert.deepEqual([0,1,2,5].map(tracks),["0 skladeb","1 skladba","2 skladby","5 skladeb"]);
  assert.equal(filesCount(3),"3 soubory");
  assert.equal(decimal(31.6),"31,6");
  assert.equal(clock(undefined),"—");
  assert.equal(clock(0),"0:00");
  assert.equal(albumTime(0),"0 s");
  assert.equal(albumTime(4100),"1 h 8 min");
  assert.equal(reason("duration,genre"),"Délka, Žánr");
});
test("shared pending reads expire after a write and 504 has an actionable result",async()=>{
  const original=globalThis.fetch;
  try{
    let count=0;
    globalThis.fetch=async()=>new Response(JSON.stringify(++count));
    const a=api("/players"),b=api("/players");
    assert.equal(a,b);
    await api("/transport","POST");
    await api("/players");
    assert.equal(count,3);
    globalThis.fetch=async()=>new Response("",{status:504});
    await assert.rejects(api("/preview","POST"),/Časový limit/);
  }finally{globalThis.fetch=original;}
});
