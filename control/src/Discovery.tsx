import {confirmAction} from "./confirm";
import {useEffect,useState} from "react";
import {api} from "./api";
import {countLabel,displayError,providerText} from "./providerText";
import {Article} from "./Article";

type Job={scope?:string;recheck?:boolean;flagged_total?:number;flagged?:{artist:string;title:string;id:string;track:string}[];planned?:number;retry_at?:number;attempts?:number;unmatched?:number;enrich?:boolean;automatic?:boolean;state:string;active:boolean;linked:number;review:number;skipped:number;error?:string;
  total:number;items:{hits:number;id:string;track:string;title:string;artist:string}[]};

type SourceResult={provider:string;state:string;retry:number;candidates:{tracks?:string[];seconds?:(number|null)[];credit?:string;catalog_number?:string;release_type?:string;count?:number;name:string;detail?:string;year?:string;external_id?:string;mbid?:string;score?:number|null;coverage?:number;matches:string[];conflicts:string[];confidence?:string;hard_conflicts?:string[]}[]};
type Provider={name:string;configured:boolean;enabled:boolean;configuration:string};
type Completeness={provider:string;total:number;ready:number;missing:number;failed:number};
type Probe={provider:string;state:string;retry:number};
type EntityKind='artist'|'album'|'release';
const entityLabels:Record<EntityKind,string>={artist:'Interpret',album:'Album',release:'Nosič'};
const providerStates:Record<string,string>={ready:"Dostupný",waiting:"Čeká na limit",temporary:"Dočasná chyba",invalid:"Neplatná odpověď",auth:"Chyba přihlášení",disabled:"Vypnuto",missing:"Bez odpovědi"};
export function ProviderCandidates({release,onConfirmed,subject,request=0,artist="",pending=false,query="",provider=""}:{
  release:string;onConfirmed:()=>void;subject?:EntityKind;request?:number;query?:string;provider?:string;artist?:string;pending?:boolean
}){
  const [kind,setKind]=useState<string>(subject||"release"),[sources,setSources]=useState<SourceResult[]>([]),
    [busy,setBusy]=useState(false),[error,setError]=useState("");
  const [expires,expire]=useState(0);
  useEffect(()=>{if(request)void search();},[request]);
  useEffect(()=>{
    if(!expires)return;
    const timer=window.setTimeout(()=>{setSources([]);setError("Platnost návrhů vypršela. Obnovte hledání.");},Math.max(1,expires-Date.now()));
    return ()=>window.clearTimeout(timer);
  },[expires]);
  async function search(){
    expire(0);setBusy(true);setError("");setSources([]);
    try{const result=await api<{sources:SourceResult[]}>("/discovery/candidates/"+encodeURIComponent(release)+"/"+kind+(subject?"?"+new URLSearchParams({missing_only:"true",artist,q:query,provider}):""));
      setSources(result.sources);expire(Date.now()+300000);}
    catch(e){setError(displayError(e));}finally{setBusy(false);}
  }
  type Candidate=SourceResult["candidates"][number];
  const rank:Record<string,number>={strong:4,review:3,insufficient:2,weak:1,conflict:0};
  const ranked=sources.flatMap(s=>s.candidates.map(c=>({s,c}))).sort((a,b)=>
    (rank[b.c.confidence||""]||0)-(rank[a.c.confidence||""]||0)||
    (b.c.score||0)-(a.c.score||0)||(b.c.coverage||0)-(a.c.coverage||0));
  const strong=ranked.filter(x=>x.c.confidence==="strong");
  async function act(action:"compare"|"reject"|"confirm",s:SourceResult,c:Candidate){
    const id=c.external_id||c.mbid;
    if(!id)return;
    if(action==="confirm"&&c.confidence==="conflict"&&!await confirmAction("Kandidát "+c.name+" ("+s.provider+" · "+id+") obsahuje zásadní rozpory. "+(c.detail||"")+" Přesto potvrdit ID?"))return;
    setBusy(true);setError("");
    try{
      const path=action==="compare"?[release,s.provider,id]:[release,kind,s.provider,id];
      const result=await api<{candidate?:Candidate;state?:string;retry?:number}>("/discovery/"+action+"/"+path.map(encodeURIComponent).join("/"),"POST");
      if(action==="compare"){
        const detail=result.candidate;
        if(!detail){setError((providerStates[result.state||""]||"Detail není dostupný")+(result.retry?" · "+Math.ceil(result.retry)+" s":""));return;}
        setSources(sources.map(x=>x!==s?x:{...s,candidates:s.candidates.map(hit=>hit===c?{...c,...detail}:hit)}));
      }else if(action==="reject"){
        setSources(sources.map(x=>x!==s?x:{...s,candidates:s.candidates.filter(hit=>hit!==c)}));
        onConfirmed();
      }else{setSources(sources.map(x=>x===s?{...x,state:"linked"}:x));setError(s.provider+" · ID "+id+" potvrzeno.");onConfirmed();}
    }catch(e){setError(displayError(e));}finally{setBusy(false);}
  }
  if(subject)return <fieldset disabled={pending} className="source-list">
    {busy&&<p role="status">{provider} · hledám…</p>}
    {!busy&&!error&&!sources.length&&<p>{provider} · bez dalších návrhů.</p>}
    {error&&<p role="status">{error}</p>}
    {sources.map(s=>{
      const hits=ranked.filter(x=>x.s===s);
      const ambiguous=hits.filter(x=>x.c.confidence==="strong").length>1;
      return <details key={s.provider} >
        <summary>{s.provider} · {s.state==="linked"?"Propojeno":hits.length?countLabel(hits.length,"návrh","návrhy","návrhů"):s.state==="review"||s.state==="missing"?"Bez shody":providerStates[s.state]||"Nedostupné"}</summary>
        {ambiguous&&<p>Více silných shod u tohoto zdroje. Vyberte odpovídající záznam.</p>}
        {hits.map(({c},i)=>{
          const id=c.external_id||c.mbid;
          return <details className="candidate" key={id||i} open={i===0&&c.confidence!=="conflict"&&c.confidence!=="weak"}>
            <summary>{[c.credit,c.name,c.year].filter(Boolean).join(" · ")} {c.score!=null&&" · "+c.score+" %"}</summary>
            <small>{[c.detail,c.catalog_number,c.release_type].map(providerText).concat(id?"ID "+id:"").filter(Boolean).join(" · ")} {c.coverage!=null&&" · Pokrytí "+c.coverage+" %"}</small>
            {s.provider==="Discogs"&&<a href={"https://www.discogs.com/"+(kind==="album"?"master":kind)+"/"+encodeURIComponent(id||"")} target="_blank" rel="noreferrer">Data provided by Discogs</a>}
            {!!c.conflicts?.length&&<p className="warning">Rozdíly · {c.conflicts.join(", ")}</p>}
            {c.tracks&&<ol>{c.tracks.map((t,j)=><li key={j}>{t}</li>)}</ol>}
            {s.state!=="linked"&&<div className="ws-bar">
              {kind==="release"&&<button disabled={busy} onClick={()=>void act("compare",s,c)}>Porovnat skladby</button>}
              {c.external_id&&<button className="ws-primary" disabled={busy} onClick={()=>void act("confirm",s,c)}>Potvrdit ID</button>}
              {c.mbid&&<span>Vyberte MusicBrainz v kroku Identita.</span>}
              <button disabled={busy} onClick={()=>void act("reject",s,c)}>Odmítnout</button>
            </div>}
          </details>;
        })}
      </details>;
    })}
  </fieldset>;
  return <section><h4>Porovnání externích zdrojů</h4>
    <select value={kind} disabled={busy} onChange={e=>{setKind(e.target.value);setSources([]);}}>
      <option value="release">Údaje o nosiči</option><option value="album">Album</option><option value="artist">Interpret</option>
    </select>
    <button disabled={busy} onClick={()=>void search()}>{busy?"Vyhledávám…":"Vyhledat u poskytovatelů"}</button>
    <button disabled={busy} onClick={async()=>{setBusy(true);setError("");try{const result=await api<{sources:Omit<SourceResult,"candidates">[]}>("/discovery/verify-links/"+encodeURIComponent(release)+"/"+kind,"POST");setSources(result.sources.map(s=>({...s,candidates:[]})));if(!result.sources.length)setError("Žádné aktivní alternativní propojení.");}catch(e){setError(displayError(e));}finally{setBusy(false);}}}>Ověřit uložená ID</button>
    <p className="muted">Výsledky jsou dočasné. Potvrzení MusicBrainz je dostupné níže. Ostatní zdroje ukládají pouze potvrzené ID.</p>
    {error&&<p role="alert">{error}</p>}
    {sources.map(s=><div key={s.provider}><strong>{s.provider}</strong> · {({linked:"Propojeno",review:"K revizi",missing:"Bez shody",waiting:"Čekání",temporary:"Nedostupné",auth:"Chyba autentizace",disabled:"Vypnuto",invalid:"Neplatná odpověď"} as Record<string,string>)[s.state]||s.state}
      {s.retry>0&&<> · {Math.ceil(s.retry)} s</>}
    </div>)}
    <button disabled={busy} onClick={async()=>{
      setBusy(true);setError("");
      try{await api("/discovery/restore-rejected/"+encodeURIComponent(release)+"/"+kind,"POST");onConfirmed();await search();}
      catch(e){setError(displayError(e));}finally{setBusy(false);}
    }}>Obnovit odmítnuté pro vybraný záznam</button>
    {new Set(strong.map(x=>x.s.provider)).size<strong.length&&<p className="warning">Více silných shod. Ověřte konkrétní vydání podle formátu a katalogového čísla.</p>}
    <ol>{ranked.map(({s,c},i)=><li key={s.provider+(c.external_id||c.mbid||i)}>
      <b>{s.provider} · {c.credit} {c.name}</b> {c.year} {c.detail} {c.catalog_number} {c.release_type}
      {s.provider==="Discogs"&&<a href={"https://www.discogs.com/"+(kind==="album"?"master":kind)+"/"+encodeURIComponent(c.external_id||"")} target="_blank" rel="noreferrer"> Data provided by Discogs</a>}
      {c.score!=null&&<> · Shoda {c.score}% (pokrytí {c.coverage}%)</>}
      <p>{({strong:"Silná shoda",review:"K ruční kontrole",insufficient:"Nedostatek údajů",conflict:"Zásadní rozpor",weak:"Slabá shoda"} as Record<string,string>)[c.confidence||""]}
      {!!c.matches?.length&&<> · Sedí {c.matches.join(", ")}</>}
      {!!c.conflicts?.length&&<> · Rozpor {c.conflicts.join(", ")}</>}
      {!!c.hard_conflicts?.length&&<strong className="warning"> · Zásadní rozpory {c.hard_conflicts.join(", ")}</strong>}</p>
      {c.tracks&&<details><summary>Skladby ({c.tracks.length})</summary><ol>{c.tracks.map((title,j)=><li key={j}>{title} {c.seconds?.[j]?Math.round(c.seconds[j]!)+" s":""}</li>)}</ol></details>}
      {kind==="release"&&<button disabled={busy} onClick={()=>void act("compare",s,c)}>Porovnat skladby</button>}
      {c.external_id&&<button disabled={busy} onClick={()=>void act("confirm",s,c)}>Potvrdit ID</button>}
      <button disabled={busy} onClick={()=>void act("reject",s,c)}>Odmítnout</button>
    </li>)}</ol>
  </section>;
}

