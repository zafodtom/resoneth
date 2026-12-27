import type {Now,Track} from "./api";

export function channels(n?:number|null){
  return n===2?"stereo":n===1?"mono":n? n+" kanály":"";
}
export function sourceFormat(t:Track){
  const rate=t.sample_rate??0;
  if(["DSF","DFF","DSD"].includes(t.codec.toUpperCase())){
    return [rate? "DSD"+Math.round(rate/44100):"DSD",rate? (rate/1e6).toLocaleString("cs",{maximumFractionDigits:4})+" MHz":"",channels(t.channels)].filter(Boolean).join(" · ");
  }
  return [t.codec,t.bits? t.bits+" bit":"",rate? (rate/1000).toLocaleString("cs")+" kHz":"",channels(t.channels)].filter(Boolean).join(" · ");
}
export function outputFormat(now:Now){
  const f=now.format;
  if(now.audio!=="RUNNING"||!f?.rate)return "";
  const rate=parseInt(f.rate,10);
  const bits=f.format?.match(/^S(\d+)/)?.[1];
  const converted=now.track&&["DSF","DFF","DSD"].includes(now.track.codec.toUpperCase());
  return [converted?"DSD → PCM":"PCM",bits?bits+" bit":f.format,Number.isFinite(rate)?(rate/1000).toLocaleString("cs")+" kHz":"",channels(Number(f.channels)),now.track?.channels&&Number(f.channels)>0&&now.track.channels>Number(f.channels)?"downmix":""].filter(Boolean).join(" · ");
}
export function progressAt(elapsed:number,duration:number,ageMs:number,playing:boolean){
  return Math.max(0,Math.min(duration,elapsed+(playing?Math.max(0,Math.min(ageMs,2500))/1000:0)));
}

// The stopped cursor points at the prepared track, not at an active decoder.
export function trackDuration(now:Now){
  if(!now.track)return 0;
  if(now.state!=="stop"&&!now.queue_unlocked&&(now.duration??0)>0)return now.duration!;
  return now.track.duration??0;
}
