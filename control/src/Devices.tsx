import {confirmAction} from "./confirm";
import {Ambient} from "./Ambient";
import React,{useEffect,useState,useCallback} from "react";
import {api,type Player} from "./api";
import {usePolling,type Action} from "./ui";
export const storageLabel=(value:string="unknown")=>({mounted:"Hudba připojena",unmounted:"Hudba nepřipojena",missing:"Hudba nedostupná",error:"Chyba úložiště",unknown:"Stav úložiště neznámý"} as Record<string,string>)[value]||value;
export const audioLabel=(value:string="unknown")=>({closed:"Audio v klidu",open:"Audio aktivní",playing:"Přehrává",error:"Chyba audia",unknown:"Stav audia neznámý"} as Record<string,string>)[value]||value;
export function Devices({run,busy,players,selected}:{run:Action;busy:boolean;players:Player[];selected?:Player}){
  const [code,setCode]=useState("");const [expires,setExpires]=useState(0);  return <div className="studio-grid">
<Ambient players={players.filter(p=>p.touch)} selected={selected}/>

  <section className="panel studio-panel">
<h2>Zařízení</h2>{players.map(p=>
<div className="device" key={p.id}>
<span className={"dot "+(p.online?"online":"")}/>
<b>{p.name}
</b>
<span>{p.online?p.mpd==="ok"?"Připojeno":"MPD nedostupné":"Odpojeno"}{p.online&&<small> · {storageLabel(p.storage)} · {audioLabel(p.audio)}</small>}
</span>
</div>)}<button disabled={busy} className="primary" onClick={()=>run("device.pair_code",async()=>{const r=await api<{code:string;expires_in:number}>("/players/pairing-code","POST");setCode(r.code);setExpires(Date.now()+r.expires_in*1000);})}>Vytvořit párovací kód</button>{code&&<div className="pair-code">
<strong>{code}
</strong>
<p>Platnost do {new Date(expires).toLocaleTimeString("cs")} · jednorázový</p>
</div>}
</section>

</div>;
}

export function CoreSettings({busy,run}:{busy:boolean;run:Action}){
  const [analytics,setAnalytics]=useState(false);
  useEffect(()=>{api<{enabled:boolean}>("/analytics").then(s=>setAnalytics(s.enabled)).catch(()=>{});},[]);
  const {value:health,error}=usePolling(useCallback(()=>api<{version:string;protocol:number;schema:number}>("/health"),[]),10000,null);
  return <><section className="panel studio-panel"><h2>Resoneth Core</h2>
<p>{error|| (health?"Online · "+health.version:"Připojování…")}</p>
<p className="muted">Protokol {health?.protocol} · SQLite v{health?.schema??"—"}</p></section>  <section className="panel studio-panel">
<h2>Analytika ovládání</h2>
<label className="check">
<input type="checkbox" checked={analytics} disabled={busy} onChange={e=>{const enabled=e.target.checked;void run("analytics.toggle",async()=>{await api("/analytics","PUT",{enabled});setAnalytics(enabled);localStorage.setItem("resoneth.analytics",enabled?"1":"0");});}}/>Ukládat anonymizované akce lokálně</label>
<div className="quick">
<a className="button" href="/api/v1/analytics/export">Export CSV</a>
<button onClick={async()=>{if(await confirmAction("Smazat zaznamenané akce?"))void run("analytics.delete",()=>api("/analytics","DELETE"));}}>Smazat data</button>
</div>
</section></>;
}