type Coverage={
  links:{kind:string;provider:string;manual:number;automatic:number;legacy:number;rejected:number}[];
  fields:{kind:string;provider:string;field:string;total:number;ready:number;missing:number;failed:number;pending:number;review:number;stale:number}[];
};
export const labels:Record<string,string>={...entityLabels,track:"Skladba",name:"Název",biography:"Životopis",origin:"Původ",activity:"Aktivita",genre:"Žánr",genres:"Žánry",style:"Styl",styles:"Styly",members:"Členové",realname:"Vlastní jméno",date:"Datum",credits:"Autoři",label:"Vydavatelství",history:"Historie",listing:"Seznam skladeb",track_count:"Počet skladeb",identity:"Identita",article:"Článek",independent_article:"Článek přes Wikidata",portrait:"Fotografie",cover:"Obal",detail:"Detail",verification:"Ověření ID",automatic_check:"Kontrola propojení"};
function CoverageReport({revision}:{revision:number}){
  const [open,show]=useState(false),[filter,choose]=useState(""),[version,refresh]=useState(0);
  const [data,set]=useState<Coverage>(),[error,say]=useState("");
  useEffect(()=>{
    if(!open)return;
    let live=true;
    say("");
    api<Coverage>("/discovery/coverage").then(r=>{if(live)set(r);}).catch(e=>{if(live)say(String(e));});
    return ()=>{live=false;};
  },[open,revision,version]);
  const links=data?.links.filter(row=>!filter||row.provider===filter)??[];
  const fields=data?.fields.filter(row=>!filter||row.provider===filter)??[];
  return <details onToggle={e=>show(e.currentTarget.open)}>
    <summary>Úplnost údajů a propojení</summary>
    {error&&<p role="alert">{error}</p>}
    {data&&<>
      <div className="s-tools"><select value={filter} aria-label="Zdroj údajů" onChange={e=>choose(e.target.value)}>
        <option value="">Všechny zdroje</option>
        {[...new Set([...data.links,...data.fields].map(r=>r.provider))].sort().map(p=><option key={p}>{p}</option>)}
      </select><button onClick={()=>refresh(x=>x+1)}>Aktualizovat počty</button></div>
      <h4>Propojení</h4>
      {links.length?<div className="data-wrap"><table className="data-grid"><thead><tr>{["Zdroj","Typ","Ruční","Automatická","Původní","Odmítnutá"].map(x=><th key={x}>{x}</th>)}</tr></thead>
        <tbody>{links.map(r=><tr key={r.kind+r.provider}><td>{r.provider}</td><td>{labels[r.kind]||r.kind}</td><td>{r.manual}</td><td>{r.automatic}</td><td>{r.legacy}</td><td>{r.rejected}</td></tr>)}</tbody>
      </table></div>:<p>Zatím bez propojení.</p>}
      <h4>Údaje podle jednotlivých polí</h4>
      <p className="muted">Procenta vycházejí z evidovaných výsledků pro dané pole. Po vypršení platnosti se údaj do úplnosti nezapočítává.</p>
      {fields.length?<div className="data-wrap"><table className="data-grid"><thead><tr>{["Zdroj","Typ","Pole","Aktuální","Podíl","Po platnosti","Chybí","Čeká","Chyby","K revizi"].map(x=><th key={x}>{x}</th>)}</tr></thead>
        <tbody>{fields.map(r=><tr key={r.kind+r.provider+r.field}><td>{r.provider}</td><td>{labels[r.kind]||r.kind}</td><td>{labels[r.field]||r.field}</td>
          <td>{r.ready-r.stale} / {r.total}</td><td>{Math.round(100*(r.ready-r.stale)/r.total)} %</td><td>{r.stale}</td><td>{r.missing}</td><td>{r.pending}</td><td>{r.failed}</td><td>{r.review}</td></tr>)}</tbody>
      </table></div>:<p>Zatím bez výsledků.</p>}
    </>}
  </details>;
}

