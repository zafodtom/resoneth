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
      <button disabled={busy||(!reset&&!value.trim()&&["title","artist","album","album_artist"].includes(field))} onClick={()=>submit()}>{preview?"Potvrdit změny":"Náhled"}</button></div>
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

export type Finding={id:string;title:string;artist:string;album:string;path:string;release_id:string;pos:number;
  field:string;reason:string;severity:number;track:number;disc:number;codec:string;dr:string;bits:number;sample_rate:number;
  year:string;edition:string;size:number;duration:number;genre:string;since?:number};
type Group={digest:string;stamp:string;status:string;reason:string;items:Finding[]};
type Page<T>={total:number;items:T[]};
const levels=["Všechny závažnosti","Chyba","Varování","Doporučení"];
const states:Record<string,string>={pending:"K posouzení",accepted:"Ponecháno",changed:"Změněné",all:"Vše"};
const defaults=()=>({q:"",severity:"0",offset:0,index:0,status:"pending",anchor:""});
const saved=[defaults(),defaults()];
export function rememberFinding(items:Finding[],index:number,offset=saved[0].offset){
  const r=items[index];
  if(r.field!=="duplicate")saved[0]={...saved[0],offset,index,anchor:"finding-"+r.id+r.field};
  return {items,index};
}
export function adjacent(r:Finding,step:number){
  const {q,severity}=saved[0];
  const pivot=JSON.stringify([r.severity,r.field,r.album,r.release_id,r.pos]);
  return "/manage/review?"+new URLSearchParams({step:String(step),q,severity,pivot,limit:"25"});
}
export function Management({duplicates,edit,swap}:{duplicates:boolean;edit:(rows:Finding[],index:number)=>void;swap:()=>void}){
  const key=Number(duplicates);
  const [filter,set]=useState(saved[key]),[msg,say]=useState(""),[revision,refresh]=useState(0);
  const [checked,mark]=useState<string[]>([]),[busy,wait]=useState(false);
  const [issues,show]=useState<Page<Finding>>(),[groups,list]=useState<Page<Group>>();
  const [stats,count]=useState<{editions:number;multi:number;missing:number}>();
  const {offset,q,severity,status}=filter;
  const change=(patch:Partial<typeof filter>)=>{
    saved[key]={...filter,offset:0,anchor:"",...patch};set(saved[key]);mark([]);
  };
  useEffect(()=>{
    let live=true;
    api<typeof stats>("/manage/coverage").then(x=>{if(live)count(x);}).catch(e=>{if(live)say(String(e));});
    return ()=>{live=false;};
  },[revision]);
  useEffect(()=>{
    let live=true;
    show(undefined);list(undefined);say("");
    const id=setTimeout(async()=>{
      try{
        const params=new URLSearchParams({q,offset:String(offset),limit:"25",severity,status});
        const data=await api<Page<Finding>|Page<Group>>("/manage/"+(duplicates?"groups":"review")+"?"+params);
        if(!live)return;
        if(!data.items.length&&offset){change({offset:offset-25});return;}
        if(duplicates)list(data as Page<Group>);else show(data as Page<Finding>);
      }catch(e){if(live)say(String(e));}
    },180);
    return ()=>{live=false;clearTimeout(id);};
  },[q,offset,severity,status,revision,duplicates]);
  useEffect(()=>{
    if(!filter.anchor||!(issues||groups))return;
    const fallback=issues?.items[Math.min(filter.index,issues.items.length-1)];
    (document.getElementById(filter.anchor)||(fallback&&document.getElementById("finding-"+fallback.id+fallback.field)))?.scrollIntoView({block:"center"});
  },[issues,groups]);
  async function act(path:string,body?:object){
    wait(true);
    try{await api(path,body?"PUT":"POST",body);mark([]);refresh(v=>v+1);}
    catch(e){say(String(e));}finally{wait(false);}
  }
  const decide=(items:Group[],accept:boolean)=>act("/manage/groups",{accept,groups:Object.fromEntries(items.map(g=>[g.digest,g.stamp]))});
  const total=(groups||issues)?.total;
  const selected=groups?.items.filter(g=>checked.includes(g.digest))||[];
  const open=(rows:Finding[],i:number,anchor:string)=>{if(duplicates)saved[key].anchor=anchor;else rememberFinding(rows,i);edit(rows,i);};
  return <section className="panel studio-panel review">
    <div className="s-tools"><h2>{duplicates?"Shodné otisky":"Kontrola knihovny"}</h2>
      <button onClick={swap}>{duplicates?"Zkontrolovat knihovnu":"Prověřit duplicity"}</button></div>
    {stats&&<p>Vydání · {stats.editions}  /  Jeden disk · {stats.editions-stats.multi}  /  Více disků · {stats.multi}  /  Bez obalu · {stats.missing}</p>}
    <div className="s-tools"><input type="search" maxLength={200} placeholder="Hledat skladbu, album, interpreta nebo cestu" value={q} onChange={e=>change({q:e.target.value})}/>
      {duplicates?<select value={status} aria-label="Stav rozhodnutí" onChange={e=>change({status:e.target.value})}>
        {Object.entries(states).map(([v,n])=><option key={v} value={v}>{n}</option>)}</select>:
      <select value={severity} aria-label="Závažnost" onChange={e=>change({severity:e.target.value})}>
        {levels.map((n,i)=><option key={n} value={i}>{n}</option>)}</select>}
      <button disabled={!offset} onClick={()=>change({offset:offset-25})}>Předchozí</button>
      <span>{total===undefined?"Načítám…":q?"Odpovídá filtru: "+total:total?(offset+1)+"–"+Math.min(offset+25,total)+" / "+total:"Bez nálezů"}</span>
      <button disabled={!total||offset+25>=total} onClick={()=>change({offset:offset+25})}>Další</button>
    </div>
    {msg&&<p role="alert">{msg}</p>}
    {issues?.items.map((r,i)=>{
      const prev=issues.items[i-1],anchor="finding-"+r.id+r.field;
      const value=({collision:r.track,gap:r.track,track:r.track,disc:r.disc,genre:r.genre,album:r.album,title:r.title,artist:r.artist,duration:r.duration} as Record<string,unknown>)[r.field];
      return <div key={anchor} id={anchor}>
        {(prev?.field!==r.field||prev?.release_id!==r.release_id)&&<h3>{levels[r.severity]} · {r.reason} <small>{r.album} · {r.artist} · {r.release_id?.slice(0,8)}</small></h3>}
        <button onClick={()=>open(issues.items,i,anchor)}>Studio · {r.title||r.path}</button> <span>Hodnota · {String(value||"—")}</span>
        {r.field==="duration"&&<button disabled={busy} onClick={()=>act("/manage/technical/"+r.id)}>Načíst technické údaje</button>}
        <small>{r.path}</small>
      </div>;
    })}
    {groups&&<><p>Shodný otisk může patřit více vydáním. Rozhodnutí lze vrátit. Soubory zůstávají beze změny.</p>
      <div className="s-tools"><button onClick={()=>mark(groups.items.map(g=>g.digest))}>Vybrat stránku</button>
        <button disabled={busy||!selected.length} onClick={()=>decide(selected,true)}>Ponechat vybrané ({selected.length})</button>
        <button disabled={busy||!selected.length} onClick={()=>decide(selected,false)}>Vrátit vybrané ke kontrole</button></div>
      {groups.items.map(g=><article key={g.digest} id={g.stamp}>
        <h3><input type="checkbox" aria-label="Vybrat skupinu" checked={checked.includes(g.digest)} onChange={e=>mark(e.target.checked?[...checked,g.digest]:checked.filter(d=>d!==g.digest))}/>
          {g.reason} · {states[g.status]} · {g.items.length}×</h3>
        {g.items.map((r,i)=><div key={r.id}>
          <button onClick={()=>open(g.items.map(x=>({...x,field:"duplicate",reason:g.reason})),i,g.stamp)}>{r.title}</button> {r.artist} · {r.album} · {r.year} {r.edition}
          <small>{r.codec} · {r.bits||"—"} bit · {r.sample_rate||"—"} Hz · DR {r.dr||"—"} · {Math.round(r.size/1024)} KiB · {r.path} {r.since?"(nedostupné)":""}</small>
        </div>)}
        <button disabled={busy} onClick={()=>decide([g],g.status!=="accepted")}>{g.status==="accepted"?"Vrátit ke kontrole":"V pořádku – ponechat"}</button>
      </article>)}</>}
  </section>;
}
