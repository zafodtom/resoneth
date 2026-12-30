import React,{useEffect,useId,useRef,useState} from "react";
import {decimal,tracks} from "./format";
import {api,clock} from "./api";
import {Article} from "./Article";
import {ProviderPicker} from "./SourcePanel";
import {readView,saveView} from "./context";
import "./metadata.css";

export type Values=Record<string,string>;
export type Changes=Record<string,Values>;
export type Song={path:string;effective?:Values;technical?:Record<string,unknown>;provenance?:Record<string,{source:string}>;original?:Values;analysis?:{dynamic_range?:{value:number|null}}};
export type Binding={provider:string;external_id:string;token:string;replace:boolean};
const names:Values={albumartist:"Interpret alba",album:"Album",date:"Rok",originaldate:"Původní rok",genre:"Žánr",label:"Vydavatelství",catalognumber:"Katalogové číslo",edition:"Označení edice",title:"Název",artist:"Interpret",tracknumber:"Číslo",discnumber:"Disk",composer:"Skladatel",lyricist:"Autor textu",conductor:"Dirigent",orchestra:"Orchestr",soloist:"Sólista",producer:"Producent",isrc:"ISRC",tracktotal:"Počet skladeb",disctotal:"Počet disků"};
const common=["albumartist","album","date","genre","label","catalognumber"];
const basic=["discnumber","tracknumber","title","artist"];
const credits=["composer","lyricist","conductor","orchestra","soloist","producer","isrc"];
const show=(k:string,v?:string)=>["date","originaldate"].includes(k)?(v||"").slice(0,4):v||"";
const value=(s:Song,k:string)=>show(k,s.effective?.[k]);
const origin=(source?:string)=>source==="manual"?"Ruční úprava":source==="catalog"?"Katalog":source==="tag"||source==="original"?"Původní tag":source||"";
function useGenreOptions(){
 const id=useId(),[genres,setGenres]=useState<{main:string;sub:string}[]>([]);
 useEffect(()=>{let active=true;void api<typeof genres>("/studio/genres").then(x=>{if(active)setGenres(x)}).catch(()=>{});return()=>{active=false}},[]);
 return {id,list:<datalist id={id}>{genres.map(g=><option key={g.main+"/"+g.sub} value={g.sub||g.main}>{g.main}</option>)}</datalist>};
}
const manual=(s:Song,k:string)=>s.provenance?.[k]?.source==="manual";
const summary=(rows:Song[],k:string)=>{const a=new Set(rows.map(s=>value(s,k)));return a.size>1?"Různé hodnoty":value(rows[0],k)};
const title=(s:Song)=>[value(s,"discnumber"),value(s,"tracknumber"),value(s,"title")||s.path.split("/").at(-1)].filter(Boolean).join(" · ");

export function Modal({label,close,children}:{label:string;close:()=>void;children:React.ReactNode}){
 const ref=useRef<HTMLDialogElement>(null);
 useEffect(()=>{const d=ref.current!,previous=document.activeElement as HTMLElement|null;d.showModal();return()=>{d.close();if(previous?.isConnected)previous.focus({preventScroll:true});}},[]);
 return <dialog className="metadata-dialog" ref={ref} aria-label={label} onCancel={e=>{e.preventDefault();close()}}><h2>{label}</h2>{children}</dialog>;
}

type Hit={name:string;external_id:string;credit:string;year:string;country?:string;label?:string;catalog_number?:string;format?:string;count?:string;detail?:string};
type Result={hits:Hit[];token:string;state:string;retry:number};
type Remote=Values & {disc:string;track:string;seconds:string};
type Detail=Hit&{state:string;genre:string;tracks:Remote[];local:{path:string;index:number|null;strong:boolean}[];count:string;url?:string};
type Picks=Record<string,Record<string,{v:string;edited:boolean}>>;
type CompareProps={changes?:Changes;path:string;revision:number;rows:Song[];links?:{provider:string;external_id:string}[];close:()=>void;
 apply:(patch:Changes,link:Binding|undefined,selection:object)=>Promise<void>};
