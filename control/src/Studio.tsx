import React,{useEffect,useState,useCallback} from "react";
import {api,clock,type Player,type Job} from "./api";
import {usePolling,type Action} from "./ui";
export function Studio({run,busy,players}:{run:Action;busy:boolean;players:Player[]}){
  const {value:summary}=usePolling(useCallback(()=>api<{tracks:number;artists:number;scan:Job|null}>("/library/summary"),[]),2000,{tracks:0,artists:0,scan:null});
  const {value:historyRows}=usePolling(useCallback(()=>api<{id:string;title:string;artist:string;player:string;elapsed:number;ended:number;reason:string}[]>("/history"),[]),5000,[]);
  const [code,setCode]=useState("");const [expires,setExpires]=useState(0);const [analytics,setAnalytics]=useState(false);
  useEffect(()=>{api<{enabled:boolean}>("/analytics").then(s=>setAnalytics(s.enabled)).catch(()=>{});},[]);
  return <div className="studio">
<h1>Studio</h1>
<div className="studio-grid">
<section className="panel studio-panel">
<h2>Knihovna</h2>
<div className="numbers">
<div>
<strong>{summary.tracks.toLocaleString("cs")}
</strong>
<span>skladeb</span>
</div>
<div>
<strong>{summary.artists.toLocaleString("cs")}
</strong>
<span>interpretů</span>
</div>
</div>{summary.scan&&<p className="muted">Indexace: {summary.scan.state} · {summary.scan.scanned} zpracováno · {summary.scan.errors} chyb</p>}<button className="primary" disabled={busy||summary.scan?.state==="running"} onClick={()=>run("library.scan",()=>api("/library/scan","POST"))}>Spustit indexaci</button>
</section>
  <section className="panel studio-panel">
<h2>Zařízení</h2>{players.map(p=>
<div className="device" key={p.id}>
<span className={"dot "+(p.online?"online":"")}/>
<b>{p.name}
</b>
<span>{p.online?p.mpd==="ok"?"Připojeno":"MPD nedostupné":"Offline"}
</span>
</div>)}<button disabled={busy} className="primary" onClick={()=>run("device.pair_code",async()=>{const r=await api<{code:string;expires_in:number}>("/players/pairing-code","POST");setCode(r.code);setExpires(Date.now()+r.expires_in*1000);})}>Vytvořit párovací kód</button>{code&&<div className="pair-code">
<strong>{code}
</strong>
<p>Platnost do {new Date(expires).toLocaleTimeString("cs")} · jednorázový</p>
</div>}
</section>
  <section className="panel studio-panel">
<h2>Analytika ovládání</h2>
<label className="check">
<input type="checkbox" checked={analytics} disabled={busy} onChange={e=>{const enabled=e.target.checked;void run("analytics.toggle",async()=>{await api("/analytics","PUT",{enabled});setAnalytics(enabled);localStorage.setItem("resoneth.analytics",enabled?"1":"0");});}}/>Ukládat anonymizované akce lokálně</label>
<div className="quick">
<a className="button" href="/api/v1/analytics/export">Export CSV</a>
<button onClick={()=>{if(confirm("Smazat zaznamenané akce?"))void run("analytics.delete",()=>api("/analytics","DELETE"));}}>Smazat data</button>
</div>
</section>
</div>
  <section className="panel studio-panel">
<h2>Historie</h2>{!historyRows.length?<p className="muted">Zatím žádné záznamy.</p>:historyRows.map(h=>
<div key={h.id} className="history-row">
<div>
<b>{h.title}
</b>
<small>{h.artist} · {h.player}
</small>
</div>
<span>{clock(h.elapsed)} · {h.reason}
</span>
<span>{new Date(h.ended*1000).toLocaleString("cs")}
</span>
</div>)}
</section>
</div>;
}
