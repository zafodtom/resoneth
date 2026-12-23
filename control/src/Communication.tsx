import {confirmAction} from "./confirm";
import {useCallback,useState} from "react";
import {api} from "./api";
import {usePolling} from "./ui";

type Entry={meta?:Record<string,string|number>;id:number;at:number;service:string;operation:string;status:number|null;outcome:string;ms:number|null;retry:number};
const time=(at:number)=>new Date(at*1000).toLocaleTimeString("cs-CZ");
const dateTime=(at:number)=>new Date(at*1000).toLocaleString("cs-CZ");
export function Copy({data}:{data:unknown}){
  const [notice,set]=useState("");
  return <><button onClick={async()=>{
    const text=JSON.stringify(data,null,2);
    try{
      if(navigator.clipboard)await navigator.clipboard.writeText(text);
      else{
        const box=document.createElement("textarea");box.value=text;document.body.appendChild(box);
        try{box.select();if(!document.execCommand("copy"))throw Error();}finally{box.remove();}
      }
      set("Zkopírováno");
    }catch{set("Prohlížeč kopírování nepovolil. Použijte export.");}
  }}>Kopírovat</button>
  <button onClick={()=>{
    const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download="resoneth-diagnostika.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }}>Export JSON</button><small role="status">{notice}</small></>;
}

export function Communication(){
  const [service,choose]=useState(""),[errors,filter]=useState(false),[revision,refresh]=useState(0);
  const [frozen,freeze]=useState<Entry[]|null>(null),[msg,say]=useState(""),[query,search]=useState(""),[clearing,setClearing]=useState(false);
  const {value,error,accept}=usePolling(useCallback(()=>api<Entry[]>("/system/communication"),[]),3000,[],revision);
  const rows=frozen??value;
  const services=Array.from(new Set(["MusicBrainz","Discogs","TheAudioDB","iTunes","Wikidata","Wikipedia","Commons","Cover Art Archive","LRCLIB","GitHub","Core",...rows.map(e=>e.service)]));
  const [showEmpty,expand]=useState(false);
  const failed=(e:Entry)=>e.status!==404&&!["OK","Přesměrování"].includes(e.outcome);
  const visible=rows.filter(e=>(!service||e.service===service)&&(!errors||failed(e))&&[e.service,e.operation,e.status,e.outcome].join(" ").toLowerCase().includes(query.trim().toLowerCase()));
  return <>
    <p className="muted">Posledních 250 událostí; Core uchovává nejvýše 1 000 záznamů i po restartu. Obnova po 3 s. Bez názvů skladeb, adres a obsahu odpovědí. Kontrola sama neposílá žádné dotazy poskytovatelům.</p>
    <button aria-expanded={showEmpty} onClick={()=>expand(!showEmpty)}>{showEmpty?"Skrýt služby bez záznamů":"Zobrazit i služby bez záznamů"}</button>
    <div className="service-grid">{services.filter(s=>showEmpty||rows.some(e=>e.service===s)).map(s=>{
      const last=rows.find(e=>e.service===s),ok=rows.find(e=>e.service===s&&e.outcome==="OK"),bad=rows.find(e=>e.service===s&&failed(e));
      const group=rows.filter(e=>e.service===s);
      const remaining=last?Math.max(0,Math.ceil(last.at+last.retry-Date.now()/1000)):0;
      return <button key={s} aria-pressed={service===s} onClick={()=>choose(service===s?"":s)}><b>{s}</b>
        <small>{group.length} událostí · {group.filter(failed).length} potíží</small>
        {remaining>0&&<small>Další pokus nejdříve za {remaining} s</small>}
        <small>{last?"Poslední odpověď · "+(last.status===404?"Obsah nenalezen":last.status===503?"Služba nedostupná":last.outcome):"Bez záznamů"}</small>
        {ok&&<small>Úspěch · {time(ok.at)}</small>}{bad&&<small className={bad===last?"warning":"muted"}>{bad===last?"Chyba":"Dřívější chyba"} · {time(bad.at)} · {bad.status} {bad.outcome}</small>}</button>;
    })}</div>
    <div className="s-tools"><select value={service} aria-label="Služba" onChange={e=>choose(e.target.value)}><option value="">Všechny služby</option>{services.map(s=><option key={s}>{s}</option>)}</select>
      <label><input type="checkbox" checked={errors} onChange={e=>filter(e.target.checked)}/> Jen potíže</label>
      <button onClick={()=>freeze(frozen?null:value)}>{frozen?"Živý přehled":"Pozastavit zobrazení"}</button>
      <input type="search" aria-label="Hledat v komunikaci" placeholder="Operace, HTTP, výsledek" value={query} onChange={e=>search(e.target.value)}/>
      <span role="status">{visible.length} / {rows.length} událostí{frozen?" · Pozastaveno":""}</span>
      <Copy data={visible}/>
      <button disabled={clearing} onClick={async()=>{if(!await confirmAction("Vymazat uložený protokol komunikace?"))return;
        setClearing(true);say("");try{await api("/system/communication","DELETE");accept([]);freeze(null);refresh(n=>n+1);}catch(e){say(String(e));}finally{setClearing(false);}}}>Vymazat protokol</button>
    </div>
    {(error||msg)&&<p role="alert">{error||msg}</p>}
    <div className="data-wrap"><table className="data-grid"><thead><tr>{["Čas","Služba","Operace","HTTP","Výsledek","Odezva","Čekání do","Hlavičky"].map(t=><th key={t}>{t}</th>)}</tr></thead>
      <tbody>{visible.map(e=><tr key={e.id}><td>{dateTime(e.at)}</td><td>{e.service}</td><td>{e.operation}</td>
        <td>{e.status??"—"}</td><td className={failed(e)?"warning":""}>{e.outcome}</td><td>{e.ms===null?"—":e.ms+" ms"}</td>
        <td>{e.retry?dateTime(e.at+e.retry):"—"}</td><td>{Object.entries(e.meta??{}).map(([k,v])=><div key={k}>{k} · {v}</div>)}</td></tr>)}</tbody></table>
      {!visible.length&&<p>Žádné odpovídající události.</p>}</div>
  </>;
}
