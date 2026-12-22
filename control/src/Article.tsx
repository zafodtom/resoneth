import {useEffect,useMemo,useState} from "react";
import {api} from "./api";
import {timedLines} from "./lyrics";

const kinds={track:"Skladba",artist:"Interpret",album:"Album",release:"Vydání"};
type Kind=keyof typeof kinds;
const fields={track:["authors","performers","versions","lyrics"],artist:["biography","origin","members","activity","discography"],album:["history","date","credits"],release:["history","date","label","producer","credits"]};
const labels:Record<string,string>={matched:"Propojení",authors:"Autoři",performers:"Účinkující",versions:"Verze",lyrics:"Text / LRC",biography:"Životopis",origin:"Původ",members:"Členové",activity:"Aktivita",discography:"Diskografie",history:"Historie",date:"Datum",credits:"Spolupracovali",label:"Vydavatel",producer:"Producent",notes:"Osobní poznámky",external:"Externí ID",name:"Název",mbid:"MusicBrainz ID"};
type Data=Record<string,string>;
type Hit={mbid:string;name:string;detail:string};
type Result={candidates:Hit[];credit?:{source:string;author?:string;license:string;link?:string;updated:number};automatic:boolean;rows:{language:string;updated:number;source:string;data:Data}[];lyrics?:{text:string;source:string}};
type Props={track:string;elapsed?:number;edit?:boolean;initialKind?:Kind};
export function Article(props:Props){
  const [kind,select]=useState<Kind>(props.initialKind||"track"),[open,toggle]=useState(false);
  return <details onToggle={e=>toggle(e.currentTarget.open)} style={{overflowWrap:"anywhere"}}>
    <summary>Hudební encyklopedie a text</summary>
    {open&&<><select aria-label="Typ záznamu" value={kind} onChange={e=>select(e.target.value as Kind)}>
      {Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
      <Page key={props.track+kind} {...props} kind={kind}/></>}
  </details>;
}
function Page({track,elapsed,edit,kind}:Props&{kind:Kind}){
  const url="/info/"+track+"/"+kind;
  const [result,set]=useState<Result>(),[msg,say]=useState(""),[lang,language]=useState("cs"),[data,draft]=useState<Data>({});
  const [mbid,id]=useState(""),[choice,preview]=useState<{data:Data;confirm:number}>(),[busy,wait]=useState(false);
  const local=(r?:Result,l=lang)=>r?.rows.find(x=>x.language===l&&x.source==="manual");
  useEffect(()=>{let active=true;api<Result>(url).then(r=>{if(active){set(r);list(r.candidates||[]);draft(local(r)?.data||{});}}).catch(e=>say(String(e)));return ()=>{active=false;};},[url]);
  const merged=Object.assign({},...(result?.rows||[]).slice().reverse().map(r=>r.data)) as Data;
  const [remote,setRemote]=useState(""),[hits,list]=useState<Hit[]>([]);
  const text=merged.lyrics||result?.lyrics?.text||remote;
  const credit=result?.credit;
  async function load(action:"lyrics"|"search"|"enrich"){
    wait(true);say("");
    try{
      if(action==="lyrics"){
        const r=await api<{text?:string;instrumental?:boolean}>(url+"/lyrics","POST");
        setRemote(r.text||"");if(r.instrumental)say("Instrumentální skladba.");
      }else if(action==="search"){
        preview(undefined);list([]);
        const r=await api<Hit[]>(url+"/search","POST");
        list(r);if(!r.length)say("Žádná shoda. Můžete zadat ID ručně.");
      }else{
        const r=await api<{message:string}>(url+"/enrich","POST");
        set(await api<Result>(url));say(r.message);
      }
    }catch(e){say(String(e));}finally{wait(false);}
  }
  const lines=useMemo(()=>timedLines(text),[text]);
  const active=lines.filter(x=>x.time<=(elapsed??-1)).length-1;
  async function submit(match=false,selected=mbid){
    wait(true);say("");
    try{
      if(match){
        const r=await api<{data:Data;confirm:number}>(url+"/match","POST",{mbid:selected,confirm:selected===mbid?choice?.confirm||0:0});
        if(!choice||selected!==mbid){id(selected);preview(r);return;}
        preview(undefined);list([]);
      }else await api(url,"PUT",{language:lang,data,revision:local(result)?.updated||0});
      set(await api<Result>(url));say("Uloženo");
    }catch(e){say(String(e));preview(undefined);}finally{wait(false);}
  }
  return <div style={{paddingBlock:12}}>
    {kind==="artist"&&result&&<img key={credit?.updated||0} src={"/api/v1/info/"+track+"/photo/local?v="+(credit?.updated||0)} style={{maxWidth:"100%",maxHeight:180}} alt="" onError={e=>e.currentTarget.hidden=true}/>}
    {kind==="release"&&credit&&<img src={"/api/v1/tracks/"+track+"/artwork?v="+credit.updated} style={{maxWidth:"100%",maxHeight:180}} alt="Obal vydání"/>}
    {credit&&<p className="muted"><a href={credit.source} target="_blank" rel="noreferrer">Externí obrázek</a> · {credit.author} {credit.link?<a href={credit.link} target="_blank" rel="noreferrer">{credit.license}</a>:credit.license} · zmenšeno do JPEG, místní obrázek má přednost</p>}
    {merged.wiki&&<p><a href={merged.wiki} target="_blank" rel="noreferrer">Wikipedia · autoři a historie článku</a> · zkrácený úvod · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a></p>}
    {result?.rows.map(r=><p key={r.source+r.language} className="muted">{r.source==="manual"?"Ručně":r.source} · {r.language} · {new Date(r.updated*1000).toLocaleString("cs")}</p>)}
    {Object.entries(merged).filter(([k])=>k!=="lyrics"&&k!=="wiki").map(([k,v])=><p key={k} style={{whiteSpace:"pre-wrap"}}><b>{labels[k]}</b> · {v}</p>)}
    {result&&kind==="track"&&!text&&<><p className="muted">Na vyžádání odešle Core do LRCLIB název skladby, interpreta, album a délku. Text zůstane jen v otevřeném detailu.</p>
      <button disabled={busy} onClick={()=>load("lyrics")}>Vyhledat text v LRCLIB</button></>}
    {text&&<><h3>Text · {merged.lyrics?"ručně":result?.lyrics?.source||"LRCLIB"}</h3>
      {lines.length&&elapsed!==undefined?<div aria-live="polite">{lines.slice(Math.max(active-1,0),active+3).map((line,i)=>
        <p key={i} className={line===lines[active]?"":"muted"}>{line===lines[active]?<strong>{line.text}</strong>:line.text}</p>)}</div>:
        <p style={{whiteSpace:"pre-wrap"}}>{text}</p>}</>}
    {result&&!text&&!Object.keys(merged).length&&<p>Zatím bez údajů.</p>}
    {edit&&result&&<><details><summary>Ruční údaje a poznámky</summary>
      <select aria-label="Jazyk" value={lang} disabled={busy} onChange={e=>{language(e.target.value);draft(local(result,e.target.value)?.data||{});}}>
        <option value="cs">Čeština</option><option value="en">English</option></select>
      {[...fields[kind],"external","notes"].map(k=><label key={k} style={{display:"block"}}>{labels[k]}
        <textarea disabled={busy} style={{width:"100%"}} value={data[k]||""} onChange={e=>draft({...data,[k]:e.target.value})}/></label>)}
      <button disabled={busy} onClick={()=>submit()}>Uložit ruční údaje</button></details>
      {merged.mbid&&kind!=="track"&&<button disabled={busy} onClick={()=>load("enrich")}>
        {kind==="release"?"Získat obal z Cover Art Archive":kind==="artist"?"Načíst životopis a fotografii z Wikimedia":"Načíst historii alba z Wikipedie"}</button>}
      <details><summary>Propojit s MusicBrainz</summary>
      <p>Vyhledání odešle název a interpreta. Náhled podle ID uložíte až potvrzením.</p>
      <button disabled={busy} onClick={()=>load("search")}>Vyhledat podle knihovny</button>
      {hits.map(h=><p key={h.mbid}><button disabled={busy||choice?.data.mbid===h.mbid} onClick={()=>submit(true,h.mbid)}>{h.name} · {h.detail||h.mbid}</button></p>)}
      {merged.mbid&&<label style={{display:"block"}}><input type="checkbox" checked={result.automatic} disabled={busy}
        onChange={async e=>{const enabled=e.target.checked;wait(true);try{await api(url+"/refresh","PUT",{enabled});set({...result,automatic:enabled});}catch(e){say(String(e));}finally{wait(false);}}}/>
        Při otevření automaticky obnovit potvrzené údaje starší než 30 dní</label>}
      <input placeholder="MusicBrainz UUID" disabled={busy} value={mbid} onChange={e=>{id(e.target.value.trim());preview(undefined);}}/>
      {choice&&Object.entries(choice.data).map(([k,v])=><p key={k}>{labels[k]} · {v}</p>)}
      <button disabled={busy||!mbid} onClick={()=>submit(true)}>{choice?"Potvrdit shodu":"Načíst náhled"}</button></details></>}
    <p role="status">{busy?"Načítám…":msg}</p>
  </div>;
}