export function Discovery({mode:area="both"}:{mode?:"settings"|"batch"|"both"}){
  const [job,set]=useState<Job>(),[offset,page]=useState(0),[message,say]=useState(""),
    [revision,refresh]=useState(0),[busy,wait]=useState(false),[automatic,enable]=useState(false);
  const [deferred,setDeferred]=useState<{pending:number;failed:number;exhausted:number}>();
  const [liveProviders,setLiveProviders]=useState<{provider:string;disabled:boolean;active:boolean;failures:number;retry:number}[]>([]);
  useEffect(()=>{if(area==="batch")return;let live=true;let active=false;async function read(){if(active||document.hidden)return;active=true;try{const r=await api<typeof liveProviders>('/discovery/provider-status');if(live)setLiveProviders(r);const q=await api<{pending:number;failed:number;exhausted:number}>('/discovery/deferred-status');if(live)setDeferred(q);}catch{}finally{active=false;}}void read();const timer=window.setInterval(read,2500);return ()=>{live=false;window.clearInterval(timer);};},[]);
  const [providers,setProviders]=useState<Provider[]>([]),[completeness,setCompleteness]=useState<Completeness[]>([]),
    [probes,setProbes]=useState<Record<string,Probe>>({}),[testing,setTesting]=useState("");
  useEffect(()=>{
    let live=true,timer=0;
    api<{providers:Provider[]}>("/discovery/providers").then(r=>{if(live)setProviders(r.providers);}).catch(()=>{});
    api<{providers:Completeness[]}>("/discovery/completeness").then(r=>{if(live)setCompleteness(r.providers);}).catch(()=>{});
    (['artist','album','release'] as EntityKind[]).forEach(kind=>api<{order:string[]}>("/discovery/providers/order/"+kind).then(r=>{if(live)setOrders(current=>({...current,[kind]:r.order}));}).catch(()=>{}));
    async function read(){
      try{
        const result=await api<Job>("/discovery?offset="+offset);
        if(!live)return;
        set(result);say("");
        if(result.active)timer=window.setTimeout(read,2500);
      }catch(e){if(live){say(String(e));timer=window.setTimeout(read,5000);}}
    }
    void read();
    return ()=>{live=false;clearTimeout(timer);};
  },[offset,revision]);
  async function change(action:string){
    wait(true);say("");
    try{await api("/discovery/"+action,"POST");refresh(x=>x+1);}
    catch(e){say(String(e));}finally{wait(false);}
  }
  const done=job?.linked!=null?job.linked+job.review+job.skipped:0;
  async function toggleProvider(provider:Provider){
    setTesting(provider.name);
    try{
      const data=await api<{providers:Provider[]}>("/discovery/providers/"+encodeURIComponent(provider.name)+"/enabled","PUT",{enabled:!provider.enabled});
      setProviders(data.providers);if(provider.name==="MusicBrainz")enable(false);
      setProbes(current=>{const next={...current};delete next[provider.name];return next;});
      select("");refresh(x=>x+1);
    }catch(e){say(String(e));}finally{setTesting("");}
  }
  async function probe(provider:string){
    setTesting(provider);
    try{const r=await api<Probe>("/discovery/providers/"+encodeURIComponent(provider)+"/test","POST");setProbes(current=>({...current,[provider]:r}));}
    catch(e){setProbes(current=>({...current,[provider]:{provider,state:"temporary",retry:0}}));say(String(e));}
    finally{setTesting("");}
  }
  const [scope,setScope]=useState("all");
  const [chosen,select]=useState(""),[mode,setMode]=useState("incremental");
  const [orderKind,setOrderKind]=useState<EntityKind>('release');
  const [orders,setOrders]=useState<Record<EntityKind,string[]>>({artist:['MusicBrainz','Discogs','TheAudioDB'],album:['Discogs','MusicBrainz','TheAudioDB','iTunes'],release:['Discogs','MusicBrainz','iTunes']});
  const [orderBusy,setOrderBusy]=useState(false);
  async function moveProvider(index:number,delta:number){
    if(orderBusy)return;
    const order=orders[orderKind]||[];const target=index+delta;if(target<0||target>=order.length)return;
    const next=[...order];next.splice(target,0,next.splice(index,1)[0]);
    setOrderBusy(true);
    setOrders(current=>({...current,[orderKind]:next}));
    try{await api('/discovery/providers/order/'+orderKind,'PUT',{order:next});}
    catch(e){setOrders(current=>({...current,[orderKind]:order}));say(String(e));}finally{setOrderBusy(false);}
  }
  const mb=providers.some(p=>p.name==="MusicBrainz"&&p.enabled);
  return <section className="panel studio-panel">
    {area!=="settings"&&<><h2>Identifikace alb</h2>
    <p>Core odešle zapnutým zdrojům názvy alb a interpretů u nepropojených alb. Skladby porovná místně. Pozastavení dokončí rozpracované vydání.</p></>}
    {area!=="batch"&&<section className="provider-settings">
      <h3>Nastavení poskytovatelů</h3>
      <p className="muted">Přístupové údaje zůstávají v konfiguraci Core. Test odešle pouze pevný kontrolní dotaz, ne údaje z knihovny.</p>
      <div className="data-wrap"><table className="data-grid"><thead><tr><th>Poskytovatel</th><th>Zapnuto</th><th>Test</th><th>Evidence (úplné / chybí / chyby)</th></tr></thead><tbody>
      {providers.map(provider=>{const counts=completeness.find(item=>item.provider===provider.name);return <tr key={provider.name}>
        <th scope="row">{provider.name}</th><td><input type="checkbox" aria-label={"Zapnout "+provider.name} checked={provider.enabled} disabled={!provider.configured||busy||job?.active||!!testing} onChange={()=>void toggleProvider(provider)}/>{!provider.configured&&<small>Chybí konfigurace Core</small>}</td>
        <td><button disabled={!provider.enabled||testing!==""} onClick={()=>void probe(provider.name)}>{testing===provider.name?"Pracuji…":"Otestovat"}</button> <small>{!provider.enabled?"Vypnuto":probes[provider.name]?providerStates[probes[provider.name].state]||probes[provider.name].state:"Netestováno"}</small></td>
        <td>{counts?[counts.ready,counts.missing,counts.failed].join(" / "):"—"}</td></tr>;})}
      </tbody></table></div>
      <div className="data-wrap"><table className="data-grid"><thead><tr><th>Poskytovatel</th><th>Aktuální stav</th><th>Selhání</th><th>Čekání</th></tr></thead><tbody>{liveProviders.map(p=><tr key={p.provider}><td>{p.provider}</td><td>{!providers.find(item=>item.name===p.provider)?.enabled?"Vypnuto":p.disabled?"Chyba autentizace":p.active?"Pracuje":p.retry>0?"Čeká":"Připraven"}</td><td>{p.failures}</td><td>{Math.ceil(p.retry)} s</td></tr>)}</tbody></table></div>
      {deferred&&<p>Odložené: {deferred.pending} · chyby: {deferred.failed} · vyčerpané pokusy: {deferred.exhausted} <button disabled={job?.active||busy} onClick={async()=>{try{await api('/discovery/deferred-reset','POST');refresh(x=>x+1);}catch(e){say(String(e));}}}>Obnovit pokusy</button> Opakování spustíte ručně v Nástrojích.</p>}
      <CoverageReport revision={revision+(job?.active?1:0)}/>
      <div className="provider-order">
        <label>Pořadí kandidátů pro <select disabled={orderBusy} value={orderKind} onChange={e=>setOrderKind(e.target.value as EntityKind)}>
          {Object.entries(entityLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <ol>{(orders[orderKind]||[]).map((name,index)=><li key={name} draggable={!orderBusy} onDragStart={e=>{e.dataTransfer.setData("text/plain",String(index));e.dataTransfer.effectAllowed="move";}} onDragOver={e=>{if(!orderBusy)e.preventDefault();}} onDrop={e=>{e.preventDefault();const raw=e.dataTransfer.getData("text/plain");const from=Number(raw);if(raw&&Number.isInteger(from)&&from>=0&&from<orders[orderKind].length&&from!==index)void moveProvider(from,index-from);}}><span style={{cursor:"grab"}}>⠿ {index+1}. {name}</span>
          <button type="button" aria-label={"Posunout "+name+" výš"} disabled={orderBusy||index===0} onClick={()=>void moveProvider(index,-1)}>↑</button>
          <button type="button" aria-label={"Posunout "+name+" níž"} disabled={orderBusy||index===orders[orderKind].length-1} onClick={()=>void moveProvider(index,1)}>↓</button>
        </li>)}</ol>
        <small>Pořadí ovlivňuje hledání kandidátů. Automatické potvrzení zůstává vyhrazené MusicBrainz.</small>
      </div>
      <p className="muted">Požadavky a čekání podle limitu sledujte v Systém → Diagnostika komunikace.</p>
    </section>}
    {area!=="settings"&&job&&<>
      <label><input type="checkbox" checked={automatic} disabled={job.active||!mb} onChange={e=>enable(e.target.checked)}/>
        V nové dávce automaticky propojit jednoznačné shody včetně interpreta, alba a skladeb</label>
      <p className="muted">Dávka načítá údaje z potvrzených ID Discogs, TheAudioDB a iTunes. V detailu lze načíst jejich textové údaje do dočasného náhledu s odkazem na zdroj. Uložené a ruční údaje zůstávají nedotčené.</p>
      <div className="s-tools">
        {job.active?<button disabled={busy} onClick={()=>change("pause")}>Pozastavit</button>:<>
          <button disabled={busy} onClick={()=>change(automatic?"start":"suggest")}>{automatic?"Spustit automatické propojení":"Vyhledat k potvrzení"}</button>
          <button disabled={busy||!mb} onClick={()=>change("recheck")}>Prověřit automatická propojení</button>
          <select aria-label="Rozsah obohacování" value={scope} onChange={e=>setScope(e.target.value)}>
            <option value="all">Celá knihovna</option><option value="artist">Interpreti</option><option value="album">Alba</option><option value="release">Údaje o nosiči</option>
          </select>
          <select aria-label="Režim obohacování" value={mode} onChange={e=>setMode(e.target.value)}>
            <option value="incremental">Inkrementální</option><option value="missing">Pouze chybějící</option><option value="retry">Opakovat chyby a nenalezené</option><option value="expired">Obnovit po platnosti</option><option value="refresh">Úplná obnova externích údajů</option>
          </select>
          <button disabled={busy} onClick={async()=>{if(mode!=="refresh"||await confirmAction("Obnovit všechny externí články a obrázky?"))void change("enrich?mode="+mode+"&scope="+scope);}}>Spustit obohacování</button>
          {job.state==="paused"&&<button disabled={busy} onClick={()=>change("resume")}>Pokračovat v původním režimu</button>}</>}
        <button onClick={()=>refresh(x=>x+1)}>Obnovit seznam</button>
      </div>
      {job.state!=="idle"&&<>
        <p role="status">{job.state==="done"?"Dokončeno":job.state==="paused"?"Pozastaveno":job.retry_at?"Čekání":"Probíhá"} · {done} / {job.planned??"—"}
          {" · "}{job.recheck?"ověřeno":job.enrich?"doplněno":"propojeno"} {job.linked} · {job.planned?Math.min(100,Math.floor(100*done/job.planned))+" %":"—"} · k revizi {job.review} (bez shody {job.unmatched||0}) · přeskočeno {job.skipped}</p>
        {!!job.planned&&<progress value={done} max={Math.max(done,job.planned)} style={{width:"100%"}}/>}
        {job.error&&<p className="warning">{job.error} {!!job.retry_at&&job.active&&<>Opakování {job.attempts}/6 · {new Date(job.retry_at*1000).toLocaleString("cs")}</>}</p>}
      </>}
      {!!job.flagged_total&&<h3>Sporná automatická propojení ({job.flagged_total})</h3>}
      {job.flagged?.map(item=><details key={item.id}><summary>Prověřit automatické ID · {item.artist} / {item.title}</summary>
        <Article track={item.track} direct initialKind="release" edit reload={revision} onMatched={()=>refresh(x=>x+1)}/></details>)}
      <h3>K ruční kontrole ({job.total})</h3>
      <div className="data-wrap"><table className="data-grid"><thead><tr><th>Interpret</th><th>Album</th><th>Kandidáti</th><th>Kontrola</th></tr></thead><tbody>
      {job.items.map(item=><tr key={item.id}><td>{item.artist}</td><td>{item.title}</td><td>{item.hits||"Bez shody"}</td>
        <td><button onClick={()=>select(item.id===chosen?"":item.id)}>{item.id===chosen?"Zavřít":"Porovnat"}</button>
        <button title="Vrátí se při novém hledání" onClick={async()=>{try{await api("/discovery/defer/"+item.id,"POST");refresh(x=>x+1);}catch(e){say(String(e));}}}>Odložit</button></td></tr>)}
      </tbody></table></div>
      {job.items.filter(item=>item.id===chosen).map(item=><div key={item.id}><ProviderCandidates key={item.id} release={item.id} onConfirmed={()=>refresh(x=>x+1)}/><details><summary>Samostatně propojit interpreta</summary><Article track={item.track} direct initialKind="artist" edit reload={revision}/></details><details><summary>Samostatně propojit album</summary><Article track={item.track} direct initialKind="album" edit reload={revision}/></details><Article track={item.track} direct initialKind="release" edit reload={revision} onMatched={()=>refresh(x=>x+1)}/></div>)}
      <div className="s-tools">
        {offset>0&&<button onClick={()=>page(offset-10)}>Předchozí</button>}
        {offset+10<Math.max(job.total,job.flagged_total||0)&&<button onClick={()=>page(offset+10)}>Další</button>}
      </div>
    </>}
    {message&&<p role="alert">{message}</p>}
  </section>;
}
