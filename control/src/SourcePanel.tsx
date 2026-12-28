import {useEffect,useRef,useState} from "react";
import {api} from "./api";
import {countLabel,displayError,providerText} from "./providerText";
import "./workspace.css";
import {fields,labels as names} from "./Article";
import {labels,ProviderCandidates} from "./Discovery";

type Kind="artist"|"album"|"release";
type Info={stamp?:string;selected_fields?:{field:string;value:string}[];release_id?:string;cached_fields?:{field:string;value:string;expires:number}[];musicbrainz:boolean;external_ids:{provider:string;external_id:string}[];
  rows:{language:string;updated:number;source:string;data:Record<string,string>}[]};
type Pair={id:string;disc:number;track:number;before:string;after:string;delta:number|null;similarity:number;edited:number|null;strong:boolean};
type Preview={missing?:string[];unsupported?:string[];tracks?:Pair[];token?:string;eligible?:string[];edition?:boolean;provider:string;url?:string;state:string;retry?:number;data?:Record<string,string>};
type Props={query:string;provider:string;track:string;editionTrack?:string;release?:string;kind:Kind;name:string;request:number;onArticle:()=>void};

function readable(text:string){
  if(/^\[(['"]).*\1\]$/.test(text))return text.slice(2,-2).split(/['"],\s*['"]/).join(" · ");
  return text.replace(/\[(?:a|l|url)=([^\]]+)\]/gi,"$1").replace(/\[\/?(?:b|i|u|url)\]/gi,"");
}
export function SourcePanel({query,provider,track,editionTrack,release,kind,name,request,onArticle}:Props){
  const url="/info/"+encodeURIComponent(track)+"/"+kind;
  const [info,setInfo]=useState<Info>(),[results,show]=useState<Preview[]>([]);
  const [editionInfo,setEditionInfo]=useState<Info>();
  const [edition,setEdition]=useState<Preview[]>([]);
  const [busy,wait]=useState(false),[notice,say]=useState("");
  const [lookup,find]=useState(0);
  const generation=useRef(0);
  const linked=info?.external_ids||[];
  const [services,setServices]=useState<string[]>([]);
  useEffect(()=>{
    let live=true;
    Promise.all([api<{providers:{name:string;enabled:boolean}[]}>("/discovery/providers"),
      api<{order:string[]}>("/discovery/providers/order/"+kind)]).then(([status,order])=>{
        if(live)setServices(order.order.filter(p=>p!=="MusicBrainz"&&(!provider||provider===p)&&status.providers.some(x=>x.name===p&&x.enabled)));
      }).catch(e=>{if(live)say(displayError(e));});
    return ()=>{live=false;};
  },[kind,provider]);
  async function load(search:boolean){
    const id=++generation.current;
    const valid=()=>generation.current===id;
    wait(true);say("");
    try{
      const data=await api<Info>(url);
      if(!valid())return;
      setInfo(data);
      const jobs:Promise<void>[]=[];
      async function details(endpoint:string,service:string){
          const r=await api<{sources:Preview[]}>(endpoint,"POST",{providers:[service]});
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
        find(id);show([]);setEdition([]);
        if(kind==="album"&&editionTrack&&provider!=="Wikidata"){
          // An existing edition link can provide data even without an album link.
          const editionUrl="/info/"+encodeURIComponent(editionTrack)+"/release";
          jobs.push((async()=>{
            const detail=await api<Info>(editionUrl);
            if(!valid()||!detail.external_ids.length)return;
            setEditionInfo(detail);
            await Promise.all(detail.external_ids.filter(x=>["Discogs","iTunes","TheAudioDB"].includes(x.provider)).map(async x=>{
              const preview=await details(editionUrl+"/external",x.provider);
              if(valid())setEdition(old=>[...old.filter(r=>r.provider!==x.provider),...preview.map(r=>({...r,edition:true}))]);
            }));
          })());
        }
      }
      for(const x of data.external_ids.filter(x=>["Discogs","iTunes","TheAudioDB"].includes(x.provider))){
        jobs.push(details(url+"/external",x.provider).then(rows=>{if(valid())show(old=>[...old.filter(r=>r.provider!==x.provider),...rows]);}));
      }
      const outcomes=await Promise.allSettled(jobs);
      if(!valid())return;
      if(outcomes.some(x=>x.status==="rejected")){
        say("Část údajů se nepodařilo načíst. Ostatní výsledky zůstávají dostupné.");
        const latest=await api<Info>(url);
        if(valid())setInfo(latest);
      }
    }catch(e){if(valid())say(displayError(e));}finally{if(valid())wait(false);}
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
  return <div className="sources">
    <h3>{kind==="artist"?"Interpret":kind==="album"?"Album":"Konkrétní vydání"} · {name}</h3>
    {busy&&<p role="status">Načítám informace…</p>}
    {notice&&<p role="status">{notice}</p>}
    {linked.length>0&&<p>{linked.map(x=>x.provider+" · "+x.external_id).join("  /  ")}</p>}
    {[...results,...edition].map(r=><details key={r.provider+String(r.edition)} open={!!r.data}>
      <summary>{r.edition?"Edice · ":""}{r.provider} · {r.data?"Dočasný náhled":r.state==="disabled"?"Vypnuto":r.state==="waiting"?"Čeká na limit":"Údaje nejsou dostupné"}</summary>
      {r.data&&<Comparison key={r.token||r.provider} source={r} info={r.edition?editionInfo:info} name={name}
        url={r.edition?"/info/"+encodeURIComponent(editionTrack!)+"/release":url} updated={onArticle}/>}
      {r.url&&<a href={r.url} target="_blank" rel="noreferrer">{r.provider==="Discogs"?"Data provided by Discogs":"Zdroj"}</a>}
    </details>)}
    {release&&provider!=="Wikidata"&&lookup>0&&services.map(service=><ProviderCandidates key={service} query={query} provider={service} release={release} subject={kind} request={lookup}
      artist={kind==="artist"?name:""} onConfirmed={()=>{onArticle();void load(false);}}/>)}
  </div>;
}

function Comparison({source,info,name,url,updated}:{source:Preview;info?:Info;name:string;url:string;updated:()=>void}){
  const [titles,selectTitles]=useState<string[]>([]);
  const values=source.data!;
  const keys=Object.keys(values);
  const local=(k:string)=>info?.rows.find(r=>r.data[k])?.data[k]||
    info?.selected_fields?.find(f=>f.field===k)?.value||info?.cached_fields?.find(f=>f.field===k&&f.expires>Date.now()/1000)?.value||(k==="name"?name:"");
  const missing=keys.filter(k=>!local(k));
  const [picked,pick]=useState(missing.filter(k=>source.eligible?.includes(k))),[busy,wait]=useState(false),[notice,say]=useState("");
  const allowed=picked.filter(k=>source.eligible?.includes(k));
  const [saved,done]=useState(false);
  async function apply(){
    wait(true);
    try{
      await api(url+"/external/select","POST",{token:source.token,fields:allowed,titles});
      done(true);say("Uloženo do knihovny. Výběr byl potvrzen.");updated();
    }catch(e){say(displayError(e));}finally{wait(false);}
  }
  return <section>
    <div className="ws-bar">
      <button disabled={busy||saved} onClick={()=>pick(missing.filter(k=>source.eligible?.includes(k)))}>Jen chybějící</button>
      <button disabled={busy||saved} onClick={()=>pick(source.eligible||[])}>Vše ze zdroje</button>
      <button disabled={busy||saved} onClick={()=>pick([])}>Ponechat místní</button>
    </div>
    <div className="compare-fields">
      <strong>Pole</strong><strong>V knihovně</strong><strong>{source.provider}</strong>
      {keys.map(k=><div key={k} className="compare-row">
        <small>{labels[k]||k} · {saved&&allowed.includes(k)?"uloženo":!values[k]?"chybí":!source.eligible?.includes(k)?"jen náhled":local(k)===values[k]?"shoda":"k výběru"}</small>
        <button disabled={busy||saved} aria-pressed={!picked.includes(k)} onClick={()=>pick(picked.filter(x=>x!==k))}>{local(k)||"—"}</button>
        <button disabled={busy||saved||!source.eligible?.includes(k)} aria-pressed={picked.includes(k)} onClick={()=>pick([...new Set([...picked,k])])}>{readable(String(values[k]))}</button>
      </div>)}
    </div>
    {!!source.missing?.length&&<p>Zdroj nevrátil · {source.missing.map(k=>labels[k]||k).join(", ")}</p>}
    {!!source.unsupported?.length&&<p>Adaptér nepodporuje · {source.unsupported.map(k=>labels[k]||k).join(", ")}</p>}
    {!!source.tracks?.length&&<details open><summary>Porovnat názvy podle disku a čísla skladby</summary>
      <p>Jen jednoznačné pozice. Změny názvů vyberte jednotlivě. Uloží se pouze v Core.</p>
      {source.tracks.map(t=><label key={t.id} style={{display:"block"}}>
        <input type="checkbox" checked={titles.includes(t.id)} disabled={busy||saved||t.before===t.after}
          onChange={e=>selectTitles(e.target.checked?[...titles,t.id]:titles.filter(id=>id!==t.id))}/>
        {t.disc}.{t.track} · {t.before} → {t.after} · {t.similarity} % · {t.delta==null?"délka neznámá":"rozdíl "+t.delta.toLocaleString("cs-CZ",{maximumFractionDigits:1})+" s"}
        {t.edited?" · přepíše ruční název":""}{!t.strong?" · ověřit":""}</label>)}
    </details>}
    {source.token&&<button disabled={saved||busy||(!allowed.length&&!titles.length)} onClick={apply}>Uložit vybrané údaje ({allowed.length+titles.length})</button>}
    <p className="muted">Uloží se pouze označená pole do Core. Výběr nahradí dosavadní hodnotu téhož pole a jazyka.</p>
    {notice&&<p role="status">{notice}</p>}
  </section>;
}

type DialogProps=Omit<Props,"kind"|"query"|"provider">&{kind:Kind|"track";close:()=>void};
type Choice={value:string;language:string;source:string;url?:string;license?:string};
type Draft={token?:string;values:Record<string,Choice>;image?:string;warnings?:string[]};
type Hit={name:string;id?:string;mbid?:string;detail?:string;description?:string};

export function SourceDialog({close,kind,...props}:DialogProps){
  const ref=useRef<HTMLDialogElement>(null);
  const endpoint="/info/"+encodeURIComponent(props.track)+"/"+kind;
  const [query,change]=useState(props.name.slice(0,200));
  const [info,setInfo]=useState<Info>();
  const [provider,select]=useState("");
  const [hits,list]=useState<Hit[]>([]);
  const [draft,setDraft]=useState<Draft>();
  const [picked,pick]=useState<string[]>([]);
  const [automatic,results]=useState<Record<string,Hit[]|string>>({});
  const [busy,wait]=useState(false),[error,say]=useState("");
  const [language,lang]=useState("cs");
  const [attempt,retry]=useState(1);
  const [otherQuery,searchOther]=useState("");
  const epoch=useRef(0),previews=useRef<Record<string,Draft>>({});
  const manual=info?.rows.find(r=>r.source==="manual"&&r.language===language);
  const value=(field:string,l:string)=>info?.rows.find(r=>(r.language===l||r.language==="und"||l==="und")&&r.data[field])?.data[field];
  const stored=(k:string,l:string)=>info?.rows.find(r=>r.language===l&&r.data[k])?.data[k]||
    (l==="und"?info?.selected_fields?.find(f=>f.field===k)?.value:"")||"";
  const local=(k:string)=>draft&&!draft.token?stored(k,language):value(k,draft?.values[k]?.language||language)||stored(k,"und");
  function reset(){
    epoch.current++;setDraft(undefined);list([]);say("");select("");pick([]);wait(false);
  }
  async function load(source:string,id?:string,current=info){
    const seq=++epoch.current;
    select(source);wait(true);say("");list([]);
    try{
      const key=id||current?.external_ids.find(x=>x.provider===source)?.external_id;
      if(key){
        const result=previews.current[source]||await api<Draft>(endpoint+"/preview","POST",{provider:source,external_id:key});
        if(seq!==epoch.current)return;
        if(!Object.keys(result.values).length)throw Error(result.warnings?.join(" ")||"Zdroj nenabízí uložitelné údaje.");
        setDraft(result);
        pick(Object.entries(result.values).filter(([k,v])=>k!=="photo"&&!current?.rows.some(r=>r.data[k]&&(r.language===v.language||v.language==="und"||r.language==="und"))).map(([k])=>k));
      }else{
        const rows=await api<Hit[]>(endpoint+(source==="MusicBrainz"?"/search":"/wikidata-search")+"?q="+encodeURIComponent(query),"POST");
        if(seq===epoch.current){list(rows);if(!rows.length)say("Žádná shoda. Upravte dotaz nebo vyberte jiný zdroj.");}
      }
    }catch(e){if(seq===epoch.current)say(displayError(e));}finally{if(seq===epoch.current)wait(false);}
  }
  useEffect(()=>{
    const dialog=ref.current!;dialog.showModal();
    let live=true;
    api<Info>(endpoint).then(r=>{
      if(!live)return;
      setInfo(r);
      for(const src of [...(kind!=="release"?["Wikidata"]:[]),...(r.musicbrainz?["MusicBrainz"]:[])]){
        const id=r.external_ids.find(x=>x.provider===src)?.external_id;
        const publish=(value:Hit[]|string)=>{if(live)results(prev=>({...prev,[src]:value}));};
        publish("Hledám…");
        if(id){
          api<Draft>(endpoint+"/preview","POST",{provider:src,external_id:id}).then(d=>{
            if(live){previews.current[src]=d;publish([{id,name:"Propojeno · porovnat"}]);}
          }).catch(e=>publish(displayError(e)));
        }else api<Hit[]>(endpoint+(src==="MusicBrainz"?"/search":"/wikidata-search")+"?q="+encodeURIComponent(query),"POST")
          .then(rows=>publish(rows.length?rows:"Bez shody")).catch(e=>publish(displayError(e)));
      }
    }).catch(e=>{if(live)say(displayError(e));});
    return ()=>{live=false;epoch.current++;dialog.close();};
  },[endpoint]);
  useEffect(()=>{
    if(!draft?.token)return;
    const timer=setTimeout(()=>{reset();say("Náhled vypršel. Obnovte údaje.");},300000);
    return ()=>clearTimeout(timer);
  },[draft]);
  function write(){
    select("manual");
    setDraft({values:Object.fromEntries(fields[kind].filter(k=>!["translation","line_map"].includes(k)||language==="cs").map(k=>[k,{
      language,source:"Ručně",value:stored(k,language)
    }]))});
  }
  async function save(){
    if(!draft||!picked.length)return;
    wait(true);say("");
    try{
      if(draft.token)await api(endpoint+"/select","POST",{token:draft.token,fields:picked});
      else await api(endpoint,"PUT",{language,revision:manual?.updated||0,stamp:info?.stamp,data:{
        ...(info?.stamp?{}:manual?.data),...Object.fromEntries(picked.map(k=>[k,draft.values[k].value]))
      }});
      props.onArticle();close();
    }catch(e){say(displayError(e));}finally{wait(false);}
  }
  return <dialog ref={ref} className="source-dialog" aria-label="Získat údaje" onCancel={e=>{e.preventDefault();if(!busy||!draft)close();}}>
    <header><strong>Získat údaje · {props.name}</strong>
      <span>{draft?"Porovnání":"Dostupné zdroje"}</span>
    </header>
    <div className="ws-body" key={draft?"compare":"identify"}>
      {!info&&!error&&<p role="status">Načítám dostupné zdroje a uložené údaje…</p>}
      {busy&&<p role="status">{draft?"Ukládám vybrané údaje…":"Ověřuji shodu u poskytovatele…"}</p>}
      {!draft&&info&&<>
        <div className="ws-bar">
          <input aria-label="Vyhledávací dotaz" maxLength={200} value={query} onChange={e=>{change(e.target.value);list([]);}}/>
          {kind!=="release"&&<button disabled={!query.trim()} onClick={()=>load("Wikidata")}>Wikidata</button>}
          {info.musicbrainz&&<button disabled={!query.trim()} onClick={()=>load("MusicBrainz")}>MusicBrainz</button>}
          {kind!=="track"&&<button onClick={()=>{reset();searchOther(query===props.name?"":query.trim());select("other");retry(n=>n+1);}}>Další zdroje</button>}
          <select aria-label="Jazyk zápisu" value={language} onChange={e=>lang(e.target.value)}>
            {["cs","und","en","de","fr","es","it","pl","sk","ja"].map(l=><option key={l}>{l}</option>)}</select>
          <button onClick={()=>{reset();write();}}>Ruční zápis</button>
        </div>
        {!provider&&Object.entries(automatic).map(([src,items])=><div key={src}><strong>{src}</strong> · {typeof items==="string"?items:items.map(h=>
          <button key={h.id||h.mbid} onClick={()=>load(src,h.id||h.mbid)}>{h.name} · {h.description||h.detail||h.id}</button>)}</div>)}
        {!!hits.length&&<details open><summary>{provider} · {hits.length}</summary>{hits.map(h=>
          <button key={h.id||h.mbid} onClick={()=>load(provider,h.id||h.mbid)}>{h.name} · {h.description||h.detail} · {h.id||h.mbid}</button>)}</details>}
        {kind==="track"&&info.release_id&&<SourcePanel key={attempt} {...props} name="Vydání skladby" release={info.release_id} request={attempt} kind="release" provider="" query=""/>}
        {kind!=="track"&&<SourcePanel key={attempt} {...props} release={props.release||info.release_id} request={attempt} kind={kind} provider="" query={otherQuery}/>}
      </>}
      {draft&&<>
        {draft.warnings?.map(w=><p key={w}>{w}</p>)}
        {draft.token&&<button disabled={busy} onClick={()=>pick(Object.keys(draft.values).filter(k=>!local(k)&&k!=="photo"))}>Jen chybějící</button>}
        {draft.token&&<><button disabled={busy} onClick={()=>pick(Object.keys(draft.values))}>Vše ze zdroje</button>
          <button disabled={busy} onClick={()=>pick([])}>Ponechat místní</button></>}
        <div className="compare-fields">
          <strong>Pole</strong><strong>V knihovně</strong><strong>{provider==="manual"?"Ruční zápis":provider}</strong>
          {(Object.keys(draft.values)).map(k=>{
            const v=draft.values[k],checked=picked.includes(k);
            return <div key={k} className="compare-row">
              <label><input type="checkbox" checked={checked} disabled={busy||(!v.value.trim()&&(!!draft.token||!stored(k,language)))} onChange={()=>pick(checked?picked.filter(x=>x!==k):[...picked,k])}/>
                {names[k]||k} · {v.language}{checked&&!v.value.trim()?" · vymazat":""}</label>
              <span>{local(k)||"—"}</span>
              <div>{!draft.token?<textarea aria-label={names[k]||k} value={v.value} onChange={e=>{
                const next=e.target.value;
                setDraft({...draft,values:{...draft.values,[k]:{...v,value:next}}});
                pick([...picked.filter(x=>x!==k),...(next.trim()!==stored(k,language)?[k]:[])]);
              }}/>:<p style={{whiteSpace:"pre-wrap"}}>{v.value}</p>}
              {k==="photo"&&<img alt="Náhled fotografie" src={"data:image/jpeg;base64,"+draft.image}/>}
              {v.url&&<a href={v.url} target="_blank" rel="noreferrer">{v.source} · {v.license}</a>}</div>
            </div>;
          })}
        </div>
        {draft.token&&<p>Uloží se vybraná pole a vazba na zdroj. Výběr nahradí dosavadní hodnotu téhož pole a jazyka.</p>}
      </>}
    </div>
    <footer>{!!error&&<span role="alert">{error}</span>}{busy&&<span role="status">Načítám…</span>}
      <button disabled={busy&&!!draft} onClick={close}>Zavřít</button>
      {draft&&<><button disabled={busy} onClick={()=>reset()}>Zpět</button>
        <button className="ws-primary" disabled={busy||!picked.length} onClick={()=>void save()}>
          {"Uložit "+countLabel(picked.length,"změnu","změny","změn")}</button></>}
    </footer>
  </dialog>;
}
