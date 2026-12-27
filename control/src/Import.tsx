import React,{useEffect,useRef,useState} from "react";
import {api} from "./api";

type Item={path:string;role:string;selected:boolean;size:number;effective?:Record<string,string>;original?:Record<string,string>;technical?:Record<string,unknown>;analysis?:Record<string,unknown>;error?:string};
type Brief={id:string;source:string;revision:number;state:string;files:number};
type Draft={id:string;revision:number;state:string;source_key:string;payload:{kind:string;files:Item[];links?:{provider:string;external_id:string}[];analysis_error?:string}};
type Plan={hash:string;revision:number;target:string;files:{source:string;dest:string;changes:Record<string,string>}[];excluded:string[];blockers:string[];warnings:string[];candidates:{id:string;title:string;artist:string;folder:string;reason:string;comparison?:{old:Record<string,unknown>;new:Record<string,unknown>|null;match:string}[]}[]};
type Job={id:string;draft_id:string;revision:number;plan_hash:string;state:string;error?:string};
type ProviderResult={token:string;state:string;retry:number;hits:{external_id:string;name:string;year:string;credit:string;detail:string}[]};
const names:Record<string,string>={stabilizing:"Čeká na dokončení kopírování",draft:"Rozpracováno",analyzing:"Analýza",confirmed:"Potvrzeno",paused:"Pozastaveno",staging:"Pracovní kopie",waiting_safe:"Čeká na indexaci",publishing:"Publikace",recovery_required:"Vyžaduje obnovu",rolling_back:"Vrací se do pracovní složky",completed:"Dokončeno",cancelled:"Zrušeno",failed:"Selhání",rolled_back:"Vráceno"};
const fields:Record<string,string>={albumartist:"Interpret alba",artist:"Interpret skladby",album:"Album",title:"Název",date:"Rok vydání",originaldate:"Původní rok",tracknumber:"Číslo skladby",tracktotal:"Počet skladeb",discnumber:"Disk",disctotal:"Počet disků",genre:"Žánr",label:"Vydavatelství",catalognumber:"Katalogové číslo",edition:"Vydání"};
const state=(s:string)=>names[s]||s;
export function ImportWorkspace(){
 const [list,setList]=useState<Brief[]>([]),[jobs,setJobs]=useState<Job[]>([]),[worker,setWorker]=useState({configured:false,online:false});
 const [draft,setDraft]=useState<Draft|null>(null),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[plan,setPlan]=useState<Plan|null>(null);
 const [mergeId,setMergeId]=useState("");
 const [action,setAction]=useState("add"),[provider,setProvider]=useState("Discogs"),[hits,setHits]=useState<ProviderResult|null>(null),[bulk,setBulk]=useState({field:"albumartist",value:""}),[split,setSplit]=useState<string[]>([]);
 const live=useRef(true);const selected=useRef<{id:string;revision:number;state:string;dirty:boolean}|null>(null);
 selected.current=draft?{id:draft.id,revision:draft.revision,state:draft.state,dirty}:null;
 async function refresh(){
  const [l,j,w]=await Promise.all([api<Brief[]>("/import/drafts"),api<Job[]>("/import/jobs"),api<typeof worker>("/import/status")]);
  if(!live.current)return;setList(l);setJobs(j);setWorker(w);
  const old=selected.current,next=l.find(x=>x.id===old?.id);
  if(old&&!old.dirty&&next&&(next.revision!==old.revision||next.state!==old.state)){
   const d=await api<Draft>("/import/drafts/"+old.id);if(live.current&&selected.current?.id===old.id&&!selected.current?.dirty){setDraft(d);setPlan(null);}
  }
 }
 useEffect(()=>{live.current=true;const load=()=>void refresh().catch(e=>{if(live.current)setError(String(e));});load();const timer=setInterval(load,3000);return()=>{live.current=false;clearInterval(timer);};},[]);
 async function run(fn:()=>Promise<void>){if(busy)return;setBusy(true);setError("");try{await fn();await refresh();}catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}}
 async function open(id:string){if(dirty&&!window.confirm("Zahodit neuložené změny?"))return;setDraft(await api<Draft>("/import/drafts/"+id));setDirty(false);setPlan(null);setHits(null);setSplit([]);}
 function change(path:string,patch:Partial<Item>){setDraft(d=>d&&({...d,payload:{...d.payload,files:d.payload.files.map(f=>f.path===path?{...f,...patch}:f)}}));setDirty(true);setPlan(null);}
 function applyBulk(){setDraft(d=>d&&({...d,payload:{...d.payload,files:d.payload.files.map(f=>f.role==="audio"&&f.selected?{...f,effective:{...f.effective,[bulk.field]:bulk.value}}:f)}}));setDirty(true);setPlan(null);}
 const editable=draft?.state==="draft"&&!busy;
 const path=draft?"/import/drafts/"+draft.id:"";
 return <section className="panel studio-panel">
 <div className="s-tools"><button disabled={busy} onClick={()=>void run(async()=>{await api("/import/discover","POST",{});})}>Vyhledat nová alba</button>
 <small role="status">{worker.online?"Import Worker dostupný":worker.configured?"Čekám na Import Worker":"Import Worker není povolený"}</small></div>
 {error&&<p role="alert">{error}</p>}
 <div className="s-tools">{list.map(d=><button key={d.id} aria-pressed={draft?.id===d.id} disabled={busy} onClick={()=>void run(()=>open(d.id))}>{d.source} · {d.files} · {state(d.state)}</button>)}</div>
 {!list.length&&<p className="muted">Vložte nové album do _nove. Návrh se připraví po stabilizaci souborů.</p>}
 {draft&&<><h2>{draft.source_key}</h2><p>{state(draft.state)} · revize {draft.revision}</p>
 <div className="s-tools"><label>Typ <select disabled={!editable} value={draft.payload.kind} onChange={e=>{setDraft({...draft,payload:{...draft.payload,kind:e.target.value}});setDirty(true);setPlan(null);}}>
 {["album","compilation","soundtrack","singles"].map((k,i)=><option key={k} value={k}>{["Album","Kompilace","Soundtrack","Singles"][i]}</option>)}</select></label>
 <button disabled={!editable||!dirty} onClick={()=>void run(async()=>{const files=Object.fromEntries(draft.payload.files.filter(f=>f.role!=="unknown").map(f=>[f.path,{selected:f.selected,...(f.role==="audio"?{tags:f.effective||{}}:{})}]));setDraft(await api<Draft>(path,"PATCH",{revision:draft.revision,kind:draft.payload.kind,files}));setDirty(false);setPlan(null);})}>Uložit návrh</button>
 <button disabled={!editable||dirty||!worker.online} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/analyze","POST",{revision:draft.revision}));setPlan(null);})}>Ověřit soubory</button>
 {draft.state==="paused"?<button disabled={busy} onClick={()=>void run(async()=>setDraft(await api<Draft>(path+"/resume","POST",{revision:draft.revision})))}>Obnovit návrh</button>:<button disabled={!editable||dirty} onClick={()=>void run(async()=>setDraft(await api<Draft>(path+"/pause","POST",{revision:draft.revision})))}>Pozastavit návrh</button>}
 <button disabled={!editable||dirty||!split.length} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/group","POST",{revision:draft.revision,paths:split}));setSplit([]);setPlan(null);})}>Rozdělit vybrané soubory</button>
 <select aria-label="Návrh ke sloučení" value={mergeId} onChange={e=>setMergeId(e.target.value)}><option value="">Připojit další návrh</option>{list.filter(x=>x.id!==draft.id&&x.state==="draft").map(x=><option key={x.id} value={x.id}>{x.source}</option>)}</select>
 <button disabled={!editable||dirty||!mergeId} onClick={()=>void run(async()=>{const other=list.find(x=>x.id===mergeId);if(!other)return;setDraft(await api<Draft>(path+"/merge","POST",{revision:draft.revision,other:other.id,other_revision:other.revision}));setMergeId("");setPlan(null);})}>Sloučit</button>
 </div>
 <div className="s-tools"><label>Hromadně <select value={bulk.field} onChange={e=>setBulk({...bulk,field:e.target.value})}>{Object.entries(fields).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><input aria-label="Hromadná hodnota" value={bulk.value} onChange={e=>setBulk({...bulk,value:e.target.value})}/><button disabled={!editable} onClick={applyBulk}>Použít na vybrané skladby</button></div>
 {draft.payload.analysis_error&&<p role="alert">Analýza selhala. {draft.payload.analysis_error}</p>}
 <div className="s-tools"><button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:f.role!=="unknown"}))}});setDirty(true);setPlan(null);}}>Vybrat vše známé</button><button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:f.role==="audio"}))}});setDirty(true);setPlan(null);}}>Pouze audio</button></div>
 {draft.payload.files.map(f=><details key={f.path} className="panel studio-panel"><summary><label><input type="checkbox" checked={f.selected} disabled={!editable||f.role==="unknown"} onClick={e=>e.stopPropagation()} onChange={e=>change(f.path,{selected:e.target.checked})}/> {f.path.split("/").at(-1)}</label> · {f.role} · {String(f.analysis?.integrity||"neověřeno")}</summary>
 <p className="muted">{f.path}</p><label><input type="checkbox" checked={split.includes(f.path)} disabled={!editable} onChange={e=>setSplit(v=>e.target.checked?[...v,f.path]:v.filter(x=>x!==f.path))}/> Vybrat k rozdělení</label>
 {f.error&&<p role="alert">{f.error}</p>}{f.role==="audio"&&<><div className="s-tools">{Object.entries(fields).map(([k,name])=><label key={k}>{name}<input value={f.effective?.[k]||""} disabled={!editable} onChange={e=>change(f.path,{effective:{...f.effective,[k]:e.target.value}})}/></label>)}</div>
 <p>DR ze souboru: {String(f.technical?.dr||"—")} · kompatibilita výpočtu: {String(f.analysis?.dr_state||"neověřena")}</p>{f.analysis&&<p>Peak: {String(f.analysis.peak_dbfs??"—")} dBFS · RMS: {String(f.analysis.rms_dbfs??"—")} dBFS · clipping: {String(f.analysis.clipping_samples??"—")}</p>}</>}
 </details>)}
 <h3>Externí vydání</h3><div className="s-tools"><select value={provider} onChange={e=>setProvider(e.target.value)}>{["Discogs","MusicBrainz","iTunes","TheAudioDB"].map(p=><option key={p}>{p}</option>)}</select>
 <button disabled={!editable||dirty} onClick={()=>void run(async()=>{setHits(await api<ProviderResult>(path+"/external","POST",{revision:draft.revision,provider}));})}>Vyhledat na vyžádání</button></div>
 {draft.payload.links?.map(l=><p key={l.provider}>Potvrzeno: {l.provider} · {l.external_id}</p>)}
 {hits&&<><p>{hits.state}</p>{hits.hits.map(h=><div key={h.external_id} className="s-tools"><span>{h.name} · {h.credit} · {h.year} · {h.detail}</span><button disabled={!editable||dirty} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/external/select","POST",{revision:draft.revision,token:hits.token,external_id:h.external_id}));setHits(null);setPlan(null);})}>Potvrdit ID</button></div>)}</>}
 <h3>Plán importu</h3><div className="s-tools"><select value={action} onChange={e=>{setAction(e.target.value);setPlan(null);}}><option value="add">Nové album</option><option value="keep_both">Ponechat obě vydání</option><option value="replace">Nahradit (zatím blokováno)</option><option value="materials">Doplnit materiály (zatím blokováno)</option><option value="defer">Odložit</option></select>
 <button disabled={!editable||dirty} onClick={()=>void run(async()=>setPlan(await api<Plan>(path+"/preview","POST",{revision:draft.revision,action,allow_duplicate:action==="keep_both"})))}>Zobrazit náhled</button></div>
 {plan&&<div><p><strong>{plan.target||"Neurčený cíl"}</strong></p>{plan.blockers.map((x,i)=><p key={i} role="alert">Blokátor: {x}</p>)}{plan.warnings.map((x,i)=><p key={i}>Upozornění: {x}</p>)}{plan.candidates.map(c=><details key={c.id}><summary>{c.artist} – {c.title} · {c.folder} · {c.reason}</summary><ul>{c.comparison?.map((t,i)=><li key={i}>{String(t.old.title)} → {String(t.new?.title||"bez shody")} · {t.match==="payload"?"shodný payload":t.match==="position_only"?"pouze shoda pozice":"nevyřešeno"} · DR {String(t.old.dr??"—")} → {String(t.new?.dr??"—")} · fronty {String(t.old.queued)} / playlisty {String(t.old.playlists)} / historie {String(t.old.history)}</li>)}</ul></details>)}
 <ul>{plan.files.map(f=><li key={f.source}>{f.dest}{Object.keys(f.changes).length>0&&<small> · Změny tagů: {Object.entries(f.changes).map(([k,v])=>k+"="+v).join(", ")}</small>}</li>)}</ul>{plan.excluded.length>0&&<details><summary>Neimportované soubory ({plan.excluded.length})</summary><ul>{plan.excluded.map(p=><li key={p}>{p}</li>)}</ul></details>}
 <button disabled={!editable||dirty||!!plan.blockers.length||!worker.online} onClick={()=>{if(window.confirm("Importovat ověřené kopie do nového adresáře? Vstupní soubory zůstanou zachovány."))void run(async()=>{await api(path+"/confirm","POST",{revision:plan.revision,hash:plan.hash,confirm:true});setDraft(await api<Draft>(path));setPlan(null);});}}>Potvrdit import</button></div>}
 </>}
 <h2>Úlohy</h2>{jobs.map(j=><div className="s-tools" key={j.id}><span>{state(j.state)} {j.error||""}</span><small>{j.id.slice(0,8)}</small>{["staging","waiting_safe"].includes(j.state)&&<button disabled={busy} onClick={()=>{if(window.confirm("Zrušit před publikací? Pracovní kopie zůstanou zachovány."))void run(async()=>{await api("/import/jobs/"+j.id+"/cancel","POST",{revision:j.revision,hash:j.plan_hash,confirm:true});});}}>Zrušit</button>}{j.state==="recovery_required"&&<button disabled={busy} onClick={()=>{if(window.confirm("Vrátit ověřený nový adresář do pracovní složky?"))void run(async()=>{await api("/import/jobs/"+j.id+"/recovery","POST",{revision:j.revision,hash:j.plan_hash,confirm:true});});}}>Obnova</button>}</div>)}
 </section>;
}
