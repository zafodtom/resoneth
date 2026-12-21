import React from "react";
import type {Job} from "./api";
export function duration(seconds:number){
  const s=Math.floor(seconds||0);
  return [s>=3600&&Math.floor(s/3600)+" h",s>=60&&Math.floor(s%3600/60)+" min",s<3600&&(s%60)+" s"].filter(Boolean).join(" ");
}
export function ScanProgress({job:j}:{job:Job}){
  const rate=j.elapsed?j.scanned/j.elapsed:0;
  const percent=j.total?Math.min(100,Math.floor(j.scanned*100/j.total)):0;
  const eta=j.state==="running"&&rate&&j.total?Math.max(0,(j.total-j.scanned)/rate):0;
  return <div className="s-progress">
    {!j.ended&&<progress max={100} value={j.total?percent:undefined}/>}
    <small>{j.total==null&&!j.ended?"Hledám soubory…":j.scanned+(j.total?" / "+j.total+" · "+percent+" %":"")+" zpracováno"}
      {" · "+j.changed+" načteno · "+j.errors+" chyb · "+duration(j.elapsed)}
      {rate>0&&" · "+rate.toFixed(1)+" soub./s"}{eta>0&&" · zbývá asi "+duration(eta)}</small>
    {j.message&&<p>{j.message}</p>}
  </div>;
}
