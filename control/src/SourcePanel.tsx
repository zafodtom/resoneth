import {useEffect,useRef,useState} from "react";
import {api} from "./api";
import {Article} from "./Article";
import {labels,ProviderCandidates} from "./Discovery";

type Kind="artist"|"album"|"release";
type Wiki={id:string;name:string;description:string};
type Info={musicbrainz:boolean;external_ids:{provider:string;external_id:string}[];
  rows:{source:string;data:Record<string,string>}[]};
type Preview={edition?:boolean;provider:string;url?:string;state:string;retry?:number;data?:Record<string,string>};
type Props={track:string;editionTrack?:string;release?:string;kind:Kind;name:string;request:number;onArticle:()=>void};

function readable(text:string){
  return text.replace(/\[(?:a|l|url)=([^\]]+)\]/gi,"$1").replace(/\[\/?(?:b|i|u|url)\]/gi,"");
}
export function SourcePanel({track,editionTrack,release,kind,name,request,onArticle}:Props){
  const url="/info/"+encodeURIComponent(track)+"/"+kind;
  const [info,setInfo]=useState<Info>(),[results,show]=useState<Preview[]>([]);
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
          const r=await api<{sources:Preview[]}>(endpoint,"POST");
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
        if(kind==="album"&&editionTrack){
          // An existing edition link can provide data even without an album link.
          const editionUrl="/info/"+encodeURIComponent(editionTrack)+"/release";
          jobs.push((async()=>{
            const detail=await api<Info>(editionUrl);
            if(!valid()||!detail.external_ids.length)return;
            const preview=await details(editionUrl+"/external");
            if(valid())setEdition(preview.map(r=>({...r,edition:true})));
          })());
        }
      }
      if(kind!=="release"&&(search||qid)){
        const known=data.external_ids.some(x=>x.provider==="Wikidata");
        if(qid||known){
          jobs.push(api<{message:string}>(url+(qid?"/wikidata-confirm/"+qid:"/enrich"),"POST").then(async r=>{
            if(!valid())return;
            list([]);say(r.message);tick(n=>n+1);onArticle();
            const updated=await api<Info>(url);
            if(valid())setInfo(updated);
          }));
        }else jobs.push(api<Wiki[]>(url+"/wikidata-search","POST").then(rows=>{if(valid())list(rows);}));
      }
      if(!qid&&data.external_ids.some(x=>x.provider!=="Wikidata")){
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
    {linked.length>0&&<p>{linked.map(x=>x.provider+" · "+x.external_id).join("  /  ")}</p>}
    {[...results,...edition].map(r=><details key={r.provider+String(r.edition)} open={!!r.data}>
      <summary>{r.edition?"Edice · ":""}{r.provider} · {r.data?"Dočasný náhled":r.state==="disabled"?"Vypnuto":r.state==="waiting"?"Čeká na limit":"Údaje nejsou dostupné"}</summary>
      {r.data&&Object.entries(r.data).map(([field,text])=>{
        const value=readable(String(text));
        const local=!r.edition&&info?.rows.find(x=>x.data[field])?.data[field];
        return <section key={field}><b>{labels[field]||"Další informace"}</b>
          {local&&local!==value&&<p className="muted">V knihovně · {local.slice(0,200)}</p>}
          <p style={{whiteSpace:"pre-line"}}>{value.slice(0,420)}</p>
          {value.length>420&&<details><summary>Číst dále</summary><p style={{whiteSpace:"pre-line"}}>{value.slice(420)}</p></details>}
        </section>;
      })}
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
    {release&&lookup>0&&<ProviderCandidates release={release} subject={kind} request={lookup} pending={busy}
      artist={kind==="artist"?name:""} onConfirmed={()=>void load(false)}/>}
    {info?.musicbrainz&&<details><summary>Podrobné nastavení a MusicBrainz</summary>
      <Article track={track} initialKind={kind} direct edit onMatched={onArticle}/></details>}
  </div>;
}
