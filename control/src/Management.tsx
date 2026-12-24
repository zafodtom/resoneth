import {useEffect,useState} from "react";
import {confirmGenres} from "./confirm";
import {api} from "./api";

const labels={year:"Rok vydání",title:"Název",artist:"Interpret",album:"Album",album_artist:"Interpret alba",genre:"Žánr",disc:"Disk",track:"Číslo skladby",composer:"Skladatel",lyricist:"Textař",conductor:"Dirigent",orchestra:"Orchestr",soloist:"Sólista",producer:"Producent"};
type Preview={token:string;rows:{id:string;title:string;before:Record<string,string>;after:Record<string,string>;manual:Record<string,number>}[]};

export function Editor({ids,done,edition=false,expanded=false,artworkOnly=false}:{ids:string[];done:()=>void;edition?:boolean;expanded?:boolean;artworkOnly?:boolean}){
  const [field,setField]=useState("title"),[value,setValue]=useState(""),[reset,setReset]=useState(false);
  const [preview,setPreview]=useState<Preview>(),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const [image,choose]=useState("");
  async function submit(action?:string){
    setError("");setBusy(true);
    try{
      if(action==="upload")await api("/manage/image/"+ids[0],"PUT",{image:image.split(",")[1]});
      else if(action)await api("/manage/edition/"+ids[0]+"?action="+action,"PUT");
      else{
        const result=await api<Preview>("/manage/edit","POST",{ids,changes:{[field]:reset?null:value},confirm:preview?.token||""});
        if(!preview){if(await confirmGenres(result))setPreview(result);return;}
      }
      setPreview(undefined);done();
    }catch(e){setPreview(undefined);setError(String(e));}finally{setBusy(false);}
  }
  return <details className="studio-panel" open={expanded||artworkOnly}><summary>{artworkOnly?"Obal a předvolba vydání":"Upravit v knihovně · "+ids.length}</summary>
    {artworkOnly?null:ids.length>200?<p>Vyberte nejvýše 200 skladeb.</p>:<>
    <div className="s-tools"><select aria-label="Pole" disabled={busy} value={field} onChange={e=>{setField(e.target.value);setPreview(undefined);}}>
      {Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
      <input list={field==="genre"?"studio-genres":undefined} placeholder="Nová hodnota" value={value} disabled={reset||busy} onChange={e=>{setValue(e.target.value);setPreview(undefined);}}/>
      <label><input type="checkbox" checked={reset} disabled={busy} onChange={e=>{setReset(e.target.checked);setPreview(undefined);}}/> Obnovit ze souboru</label>
      <button disabled={busy||(!reset&&!value.trim())} onClick={()=>submit()}>{preview?"Potvrdit změny":"Náhled"}</button></div>
      {preview&&<div style={{maxHeight:240,overflow:"auto"}}>{preview.rows.map(r=><p key={r.id}>{r.title} · {r.manual[field]?"ručně":"zdroj"} · {r.before[field]} → <b>{r.after[field]}</b></p>)}</div>}</>}
    {edition&&<div className="s-tools"><button disabled={busy} onClick={()=>submit("prefer")}>Preferovat vydání</button>
      <button disabled={busy} onClick={()=>submit("unprefer")}>Zrušit preferenci vydání</button>
      <button disabled={busy} onClick={()=>submit("cover")}>Použít obal skladby pro vydání</button>
      <button disabled={busy} onClick={()=>submit("reset")}>Obnovit obaly</button></div>}
    {edition&&<div><label>Vlastní obal vydání · do 4 MiB
      <input type="file" accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={e=>{
        const file=e.target.files?.[0];choose("");setError("");
        if(!file)return;
        if(file.size>4194304){setError("Soubor je příliš velký");return;}
        const reader=new FileReader();reader.onload=()=>choose(String(reader.result));reader.readAsDataURL(file);
      }}/></label>
      {image&&<div className="s-tools"><img width={96} src={image} alt="Náhled obalu"/><button disabled={busy} onClick={()=>submit("upload")}>Uložit obal do Core</button></div>}</div>}
    {error&&<p role="alert">{error}</p>}</details>;
}

type Duplicate={id:string;path:string;title:string;artist:string;album:string;year:string;edition:string;codec:string;dr:string;digest:string;since:number|null};
export function Management({duplicates,edit}:{duplicates:boolean;edit:(id:string)=>void}){
  const [rows,setRows]=useState<Duplicate[]>(),[msg,setMsg]=useState("");
  type Issue={id:string;title:string;artist:string;album:string;path:string;problems:string};
  const [quality,report]=useState<Issue[]>();
  const [q,find]=useState(""),[group,by]=useState<"problems"|"artist"|"album">("problems");
  const normalize=(value:string)=>value.normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase();
  const matches=(r:Pick<Issue,"title"|"artist"|"album"|"path">)=>normalize([r.title,r.artist,r.album,r.path].join(" ")).includes(normalize(q.trim()));
  const groups=new Map<string,Issue[]>();
  for(const row of quality?.filter(matches)||[]){
    for(const key of group==="problems"?row.problems.split(", "):[row[group]||"Neuvedeno"]){
      if(!groups.has(key))groups.set(key,[]);
      groups.get(key)!.push(row);
    }
  }
  useEffect(()=>{
    let active=true;
    setMsg("");setRows(undefined);report(undefined);
    const request=duplicates?api<Duplicate[]>("/manage/duplicates").then(data=>{if(active)setRows(data);}):api<Issue[]>("/manage/quality").then(data=>{if(active)report(data);});
    request.catch(e=>{if(active)setMsg(String(e));});
    return ()=>{active=false;};
  },[duplicates]);
  return <section className="panel studio-panel">
    {msg&&<p role="alert">{msg}</p>}
    {!msg&&!(duplicates?rows:quality)&&<p role="status">Načítám výsledky…</p>}
    {q.trim()&&(duplicates?rows?.length:quality?.length)?<p role="status">Odpovídá filtru: {(duplicates?rows:quality)?.filter(matches).length}</p>:null}
    <div className="s-tools"><input type="search" placeholder="Hledat skladbu, album, interpreta nebo cestu" value={q} onChange={e=>find(e.target.value)}/>
      {!duplicates&&<select aria-label="Seskupit podle" value={group} onChange={e=>by(e.target.value as typeof group)}>
        <option value="problems">Typ problému</option><option value="artist">Interpret</option><option value="album">Album</option></select>}</div>
    {!duplicates?<><h2>Kontrola po ručních úpravách · prvních 100 chyb</h2>
      {quality?.length===0&&<p>Bez zjištěných chyb.</p>}
      {Array.from(groups,([key,items])=><details key={key} open={groups.size<5}><summary>{key} ({items.length})</summary>
        {items.map(r=><p key={r.id}><button onClick={()=>edit(r.id)}>Studio · {r.title||r.path}</button> {r.artist} · {r.album} · {r.problems}<small>{r.path}</small></p>)}</details>)}
    </>:<>
    <h2>Shodné otisky</h2><p>Prvních 100 skupin, nejvýše 500 položek. Soubory zůstávají beze změny.</p>
    {rows?.length===0&&<p>Žádné shody v indexovaných souborech.</p>}
    <div className="data-wrap"><table className="data-grid"><thead><tr>{["Skladba","Interpret","Album","Vydání","Formát","DR"].map(h=><th key={h}>{h}</th>)}</tr></thead>
    <tbody>{rows?.filter(matches).map((r,i,visible)=><tr className={visible[i-1]?.digest!==r.digest?"new-group":""} key={r.path}>
      <td><details><summary>{r.title}</summary>{r.path}<button onClick={()=>edit(r.id)}>Studio</button></details>{r.since&&"Nedostupné"}</td><td>{r.artist}</td><td>{r.album}</td>
      <td>{[r.year,r.edition].filter(Boolean).join(" · ")||"—"}</td><td>{r.codec}</td><td>{r.dr||"—"}</td></tr>)}</tbody></table></div>
    </>}
  </section>;
}
