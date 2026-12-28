import React from "react";
import type {Job} from "./api";
export function duration(seconds:number){
  const s=Math.floor(seconds||0);
  return [s>=3600&&Math.floor(s/3600)+" h",s>=60&&Math.floor(s%3600/60)+" min",s<3600&&(s%60)+" s"].filter(Boolean).join(" ");
}
export function scanMessage(message:string){
  const translations:Record<string,string>={
    "Catalog entries retained; no files modified":"Záznamy katalogu zachovány, žádné soubory nebyly změněny.",
    "Scan interrupted or music root unavailable; existing catalog retained":"Indexace přerušena nebo zdroj hudby není dostupný. Stávající katalog zachován.",
    "Music root is unavailable":"Zdroj hudby není dostupný.",
    "Music source unavailable":"Zdroj hudby není dostupný.",
    "No audio files found":"Nenalezeny žádné zvukové soubory.",
    "Scan interrupted":"Indexace přerušena.",
    "Scan cancelled":"Indexace zrušena.",
    "Scan completed":"Indexace dokončena.",
    "Some files could not be read":"Některé soubory nelze přečíst."
  };
  return translations[message.trim().replace(/\.$/,"")]||message;
}
export function ScanProgress({job:j}:{job:Job}){
  const rate=j.elapsed?j.scanned/j.elapsed:0;
  const percent=j.total?Math.min(100,Math.floor(j.scanned*100/j.total)):0;
  const eta=j.state==="running"&&rate&&j.total?Math.max(0,(j.total-j.scanned)/rate):0;
  return <div className="s-progress">
    {!j.ended&&<progress max={100} value={j.total?percent:undefined}/>}
    <small>{j.total==null&&!j.ended?"Hledám soubory…":j.scanned+(j.total?" / "+j.total+" · "+percent+" %":"")+" zpracováno"}
      {" · "+j.changed+" načteno · "+j.errors+" chyb · "+duration(j.elapsed)}
      {rate>0&&" · "+rate.toLocaleString("cs-CZ",{maximumFractionDigits:1})+" soub./s"}{eta>0&&" · zbývá asi "+duration(eta)}</small>
    {j.message&&<p>{scanMessage(j.message)}</p>}
  </div>;
}