export function Compare({path,revision,rows,links,apply,close,changes}:CompareProps){
 const [provider,select]=useState(readView<string>("metadata.album.provider","Discogs"));
 const [query,edit]=useState({artist:value(rows[0],"albumartist")||value(rows[0],"artist"),album:value(rows[0],"album"),year:value(rows[0],"date")});
 const [result,list]=useState<Result>(),[detail,view]=useState<Detail>(),[pairs,map]=useState<Record<string,number>>({});
 const [picks,set]=useState<Picks>({}),[verify,approve]=useState<string[]>([]),[diff,filter]=useState(false),[bind,link]=useState(false);
 const [busy,wait]=useState(false),[message,say]=useState(""),[skip,skipped]=useState(0);
 const lock=useRef(false);
 const tracks=detail?.tracks||[];
 const count=Object.values(picks).reduce((n,r)=>n+Object.keys(r).length,0);
 const relation=links?.find(x=>x.provider===provider);
 const replacing=!!relation&&relation.external_id!==detail?.external_id;
 const canCopy=provider!=="TheAudioDB";
 function reset(){view(undefined);map({});set({});link(false);approve([]);say("");skipped(0)}
 async function run(fn:()=>Promise<void>){
  if(lock.current)return;
  lock.current=true;wait(true);say("");
  try{await fn()}catch(e){say(String(e))}finally{wait(false);lock.current=false}
 }
 function search(linked=false){void run(async()=>{
  reset();list(undefined);
  const x=await api<Result>(path+"/external","POST",{revision,provider,linked,...query});
  list(x);
  if(linked&&x.hits.length===1)await inspect(x.hits[0],x.token);
  if(!x.hits.length)say(x.state==="ready"?"Žádná shoda. Upravte dotaz.":"Zdroj není dostupný · "+x.state+(x.retry?" · opakujte za "+Math.ceil(x.retry)+" s":""));
 })}
 function choose(h:Hit){void run(()=>inspect(h,result!.token))}
 async function inspect(h:Hit,token:string){
  const d=await api<Detail>(path+"/external/detail","POST",{revision,token,external_id:h.external_id,draft_values:changes});
  if(d.state!=="ready"){say("Náhled není dostupný · "+d.state);return}
  reset();view({...h,...d,external_id:h.external_id});
  map(Object.fromEntries(d.local.filter(r=>r.index!==null).map(r=>[r.path,r.index!])));
  approve(d.local.filter(r=>r.strong).map(r=>r.path));
 }
 function remote(s:Song,k:string){
  const t=tracks[pairs[s.path]];
  const album:Values={album:detail?.name||"",albumartist:detail?.credit||"",date:detail?.year||"",label:detail?.label||"",genre:detail?.genre||"",catalognumber:detail?.catalog_number||""};
  return show(k,String((common.includes(k)?album[k]:t?.[({tracknumber:"track",discnumber:"disc"} as Values)[k]||k])||"")).trim()
 }
 function change(target:Song[],keys:string[],mode:"keep"|"source"|"missing"|"manual",text="",bulk=false){
  const next={...picks};let n=0;
  for(const s of target){
   const rec={...next[s.path]};
   for(const k of keys){
    if(mode==="keep"){delete rec[k];continue}
    const v=mode==="manual"?text:remote(s,k);
    if(!v&&mode!=="manual")continue;
    if(bulk&&(manual(s,k)||rec[k]?.edited)){n++;continue}
    if(!common.includes(k)&&!verify.includes(s.path))continue;
    if(mode==="missing"&&value(s,k))continue;
    if(v===value(s,k)&&mode!=="manual")delete rec[k];else rec[k]={v,edited:mode==="manual"}
   }
   next[s.path]=rec
  }
  set(next);skipped(n)
 }
 function field(group:Song[],k:string){
  const left=summary(group,k),right=remote(group[0],k);
  const picked=group.map(s=>picks[s.path]?.[k]);
  const edited=picked.find(r=>r?.edited);
  if(diff&&left===right&&!edited)return null;
  const n=picked.filter(Boolean).length;
  return <div key={k} className="metadata-pair">
   <small>{names[k]} {group.some(s=>manual(s,k))?"· ručně":group.some(s=>s.provenance?.[k]?.source)?"· "+([...new Set(group.map(s=>origin(s.provenance?.[k]?.source)).filter(Boolean))].join(" / ")):""} {n&&n<group.length?" · "+n+"/"+group.length:""}</small>
   <button aria-pressed={!n} onClick={()=>change(group,[k],"keep")}>{left||"—"}</button>
   <button disabled={!right||!canCopy} aria-pressed={!!n&&!edited} onClick={()=>change(group,[k],"source")}>{right||"—"}</button>
   <button title="Upravit hodnotu" aria-label={"Upravit "+names[k]} onClick={()=>change(group,[k],"manual",n?picked.find(Boolean)!.v:left==="Různé hodnoty"?"":left)}>✎</button>
   {edited&&<input aria-label={"Vlastní "+names[k]} value={edited.v} onChange={e=>change(group,[k],"manual",e.target.value)}/>}
  </div>
 }
 function actions(keys:string[]){return <div className="s-tools"><button onClick={()=>change(rows,keys,"keep")}>Ponechat aktuální</button>
  <button disabled={!canCopy} onClick={()=>change(rows,keys,"source","",true)}>Převzít ze zdroje</button>
  <button disabled={!canCopy} onClick={()=>change(rows,keys,"missing","",true)}>Doplnit chybějící</button></div>}
 function accept(){void run(async()=>{
  const binding={provider,token:result!.token,external_id:detail!.external_id,replace:replacing};
  const patch:Changes={},manual:Changes={},per_file:Record<string,string[]>={},selected:Record<string,{index:number;fields:string[];confirm_id:boolean}>={};
  for(const [id,rec] of Object.entries(picks))for(const [k,r] of Object.entries(rec)){
   if(!r.v.trim())throw Error("Prázdnou hodnotu nelze převzít.");
   (patch[id]??={})[k]=r.v.trim();
   if(r.edited)(manual[id]??={})[k]=r.v.trim();
   else if(common.includes(k))(per_file[id]??=[]).push(k);
   else (selected[id]??={index:pairs[id],fields:[],confirm_id:false}).fields.push(k)
  }
  await apply(patch,bind?binding:undefined,{revision,token:binding.token,external_id:binding.external_id,confirm_id:bind,replace_link:replacing,manual,per_file,tracks:selected,missing_only:false,replace_manual:true});
  close()
 })}
 return <Modal label="Porovnat údaje" close={()=>{if(!busy)close()}}>
 <fieldset disabled={busy} className="metadata">
 {!detail?<><div className="s-tools"><ProviderPicker value={provider} includeMB choose={p=>{select(p);saveView("metadata.album.provider",p);list(undefined);reset()}}/>
 {(["artist","album","year"] as const).map(k=><label key={k}>{k==="artist"?"Interpret":k==="album"?"Album":"Rok"}<input maxLength={k==="year"?4:300} value={query[k]} onChange={e=>{edit({...query,[k]:e.target.value});list(undefined)}}/></label>)}
 <button onClick={()=>search()}>Vyhledat</button>{relation&&<button onClick={()=>search(true)}>Načíst propojené album</button>}</div>
 <p>Místní skladby · {rows.length} {relation&&" · Propojeno s "+provider+" "+relation.external_id}</p>
 {result?.hits.map(h=><button className="metadata-hit" key={h.external_id} onClick={()=>choose(h)}>{[h.name,h.credit,h.year,h.country,h.format,h.label,h.catalog_number,h.detail,provider+" "+h.external_id,h.year&&h.year===query.year&&"stejný rok",h.credit&&h.credit===query.artist&&"stejný interpret",h.count&&h.count+" skl.",h.count&&Number(h.count)!==rows.length?"Rozdílný obsah":"","#"+h.external_id].filter(Boolean).join(" · ")}</button>)}</>:<>
 <div className="s-tools"><button onClick={reset}>Zpět na výsledky</button><b>{provider} · {detail.name} · {detail.year}</b>
 <label><input type="checkbox" checked={diff} onChange={e=>filter(e.target.checked)}/> Pouze rozdíly</label></div>
 <p>{[detail.country,detail.label,detail.catalog_number].filter(Boolean).join(" · ")} {detail.url&&<a href={detail.url} target="_blank" rel="noreferrer">Otevřít zdroj</a>}</p>
 {!canCopy&&<p>Poskytovatel umožňuje pouze propojení identity.</p>}
 <h3>Album</h3>{actions(common)}
 <div className="metadata-pair"><b>Údaj</b><b>Aktuální</b><b>{provider}</b></div>
 {common.map(k=>field(rows,k))}
 <h3>Skladby · {rows.length} místních / {detail.count||tracks.length} ze zdroje</h3>
 {Number(detail.count||tracks.length)!==rows.length&&<p role="status">Rozdílný počet skladeb. Nepřiřazené skladby zůstanou beze změny.</p>}
 {actions(["title","artist",...credits])}
 <div className="s-tools">{[["Názvy","title"],["Interpreti","artist"],["Číslování","discnumber","tracknumber"]].map(([label,...keys])=><button key={label} disabled={!canCopy} onClick={()=>change(rows,keys,"source","",true)}>{label}</button>)}</div>
 {rows.map(s=>{
  const id=s.path,i=pairs[id],t=tracks[i],safe=verify.includes(id);
  return <section className="metadata-song" key={id}><div className="metadata-pair">
   <small>{!t?"Bez páru":safe?"Spárováno":"Ověřit"}</small>
   <span>{title(s)} · {clock(Number(s.technical?.duration)||0)}</span>
   <select aria-label={"Přiřadit "+title(s)} value={i??""} onChange={e=>{
    const v=e.target.value,next={...pairs};
    change([s],[...basic,...credits],"keep");
    if(v==="")delete next[id];else next[id]=Number(v);
    map(next);approve([...verify.filter(x=>x!==id),...(v===""?[]:[id])])
   }}><option value="">Bez přiřazení</option>{tracks.map((r,j)=><option key={j} value={j} disabled={i!==j&&Object.values(pairs).includes(j)}>{r.disc}.{r.track} · {r.title} {r.seconds&&" · "+clock(Number(r.seconds))}</option>)}</select></div>
   {t&&!safe&&<button onClick={()=>approve([...verify,id])}>Potvrdit pár</button>}
   {safe&&t&&<details><summary>Údaje skladby · {Object.keys(picks[id]||{}).filter(k=>!common.includes(k)).length} změn</summary>{[...basic,...credits.filter(k=>t[k])].map(k=>field([s],k))}</details>}
   </section>
 })}
 {tracks.filter((_,i)=>!Object.values(pairs).includes(i)).map((r,i)=><p key={i}>Pouze ve zdroji · {r.title}</p>)}
 <label><input type="checkbox" checked={bind} onChange={e=>link(e.target.checked)}/>{replacing?"Nahradit dosavadní propojení":"Propojit album"} · {provider} {detail.external_id}</label>
 </>}
 {skip>0&&<p>Chráněné ruční hodnoty přeskočeny · {skip}</p>}
 <footer className="s-tools">{busy&&<span role="status">Pracuji…</span>}{message&&<span role="alert">{message}</span>}
 <button onClick={close}>Zrušit</button>{detail&&<button disabled={!count&&!bind} onClick={accept}>Použít vybrané údaje ({count})</button>}</footer>
 </fieldset></Modal>
}

