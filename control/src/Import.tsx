import {readView,saveView} from "./context";
import {decimal,filesCount,tracks} from "./format";
import React,{useEffect,useRef,useState} from "react";
import {api,clock} from "./api";
import "./import.css";
import {SourceDialog,ProviderPicker} from "./SourcePanel";
import {Article,labels as articleLabels} from "./Article";
type Profile={track:string;album_artist:string;album:string;artist:string;title:string;year:string;release_id:string};
type Picture={sample?:string;width:number;height:number;digest:string;format:string;size:number};
type WikiPreview={token:string;values:Record<string,{value:string;source:string;url:string;license:string}>;warnings:string[]};
function NewProfiles({draft,disabled,save,run}:{draft:Draft;disabled:boolean;save:(d:Draft)=>void;run:(fn:()=>Promise<void>)=>Promise<void>}){
 const audio=draft.payload.files.filter(f=>f.role==="audio"&&f.selected);
 const [source,pick]=useState(audio[0]?.path||""),[kind,select]=useState("artist"),[query,edit]=useState("");
 const [results,list]=useState<{id:string;name:string;description:string}[]|null>(null),[qid,choose]=useState(""),[preview,show]=useState<WikiPreview>(),[take,toggle]=useState<string[]>([]);
 const url="/import/drafts/"+draft.id+"/profiles",params={revision:draft.revision,path:source,kind};
 function reset(){list(null);show(undefined);choose("");toggle([]);}
 return <details><summary>Získat údaje · nové profily při importu · {draft.payload.profiles?.length||0}</summary>
 <p>Potvrzené údaje se zapíší až spolu s albem. Existující profily upravte ve společné encyklopedii.</p>
 {draft.payload.profiles?.map(p=><p key={p.qid+p.subject.join("/")+p.kind}>{p.subject.join(" · ")} · {p.qid} · {Object.keys(p.values).map(k=>articleLabels[k]||k).join(", ")}</p>)}
 <fieldset disabled={disabled}>
 {!!draft.payload.profiles?.length&&<button onClick={()=>void run(async()=>save(await api<Draft>(url,"POST",{...params,clear:true})))}>Zrušit výběr profilů</button>}
 <select aria-label="Skladba profilu" value={source} onChange={e=>{pick(e.target.value);reset();}}>{audio.map(f=><option key={f.path} value={f.path}>{f.effective?.artist} · {f.effective?.title}</option>)}</select>
 <select aria-label="Nový profil" value={kind} onChange={e=>{select(e.target.value);reset();}}><option value="artist">Interpret skladby</option><option value="album">Album jako dílo</option><option value="track">Skladba</option></select>
 <input aria-label="Výraz pro Wikidata" maxLength={300} placeholder="Podle metadat" value={query} onChange={e=>edit(e.target.value)}/>
 <button disabled={!source} onClick={()=>void run(async()=>{reset();list(await api<NonNullable<typeof results>>(url,"POST",{...params,query}));})}>Vyhledat ve Wikidatech</button>
 {results?.length===0&&<p>Žádná shoda</p>}
 {results?.map(h=><p key={h.id}><button aria-pressed={qid===h.id} onClick={()=>void run(async()=>{show(undefined);choose(h.id);toggle([]);show(await api<WikiPreview>(url,"POST",{...params,qid:h.id}));})}>{h.name} · {h.id}</button> {h.description}</p>)}
 {preview&&<><h4>{qid}</h4>{preview.warnings.map(w=><p key={w}>{w}</p>)}
 {Object.entries(preview.values).map(([field,v])=><section key={field}><label><input type="checkbox" checked={take.includes(field)} onChange={e=>toggle(e.target.checked?[...take,field]:take.filter(x=>x!==field))}/>{articleLabels[field]||field}</label><p>{display(field,v.value)}</p><a href={v.url} target="_blank" rel="noreferrer">{v.source} · {v.license}</a></section>)}
 <button disabled={!take.length} onClick={()=>void run(async()=>save(await api<Draft>(url,"POST",{...params,qid,token:preview.token,fields:take,confirm:true})))}>Potvrdit identitu a vybrané údaje pro import</button></>}
 </fieldset></details>
}
function Profiles({path,track}:{path?:string;track?:string}){
 const [rows,setRows]=useState<Profile[]>([]),[index,pick]=useState(0),[kind,select]=useState<"artist"|"album"|"track"|"release">("artist");
 const [dialog,open]=useState(false),[version,reload]=useState(0),[error,say]=useState("");
 const row=rows[index];
 const id=track||row?.track;
 const name=row?(kind==="artist"?row.artist:kind==="track"?row.title:row.album):"";
 return <details><summary>Společná encyklopedie</summary>
 <p>Změny existujícího profilu se ukládají samostatně. Nové profily jsou dostupné po importu.</p>
 {path&&<button onClick={()=>void api<Profile[]>(path+"/profiles").then(r=>{pick(0);setRows(r);say(r.length?"":"V knihovně není odpovídající interpret.");}).catch(e=>say(String(e)))}>Vyhledat v knihovně</button>}
 {error&&<p>{error}</p>}
 {!!rows.length&&<select value={index} onChange={e=>pick(Number(e.target.value))}>{rows.map((r,i)=><option key={r.track} value={i}>{r.artist} · {r.album} ({r.year}) · {r.title}</option>)}</select>}
 {id&&<><select value={kind} onChange={e=>select(e.target.value as typeof kind)}><option value="artist">Interpret skladby</option><option value="album">Album</option><option value="track">Skladba</option></select>
 <button onClick={()=>open(true)}>Porovnat zdroje a doplnit profil</button>
 <Article key={id+kind} track={id} initialKind={kind} direct reading reload={version}/>
 {dialog&&<SourceDialog track={id} name={name} release={row?.release_id} kind={kind} request={1} close={()=>open(false)} onArticle={()=>reload(v=>v+1)}/>}</>}
 </details>;
}
const phaseNames:Record<string,string>={verification_seconds:"Kontrola cíle",index_seconds:"Indexace a zápis do katalogu",publish_seconds:"Publikace souborů",copy_verify_seconds:"Kopírování a ověření",tag_seconds:"Zápis tagů",audio_verify_seconds:"Kontrola audia",materials_seconds:"Doprovodné soubory"};
function pictures(files:Item[]){
 const groups=new Map<string,Item[]>();
 for(const f of files){const p=f.analysis?.picture;if(p)groups.set(p.digest,[...(groups.get(p.digest)||[]),f]);}
 const rows=[...groups.values()].map(group=>{
  const p=group[0].analysis!.picture!;
  const pixels=p.sample?.match(/../g)?.map(x=>parseInt(x,16));
  return {group,p,pixels,similar:""};
 });
 for(let i=0;i<rows.length;i++){
  const a=rows[i],x=a.pixels;
  if(!x?.length)continue;
  for(let j=0;j<i;j++){
   const b=rows[j],y=b.pixels;
   if(!y||x.length!==y.length||Math.abs(a.p.width*b.p.height/(a.p.height*b.p.width)-1)>.05)continue;
   let distance=0;
   for(let k=0;k<x.length&&distance<=10*x.length;k++)distance+=Math.abs(x[k]-y[k]);
   if(distance<=10*x.length){a.similar=b.group[0].path;break;}
  }
 }
 return rows;
}

