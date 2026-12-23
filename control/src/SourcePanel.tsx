import {useEffect,useRef,useState} from "react";
import {api} from "./api";
import {Article} from "./Article";
import {labels,ProviderCandidates} from "./Discovery";

type Kind="artist"|"album"|"release";
type Wiki={id:string;name:string;description:string};
type Info={cached_fields?:{field:string;value:string;expires:number}[];musicbrainz:boolean;external_ids:{provider:string;external_id:string}[];
  rows:{source:string;data:Record<string,string>}[]};
type Preview={token?:string;eligible?:string[];edition?:boolean;provider:string;url?:string;state:string;retry?:number;data?:Record<string,string>};
type Props={query:string;provider:string;track:string;editionTrack?:string;release?:string;kind:Kind;name:string;request:number;onArticle:()=>void};

function readable(text:string){
  return text.replace(/\[(?:a|l|url)=([^\]]+)\]/gi,"$1").replace(/\[\/?(?:b|i|u|url)\]/gi,"");
}
export function SourcePanel({query,provider,track,editionTrack,release,kind,name,request,onArticle}:Props){
  const url="/info/"+encodeURIComponent(track)+"/"+kind;
  const [info,setInfo]=useState<Info>(),[results,show]=useState<Preview[]>([]);
  const [editionInfo,setEditionInfo]=useState<Info>();
  const [edition,setEdition]=useState<Preview[]>([]);
  const [wiki,list]=useState<Wiki[]>([]),[busy,wait]=useState(false),[notice,say]=useState("");
  const [lookup,find]=useState(0);
  const generation=useRef(0);
  const [articleTick,tick]=useState(0);
  const linked=info?.external_ids||[];
  async function load(search:boolean,qid?:string){
    const id=++generation.current;
    const valid=()=>generation.current===id;
    wait(true);say("");
    try{
      const data=await api<Info>(url);
      if(!valid())return;
      setInfo(data);
      const jobs:Promise<void>[]=[];
      async function details(endpoint:string){
          const r=await api<{sources:Preview[]}>(endpoint,"POST",provider?{providers:[provider]}:{});
          const pending=r.sources.filter(x=>x.state==="waiting"&&x.retry&&x.retry<=4);
          if(pending.length){
            await new Promise(resolve=>setTimeout(resolve,Math.max(...pending.map(x=>x.retry||0))*1000+150));
            if(!valid())return [];
            const retry=await api<{sources:Preview[]}>(endpoint,"POST",{providers:pending.map(x=>x.provider)});
            r.sources=r.sources.map(x=>pending.includes(x)?retry.sources.find(y=>y.provider===x.provider)||x:x);
          }
          return r.sources;
      }
      if(search){
        find(id);list([]);show([]);setEdition([]);
        if(kind==="album"&&editionTrack&&provider!=="Wikidata"){
          // An existing edition link can provide data even without an album link.
          const editionUrl="/info/"+encodeURIComponent(editionTrack)+"/release";
          jobs.push((async()=>{
            const detail=await api<Info>(editionUrl);
            if(!valid()||!detail.external_ids.length)return;
            setEditionInfo(detail);
            const preview=await details(editionUrl+"/external");
            if(valid())setEdition(preview.map(r=>({...r,edition:true})));
          })());
        }
      }
      if(kind!=="release"&&(!provider||provider==="Wikidata")&&(search||qid)){
        const known=data.external_ids.some(x=>x.provider==="Wikidata");
        if(qid){
          jobs.push(api<{message:string}>(url+(qid?"/wikidata-confirm/"+qid:"/enrich"),"POST").then(async r=>{
            if(!valid())return;
            list([]);say(r.message);tick(n=>n+1);onArticle();
            const updated=await api<Info>(url);
            if(valid())setInfo(updated);
          }));
        }else if(!known)jobs.push(api<Wiki[]>(url+"/wikidata-search","POST").then(rows=>{if(valid())list(rows);}));
      }
      if(!qid&&provider!=="Wikidata"&&data.external_ids.some(x=>x.provider!=="Wikidata")){
        jobs.push(details(url+"/external").then(rows=>{if(valid())show(rows);}));
      }
      const outcomes=await Promise.allSettled(jobs);
      if(!valid())return;
      if(outcomes.some(x=>x.status==="rejected")){
        say("Část údajů se nepodařilo načíst. Ostatní výsledky zůstávají dostupné.");
        const latest=await api<Info>(url);
        if(valid()){setInfo(latest);if(latest.external_ids.some(x=>x.provider==="Wikidata"))list([]);}
      }
    }catch(e){if(valid())say(String(e));}finally{if(valid())wait(false);}
  }
  useEffect(()=>{if(request)void load(true);return ()=>{generation.current++;};},[request]);
  useEffect(()=>{
    if(!results.length)return;
    const timer=setTimeout(()=>show([]),300000);
    return ()=>clearTimeout(timer);
  },[results]);
  useEffect(()=>{
    if(!edition.length)return;
    const timer=setTimeout(()=>setEdition([]),300000);
    return ()=>clearTimeout(timer);
  },[edition]);
  useEffect(()=>{
    if(!wiki.length)return;
    const timer=setTimeout(()=>list([]),300000);
    return ()=>clearTimeout(timer);
  },[wiki]);
  return <div className="sources">
    <h3>{kind==="artist"?"Interpret":kind==="album"?"Album":"Konkrétní vydání"} · {name}</h3>
    {busy&&<p role="status">Načítám informace…</p>}
    {notice&&<p role="status">{notice}</p>}
    {info?.rows.some(x=>x.source==="Wikipedia")&&<Article track={track} initialKind={kind} direct reading reload={request+articleTick}/>}
    {linked.some(l=>l.provider==="Wikidata")&&kind!=="release"&&<button disabled={busy} onClick={async()=>{
      wait(true);try{const r=await api<{message:string}>(url+"/enrich","POST");say(r.message);setInfo(await api<Info>(url));tick(v=>v+1);onArticle();}
      catch(e){say(String(e));}finally{wait(false);}
    }}>Obnovit propojený článek</button>}
    {linked.length>0&&<p>{linked.map(x=>x.provider+" · "+x.external_id).join("  /  ")}</p>}
    {[...results,...edition].map(r=><details key={r.provider+String(r.edition)} open={!!r.data}>
      <summary>{r.edition?"Edice · ":""}{r.provider} · {r.data?"Dočasný náhled":r.state==="disabled"?"Vypnuto":r.state==="waiting"?"Čeká na limit":"Údaje nejsou dostupné"}</summary>
      {r.data&&<Comparison key={r.token||r.provider} source={r} info={r.edition?editionInfo:info} name={name}
        url={r.edition?"/info/"+encodeURIComponent(editionTrack!)+"/release":url} updated={onArticle}/>}
      {r.url&&<a href={r.url} target="_blank" rel="noreferrer">{r.provider==="Discogs"?"Data provided by Discogs":"Zdroj"}</a>}
    </details>)}
    {wiki.length>0&&<details open><summary>Wikidata · vyberte článek</summary>
      {wiki.slice(0,3).map(h=><div key={h.id} className="wiki-hit"><span><a href={"https://www.wikidata.org/wiki/"+h.id} target="_blank" rel="noreferrer">{h.name}</a> · {h.description}</span>
        <button disabled={busy} onClick={()=>void load(false,h.id)}>Potvrdit a načíst</button></div>)}
      {wiki.length>3&&<details><summary>Další výsledky ({wiki.length-3})</summary>
        {wiki.slice(3).map(h=><div className="wiki-hit" key={h.id}><span>{h.name} · {h.description}</span>
          <button disabled={busy} onClick={()=>void load(false,h.id)}>Potvrdit a načíst</button></div>)}
      </details>}
    </details>}
    {release&&provider!=="Wikidata"&&lookup>0&&<ProviderCandidates query={query} provider={provider} release={release} subject={kind} request={lookup} pending={busy}
      artist={kind==="artist"?name:""} onConfirmed={()=>void load(false)}/>}
    {info?.musicbrainz&&<details><summary>Podrobné nastavení a MusicBrainz</summary>
      <Article track={track} initialKind={kind} direct edit onMatched={onArticle}/></details>}
  </div>;
}

