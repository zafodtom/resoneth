import {useCallback,useEffect,useRef,useState} from "react";
import {api} from "./api";
import {usePolling} from "./ui";
import {decimal,tracks} from "./format";
import {duration} from "./ScanProgress";
import {confirmAction} from "./confirm";
import {Icon} from "./Icon";
type Job={state:string;release?:string;action?:string;index?:number;total?:number;errors?:number;success?:number;elapsed?:number;current?:string;pending?:[string,string][];queued_error?:string;updated?:number;reused?:number};
type List={coverage:{total:number;measured:number}|null;job:Job;online:boolean};
const labels:Record<string,string>={idle:"Připraveno",running:"Měření",paused:"Pozastaveno",completed:"Dokončeno",cancelled:"Zastaveno",partial:"Část skladeb bez výsledku",stale:"Obsah se změnil"};
export function DynamicRange({album,onMeasured}:{album?:string;onMeasured?:()=>void}={}){
 const [revision,refresh]=useState(0),[busy,wait]=useState(false),[error,warn]=useState("");
 const {value:list,error:readError}=usePolling(useCallback(()=>api<List>("/import/dr/status"+(album?"?include_coverage=false":"")),[album]),3000,null as List|null,revision);
 const job=list?.job,active=!!job&&["running","paused"].includes(job.state),mine=!!job&&(album?job.release===album:job.release==="all"),queued=job?.pending?.some(([id])=>id===album);
 const previous=useRef("");
 useEffect(()=>{
  if(!album||!job)return;
  const key=mine?job.state+":"+job.index:queued?"queued":"";
  if(previous.current!==key&&mine&&(!active||job.index))onMeasured?.();
  previous.current=key;
 },[album,mine,queued,job?.state,job?.index]);
 async function run(action:string,id:string){
  if(busy)return;
  if(action==="remeasure"&&!album&&!await confirmAction("Přeměřit DR všech podporovaných skladeb? Měření může trvat dlouho."))return;
  wait(true);warn("");
  try{await api("/import/dr/"+encodeURIComponent(id)+"/"+action,"POST",{});refresh(n=>n+1);}
  catch(e){warn(String(e));}finally{wait(false);}
 }
 const status=job?.release&&<div className="dr-progress">
  <strong role="status">{labels[job.state]||job.state} · {job.release==="all"?"Celá knihovna":"Album"}</strong>
  <progress aria-label="Průběh měření DR" value={job.index??0} max={Math.max(1,job.total??1)}/>
  <small>{decimal(job.index,0)} / {decimal(job.total,0)} · změřeno {job.success==null?"dosud bez výsledku":decimal(job.success,0)} · chyby {job.errors==null?"dosud bez výsledku":decimal(job.errors,0)} · {duration(job.elapsed??0)}</small>
  {job.current&&<small title={job.current}>{job.current.split("/").at(-1)}</small>}
  {!!job.pending?.length&&<small>Čekající úlohy: {decimal(job.pending.length,0)}</small>}{job.queued_error&&<small role="alert">Čekající album nelze změřit. Zkontrolujte dostupnost a formát.</small>}
  {active&&(!album||mine)&&<div className="s-tools"><button disabled={busy||!list?.online} onClick={()=>void run(job.state==="paused"?"resume":"pause",job.release!)}>{job.state==="paused"?"Pokračovat":"Pozastavit po skladbě"}</button>
  <button disabled={busy} onClick={()=>void run("cancel",job.release!)}><Icon name="stop"/> Zastavit</button></div>}
 </div>;
 return <section className={album?"dr-album":"panel studio-panel dr-tools"}>
 {!album&&<><h2>Měření dynamického rozsahu</h2>{list?.coverage?<p role="status">Pokrytí · {decimal(list.coverage.measured,0)} / {decimal(list.coverage.total,0)} · {decimal(list.coverage.total?100*list.coverage.measured/list.coverage.total:0)} %</p>:<p>Načítám stav…</p>}</>}
 {(error||readError)&&<p role="alert">{error||readError}</p>}
 {list&&!list.online&&<small>Import Worker není dostupný. Uložené výsledky lze prohlížet.</small>}
 {album?<><button disabled={!list?.online||busy||queued||(active&&mine)||job?.state==="paused"} onClick={()=>void run("remeasure",album)}><Icon name="wave"/> Změřit DR</button>{queued&&<small role="status">Album čeká na měření.</small>}{mine&&status}</>:
 <>{status}<button className="primary" disabled={!list?.online||busy||active||!!job?.pending?.length} onClick={()=>void run("start_missing","all")}>Změřit chybějící DR v celé knihovně</button>
 <details><summary>Pokročilé</summary><button disabled={!list?.online||busy||active||!!job?.pending?.length} onClick={()=>void run("remeasure","all")}>Přeměřit celou knihovnu</button><p className="muted">Platné výsledky zůstávají zachovány při chybě. Audio běžné knihovny se nemění.</p></details></>}
 </section>;
}