type GridProps={loadTags?:(ids:string[])=>Promise<Changes>;rows:Song[];change:(patch:Changes)=>void;disabled?:boolean;extras?:(s:Song)=>React.ReactNode};
export function TrackGrid({rows,change,disabled,extras,loadTags}:GridProps){
 const genre=useGenreOptions();
 const [marked,mark]=useState<string[]>([]),[key,field]=useState("artist"),[text,edit]=useState("");
 const [focus,open]=useState(""),[work,draft]=useState<Changes>({});
 const index=rows.findIndex(s=>s.path===focus),song=rows[index];
 const targets=rows.filter(s=>marked.includes(s.path));
 const [reading,wait]=useState(false),[message,notify]=useState("");
 const [tags,cache]=useState<Changes>({});
 async function originals(group:Song[],restore?:string){
  wait(true);notify("");
  try{
   const fresh=loadTags?await loadTags(group.map(s=>s.path)):Object.fromEntries(group.map(s=>[s.path,s.original||{}]));
   cache(old=>({...old,...fresh}));
   if(restore){
    const patch:Changes={};
    for(const s of group){
      let v=show(restore,fresh[s.path]?.[restore]);
      if(restore.endsWith("number"))v=v.split("/")[0];
      if(v)patch[s.path]={[restore]:v}
    }
    const n=Object.keys(patch).length;
    if(n&&window.confirm("Převzít z tagů do návrhu · "+names[restore]+" · "+n+" skladeb?"))change(patch);
    if(n<group.length)notify("Chybějící údaje přeskočeny · "+(group.length-n));
   }
  }catch(e){notify(String(e))}finally{wait(false)}
 }
 function bulk(){
  const discs=new Map<string,number>(),patch:Changes={};
  for(const s of targets){
   const disc=value(s,"discnumber"),n=discs.get(disc)??Number(text);
   discs.set(disc,n+1);
   patch[s.path]={[key]:key==="tracknumber"?String(n):text.trim()}
  }
  change(patch);mark([]);edit("")
 }
 function close(){open("");draft({})}
 return <div className="metadata">{genre.list}
 <fieldset disabled={disabled||reading}>
 <div className="s-tools"><button onClick={()=>mark(targets.length===rows.length?[]:rows.map(s=>s.path))}>{targets.length===rows.length?"Zrušit označení":"Označit všechny pro úpravy"}</button>
 {!!targets.length&&<><span>Vybráno {targets.length}</span>
 <select aria-label="Hromadná úprava" value={key} onChange={e=>{field(e.target.value);edit("")}}>
 {["artist","genre","date","discnumber","tracknumber",...credits].map(k=><option key={k} value={k}>{k==="tracknumber"?"Přečíslovat po discích od":names[k]}</option>)}</select>
 <input aria-label="Nová hodnota" list={key==="genre"?genre.id:undefined} maxLength={key==="date"?4:300} inputMode={key==="date"||key.endsWith("number")?"numeric":"text"} value={text} onChange={e=>{if(key==="date"&&/\D/.test(e.target.value))return;edit(e.target.value)}}/>
 <button disabled={!text.trim()||key==="tracknumber"&&(!/^\d+$/.test(text)||Number(text)<1||Number(text)+targets.length>10000)} onClick={bulk}>Použít</button>
 <button onClick={()=>void originals(targets,key)}>Obnovit pole z tagů</button></>}
 </div>
 <div className="import-table"><table><thead><tr><th>Úpravy</th><th>Disk</th><th>Č.</th><th>Název</th><th>Interpret</th><th>Délka</th><th>DR</th><th>Detail</th></tr></thead>
 <tbody>{rows.map(s=><tr key={s.path}><td><input type="checkbox" aria-label={"Upravit "+title(s)} checked={marked.includes(s.path)} onChange={e=>mark(e.target.checked?[...marked,s.path]:marked.filter(id=>id!==s.path))}/></td>
 {basic.map(k=><td key={k}><input aria-label={names[k]+" "+s.path} value={value(s,k)} maxLength={k.endsWith("number")?4:300} onChange={e=>change({[s.path]:{[k]:e.target.value}})}/></td>)}
 <td>{clock(Number(s.technical?.duration)||0)}</td><td>{String(s.technical?.dr||s.analysis?.dynamic_range?.value||"—")}</td><td><button onClick={()=>open(s.path)}>Detail</button></td></tr>)}</tbody></table></div>
 </fieldset>
 {message&&!song&&<p role="status">{message}</p>}
 {song&&<Modal label="Detail skladby" close={close}><p>{value(song,"albumartist")} › {value(song,"album")} › {title(song)}</p>
 <div className="metadata-fields">{[...basic,"genre","date",...credits,...(song.original?["tracktotal","disctotal"]:[])].map(k=><label key={k}>{names[k]} <small>{origin(song.provenance?.[k]?.source)}</small>
 <input aria-label={names[k]} list={k==="genre"?genre.id:undefined} maxLength={k==="date"?4:300} inputMode={k==="date"?"numeric":"text"} value={work[focus]?.[k]??value(song,k)} onChange={e=>{if(k==="date"&&/\D/.test(e.target.value))return;draft({...work,[focus]:{...work[focus],[k]:e.target.value}})}}/></label>)}</div>
 <p>{[song.technical?.path||song.path,song.technical?.codec,song.technical?.bits&&song.technical.bits+" bit",song.technical?.sample_rate&&decimal(Number(song.technical.sample_rate)/1000,3)+" kHz",clock(Number(song.technical?.duration)||0),"DR "+(song.technical?.dr||"—")].filter(Boolean).join(" · ")}</p>
 {message&&<p role="status">{message}</p>}
 {loadTags&&!tags[song.path]&&<button disabled={reading} onClick={()=>void originals([song])}>Načíst původní tagy</button>}
 {(tags[song.path]||song.original)&&<details><summary>Původní tagy</summary>{Object.entries(tags[song.path]||song.original||{}).map(([k,v])=><p key={k}>{names[k]||k} · {show(k,v)||"—"}</p>)}</details>}
 {extras?.(song)}
 <footer className="s-tools"><button disabled={index<=0} onClick={()=>open(rows[index-1].path)}>Předchozí skladba</button>
 <button disabled={index===rows.length-1} onClick={()=>open(rows[index+1].path)}>Další skladba</button>
 <button onClick={close}>Zrušit</button><button disabled={disabled} onClick={()=>{change(work);close()}}>Použít změny</button></footer></Modal>}
 </div>
}

