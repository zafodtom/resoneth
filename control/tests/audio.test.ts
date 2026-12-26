import test from "node:test";
import assert from "node:assert/strict";
import {sourceFormat,outputFormat,progressAt} from "../src/audio.ts";
import type {Now,Track} from "../src/api.ts";
const track:Track={id:"1",title:"Test",artist:"Artist",album:"Album",album_artist:"Artist",genre:"",codec:"FLAC",sample_rate:44100,bits:16,channels:2,duration:120};
test("readable PCM and DSD formats, actual ALSA conversion",()=>{
  assert.equal(sourceFormat(track),"FLAC · 16 bit · 44,1 kHz · stereo");
  const dsd={...track,codec:"DSF",sample_rate:2822400,bits:1};
  assert.equal(sourceFormat(dsd),"DSD64 · 2,8224 MHz · stereo");
  const now:Now={online:true,cursor:0,total:1,mode:"sequential",track:dsd,audio:"RUNNING",format:{format:"S24_LE",rate:"352800 (705600/2)",channels:"2"}};
  assert.equal(outputFormat(now),"DSD → PCM · 24 bit · 352,8 kHz · stereo");
  const dsd128={...dsd,sample_rate:5644800};
  assert.equal(sourceFormat(dsd128),"DSD128 · 5,6448 MHz · stereo");
  assert.equal(outputFormat({...now,track:dsd128,format:{format:"S24_LE",rate:"384000 (768000/2)",channels:"2"}}),"DSD → PCM · 24 bit · 384 kHz · stereo");
  const hires={...track,sample_rate:96000,bits:24};
  assert.equal(outputFormat({...now,track:hires,format:{format:"S24_LE",rate:"96000 (768000/8)",channels:"2"}}),"PCM · 24 bit · 96 kHz · stereo");
  assert.match(outputFormat({...now,track:{...track,channels:4}}),/downmix/);
  assert.equal(outputFormat({...now,audio:"closed"}),"");
});
test("progress interpolates, freezes, and clamps",()=>{
  assert.equal(progressAt(20,120,1250,true),21.25);
  assert.equal(progressAt(20,120,5000,true),22.5);
  assert.equal(progressAt(20,120,1250,false),20);
  assert.equal(progressAt(119,120,1500,true),120);
  assert.equal(progressAt(0,120,-100,true),0);
});
