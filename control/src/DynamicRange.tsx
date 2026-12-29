import {useEffect,useState} from "react";
import {api} from "./api";

type Job={state:string;release?:string;index?:number;total?:number;errors?:number};
type List={coverage:{total:number;measured:number};job:Job;online:boolean};
const labels:Record<string,string>={running:"Měření",paused:"Pozastaveno po skladbě",completed:"Dokončeno",cancelled:"Zrušeno",partial:"Část skladeb bez výsledku",stale:"Album se změnilo"};
export function DynamicRange(){
 const [list,show]=useState<List|null>(null);
 const [error,warn]=useState(""),[busy,wait]=useState(false),[revision,refresh]=useState(0);
 useEffect(()=>{
  let live=true,timer:number;
  async function load(){
   try{
    const next=await api<List>("/import/dr/status");
    if(live){warn("");show(next);}
   }catch(e){if(live)warn(String(e));}
   finally{if(live)timer=window.setTimeout(load,4000);}
  }
  timer=window.setTimeout(load,200);
  return ()=>{live=false;clearTimeout(timer);};
 },[revision]);
 async function run(action:string,id:string){
  wait(true);warn("");
  try{await api("/import/dr/"+encodeURIComponent(id)+"/"+action,"POST",{});refresh(n=>n+1);}
  catch(e){warn(String(e));}finally{wait(false);}
 }
 const job=list?.job,active=job&&["running","paused"].includes(job.state);
 return <section className="panel studio-panel">
 <h2>Měření dynamického rozsahu</h2>
 {list&&<p>Pokrytí · {list.coverage.measured} / {list.coverage.total}</p>}
 {error&&<p role="alert">{error}</p>}
 {list&&!list.online&&<p>Import Worker není dostupný. Uložené výsledky lze prohlížet.</p>}
 {job?.release&&<div className="s-tools"><span role="status">{labels[job.state]} · {job.index}/{job.total} · bez výsledku {job.errors}</span>
 <strong>{job.release==="all"?"Celá knihovna":"Album"}</strong>
 {active&&<><button disabled={busy} onClick={()=>void run(job.state==="paused"?"resume":"pause",job.release!)}>{job.state==="paused"?"Pokračovat":"Pozastavit po skladbě"}</button>
 <button disabled={busy} onClick={()=>void run("cancel",job.release!)}>Zrušit měření</button></>}</div>}
 <button disabled={!list?.online||busy||active} onClick={()=>void run("start_missing","all")}>Změřit chybějící DR v celé knihovně</button>
 <details><summary>Pokročilé</summary>
 <button disabled={!list?.online||busy||active} onClick={()=>void run("remeasure","all")}>Přeměřit celou knihovnu</button></details>
 </section>;
}