function SongNotes({id}:{id:string}){
 const [show,read]=useState(false);
 return show?<Article track={id} direct reading initialKind="track"/>:<button onClick={()=>read(true)}>Zobrazit uložené údaje</button>
}

type Album={revision:number;payload:{files:Song[];kind:string;links:Binding[]}};
export function AlbumEditor({album,close,saved,compare=false}:{album:string;close:()=>void;saved:(a:Values)=>void;compare?:boolean}){
 const genre=useGenreOptions();
 const path="/studio/editor/"+encodeURIComponent(album);
 const [base,load]=useState<Album>(),[changes,set]=useState<Changes>({}),[error,say]=useState("");
 const [links,bind]=useState<Binding[]>([]),[busy,wait]=useState(false),[comparing,open]=useState(compare);
 const [kind,type]=useState(""),[editing,edit]=useState("");
 useEffect(()=>{let live=true;void api<Album>(path).then(a=>{if(live){load(a);type(a.payload.kind)}}).catch(e=>{if(live)say(String(e))});return()=>{live=false}},[path]);
 const original=base?.payload.files||[];
 const rows=original.map(s=>({...s,effective:{...s.effective,...changes[s.path]},provenance:{...s.provenance,...Object.fromEntries(Object.keys(changes[s.path]||{}).map(k=>[k,{source:"manual"}]))}}));
 function change(patch:Changes){
  set(old=>{
   const next={...old};
   for(const [id,rec] of Object.entries(patch)){
    const row=original.find(s=>s.path===id)!;
    const updated={...next[id],...rec};
    for(const k in updated)if(updated[k]===value(row,k))delete updated[k];
    if(Object.keys(updated).length)next[id]=updated;else delete next[id]
   }
   return next
  })
 }
 const dirty=!!Object.keys(changes).length||!!links.length||!!base&&kind!==base.payload.kind;
 useEffect(()=>{const guard=(e:BeforeUnloadEvent)=>{if(dirty){e.preventDefault();e.returnValue=true}};window.addEventListener("beforeunload",guard);return()=>window.removeEventListener("beforeunload",guard)},[dirty]);
 function cancel(){if(!busy&&(!dirty||window.confirm("Zahodit rozpracované změny alba?")))close()}
 async function save(){
  if(!base||busy)return;
  wait(true);say("");
  try{
   const data=await api<Album>(path,"PUT",{revision:base.revision,changes,links:links.map(({provider,...r})=>r),...(kind!==base.payload.kind?{kind}:{})});
   saved(data.payload.files[0].effective!);close()
  }catch(e){say(String(e))}finally{wait(false)}
 }
 return <Modal label="Upravit album a skladby" close={cancel}>
 {base?<fieldset disabled={busy}><div className="s-tools">
 <button onClick={()=>open(true)}>Získat údaje</button>
 <label>Typ alba <select value={kind} onChange={e=>type(e.target.value)}>{["album","compilation","various","soundtrack"].map((k,i)=><option key={k} value={k}>{["Album","Kompilace","Various Artists","Soundtrack / OST"][i]}</option>)}</select></label></div>
 <div className="metadata-fields">{[...common,"originaldate","edition"].map(k=>{
  const v=summary(rows,k);
  return <label key={k}>{names[k]}<input list={k==="genre"?genre.id:undefined} inputMode={k.endsWith("date")?"numeric":"text"} maxLength={k.endsWith("date")?4:300} placeholder={v==="Různé hodnoty"?v:""} value={v==="Různé hodnoty"?"":v} onFocus={()=>edit(k)} onBlur={()=>edit("")} onChange={e=>{if(k.endsWith("date")&&/\D/.test(e.target.value))return;change(Object.fromEntries(rows.map(s=>[s.path,{[k]:e.target.value}])));}} /></label>
 })}</div>
 {editing&&<small>Společná změna pro celé album · {tracks(rows.length)}</small>}
 {genre.list}<TrackGrid rows={rows} change={change} loadTags={ids=>api<Changes>(path+"/originals","POST",{ids,revision:base.revision})} extras={song=><details key={song.path}><summary>Text a encyklopedie skladby</summary>
 <SongNotes id={song.path}/></details>}/>
 {dirty&&<details><summary>Neuložené změny · {tracks(Object.keys(changes).length)} · {links.length} propojení</summary>
 {rows.map((s,i)=>Object.entries(changes[s.path]||{}).map(([k,v])=><p key={s.path+k}>{title(s)} · {names[k]} · {value(original[i],k)||"—"} → {v||"—"}</p>))}
 {links.map(l=><p key={l.provider}>{l.provider} · {l.external_id} <button onClick={()=>bind(links.filter(x=>x!==l))}>Zrušit návrh propojení</button></p>)}</details>}
 {comparing&&<Compare changes={changes} path={path} revision={base.revision} rows={rows} links={[...links,...base.payload.links]} close={()=>open(false)} apply={async(patch,link)=>{
  change(patch);if(link)bind([...links.filter(l=>l.provider!==link.provider),link])
 }}/>}</fieldset>:!error&&<p>Načítám skladby alba…</p>}
 <footer className="s-tools">{error&&<span role="alert">{error}</span>}<button disabled={busy} onClick={cancel}>{dirty?"Zahodit změny":"Zrušit"}</button>
 <button disabled={busy||!dirty} onClick={()=>void save()}>Uložit změny</button></footer>
 </Modal>
}