type Credit={name:string;external:string;role:string;position:number;path:string};
type Item={credit?:Credit;portrait?:string;location?:string;artwork_name?:string;recording_id?:string;path:string;role:string;selected:boolean;size:number;effective?:Record<string,string>;original?:Record<string,string>;technical?:Record<string,unknown>;provenance?:Record<string,{source:string;external_id?:string}>;analysis?:Record<string,unknown>&{picture?:Picture;dynamic_range?:{method:string;value:number|null;db:number|null;status:string};report?:{status:string;album?:number;tracks?:number[]}};error?:string};
type Brief={year?:string;codec?:string;cover?:number;artist?:string;album?:string;tracks?:number;discs?:number;started?:number;id:string;source:string;revision:number;state:string;files:number};
type Draft={portraits:Credit[];id:string;revision:number;state:string;source_key:string;payload:{people?:Record<string,{id:string;alias:boolean}>;profiles?:{kind:string;subject:string[];qid:string;values:Record<string,unknown>}[];discard_result?:{source:string;state:string;recovery?:string}[];kind:string;embedded_policy?:string;cover?:string;external_cover?:{mbid:string;credit:{source:string;license:string}};files:Item[];links?:{provider:string;external_id:string}[];analysis_error?:string;analysis_total?:number;pending_audio?:unknown[]}};
type Plan={dynamic_range?:{value:number|null;tracks:number;measured:number};hash:string;revision:number;target:string;files:{source:string;dest:string;changes:Record<string,string>}[];excluded:string[];blockers:string[];warnings:string[];candidates:{id:string;title:string;artist:string;folder:string;reason:string;advice?:string;comparison?:{old:Record<string,unknown>;new:Record<string,unknown>|null;match:string}[]}[]};
type Job={id:string;draft_id:string;revision:number;plan_hash:string;state:string;error?:string};
type ProviderResult={token:string;state:string;retry:number;hits:{external_id:string;name:string;year:string;credit:string;detail:string}[]};
type ExternalTrack={composer?:string;lyricist?:string;conductor?:string;orchestra?:string;soloist?:string;producer?:string;isrc?:string;disc:number;track:number;title:string;artist:string;seconds:number|null;external_id:string};
type ExternalDetail={genre?:string;state:string;retry:number;name?:string;credit?:string;year?:string;label?:string;country?:string;catalog_number?:string;release_type?:string;url?:string;count?:number;tracks?:ExternalTrack[];local?:{path:string;title:string;disc:number;track:number;seconds:number|null;index:number|null}[]};
type TrackChoice={index:number;fields:string[];confirm_id:boolean};
const names:Record<string,string>={discarding:"Odstraňuje se vstup",discard_failed:"Odstranění vstupu nedokončeno",stabilizing:"Čeká na dokončení kopírování",draft:"Rozpracováno",analyzing:"Analýza",analysis_paused:"Pozastaveno po aktuální skladbě",confirmed:"Potvrzeno",paused:"Pozastaveno",staging:"Pracovní kopie",waiting_safe:"Čeká na indexaci",publishing:"Publikace",recovery_required:"Vyžaduje obnovu",rolling_back:"Vrací se do pracovní složky",completed:"Dokončeno",cancelled:"Zrušeno",failed:"Selhání",rolled_back:"Vráceno"};
const fields:Record<string,string>={albumartist:"Interpret alba",artist:"Interpret skladby",album:"Album",title:"Název",date:"Rok vydání",originaldate:"Původní rok",tracknumber:"Číslo skladby",tracktotal:"Počet skladeb",discnumber:"Disk",disctotal:"Počet disků",genre:"Žánr",label:"Vydavatelství",catalognumber:"Katalogové číslo",edition:"Označení alba",composer:"Skladatel",lyricist:"Autor textu",conductor:"Dirigent",orchestra:"Orchestr",soloist:"Sólista",producer:"Producent",isrc:"ISRC"};
const state=(s:string)=>names[s]||s;
const db=(n:unknown)=>typeof n==="number"&&Number.isFinite(n)?decimal(n,2):"—";
const integrity=(v:unknown)=>(({verified:"Ověřeno dekódováním",encoded_only:"Pouze zakódované rámce",not_audio:"Doprovodný soubor",corrupt:"Poškozený soubor"} as Record<string,string>)[String(v)]||String(v||"neověřeno"));
const steps={overview:"Původní údaje",editions:"Externí zdroje",metadata:"Album",tracks:"Skladby",artwork:"Obaly a soubory",dr:"Dynamický rozsah",publish:"Import",finish:"Dokončení"};
type Tab=keyof typeof steps;
const order=Object.keys(steps) as Tab[];
function Wizard({step,title,close,children}:{step:Tab;title:string;close:()=>void;children:React.ReactNode}){
 const ref=useRef<HTMLDialogElement>(null);
 useEffect(()=>{const d=ref.current!;d.showModal();return()=>d.close();},[]);
 useEffect(()=>{ref.current?.scrollTo(0,0);ref.current?.querySelector("h2")?.focus();},[step]);
 return <dialog ref={ref} className="import-wizard panel studio-panel" aria-label="Import alba" onCancel={e=>{e.preventDefault();close();}}>
 <header className="s-tools"><h2 tabIndex={-1}>{order.indexOf(step)+1} / 8 · {steps[step]}</h2><strong>{title}</strong><button onClick={close}>Zavřít</button></header>{children}</dialog>;
}
type Person={token:string;name:string;selected:string;alias:boolean;mbid:string;options:{id:string;name:string;mbid:string[]}[]};
function People({draft,change,disabled}:{draft:Draft;change:(d:Draft)=>void;disabled:boolean}){
 const [rows,show]=useState<Person[]>([]),[error,warn]=useState("");
 useEffect(()=>{let active=true;warn("");
 void api<Person[]>("/import/drafts/"+draft.id+"/artists?revision="+draft.revision).then(x=>{if(active)show(x);}).catch(e=>{if(active)warn(String(e));});
 return()=>{active=false;};},[draft.id,draft.revision]);
 return <fieldset disabled={disabled}><legend>Interpreti a hosté</legend>{error&&<p role="alert">{error}</p>}
 {rows.map(r=>{
 const choice=draft.payload.people?.[r.token]??{id:r.selected,alias:r.alias};
 const pick=(id:string,alias:boolean)=>change({...draft,payload:{...draft.payload,people:{...draft.payload.people,[r.token]:{id,alias}}}});
 return <div key={r.token} className="s-tools"><label>{r.name} {r.mbid}<select value={choice.id} onChange={e=>pick(e.target.value,false)}>
 <option value="">Rozhodněte o shodě</option>{r.options.map(x=><option key={x.id} value={x.id}>{x.name} · {x.mbid.join(", ")||x.id.slice(0,8)}</option>)}
 <option value="new">Nový interpret</option></select></label>
 {choice.id&&choice.id!=="new"&&<label><input type="checkbox" checked={choice.alias} onChange={e=>pick(choice.id,e.target.checked)}/> Uložit alternativní jméno</label>}</div>;
 })}</fieldset>;
}
const terminal=["completed","cancelled","failed","rolled_back"];
const albumFields=["albumartist","album","date","originaldate","genre","label","catalognumber","edition"];
type JobDetail=Job&{originals?:Record<string,string[]>;missing_identity?:string[];skipped_profiles?:string[];legacy?:boolean;track?:string;folders?:string[];timings?:Record<string,number>;cover_credit?:{source:string;license:string}|null;total?:number;target?:string;excluded?:number;elapsed?:number;stage_seconds?:number;release_id?:string;events?:{phase:string;at:number}[];progress?:{done:number;total:number;file:string};cleanup?:{state:string;error?:string;files?:{source:string;state:string;recovery?:string}[]}};
type WorkerStatus={configured:boolean;online:boolean;incoming_readable?:boolean;requests_writable?:boolean;results_readable?:boolean;library_readable?:boolean;worker_permissions?:Record<string,boolean>};
let lastDraft=readView("import.id","");
const isYear=(k:string)=>k==="date"||k==="originaldate";
const display=(k:string,v="")=>isYear(k)?v.slice(0,4):v;
const ordered=(files:Item[])=>files.filter(f=>f.role==="audio").sort((a,b)=>parseInt(a.effective?.discnumber||"1")-parseInt(b.effective?.discnumber||"1")||parseInt(a.effective?.tracknumber||"0")-parseInt(b.effective?.tracknumber||"0"));
const draftTabs=new Map<string,Tab>();
const unsaved=new Map<string,Draft>();
export function ImportWorkspace({openRelease}:{openRelease?:(id:string)=>void}={}){
 type Area="drafts"|"sources"|"jobs";
 const direct=new URLSearchParams(location.search);
 const requestedDraft=useRef(direct.get("draft"));
 const [area,selectArea]=useState<Area>(()=>direct.has("job")?"jobs":direct.has("draft")?"drafts":readView<Area>("import.area","drafts"));
 useEffect(()=>saveView("import.area",area),[area]);
 type Inventory={extra:string[];missing:string[]};
 const [inventory,inspected]=useState<{job:string;folder:string;data:Inventory}>();
 const [ready,loaded]=useState(false),[pollError,failed]=useState(""),[work,label]=useState("");
 const refreshSeq=useRef(0);
 const [genres,setGenres]=useState<{main:string;sub:string}[]>([]);
 useEffect(()=>{void api<typeof genres>("/import/genres").then(setGenres).catch(()=>setGenres([]));},[]);
 const [marked,mark]=useState<string[]>([]),[query,setQuery]=useState({artist:"",album:"",year:""}),[diffOnly,setDiffOnly]=useState(false);
 const [sources,setSources]=useState<{id:string;folders:string[];state?:string}[]>([]);
 const [list,setList]=useState<Brief[]>([]),[jobs,setJobs]=useState<Job[]>([]),[worker,setWorker]=useState<WorkerStatus>({configured:false,online:false});
 const [draft,setDraft]=useState<Draft|null>(null),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[plan,setPlan]=useState<Plan|null>(null);
 const pictureGroups=React.useMemo(()=>pictures(draft?.payload.files??[]),[draft?.payload.files]);
 const [tab,setTab]=useState<Tab>("overview"),[trackFocus,setTrackFocus]=useState(""),[lyrics,setLyrics]=useState<{path:string;source?:string;text?:string;instrumental?:boolean}|null>(null),[job,setJob]=useState<JobDetail|null>(null);
 const [albumEdit,setAlbumEdit]=useState<{field:string,value:string,paths:Set<string>}|null>(null);
 const [artistQuery,setArtistQuery]=useState(""),[artists,setArtists]=useState<string[]>([]),[overwriteIndividual,setOverwriteIndividual]=useState(false);
 const [release,setRelease]=useState(""),[take,setTake]=useState<string[]>([]);
 const [detail,setDetail]=useState<ExternalDetail|null>(null),[candidate,setCandidate]=useState(""),[choices,setChoices]=useState<Record<string,TrackChoice>>({}),[missingOnly,setMissingOnly]=useState(true),[confirmIdentity,setConfirmIdentity]=useState(false);
 const [mergeId,setMergeId]=useState("");
 const [action,setAction]=useState("add"),[provider,setProvider]=useState("Discogs"),[hits,setHits]=useState<ProviderResult|null>(null),[bulk,setBulk]=useState({field:"albumartist",value:""}),[split,setSplit]=useState<string[]>([]);
 const live=useRef(true);const busyRef=useRef(false);const jobId=useRef(direct.get("job")||"");const selected=useRef<{id:string;revision:number;state:string;dirty:boolean}|null>(null);
 if(draft&&dirty)unsaved.set(draft.id,draft);
 selected.current=draft?{id:draft.id,revision:draft.revision,state:draft.state,dirty}:null;
 async function refresh(){
  const seq=++refreshSeq.current;
  const {sources:s,drafts:l,jobs:j,worker:w}=await api<{sources:typeof sources;drafts:Brief[];jobs:Job[];worker:WorkerStatus}>("/import/workspace");
  if(seq!==refreshSeq.current||!live.current)return;
  loaded(true);failed("");
  if(!live.current)return;setSources(s);setList(l);setJobs(j);setWorker(w);
  if(requestedDraft.current){if(l.some(x=>x.id===requestedDraft.current))lastDraft=requestedDraft.current;requestedDraft.current=null;}
  if(jobId.current&&!j.some(x=>x.id===jobId.current)&&!s.some(x=>x.id===jobId.current)){jobId.current="";setJob(null);}
  if(jobId.current){const id=jobId.current;const current=await api<JobDetail>("/import/jobs/"+id);if(live.current&&seq===refreshSeq.current&&jobId.current===id){if(current.state==="closed"){jobId.current="";setJob(null);}else setJob(current);}}
  const old=selected.current,next=l.find(x=>x.id===old?.id);
  if(old&&!next&&!old.dirty&&!busyRef.current){setDraft(null);setPlan(null);lastDraft="";saveView("import.id","");}
  if(!old&&lastDraft&&l.some(x=>x.id===lastDraft)&&!busyRef.current){
   const d=await api<Draft>("/import/drafts/"+lastDraft);if(live.current&&seq===refreshSeq.current&&!selected.current&&!busyRef.current){const pending=unsaved.get(d.id);setDraft(pending?.revision===d.revision?pending:d);setDirty(pending?.revision===d.revision);setTab(draftTabs.get(d.id)||readView<Tab>("import.tab."+d.id,"overview"));}
  }
  if(old&&!old.dirty&&!busyRef.current&&next&&(next.revision!==old.revision||next.state!==old.state)){
   const d=await api<Draft>("/import/drafts/"+old.id);if(live.current&&seq===refreshSeq.current&&selected.current?.revision===old.revision&&!busyRef.current&&selected.current?.id===old.id&&!selected.current?.dirty){setDraft(d);setPlan(null);}
  }
 }
 useEffect(()=>{
  live.current=true;
  let timer:number;
  async function load(){
   try{if(!document.hidden&&!busyRef.current)await refresh();}
   catch(e){if(live.current)failed(String(e));}
   finally{if(live.current)timer=window.setTimeout(load,3000);}
  }
  void load();
  return()=>{live.current=false;refreshSeq.current++;clearTimeout(timer);};
 },[]);
 useEffect(()=>{
  const guard=(e:Event)=>{if(dirty){e.preventDefault();setError("Nejprve uložte rozpracovaný návrh.");}};
  const leave=(e:BeforeUnloadEvent)=>{if(dirty){e.preventDefault();e.returnValue=true;}};
  const protect=(e:MouseEvent)=>{if(dirty&&(e.target as Element).closest(".top a,.global-find")){e.preventDefault();e.stopPropagation();if(!busyRef.current&&draft)void run(()=>persist(draft));}};
  window.addEventListener("beforeunload",leave);window.addEventListener("resoneth-leave",guard);
  document.addEventListener("click",protect,true);
  return()=>{window.removeEventListener("beforeunload",leave);window.removeEventListener("resoneth-leave",guard);document.removeEventListener("click",protect,true);};
 },[dirty,draft]);
 useEffect(()=>{if(ready&&draft)saveView("import.id",draft.id);},[ready,draft?.id]);
 async function run(fn:()=>Promise<void>){
  if(busyRef.current)return;
  busyRef.current=true;setBusy(true);setError("");
  const name=document.activeElement?.textContent?.trim();
  label(dirty?"Ukládám návrh…":name&&name.length<70?name+"…":"Ověřuji stav importu…");
  try{await fn();if(live.current)await refresh();}
  catch(e){setError(e instanceof Error?e.message:String(e));}
  finally{busyRef.current=false;setBusy(false);label("");}
 }
 async function persist(d:Draft){
  const files=Object.fromEntries(d.payload.files.filter(f=>f.role!=="unknown").map(f=>[f.path,{selected:f.selected,...(f.role==="audio"?{tags:f.effective||{}}:! /\.(cue|lrc)$/i.test(f.path)?{artwork_name:f.artwork_name||"",...(/\.jpe?g$/i.test(f.path)?{portrait:f.portrait||"",credit:f.credit}:{}),...(f.role==="video"?{}:{location:f.location||""})}:{})}]));
  const cover=d.payload.cover;const validCover=!cover||cover==="embedded"||cover==="external"||cover==="embedded_export"||d.payload.files.some(f=>f.path===cover&&f.selected);
  const result=await api<Draft>("/import/drafts/"+d.id,"PATCH",{revision:d.revision,kind:d.payload.kind,people:d.payload.people,embedded:d.payload.embedded_policy||"keep",files,...(cover!==undefined?{cover:validCover?cover:""}:{})});
  unsaved.delete(d.id);setDraft(result);setDirty(false);setPlan(null);setHits(null);setDetail(null);
 }
 useEffect(()=>{if(!draft||!dirty||busy||error)return;const timer=window.setTimeout(()=>void run(()=>persist(draft)),700);return()=>clearTimeout(timer);},[draft,dirty,busy,error]);
 const [previewError,previewFailed]=useState(""),[planning,planBusy]=useState(false);
 const previewKey=JSON.stringify([draft?.id,draft?.revision,draft?.state,dirty,action,release]);
 const currentKey=useRef(previewKey);currentKey.current=previewKey;
 const inFlight=useRef<{key:string;promise:Promise<Plan>}|null>(null);
 async function preview(){
  if(!draft||dirty||draft.state!=="draft"||inFlight.current?.key===previewKey)return;
  previewFailed("");setPlan(null);planBusy(true);
  const request={key:previewKey,promise:api<Plan>("/import/drafts/"+draft.id+"/preview","POST",
    {revision:draft.revision,action,release_id:release,allow_duplicate:action==="keep_both"})};
  inFlight.current=request;
  const valid=()=>live.current&&inFlight.current===request&&currentKey.current===request.key;
  try{const p=await request.promise;if(valid()&&p.revision===draft.revision)setPlan(p);}
  catch(e){if(valid())previewFailed(String(e));}
  finally{if(valid())planBusy(false);if(inFlight.current===request)inFlight.current=null;}
 }
 useEffect(()=>{setPlan(null);previewFailed("");planBusy(false);inFlight.current=null;},[previewKey]);
 useEffect(()=>{
  if(!draft||draft.state!=="draft"||dirty||busy||tab!=="publish"||area!=="drafts"||plan||planning||previewError)return;
  const timer=window.setTimeout(()=>void preview(),400);
  return()=>clearTimeout(timer);
 },[previewKey,busy,tab,area,plan,planning,previewError]);
 useEffect(()=>{if(!artistQuery.trim()){setArtists([]);return;}let live=true;const timer=window.setTimeout(()=>api<string[]>("/import/artists?q="+encodeURIComponent(artistQuery)).then(v=>{if(live)setArtists(v);}).catch(()=>{}),250);return()=>{live=false;clearTimeout(timer);};},[artistQuery]);
 async function decide(id:string,folder:string,mode:string){
  const url="/import/sources/"+id;
  if(mode==="keep"){
   if(!window.confirm("Ponechat originály a uzavřít správu složky "+folder+"?"))return;
   await api(url,"POST",{mode,folder,confirm:true});
  }else{
   const recheck=job?.missing_identity?.includes(folder)??false;
   if(recheck&&window.prompt("Znovu ověřit vazbu na dokončené album. Opište přesnou vstupní složku "+folder)!==folder)return;
   const preview=await api<{digest:string;files:string[];directories:number}>(url,"POST",{folder,mode,recheck});
   const warning=mode==="folder"?"Odstranit CELOU složku včetně neimportovaných souborů a podsložek":mode==="force"?"VYNUCENĚ odstranit i změněné originály na importovaných cestách":"Odstranit pouze shodné ověřené originály";
   if(!window.confirm(warning+"?\n"+folder+" · "+preview.files.length+" souborů\n"+preview.files.slice(0,20).join("\n")+(preview.files.length>20?"\n…":"")))return;
   if(mode!=="standard"&&window.prompt("Pro trvalé odstranění opište cestu "+folder)!==folder)return;
   await api(url,"POST",{folder,mode,recheck,confirm:true,digest:preview.digest});
  }
 }
 async function showJob(id:string){
  jobId.current=id;setJob(null);inspected(undefined);
  const detail=await api<JobDetail>("/import/jobs/"+id);
  if(live.current&&jobId.current===id&&detail.state!=="closed")setJob(detail);
 }
 async function inspectFolder(id:string,folder:string){
  inspected(undefined);
  const data=await api<Inventory>("/import/sources/"+id,"POST",{mode:"inspect",folder});
  if(live.current&&jobId.current===id)inspected({job:id,folder,data});
 }
 function chooseTab(t:Tab){setTab(t);if(draft){draftTabs.set(draft.id,t);saveView("import.tab."+draft.id,t);}}

 async function open(id:string){if(dirty&&draft)await persist(draft);const d=await api<Draft>("/import/drafts/"+id);lastDraft=id;const pending=unsaved.get(id);if(pending&&pending.revision!==d.revision)throw Error("Návrh byl mezitím změněn. Obnovte stránku.");setAlbumEdit(null);setOverwriteIndividual(false);setDraft(pending||d);setDirty(!!pending);setTab(draftTabs.get(id)||readView<Tab>("import.tab."+id,"overview"));mark([]);setQuery({artist:"",album:"",year:""});setTrackFocus("");selectArea("drafts");setPlan(null);setHits(null);setDetail(null);setCandidate("");setChoices({});setSplit([]);setRelease("");setTake([]);setAction("add");}
 function change(path:string,patch:Partial<Item>){setError("");setDraft(d=>d&&({...d,payload:{...d.payload,files:d.payload.files.map(f=>f.path===path?{...f,...patch}:f)}}));setDirty(true);setPlan(null);}
 function applyBulk(){
  if(!draft||!marked.length)return;
  const rows=ordered(draft.payload.files).filter(f=>marked.includes(f.path));
  const start=Number(bulk.value);
  if(bulk.field==="tracknumber"&&(!Number.isInteger(start)||start<1||start+rows.length>10000))return setError("Zadejte platné počáteční číslo.");
  if(!window.confirm(fields[bulk.field]+" · "+rows.length+" skladeb · "+bulk.value+(bulk.field==="tracknumber"?" až "+(start+rows.length-1):"")+"?"))return;
  rows.forEach((f,i)=>change(f.path,{effective:{...f.effective,[bulk.field]:bulk.field==="tracknumber"?String(start+i):bulk.value}}));
 }
 const editable=draft?.state==="draft"&&!busy;
 const path=draft?"/import/drafts/"+draft.id:"";
 const audio=draft?.payload.files.filter(f=>f.role==="audio"&&f.selected)??[];
 const first=audio[0]?.effective;
 const step=order.indexOf(tab);
 function closeDraft(){
  void run(async()=>{if(draft&&dirty)await persist(draft);lastDraft="";saveView("import.id","");setDraft(null);setPlan(null);switchTo("drafts");});
 }
 function navigate(next:Tab){
  void run(async()=>{
   if(!draft)return;
   if(dirty)await persist(draft);
   if(next==="editions")setQuery({album:first?.album||"",artist:first?.albumartist||first?.artist||"",year:display("date",first?.date)});
   setDetail(null);setHits(null);setTake([]);setChoices({});setConfirmIdentity(false);
   setAction("add");setRelease("");setPlan(null);chooseTab(next);
  });
 }
 const history=area==="jobs";
 const switchTo=(next:typeof area)=>{
  const url=new URL(location.href);url.searchParams.delete("job");url.searchParams.delete("draft");
  window.history.replaceState(window.history.state,"",url);
  selectArea(next);jobId.current="";setJob(null);setError("");};
 return <section className="panel studio-panel import-workspace">
 <div className="s-tools import-areas">
 <button aria-pressed={area==="drafts"} onClick={()=>switchTo("drafts")}>Aktivní importy</button>
 <button aria-pressed={area==="sources"} onClick={()=>switchTo("sources")}>Originály po importu ({sources.length})</button>
 <button aria-pressed={history} onClick={()=>switchTo("jobs")}>Chybové úlohy</button>
 </div>
 {busy&&<p role="status" className="action-progress">{work}</p>}
 {pollError&&<p role="alert">Stav importu může být zastaralý. {pollError}</p>}
 <div className="s-tools"><button disabled={busy} onClick={()=>void run(async()=>{await api("/import/discover","POST",{});})}>Vyhledat nová alba</button>
 <small role="status">{!ready?"Zjišťuji dostupnost Workeru…":worker.online?"Import Worker dostupný":worker.configured?"Čekám na Import Worker":"Import Worker není povolený"}</small></div>
 {error&&<p role="alert">{error}</p>}
 <details><summary>Diagnostika importu</summary><dl className="import-diagnostics">{Object.entries({"Core: hudba RO":worker.library_readable,"Core: vstupy":worker.incoming_readable,"Core: requests RW":worker.requests_writable,"Core: results RO":worker.results_readable,"Worker: hudba RW":worker.worker_permissions?.library_writable,"Worker: vstupy RW":worker.worker_permissions?.incoming_writable,"Worker: requests RO":worker.worker_permissions?.requests_readable,"Worker: results RW":worker.worker_permissions?.results_writable}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v===undefined?"Neověřeno":v?"Dostupné":"Nedostupné"}</dd></div>)}</dl></details>
 <datalist id="import-genres">{genres.map(g=><option key={g.main+"/"+g.sub} value={g.sub||g.main}>{g.main}</option>)}</datalist>
 {area==="drafts"&&<>
 {[false,true].map(started=><div key={String(started)}><h3>{started?"Rozpracované":"Nová alba v _nove"}</h3>
 <div className="import-drafts">{list.filter(d=>!terminal.includes(d.state)&&(!!d.started||draftTabs.has(d.id)||readView<Tab>("import.tab."+d.id,"overview")!=="overview")===started).map(d=><button key={d.id} onClick={()=>void run(()=>open(d.id))} disabled={busy}>
 <b>{d.artist&&d.artist+" · "}{d.album||d.source}</b>{d.year&&" · "+d.year}{d.codec&&" · "+d.codec}{!!d.cover&&" · obal"} · {tracks(d.tracks||0)} · {d.discs||1} CD · {state(d.state)} · {started?"Pokračovat":"Importovat"}</button>)}</div></div>)}
 {ready&&!list.some(d=>!terminal.includes(d.state))&&<p className="muted">Vložte nové album do _nove. Návrh se připraví po stabilizaci souborů.</p>}
 {!history&&draft&&!job&&!terminal.includes(draft.state)&&<Wizard step={tab} title={first?.album||draft.source_key} close={closeDraft}>
 {error&&<p role="alert">{error}</p>}{busy&&<p role="status">{work}</p>}
 {draft.state!=="draft"&&<p role="status">{state(draft.state)} {draft.payload.analysis_total?draft.payload.analysis_total-(draft.payload.pending_audio?.length||0)-1+" / "+draft.payload.analysis_total:""}</p>}
 {draft.payload.analysis_error&&<p role="alert">{draft.payload.analysis_error}</p>}
 {tab==="overview"&&<section className="album-brief">
   <h3>{first?.album||"Přehled alba"}</h3>
   <p>{[first?.albumartist,first?.date?.slice(0,4),tracks(audio.length),filesCount(draft.payload.files.filter(f=>f.role!=="audio"&&f.selected).length)+" doprovodu"].filter(Boolean).join(" · ")}</p>
   <p>{first?.genre} · {filesCount(draft.payload.files.length)} · {decimal(draft.payload.files.reduce((n,f)=>n+f.size,0)/1048576)} MiB</p>
   {draft.payload.files.filter(f=>f.technical?.embedded||f.role==="artwork"&&!/\.pdf$/i.test(f.path)).slice(0,1).map(f=><img key={f.path} width="120" alt="Původní obal" src={"/api/v1"+path+"/artwork?path="+encodeURIComponent(f.path)}/>)}
   {draft.payload.files.map(f=><div key={f.path}><label><input type="checkbox" checked={split.includes(f.path)} onChange={e=>setSplit(x=>e.target.checked?[...x,f.path]:x.filter(p=>p!==f.path))}/> {f.path}</label>
   {f.role==="audio"&&<small> · {f.original?.artist} · {f.original?.title} · {String(f.technical?.codec||"—")} · {String(f.technical?.bits||"—")} bit · {String(f.technical?.sample_rate||"—")} Hz · {clock(Number(f.technical?.duration||0))} · DR {String(f.technical?.dr||"—")}</small>}</div>)}
 </section>}
 {tab==="metadata"&&<>
 <div className="s-tools"><label>Typ <select disabled={!editable} value={draft.payload.kind} onChange={e=>{setDraft({...draft,payload:{...draft.payload,kind:e.target.value}});setDirty(true);setPlan(null);}}>
 {["album","compilation","various","soundtrack"].map((k,i)=><option key={k} value={k}>{["Album","Kompilace","Various Artists","Soundtrack / OST"][i]}</option>)}</select></label>
 </div><People draft={draft} disabled={!editable} change={d=>{setDraft(d);setDirty(true);}}/></>}
 {tab==="overview"&&<><details><summary>Pokročilé kontroly a správa návrhu</summary><div className="s-tools">
 <button disabled={!editable||dirty||!worker.online} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/analyze","POST",{revision:draft.revision,deep:true}));setPlan(null);})}>Hloubková kontrola</button>
 {["paused","analysis_paused"].includes(draft.state)?<button disabled={busy} onClick={()=>void run(async()=>setDraft(await api<Draft>(path+"/resume","POST",{revision:draft.revision})))}>{draft.state==="analysis_paused"?"Pokračovat v analýze":"Obnovit návrh"}</button>:<button disabled={busy||(!editable&&draft.state!=="analyzing")||dirty} onClick={()=>void run(async()=>setDraft(await api<Draft>(path+"/pause","POST",{revision:draft.revision})))}>{draft.state==="analyzing"?"Pozastavit po skladbě":"Pozastavit návrh"}</button>}
 <button disabled={!editable||dirty||!split.length} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/group","POST",{revision:draft.revision,paths:split}));setSplit([]);setPlan(null);})}>Rozdělit vybrané soubory</button>
 <select aria-label="Návrh ke sloučení" value={mergeId} onChange={e=>setMergeId(e.target.value)}><option value="">Připojit další návrh</option>{list.filter(x=>x.id!==draft.id&&x.state==="draft").map(x=><option key={x.id} value={x.id}>{x.source}</option>)}</select>
 <button disabled={!editable||dirty||!mergeId} onClick={()=>void run(async()=>{const other=list.find(x=>x.id===mergeId);if(!other)return;setDraft(await api<Draft>(path+"/merge","POST",{revision:draft.revision,other:other.id,other_revision:other.revision}));setMergeId("");setPlan(null);})}>Sloučit</button>
 <button disabled={!editable||dirty} onClick={()=>{if(window.confirm("Zrušit návrh? Vstupní soubory zůstanou zachovány."))void run(async()=>{await api(path+"/cancel","POST",{revision:draft.revision});setDraft(null);lastDraft="";});}}>Zrušit návrh</button>
 <button disabled={!editable||dirty} onClick={()=>{if(window.confirm("Obnovit z původních souborů? Úpravy návrhu budou zahozeny."))void run(async()=>{setDraft(await api<Draft>(path+"/reload","POST",{revision:draft.revision}));setPlan(null);setHits(null);setDetail(null);mark([]);chooseTab("overview");});}}>Znovu načíst vstup</button>
 {draft.payload.discard_result?.map(r=><small key={r.source}>{r.source} · {r.recovery==="conflict"?"zkontrolujte skrytý soubor .resoneth-":r.recovery==="restored"?"obnoven původní název":r.state==="removed"?"odstraněno":r.state==="absent"?"již chybí":"ponecháno"}</small>)}
 <details><summary>Odstranění rozpracovaného alba</summary>
 <button disabled={busy||dirty||!worker.online||!["draft","discard_failed"].includes(draft.state)} onClick={()=>void run(async()=>{
 const url=path+"/discard",revision=draft.revision;
 const preview=await api<{files:string[];folder:string;digest:string}>(url,"POST",{revision});
 if(!window.confirm("Trvale odstranit návrh a celou vstupní složku včetně nevybraných souborů? "+preview.folder+" · "+preview.files.length+" souborů"))return;
 if(window.prompt("Opište cestu "+preview.folder)!==preview.folder)return;
 setDraft(await api<Draft>(url,"POST",{revision,confirm:true,hash:preview.digest}));setPlan(null);
 })}>Odstranit návrh včetně zdrojů</button></details>
 </div></details></>}
 {tab==="metadata"&&<section><h3>Společná metadata alba</h3><p>Změny se promítnou do vybraných skladeb. Různé hodnoty zůstávají beze změny, dokud je výslovně nesjednotíte.</p><label><input type="checkbox" checked={overwriteIndividual} onChange={e=>setOverwriteIndividual(e.target.checked)}/> Přepsat i dříve ručně upravené hodnoty</label><div className="import-fields">{albumFields.map(k=>{const selectedAudio=draft.payload.files.filter(f=>f.role==="audio"&&f.selected);
 const values=[...new Set(selectedAudio.map(f=>display(k,f.effective?.[k])))];
 const editing=albumEdit?.field===k?albumEdit:null;
 const paths=editing?.paths??new Set(selectedAudio.filter(f=>overwriteIndividual||values.length<=1||f.provenance?.[k]?.source!=="manual").map(f=>f.path));
 return <label key={k}>{fields[k]}<input maxLength={isYear(k)?4:300} inputMode={isYear(k)?"numeric":"text"} list={k==="albumartist"?"import-artists":k==="genre"?"import-genres":undefined} value={editing?.value??(values.length===1?values[0]:"")} placeholder={!paths.size&&values.length?"Ručně upraveno":values.length>1?"Různé hodnoty":""} disabled={draft.state!=="draft"||!paths.size} readOnly={busy} onBlur={()=>setAlbumEdit(null)} onChange={e=>{const v=e.target.value;if(isYear(k)&&/\D/.test(v))return;setAlbumEdit({field:k,value:v,paths});setError("");if(k==="albumartist")setArtistQuery(v);setDraft(d=>d&&({...d,payload:{...d.payload,files:d.payload.files.map(f=>paths.has(f.path)?{...f,effective:{...f.effective,[k]:v}}:f)}}));setDirty(true);setPlan(null);}}/></label>;})}</div><datalist id="import-artists">{artists.map(a=><option key={a} value={a}/>)}</datalist></section>}
 {tab==="tracks"&&<><div className="s-tools"><button disabled={!editable} onClick={()=>mark(marked.length?[]:ordered(draft.payload.files).map(f=>f.path))}>{marked.length?"Odznačit":"Označit všechny pro úpravy"}</button><label>Hromadně <select value={bulk.field} onChange={e=>setBulk({...bulk,field:e.target.value})}>{Object.entries(fields).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><input maxLength={isYear(bulk.field)?4:300} list={bulk.field==="genre"?"import-genres":undefined} aria-label="Hromadná hodnota" value={bulk.value} onChange={e=>setBulk({...bulk,value:e.target.value})}/><button disabled={!editable||!marked.length} onClick={applyBulk}>Změnit označené ({marked.length})</button></div>
 {draft.payload.analysis_error&&<p role="alert">Analýza selhala. {draft.payload.analysis_error}</p>}
 <div className="s-tools"><button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:f.role!=="unknown"}))}});setDirty(true);setPlan(null);}}>Vybrat vše známé</button><button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:f.role==="audio"}))}});setDirty(true);setPlan(null);}}>Pouze audio</button>
 <button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:f.role!=="unknown"&&f.role!=="video"&&!/\.(cue|m3u8?)$/i.test(f.path)}))}});setDirty(true);setPlan(null);}}>Výchozí výběr</button>
 <button disabled={!editable} onClick={()=>{setDraft({...draft,payload:{...draft.payload,files:draft.payload.files.map(f=>({...f,selected:false}))}});setDirty(true);setPlan(null);}}>Zrušit výběr</button></div>
 <div className="import-table" style={{maxHeight:"55vh",overflow:"auto"}}><table><thead style={{position:"sticky",top:0,zIndex:1,background:"Canvas",color:"CanvasText"}}><tr><th>Úpravy</th><th>Import</th><th>Disk</th><th>Č.</th><th>Název</th><th>Interpret</th><th>Délka</th><th>DR</th><th>Detail</th></tr></thead>
 <tbody>{ordered(draft.payload.files).map(f=><tr key={f.path}>
 <td><input aria-label={"Upravit "+f.path} type="checkbox" checked={marked.includes(f.path)} onChange={e=>mark(e.target.checked?[...marked,f.path]:marked.filter(p=>p!==f.path))}/></td>
 <td><input aria-label={"Importovat "+f.path} type="checkbox" checked={f.selected} disabled={!editable} onChange={e=>change(f.path,{selected:e.target.checked})}/></td>
 {["discnumber","tracknumber","title","artist"].map((k,i)=><td key={k}><input style={{width:i<2?"4em":"100%",minWidth:i<2?"3em":i===2?"16em":"10em"}} aria-label={fields[k]+" "+f.path} value={f.effective?.[k]||""} disabled={!editable} onChange={e=>change(f.path,{effective:{...f.effective,[k]:e.target.value}})}/></td>)}
 <td>{Number(f.technical?.duration)>0?clock(Number(f.technical?.duration)):"—"}</td><td>{String(f.technical?.dr??f.analysis?.dynamic_range?.value??"—")}</td><td><button onClick={()=>{setTrackFocus(f.path);setLyrics(null);}}>Detail</button></td></tr>)}</tbody></table></div>
 {draft.payload.files.filter(f=>f.role==="audio"&&f.path===trackFocus).map(f=><details open key={f.path} className="panel studio-panel"><summary><label><input type="checkbox" checked={f.selected} disabled={!editable||f.role==="unknown"} onClick={e=>e.stopPropagation()} onChange={e=>change(f.path,{selected:e.target.checked})}/> {f.path.split("/").at(-1)}</label> · {f.role} · {integrity(f.analysis?.integrity)}</summary>
 <p className="muted">{f.path} · {String(f.technical?.codec||"—")} · {f.technical?.sample_rate?decimal(Number(f.technical.sample_rate)/1000,3)+" kHz":"—"} · {String(f.technical?.bits||"—")} bit</p><label><input type="checkbox" checked={split.includes(f.path)} disabled={!editable} onChange={e=>setSplit(v=>e.target.checked?[...v,f.path]:v.filter(x=>x!==f.path))}/> Vybrat k rozdělení</label>
 {f.analysis?.report&&<p>DR report · {f.analysis.report.status==="reported_only"?"Album DR "+f.analysis.report.album+" · skladby "+f.analysis.report.tracks?.join(", ")+" (údaje z reportu)": "Formát se nepodařilo ověřit"}</p>}
 {f.analysis?.pcm_method!==undefined&&<p>Analytické PCM · {String(f.analysis.pcm_method)}</p>}
 {f.error&&<p role="alert">{f.error}</p>}{f.role==="audio"&&<><div className="s-tools">{Object.entries(fields).map(([k,name])=><label key={k}>{name}{f.provenance?.[k]&&<small> · {f.provenance[k].source==="manual"?"ručně":f.provenance[k].source==="inferred"?"automatický návrh":f.provenance[k].source}</small>}<input list={k==="genre"?"import-genres":undefined} maxLength={isYear(k)?4:1000} value={display(k,f.effective?.[k])} disabled={!editable} onChange={e=>change(f.path,{effective:{...f.effective,[k]:isYear(k)?e.target.value.replace(/\D/g,""):e.target.value}})}/>{f.original&&f.original[k]!==f.effective?.[k]&&<button disabled={!editable} onClick={()=>change(f.path,{effective:{...f.effective,[k]:f.original?.[k]||""}})}>Obnovit {display(k,f.original[k])||"prázdné"}</button>}</label>)}</div>
 {f.recording_id&&<p><a href={"https://musicbrainz.org/recording/"+encodeURIComponent(f.recording_id)} target="_blank" rel="noreferrer">Potvrzená nahrávka MusicBrainz</a></p>}
 <div className="s-tools"><button disabled={busy||dirty} onClick={()=>void run(async()=>setLyrics({...await api<{text?:string;source?:string}>(path+"/lyrics","POST",{revision:draft.revision,path:f.path}),path:f.path}))}>Zobrazit lokální text</button>
 <button disabled={busy||dirty} title="Odešle název, album, interpreta a délku do LRCLIB; text zůstane pouze v náhledu." onClick={()=>void run(async()=>setLyrics({...await api<{text?:string;source?:string;instrumental?:boolean}>(path+"/lyrics","POST",{revision:draft.revision,path:f.path,online:true}),path:f.path}))}>Vyhledat text v LRCLIB</button></div>
 {lyrics?.path===f.path&&<div><small>{lyrics.source}</small><pre className="import-lyrics">{lyrics.instrumental?"Instrumentální skladba":lyrics.text||"Text není dostupný"}</pre></div>}
 <p>DR ze souboru: {String(f.technical?.dr||"—")} · Odhad Resoneth DR v2: {f.analysis?.dynamic_range&&f.analysis.dynamic_range.method!=="resoneth-dr-v2"?"zopakujte měření":f.analysis?.dynamic_range?.value??"—"} {f.analysis?.dynamic_range?.status==="short"?"(krátká ukázka)":""}</p>{f.analysis&&<p>Peak: {db(f.analysis.peak_dbfs)} dBFS · RMS: {db(f.analysis.rms_dbfs)} dBFS · clipping: {String(f.analysis.clipping_samples??"—")}</p>}</>}
 </details>)}</>}
 {tab==="artwork"&&<section><h3>Obaly a doprovodné materiály</h3><label><input type="radio" name="cover" checked={!draft.payload.cover} onChange={()=>{setDraft({...draft,payload:{...draft.payload,cover:""}});setDirty(true);setPlan(null);}} disabled={!editable}/> Automatický výběr cover/folder/front (JPG, PNG)</label>
 <label><input type="radio" name="cover" checked={draft.payload.cover==="embedded"} onChange={()=>{setDraft({...draft,payload:{...draft.payload,cover:"embedded"}});setDirty(true);setPlan(null);}} disabled={!editable}/> Zachovat embedded obal bez výběru samostatného JPG</label>
 <label>Obaly uvnitř FLAC <select disabled={!editable} value={draft.payload.embedded_policy||"keep"} onChange={e=>{setDraft({...draft,payload:{...draft.payload,embedded_policy:e.target.value}});setDirty(true);setPlan(null);}}>
 <option value="keep">Zachovat původní</option><option value="missing">Doplnit chybějící přední</option><option value="replace">Sjednotit přední</option><option value="remove">Odstranit všechny z kopií</option></select></label>
 {pictureGroups.map(({group,p,similar})=>{return <details key={p.digest}><summary>{p.format} · {p.width} × {p.height} · {Math.ceil(p.size/1024)} KiB · {group.length}× · {[...new Set(group.map(f=>f.role==="audio"?"vložený":"lokální"))].join(", ")}{similar&&<strong> · Možná duplicita s {similar}</strong>}</summary>{group.map(f=><p key={f.path}>{f.path}</p>)}</details>;})}
 <p>Nezařazené soubory mimo import · {draft.payload.files.filter(f=>f.role==="unknown").length}</p>
 <div className="import-artwork">{draft.payload.files.filter(f=>f.role!=="unknown"&&(f.role!=="audio"||f.technical?.embedded&&(!f.analysis?.picture||draft.payload.files.find(x=>x.role==="audio"&&x.selected===f.selected&&x.analysis?.picture?.digest===f.analysis?.picture?.digest)===f))).map(f=><article key={f.path}>
 {(f.role==="artwork"&&!/\.pdf$/i.test(f.path)||f.role==="audio")&&<img loading="lazy" src={"/api/v1"+path+"/artwork?path="+encodeURIComponent(f.path)} alt="Náhled obalu" onError={e=>{e.currentTarget.hidden=true;}}/>}
 <strong>{f.path.split("/").at(-1)}</strong>{f.role==="audio"?<><small>Embedded · zůstává v audio souboru</small><button disabled={!editable||dirty||!f.selected} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/artwork/embedded","POST",{revision:draft.revision,path:f.path,confirm:true}));setPlan(null);})}>Použít vložený obal jako cover.jpg</button></>:<><label><input type="checkbox" checked={f.selected} disabled={!editable||f.role==="unknown"} onChange={e=>{if(!e.target.checked&&draft.payload.cover===f.path){setDraft({...draft,payload:{...draft.payload,cover:"",files:draft.payload.files.map(x=>x.path===f.path?{...x,selected:false}:x)}});setDirty(true);setPlan(null);}else change(f.path,{selected:e.target.checked});}}/> Importovat</label>
 {! /\.(cue|lrc)$/i.test(f.path)&&f.role!=="unknown"&&<>{f.role!=="video"&&<label>Umístění<select disabled={!editable||draft.payload.cover===f.path} value={f.location||""} onChange={e=>change(f.path,{location:e.target.value})}><option value="">Automaticky</option><option value="root">Kořen alba</option><option value="Artwork">Artwork</option></select></label>}<label>Výsledný název<input disabled={!editable} value={f.artwork_name??f.path.split("/").at(-1)} onChange={e=>change(f.path,{artwork_name:e.target.value})}/></label>
 {/\.jpe?g$/i.test(f.path)&&<label>Portrét interpreta<select disabled={!editable||!f.selected} value={JSON.stringify(f.credit||draft.portraits.find(c=>c.path===f.portrait))||""} onChange={e=>{const credit=draft.portraits.find(c=>JSON.stringify(c)===e.target.value);change(f.path,{portrait:credit?.path||"",credit});}}><option value="">Nepřiřadit</option>{draft.portraits.map(x=><option key={JSON.stringify(x)} value={JSON.stringify(x)}>{x.name}{x.external?" · "+x.external:""}</option>)}</select></label>}
 {/\.(jpe?g|png)$/i.test(f.path)&&<label><input type="radio" name="cover" checked={draft.payload.cover===f.path} disabled={!editable||!f.selected} onChange={()=>{setDraft({...draft,payload:{...draft.payload,cover:f.path}});setDirty(true);setPlan(null);}}/> Hlavní obal</label>}</>}</>}
 </article>)}</div><div className="s-tools"><button disabled={!editable||dirty||!draft.payload.links?.some(l=>l.provider==="MusicBrainz")} onClick={()=>{if(window.confirm("Vyžádat přední obal potvrzeného vydání z Cover Art Archive a zvolit jej jako hlavní? Lokální a vložené obrázky zůstanou zachovány."))void run(async()=>{setDraft(await api<Draft>(path+"/artwork/external","POST",{revision:draft.revision,confirm:true}));setPlan(null);});}}>Vybrat obal z Cover Art Archive</button></div>
 {draft.payload.external_cover&&<article className="import-external-cover"><img src={"/api/v1"+path+"/artwork?path=%40external-cover"} alt="Vybraný externí obal"/><p>{draft.payload.external_cover.credit.license} · <a href={draft.payload.external_cover.credit.source} target="_blank" rel="noreferrer">Zdroj</a></p>{draft.payload.cover==="external"?"Hlavní cover.jpg":"Externí obal uložený v návrhu"}</article>}
 {draft.payload.cover==="embedded_export"&&<article className="import-external-cover"><img src={"/api/v1"+path+"/artwork?path=%40embedded-cover"} alt="Vybraný vložený obal"/><p>Vložený obal jako hlavní cover.jpg</p></article>}
 <p>Lokální obrázky se nekonvertují. Vzdálený obal se načte pouze na výslovnou žádost.</p></section>}
 {tab==="editions"&&<><NewProfiles key={draft.id+":"+draft.revision} draft={draft} disabled={!editable||dirty} save={d=>{setDraft(d);setPlan(null);setDetail(null);setHits(null);}} run={run}/><h3>Údaje od poskytovatele</h3><div className="s-tools">{(["artist","album","year"] as const).map(k=><label key={k}>{k==="artist"?"Interpret":k==="album"?"Album":"Rok"}<input placeholder={k==="year"?"YYYY":"Podle návrhu"} maxLength={k==="year"?4:300} value={query[k]} onChange={e=>setQuery({...query,[k]:e.target.value})}/></label>)}</div><div className="s-tools"><ProviderPicker value={provider} includeMB disabled={busy} choose={p=>{setProvider(p);setHits(null);setDetail(null);setCandidate("");setTake([]);setChoices({});setConfirmIdentity(false);}}/>
 <button disabled={!editable||dirty} onClick={()=>void run(async()=>{setHits(await api<ProviderResult>(path+"/external","POST",{revision:draft.revision,provider,...query}));setDetail(null);setCandidate("");setTake([]);setChoices({});})}>Vyhledat na vyžádání</button></div>
 {draft.payload.links?.map(l=><p key={l.provider}>Potvrzeno: {l.provider} · {l.external_id}</p>)}
 {hits&&<><p>{({ready:"Hledání dokončeno",offline:"Zdroj nedostupný",timeout:"Vypršel časový limit",disabled:"Zdroj vypnutý"} as Record<string,string>)[hits.state]||"Zdroj nevrátil výsledek"}</p>{hits.state==="ready"&&!hits.hits.length&&<p>Žádná shoda. Upravte dotaz nebo pokračujte bez zdroje.</p>}{hits.hits.map(h=><div key={h.external_id} className="s-tools"><span>{h.name} · {h.credit} · {display("date",h.year)} · {h.detail}</span>
 <button disabled={!editable||dirty} onClick={()=>void run(async()=>{setCandidate(h.external_id);setDetail(null);setConfirmIdentity(false);setTake([]);const result=await api<ExternalDetail>(path+"/external/detail","POST",{revision:draft.revision,token:hits.token,external_id:h.external_id});setDetail(result);setChoices(Object.fromEntries((result.local||[]).filter(r=>r.index!==null).map(r=>[r.path,{index:r.index!,fields:[],confirm_id:false}])));})}>Porovnat album</button>
 <button disabled={!editable||dirty} onClick={()=>void run(async()=>{if(!missingOnly&&!window.confirm("Přepsat vybrané hodnoty včetně dřívějších ručních úprav?"))return;setDraft(await api<Draft>(path+"/external/select","POST",{revision:draft.revision,token:hits.token,external_id:h.external_id,fields:[]}));setHits(null);setDetail(null);setPlan(null);})}>Potvrdit pouze ID</button></div>)}
 {detail&&<section className="panel studio-panel"><p>{detail.state}{detail.retry>0?" · opakujte za "+Math.ceil(detail.retry)+" s":""}</p>{detail.state==="ready"&&<>
 <h4>{detail.name} · {detail.credit}</h4><p>{[display("date",detail.year),detail.release_type,detail.country,detail.label,detail.catalog_number,detail.count?detail.count+" skladeb":""].filter(Boolean).join(" · ")} {detail.url&&<a href={detail.url} target="_blank" rel="noreferrer">Otevřít zdroj</a>}</p>
 <label><input type="checkbox" checked={missingOnly} onChange={e=>setMissingOnly(e.target.checked)}/> Pouze chybějící údaje (po vypnutí bude přepsání vyžadovat potvrzení)</label>
 <fieldset><legend>Metadata alba</legend><label><input type="checkbox" checked={diffOnly} onChange={e=>setDiffOnly(e.target.checked)}/> Jen rozdíly</label>{["album","albumartist","date","label","catalognumber","genre"].map((k,i)=>{const here=[...new Set(draft.payload.files.filter(f=>f.selected&&f.role==="audio").map(f=>display(k,f.effective?.[k])))].join(" / ");const there=display(k,[detail.name,detail.credit,detail.year,detail.label,detail.catalog_number,detail.genre][i]);return !there||diffOnly&&here===there?null:<label key={k}><input type="checkbox" checked={take.includes(k)} onChange={e=>setTake(a=>e.target.checked?[...a,k]:a.filter(x=>x!==k))}/>{fields[k]} · původně {[...new Set(audio.map(f=>display(k,f.original?.[k])))].join(" / ")||"—"} · návrh {here||"—"} → {there} {here&&here!==there&&"· přepsat současnou hodnotu"}</label>})}</fieldset>
 {!!detail.tracks?.length&&<><div className="s-tools"><button disabled={!editable} onClick={()=>setChoices(old=>Object.fromEntries(Object.entries(old).map(([p,c])=>[p,{...c,fields:["title","artist"]}])))}>Vybrat názvy a interprety spárovaných skladeb</button><button onClick={()=>setChoices(old=>Object.fromEntries(Object.entries(old).map(([p,c])=>[p,{...c,fields:[],confirm_id:false}])))}>Zrušit převzetí všech</button></div>
 {(detail.local||[]).map(r=>{const c=choices[r.path],t=c?detail.tracks?.[c.index]:undefined,local=audio.find(f=>f.path===r.path);return <div key={r.path} className="panel studio-panel"><strong>{r.disc}.{r.track} · {r.title||r.path.split("/").at(-1)}</strong> {r.seconds?Math.round(r.seconds)+" s":""}
 <select aria-label={"Externí skladba pro "+r.path} value={c?.index??""} onChange={e=>{const v=e.target.value;setChoices(old=>{const next={...old};if(v==="")delete next[r.path];else next[r.path]={index:Number(v),fields:[],confirm_id:false};return next;});}}><option value="">Bez přiřazení</option>{detail.tracks?.map((t,i)=><option key={i} value={i} disabled={Object.entries(choices).some(([p,c])=>p!==r.path&&c.index===i)}>{t.disc}.{t.track} · {t.title} · {t.artist} {t.seconds?Math.round(t.seconds)+" s":""}</option>)}</select>
 {c&&t&&<div className="s-tools">{["title","artist","discnumber","tracknumber","composer","lyricist","producer","conductor","orchestra","soloist","isrc"].filter(k=>["title","artist","discnumber","tracknumber"].includes(k)||!!t[k as keyof ExternalTrack]).map((k)=><label key={k}><input type="checkbox" checked={c.fields.includes(k)} onChange={e=>setChoices(old=>({...old,[r.path]:{...c,fields:e.target.checked?[...c.fields,k]:c.fields.filter(x=>x!==k)}}))}/>{fields[k]} · původně {local?.original?.[k]||"—"} · návrh {local?.effective?.[k]||"—"} → {String(k==="discnumber"?t.disc:k==="tracknumber"?t.track:t[k as keyof ExternalTrack]||"—")}</label>)}{t.external_id&&<label><input type="checkbox" checked={c.confirm_id} onChange={e=>setChoices(old=>({...old,[r.path]:{...c,confirm_id:e.target.checked}}))}/> Potvrdit ID nahrávky</label>}</div>}</div>;})}</>}
 <div className="s-tools"><label><input type="checkbox" checked={confirmIdentity} onChange={e=>setConfirmIdentity(e.target.checked)}/> Potvrdit také externí ID alba</label><button disabled={!editable||dirty||(!confirmIdentity&&!take.length&&!Object.values(choices).some(c=>c.fields.length||c.confirm_id))} onClick={()=>void run(async()=>{if(!missingOnly&&!window.confirm("Přepsat vybrané hodnoty včetně dřívějších ručních úprav?"))return;setDraft(await api<Draft>(path+"/external/select","POST",{revision:draft.revision,token:hits.token,external_id:candidate,fields:take,tracks:Object.fromEntries(Object.entries(choices).filter(([,c])=>c.fields.length||c.confirm_id)),missing_only:missingOnly,confirm_id:confirmIdentity,replace_manual:!missingOnly}));setHits(null);setDetail(null);setTake([]);setChoices({});setPlan(null);})}>Použít vybrané údaje</button></div></>}</section>}</>}</>}
 {tab==="dr"&&<><p>{tracks(audio.length)} · {audio.filter(f=>f.technical?.dr||f.analysis?.dynamic_range?.value!=null).length} s hodnotou DR</p>
 {audio.map(f=><p key={f.path}>{f.effective?.title} · tag {String(f.technical?.dr||"—")} · měření {String(f.analysis?.dynamic_range?.value??"—")}</p>)}
 <button disabled={!editable||dirty||!worker.online} onClick={()=>void run(async()=>{setDraft(await api<Draft>(path+"/analyze","POST",{revision:draft.revision,deep:true}));})}>Přeměřit DR</button></>}
 {tab==="publish"&&<><h3>{first?.albumartist} · {first?.album}</h3>
 <p>{tracks(audio.length)} · {filesCount(draft.payload.files.filter(f=>f.selected&&f.role!=="audio").length)} příloh · {decimal(draft.payload.files.reduce((n,f)=>n+(f.selected?f.size:0),0)/1048576)} MiB</p><div className="s-tools"><select value={action==="keep_both"?"add":action} onChange={e=>{setAction(e.target.value);setRelease("");setPlan(null);}}><option value="add">Nové album</option><option value="materials">Doplnit novou složku Artwork</option></select>
 <button disabled={!editable||dirty||planning} onClick={()=>void preview()}>{planning?"Sestavuji náhled…":previewError?"Zopakovat náhled":plan?"Obnovit náhled":"Zobrazit náhled"}</button></div>
 {previewError&&<p role="alert">{previewError} Opakujte náhled.</p>}
 {plan&&<div>{!!plan.candidates.length&&action!=="materials"&&<label><input type="checkbox" checked={action==="keep_both"} onChange={e=>setAction(e.target.checked?"keep_both":"add")}/> Zkontroloval jsem možné duplicity a chci samostatné album</label>}{plan.dynamic_range&&<p>Odhad DR výběru: {plan.dynamic_range.value??"—"} · změřeno {plan.dynamic_range.measured}/{plan.dynamic_range.tracks} · původní DR tagy zůstanou zachovány</p>}<p><strong>{plan.target||"Neurčený cíl"}</strong></p>{Object.entries(plan.blockers.reduce<Record<string,string[]>>((groups,x)=>{(groups[x.split(": ")[0]]??=[]).push(x);return groups;},{})).map(([cause,rows])=>rows.length===1?<p key={cause} role="alert">Blokátor: {rows[0]}</p>:<details key={cause}><summary>Blokátor · {cause} ({rows.length})</summary>{rows.map(x=><p key={x}>{x}</p>)}</details>)}{plan.warnings.map((x,i)=><p key={i}>Upozornění: {x}</p>)}{plan.candidates.map(c=><details key={c.id}><summary>{c.artist} – {c.title} · {c.folder} · {c.reason}</summary><p>{c.advice}</p>{action==="materials"&&<button disabled={busy||dirty} onClick={()=>{setRelease(c.id);setPlan(null);}}>Vybrat toto album pro Artwork</button>}<ul>{c.comparison?.map((t,i)=><li key={i}>{String(t.old.title)} → {String(t.new?.title||"bez shody")} · {t.match==="payload"?"shodný payload":t.match==="position_only"?"pouze shoda pozice":"nevyřešeno"} · DR {String(t.old.dr??"—")} → {String(t.new?.dr??"—")} · {String(t.old.bits??"—")} bit / {String(t.old.sample_rate??"—")} Hz → {String(t.new?.bits??"—")} bit / {String(t.new?.sample_rate??"—")} Hz · hodnocení {t.old.rated?"ano":"ne"} · fronty {String(t.old.queued)} / playlisty {String(t.old.playlists)} / historie {String(t.old.history)}</li>)}</ul></details>)}
 <details><summary>Výsledné soubory ({plan.files.length})</summary><ul>{plan.files.map(f=><li key={f.source}>{f.dest}{Object.keys(f.changes).length>0&&<small> · Změny tagů: {Object.entries(f.changes).map(([k,v])=>k+"="+v).join(", ")}</small>}</li>)}</ul></details>{plan.excluded.length>0&&<details><summary>Neimportované soubory ({plan.excluded.length})</summary><ul>{plan.excluded.map(p=><li key={p}>{p}</li>)}</ul></details>}
 <button disabled={!editable||dirty||!!plan.blockers.length||!worker.online} onClick={()=>{if(window.confirm(action==="materials"?"Přidat pouze vybrané obrázky a PDF do nové složky Artwork?":"Importovat ověřené kopie do nového adresáře? Vstupní soubory zůstanou zachovány."))void run(async()=>{const j=await api<Job>(path+"/confirm","POST",{revision:plan.revision,hash:plan.hash,confirm:true});jobId.current=j.id;setJob(j);setDraft(null);lastDraft="";saveView("import.id","");setPlan(null);await showJob(j.id);});}}>Importovat</button></div>}
 </>}
 <footer className="s-tools">
 {step>0&&<button disabled={busy} onClick={()=>navigate(order[step-1])}>Zpět</button>}
 <small>{dirty?"Čeká na uložení…":state(draft.state)}</small>
 {step<6&&<button disabled={!editable} onClick={()=>navigate(order[step+1])}>Pokračovat</button>}
 </footer></Wizard>}
 </>}
 {area==="sources"&&<section><h2>Originály po importu</h2>{ready&&!sources.length&&<p>Žádné originály nečekají na rozhodnutí.</p>}{sources.map(s=><button key={s.id} onClick={()=>void run(()=>showJob(s.id))}>{s.folders.join(", ")} · {s.state==="failed"?"Vyžaduje pozornost":s.state==="pending"?"Probíhá odstranění":"Rozhodnout"}</button>)}</section>}
 {history&&<><h2>Chybové úlohy</h2><p>Nedokončené a chybové procesy</p>{ready&&!jobs.length&&<p>Žádné nedokončené ani chybové úlohy.</p>}{jobs.map(j=><div className="s-tools" key={j.id}><span>{state(j.state)} {j.error||""}</span><button onClick={()=>void run(()=>showJob(j.id))}>{list.find(d=>d.id===j.draft_id)?.source||j.id.slice(0,8)} · detail</button>{["staging","waiting_safe"].includes(j.state)&&<button disabled={busy} onClick={()=>{if(window.confirm("Zrušit před publikací? Pracovní kopie zůstanou zachovány."))void run(async()=>{await api("/import/jobs/"+j.id+"/cancel","POST",{revision:j.revision,hash:j.plan_hash,confirm:true});});}}>Zrušit</button>}{j.state==="recovery_required"&&<button disabled={busy} onClick={()=>{if(window.confirm("Vrátit ověřený nový adresář do pracovní složky?"))void run(async()=>{await api("/import/jobs/"+j.id+"/recovery","POST",{revision:j.revision,hash:j.plan_hash,confirm:true});});}}>Obnova</button>}</div>)}
 </>}
 {job&&<Wizard step={job.state==="completed"?"finish":"publish"} title={job.target||state(job.state)} close={()=>{jobId.current="";setJob(null);}}>
 {error&&<p role="alert">{error}</p>}{pollError&&<p role="alert">{pollError}</p>}
 <section className="panel studio-panel"><h3>Výsledek / průběh úlohy</h3><p role="status">{state(job.state)} · {job.target||"—"} · {filesCount(job.total)}</p>{job.progress&&<><progress value={job.progress.done} max={job.progress.total}/><p>{job.progress.done}/{job.progress.total} · {job.progress.file}</p></>}{job.events?.map((e,i)=><small key={i}>{new Date(e.at*1000).toLocaleTimeString("cs-CZ")} · {state(e.phase)} </small>)}
 {job.state==="completed"&&<>{job.cover_credit&&<p>Obal: {job.cover_credit.license} {job.cover_credit.source.startsWith("https://")&&<a href={job.cover_credit.source} target="_blank" rel="noreferrer">Zdroj</a>}</p>}<p>Indexace dokončena · {job.excluded??0} neimportovaných souborů · {decimal(job.elapsed)} s celkem · {decimal(job.stage_seconds)} s příprava</p>{job.release_id&&openRelease&&<button onClick={()=>openRelease(job.release_id!)}>Otevřít album v knihovně</button>}
 <p>Originály: {job.cleanup?.state==="pending"?"Probíhá kontrola a odstranění":job.cleanup?.state==="completed"?"Kontrola dokončena":job.cleanup?.state==="failed"?"Nelze bezpečně odstranit":"Ponechány"}</p>{job.cleanup?.error==="InterruptedCleanup"&&<p role="alert">Odstranění bylo přerušeno. Zkontrolujte soubory před dalším rozhodnutím.</p>}{job.cleanup?.files?.map(f=><small key={f.source}>{f.source} · {f.recovery==="conflict"?"zkontrolujte skrytý soubor .resoneth- ve zdrojové složce":f.recovery==="restored"?"obnoven původní název":f.state==="removed"?"odstraněno":f.state==="absent"?"již chybí":"ponecháno"} </small>)}
 {!!job.skipped_profiles?.length&&<p role="alert">Profily vyžadují ruční kontrolu · {job.skipped_profiles.join(", ")}</p>}
 {job.track&&<Profiles key={job.track} track={job.track}/>}
 {job.timings&&<p>{Object.entries(job.timings).map(([k,v])=>(phaseNames[k]??k)+" "+v.toLocaleString("cs-CZ",{maximumFractionDigits:3})+" s").join(" · ")}</p>}
 {job.legacy&&<p role="alert">Starší import bez ověřené identity složky. Předchozí pokus se nebude opakovat. Zvolte složku a způsob odstranění. Před potvrzením se znovu ověří identita a vazba na album.</p>}
 {job.folders?.map(folder=><fieldset key={folder} disabled={busy||job.cleanup?.state==="pending"}><legend>{folder}</legend>
 <details><summary>Importované originály</summary>{job.originals?.[folder]?.map(path=><p key={path}>{path}</p>)}</details>
 <button onClick={()=>void run(()=>inspectFolder(job.id,folder))}>Porovnat obsah složky</button>
 {inventory?.job===job.id&&inventory.folder===folder&&<div role="status">
 <p>Neimportované soubory · {filesCount(inventory.data.extra.length)}</p>
 {inventory.data.extra.map(path=><p key={path}>{path}</p>)}
 {inventory.data.missing.map(path=><p key={path}>Chybí · {path}</p>)}
 </div>}
 {job.missing_identity?.includes(folder)&&<p>Každé odstranění vyžaduje nové ověření této složky.</p>}
 <button onClick={()=>void run(()=>decide(job.id,folder,"keep"))}>Ponechat originály</button>
 <button disabled={!worker.online||!!pollError} onClick={()=>void run(()=>decide(job.id,folder,"standard"))}>Odstranit ověřené originály</button>
 <details><summary>Další možnosti odstranění</summary><button disabled={!worker.online||!!pollError} onClick={()=>void run(()=>decide(job.id,folder,"force"))}>Vynutit odstranění importovaných originálů</button>
 <button disabled={!worker.online||!!pollError} onClick={()=>void run(()=>decide(job.id,folder,"folder"))}>Odstranit celou vstupní složku</button></details></fieldset>)}</>}
 <button onClick={()=>{jobId.current="";setJob(null);}}>Zavřít detail</button></section></Wizard>}
 </section>;
}
