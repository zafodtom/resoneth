import {useEffect,useState} from "react";
import {api} from "./api";

const labels={title:"Název",artist:"Interpret",album:"Album",album_artist:"Interpret alba",genre:"Žánr",disc:"Disk",track:"Číslo skladby"};
type Preview={token:string;rows:{id:string;title:string;before:Record<string,string>;after:Record<string,string>;manual:Record<string,number>}[]};

export function Editor({ids,done,edition=false}:{ids:string[];done:()=>void;edition?:boolean}){
  const [field,setField]=useState("title"),[value,setValue]=useState(""),[reset,setReset]=useState(false);
  const [preview,setPreview]=useState<Preview>(),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  async function submit(action?:string){
    setError("");setBusy(true);
    try{
      if(action)await api("/manage/edition/"+ids[0]+"?action="+action,"PUT");
      else{
        const result=await api<Preview>("/manage/edit","POST",{ids,changes:{[field]:reset?null:value},confirm:preview?.token||""});
        if(!preview){setPreview(result);return;}
      }
      setPreview(undefined);done();
    }catch(e){setPreview(undefined);setError(String(e));}finally{setBusy(false);}
  }
  return <details className="studio-panel"><summary>Upravit v knihovně · {ids.length}</summary>
    {ids.length>200?<p>Vyberte nejvýše 200 skladeb.</p>:<>
    <div className="s-tools"><select aria-label="Pole" disabled={busy} value={field} onChange={e=>{setField(e.target.value);setPreview(undefined);}}>
      {Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
      <input placeholder="Nová hodnota" value={value} disabled={reset||busy} onChange={e=>{setValue(e.target.value);setPreview(undefined);}}/>
      <label><input type="checkbox" checked={reset} disabled={busy} onChange={e=>{setReset(e.target.checked);setPreview(undefined);}}/> Obnovit ze souboru</label>
      <button disabled={busy||(!reset&&!value.trim())} onClick={()=>submit()}>{preview?"Potvrdit změny":"Náhled"}</button></div>
      {preview&&<div style={{maxHeight:240,overflow:"auto"}}>{preview.rows.map(r=><p key={r.id}>{r.title} · {r.manual[field]?"ručně":"zdroj"} · {r.before[field]} → <b>{r.after[field]}</b></p>)}</div>}</>}
    {edition&&<div className="s-tools"><button disabled={busy} onClick={()=>submit("prefer")}>Preferovat vydání</button>
      <button disabled={busy} onClick={()=>submit("cover")}>Použít obal skladby pro vydání</button>
      <button disabled={busy} onClick={()=>submit("reset")}>Obnovit obaly</button></div>}
    {error&&<p role="alert">{error}</p>}</details>;
}

type Duplicate={path:string;title:string;digest:string;since:number|null};
export function Management({done}:{done:()=>void}){
  const [rows,setRows]=useState<Duplicate[]>(),[msg,setMsg]=useState("");
  const [main,setMain]=useState(""),[target,setTarget]=useState("");
  useEffect(()=>{api<Duplicate[]>("/manage/duplicates").then(setRows).catch(e=>setMsg(String(e)));},[]);
  return <section className="panel studio-panel"><h2>Přejmenovat nebo sloučit hlavní žánr</h2>
    <div className="s-tools"><input placeholder="Přesný název" value={main} onChange={e=>setMain(e.target.value)}/>
    <input placeholder="Cílový žánr" value={target} onChange={e=>setTarget(e.target.value)}/>
    <button disabled={!main.trim()||!target.trim()} onClick={async()=>{
      if(!window.confirm("Přesunout všechny aliasy a podžánry z "+main+" do "+target+"?"))return;
      try{const r=await api<{aliases:number}>("/manage/genres","POST",{main,target});setMsg("Přesunuto aliasů · "+r.aliases);done();}catch(e){setMsg(String(e));}
    }}>Přesunout</button></div><p role="status">{msg}</p>
    <h2>Shodné otisky</h2><p>Prvních 100 skupin, nejvýše 500 položek. Soubory zůstávají beze změny.</p>
    {rows?.length===0&&<p>Žádné shody v indexovaných souborech.</p>}
    {rows?.map((r,i)=><div key={r.path} style={{overflowWrap:"anywhere"}}>{rows[i-1]?.digest!==r.digest&&<h3>{r.title}</h3>}{r.path} {r.since?"· nedostupné":""}</div>)}
  </section>;
}