function Comparison({source,info,name,url,updated}:{source:Preview;info?:Info;name:string;url:string;updated:()=>void}){
  const values=source.data!;
  const keys=Object.keys(values);
  const local=(k:string)=>info?.rows.find(r=>r.data[k])?.data[k]||
    info?.cached_fields?.find(f=>f.field===k&&f.expires>Date.now()/1000)?.value||(k==="name"?name:"");
  const missing=keys.filter(k=>!local(k));
  const [picked,pick]=useState(missing),[busy,wait]=useState(false),[notice,say]=useState("");
  const allowed=picked.filter(k=>source.eligible?.includes(k));
  const [saved,done]=useState(false);
  async function apply(){
    wait(true);
    try{
      await api(url+"/external/select","POST",{token:source.token,fields:allowed});
      done(true);say("Uloženo do dočasné paměti Discogs. Ruční údaje mají přednost.");updated();
    }catch(e){say(String(e));}finally{wait(false);}
  }
  return <section>
    <div className="ws-bar">
      <button onClick={()=>pick(missing)}>Jen chybějící</button>
      <button onClick={()=>pick(keys)}>Vše ze zdroje</button>
      <button onClick={()=>pick([])}>Ponechat místní</button>
    </div>
    <div className="compare-fields">
      <strong>Pole</strong><strong>V knihovně</strong><strong>{source.provider}</strong>
      {keys.map(k=><div key={k} className="compare-row">
        <small>{labels[k]||k}{source.eligible?.includes(k)?" · 6 h":""}</small>
        <button aria-pressed={!picked.includes(k)} onClick={()=>pick(picked.filter(x=>x!==k))}>{local(k)||"—"}</button>
        <button aria-pressed={picked.includes(k)} onClick={()=>pick([...new Set([...picked,k])])}>{readable(String(values[k]))}</button>
      </div>)}
    </div>
    <details><summary>Výsledný náhled</summary>{keys.map(k=><p key={k}><b>{labels[k]||k}</b> · {picked.includes(k)?readable(String(values[k])):local(k)||"—"}</p>)}</details>
    {source.token?<button className="ws-primary" disabled={saved||busy||!allowed.length} onClick={apply}>Uložit označená pole na 6 h ({allowed.length})</button>:null}
    <p className="muted">Pole bez označení 6 h slouží pouze k porovnání. Původní soubory a ruční hodnoty zůstávají beze změny.</p>
    {notice&&<p role="status">{notice}</p>}
  </section>;
}

