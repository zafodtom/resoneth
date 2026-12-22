import {useEffect,useState} from "react";
import {api} from "./api";

type Report={core:string;control:string;protocol:number;schema:number;free_mb:number;root_visible:boolean;scan_errors:number|null;missing:number;devices:{online:boolean;version:string|null;storage_ok:boolean;audio_error:boolean}[]};
type Stats={label:string;events:number;seconds:number};
const groups={artist:"Interpret",album:"Album",genre:"Žánr",device:"Zařízení",day:"Den UTC",month:"Měsíc UTC"};

export function System(){
  const [report,set]=useState<Report>(),[group,choose]=useState("artist"),[days,period]=useState("30");
  const [rows,list]=useState<Stats[]>(),[msg,say]=useState(""),[error,fail]=useState("");
  const [release,show]=useState<{tag:string;newer:boolean}>();
  useEffect(()=>{api<Report>("/system/overview").then(set).catch(e=>say(String(e)));},[]);
  useEffect(()=>{let active=true;list(undefined);fail("");
    api<Stats[]>("/system/statistics?group="+group+"&days="+days).then(r=>{if(active)list(r);}).catch(e=>{if(active)fail(String(e));});
    return ()=>{active=false;};
  },[group,days]);
  return <>
    <section className="panel studio-panel"><h2>Stav systému</h2>
      {report&&<>
        <p>Core {report.core} · Control {report.control} · protokol {report.protocol} · databáze v{report.schema}</p>
        <p>Volné místo {report.free_mb.toLocaleString("cs")} MB · složka hudby {report.root_visible?"viditelná":"nedostupná"}</p>
        <p>Chyby poslední indexace {report.scan_errors??"—"} · nedostupné skladby {report.missing}</p>
        {report.devices.map((d,i)=><p key={i}>Přehrávač {i+1} · {d.version||"verze nehlášena"} · {d.online?"online":"offline"} {d.online&&!d.storage_ok&&" · ověřte úložiště"} {d.audio_error&&" · chyba audia"}</p>)}
        <details><summary>Diagnostika bez názvů a cest</summary><pre style={{whiteSpace:"pre-wrap"}}>{JSON.stringify(report,null,2)}</pre></details>
      </>}
      <h3>Aktualizace</h3>
      <button onClick={async()=>{say("Ověřuji…");show(undefined);try{show(await api("/system/check","POST"));say("");}catch(e){say(String(e));}}}>Ověřit stabilní vydání na GitHubu</button>
      {release&&<p><a href={"https://github.com/zafodtom/resoneth/releases/tag/"+release.tag}>{release.tag}</a> · {release.newer?"Dostupná aktualizace":"Novější stabilní verze nenalezena"}</p>}
      <p role="status">{msg}</p>
      <p>Před ruční aktualizací ověřte zálohu a kompatibilitu. Nejprve aktualizujte Core, potom přehrávače. Kontrola nic neinstaluje.</p>
    </section>
    <section className="panel studio-panel"><h2>Poslech · prvních 100 skupin</h2>
      <div className="s-tools"><select value={group} aria-label="Seskupit" onChange={e=>choose(e.target.value)}>
        {Object.entries(groups).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
        <select value={days} aria-label="Období" onChange={e=>period(e.target.value)}>
          <option value="7">7 dní</option><option value="30">30 dní</option><option value="365">365 dní</option><option value="0">Celá historie</option></select></div>
      {error&&<p role="alert">{error}</p>}
      {rows?.length===0?<p>Za zvolené období nejsou žádné záznamy.</p>:<table style={{width:"100%",overflowWrap:"anywhere",tableLayout:"fixed"}}><thead>
        <tr><th>Skupina</th><th>Události</th><th>Minuty</th></tr></thead><tbody>
        {rows?.map(r=><tr key={r.label}><td>{r.label||"Neurčeno"}</td><td>{r.events}</td><td>{(r.seconds/60).toFixed(1)}</td></tr>)}</tbody></table>}
    </section>
  </>;
}
