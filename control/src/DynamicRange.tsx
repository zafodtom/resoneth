import {useEffect,useState} from "react";
import {api} from "./api";

type Release={id:string;title:string;artist:string;folder:string};
type Job={state:string;release?:string;index?:number;total?:number;errors?:number};
type List={items:Release[];more:boolean;job:Job;online:boolean};
type Track={id:string;title:string;dr?:string;album_dr?:string;measured?:number;dynamic_range?:{value:number|null;db:number|null;status:string}};
type Result={album:{value:number|null;measured:number;tracks:number};tracks:Track[]};
const labels:Record<string,string>={running:"Měření",paused:"Pozastaveno po skladbě",completed:"Dokončeno",cancelled:"Zrušeno",partial:"Část skladeb bez výsledku",stale:"Vydání se změnilo"};
export function DynamicRange(){
 const [query,search]=useState(""),[offset,page]=useState(0),[list,show]=useState<List|null>(null);
 const [selected,select]=useState(""),[result,display]=useState<Result|null>(null);
 const [error,warn]=useState(""),[busy,wait]=useState(false),[revision,refresh]=useState(0);
 useEffect(()=>{
  let live=true,timer:number;
  async function load(){
   try{
    const next=await api<List>("/import/dr?q="+encodeURIComponent(query)+"&offset="+offset);
    const detail=selected?await api<Result>("/import/dr/"+encodeURIComponent(selected)):null;
    if(live){warn("");show(next);display(detail);}
   }catch(e){if(live)warn(String(e));}
   finally{if(live)timer=window.setTimeout(load,4000);}
  }
  timer=window.setTimeout(load,200);
  return ()=>{live=false;clearTimeout(timer);};
 },[query,offset,selected,revision]);
 function open(id:string){display(null);select(id);warn("");}
 async function run(action:string,id:string){
  wait(true);warn("");
  try{await api("/import/dr/"+encodeURIComponent(id)+"/"+action,"POST",{});refresh(n=>n+1);}
  catch(e){warn(String(e));}finally{wait(false);}
 }
 const job=list?.job,active=job&&["running","paused"].includes(job.state);
 return <section className="panel studio-panel">
 <h2>Měření dynamického rozsahu</h2>
 <p>Resoneth DR v2 · odhad z nejhlasitějších 20 % třísekundových bloků. Ověřeno na čtyřech testovacích souborech. Soubory a tagy zůstanou beze změny.</p>
 {error&&<p role="alert">{error}</p>}
 {list&&!list.online&&<p>Import Worker není dostupný. Uložené výsledky lze prohlížet.</p>}
 {job?.release&&<div className="s-tools"><span role="status">{labels[job.state]} · {job.index}/{job.total} · bez výsledku {job.errors}</span>
 {job.release!=='all'&&<button onClick={()=>open(job.release!)}>Zobrazit měření</button>}{job.release==='all'&&<strong>Celá knihovna</strong>}
 {active&&<><button disabled={busy} onClick={()=>void run(job.state==="paused"?"resume":"pause",job.release!)}>{job.state==="paused"?"Pokračovat":"Pozastavit po skladbě"}</button>
 <button disabled={busy} onClick={()=>void run("cancel",job.release!)}>Zrušit měření</button></>}</div>}
 <button disabled={!list?.online||busy||active} onClick={()=>void run("start_missing","all")}>Změřit chybějící DR v celé knihovně</button>
 <div className="s-tools"><input type="search" aria-label="Hledat vydání pro DR" placeholder="Album nebo interpret" value={query} onChange={e=>{search(e.target.value);page(0);}}/>
 <button disabled={!offset} onClick={()=>page(offset-30)}>Předchozí</button>
 <button disabled={!list?.more} onClick={()=>page(offset+30)}>Další</button></div>
 <div className="s-tools"><select aria-label="Vydání pro DR" value={selected} onChange={e=>open(e.target.value)}>
 <option value="">Vyberte vydání</option>
 {selected&&!list?.items.some(x=>x.id===selected)&&<option value={selected}>Vybrané vydání mimo filtr</option>}
 {list?.items.map(r=><option key={r.id} value={r.id}>{r.artist} – {r.title} · {r.folder}</option>)}</select>
 <button disabled={!selected||!list?.online||busy||active||!result?.tracks.length} onClick={()=>void run("start",selected)}>Změřit vydání</button>
 <button disabled={!selected||!list?.online||busy||active||!result?.tracks.length} onClick={()=>void run("start_missing",selected)}>Změřit chybějící DR</button></div>
 {result&&<><h3>Odhad DR alba {result.album.value??"—"} · {result.album.measured}/{result.album.tracks} skladeb</h3>
 <div style={{overflowX:"auto"}}><table><thead><tr><th>Skladba</th><th>Tag DR</th><th>Tag alba</th><th>Odhad DR</th><th>Poslední měření</th></tr></thead>
 <tbody>{result.tracks.map(t=><tr key={t.id}><td>{t.title}</td><td>{t.dr||"—"}</td><td>{t.album_dr||"—"}</td>
 <td>{t.dynamic_range?.value??"—"} {t.dynamic_range?.status==="short"?"(krátká)":""}</td>
 <td>{t.measured?new Date(t.measured*1000).toLocaleString("cs-CZ"):"—"}</td></tr>)}</tbody></table></div></>}
 </section>;
}