type DialogProps=Omit<Props,"kind"|"query"|"provider">&{kind:Kind|"track";close:()=>void};
export function SourceDialog({close,kind,...props}:DialogProps){
  const ref=useRef<HTMLDialogElement>(null);
  const [text,change]=useState(props.name.slice(0,200)),[provider,select]=useState("");
  const [search,submit]=useState({query:"",provider:"",id:1});
  useEffect(()=>{
    const dialog=ref.current!;dialog.showModal();
    return ()=>dialog.close();
  },[]);
  return <dialog ref={ref} className="source-dialog" aria-label="Získat údaje" onCancel={close}>
    <header><strong>Získat údaje · {props.name}</strong>
      {kind!=="track"&&<form className="ws-bar" onSubmit={e=>{e.preventDefault();submit({query:text.trim()===props.name?"":text.trim(),provider,id:search.id+1});}}>
        <input aria-label="Vyhledávací dotaz" required maxLength={200} value={text} onChange={e=>change(e.target.value)}/>
        <select aria-label="Zdroj kandidátů" value={provider} onChange={e=>select(e.target.value)}>
          <option value="">Všechny aktivní zdroje</option>{["Discogs","iTunes","TheAudioDB","MusicBrainz"].map(p=><option key={p}>{p}</option>)}
        </select>
        <button disabled={!text.trim()}>Hledat znovu</button>
      </form>}
    </header>
    <div className="ws-body">{kind==="track"?<Article track={props.track} initialKind="track" direct edit onMatched={props.onArticle}/>:
      <SourcePanel {...props} key={search.id} kind={kind} query={search.query} provider={search.provider} request={search.id}/>}</div>
    <footer><small>Esc zavře náhled. Potvrzené změny zůstávají uložené.</small><button onClick={close}>Zavřít</button></footer>
  </dialog>;
}
