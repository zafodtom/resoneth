import {useEffect,useState} from "react";
import {Copy} from "./Communication";
import {api} from "./api";

type Report={core:string;control:string;protocol:number;schema:number;free_mb:number;root_visible:boolean;scan_errors:number|null;missing:number;devices:{name?:string;online:boolean;version:string|null;storage_ok:boolean;audio_error:boolean}[]};
type Stats={label:string;events:number;seconds:number};
const groups={artist:"Interpret",album:"Album",genre:"Žánr",device:"Zařízení",day:"Den",month:"Měsíc"};

function capacity(mb:number){
  const n=mb>=1048576?2:mb>=1024?1:0;
  return (mb/1024**n).toLocaleString("cs",{maximumFractionDigits:2})+" "+["MiB","GiB","TiB"][n];
}
type Projection={reason:string;elapsed_ms?:number;error?:string;sections_state:{name:string;revision:number;built:number;updated:number}[]};
function OverviewStatus(){
  const [data,set]=useState<Projection>(),[error,fail]=useState("");
  const names:Record<string,string>={catalog:"Katalog",history:"Historie",ratings:"Hodnocení"};
  const reasons:Record<string,string>={cold:"První načtení",restored:"Obnoveno z databáze",initial:"První výpočet",daily:"Denní kontrola",changed:"Aktualizace"};
  return <details onToggle={e=>{if(e.currentTarget.open){
    fail("");api<Projection>("/studio/overview/status").then(set).catch(e=>fail(String(e)));
  }}}><summary>Výpočty Přehledu</summary>
    {data&&<><p>{reasons[data.reason]} · {data.elapsed_ms??"—"} ms</p>
      {data.sections_state.map(r=><p key={r.name}>{names[r.name]} · {r.updated?new Date(r.updated*1000).toLocaleString("cs"):"—"} · {r.revision===r.built?"aktuální":"čeká na přepočet"}</p>)}</>}
    {(error||data?.error)&&<p role="alert">{error||data?.error}</p>}
  </details>;
}
export function System({stats=false}:{stats?:boolean}){
  const [sort,order]=useState<keyof Stats>(),[desc,reverse]=useState(false);

  const [report,set]=useState<Report>(),[group,choose]=useState("artist"),[days,period]=useState("30");
  const [rows,list]=useState<Stats[]>(),[msg,say]=useState(""),[error,fail]=useState("");
  const [release,show]=useState<{tag:string;newer:boolean}>();
  useEffect(()=>{if(stats)return;api<Report>("/system/overview?named=true").then(set).catch(e=>say(String(e)));},[]);
  useEffect(()=>{if(!stats)return;let active=true;list(undefined);order(undefined);fail("");
    api<Stats[]>("/system/statistics?group="+group+"&days="+days+"&zone="+encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone||"Europe/Prague")).then(r=>{if(active)list(r);}).catch(e=>{if(active)fail(String(e));});
    return ()=>{active=false;};
  },[group,days]);
  const display=sort?[...(rows||[])].sort((a,b)=>(desc?-1:1)*(sort==="label"?a.label.localeCompare(b.label,"cs"):a[sort]-b[sort])):rows;
  const anonymous=report&&{...report,devices:report.devices.map(({name,...rest})=>rest)};
  return <>{!stats?
    <section className="panel studio-panel"><h2>Stav systému</h2>
      {report&&<>
        <p>Core {report.core} · Control {report.control} · protokol {report.protocol} · databáze v{report.schema}</p>
        <p>Volné místo {capacity(report.free_mb)} · složka hudby {report.root_visible?"viditelná":"nedostupná"}</p>
        <p>Chyby poslední indexace {report.scan_errors??"—"} · nedostupné skladby {report.missing}</p>
        {report.devices.map((d,i)=><p key={i}>{d.name||"Přehrávač "+(i+1)} · {d.version||"verze nehlášena"} · {d.online?"online":"offline"} {d.online&&!d.storage_ok&&" · ověřte úložiště"} {d.audio_error&&" · chyba audia"}</p>)}
        <details><summary>Diagnostika bez názvů a cest</summary><Copy data={anonymous}/><pre style={{whiteSpace:"pre-wrap"}}>{JSON.stringify(anonymous,null,2)}</pre></details>
      </>}
      <OverviewStatus/>
      <h3>Aktualizace</h3>
      <button onClick={async()=>{say("Ověřuji…");show(undefined);try{show(await api("/system/check","POST"));say("");}catch(e){say(String(e));}}}>Ověřit stabilní vydání na GitHubu</button>
      {release&&<p><a href={"https://github.com/zafodtom/resoneth/releases/tag/"+release.tag}>{release.tag}</a> · {release.newer?"Dostupná aktualizace":"Novější stabilní verze nenalezena"}</p>}
      <p role="status">{msg}</p>
      <p>Před ruční aktualizací ověřte zálohu a kompatibilitu. Nejprve aktualizujte Core, potom přehrávače. Kontrola nic neinstaluje.</p>
    </section>:
    <section className="panel studio-panel"><small>Nejvýše 100 výsledků · místní čas</small>
      <div className="s-tools"><select value={group} aria-label="Seskupit" onChange={e=>choose(e.target.value)}>
        {Object.entries(groups).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
        <select value={days} aria-label="Období" onChange={e=>period(e.target.value)}>
          <option value="7">7 dní</option><option value="30">30 dní</option><option value="365">365 dní</option><option value="0">Celá historie</option></select></div>
      {error&&<p role="alert">{error}</p>}
      {rows?.length===0?<p>Za zvolené období nejsou žádné záznamy.</p>:<div className="data-wrap"><table className="data-grid stats"><thead>
        <tr>{(["label","events","seconds"] as const).map((field,i)=><th key={field} aria-sort={field===sort?(desc?"descending":"ascending"):"none"}>
          <button onClick={()=>{reverse(field===sort?!desc:i>0);order(field);}}>{[groups[group as keyof typeof groups],"Události","Poslech"][i]} {field===sort?(desc?"↓":"↑"):""}</button></th>)}</tr></thead><tbody>
        {display?.map(r=>{const m=Math.round(r.seconds/60);return <tr key={r.label}><td>{r.label||"Neurčeno"}</td><td>{r.events}</td><td>{Math.floor(m/60)} h {m%60} min</td></tr>;})}</tbody></table></div>}
    </section>}
  </>;
}
