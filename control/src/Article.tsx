import {confirmAction} from "./confirm";
import {useEffect,useMemo,useState} from "react";
import {api} from "./api";
import {timedLines} from "./lyrics";

function excerpt(text:string){
  const end=text.slice(350).search(/[.!?](?=\s)/);
  return text.length<=420||end<0?text.length:351+end;
}
const kinds={track:"Skladba",artist:"Interpret",album:"Album",release:"Nosič"};
type Kind=keyof typeof kinds;
export const fields={track:["authors","performers","versions","lyrics","translation","line_map","history","meaning","date","genres","credits"],artist:["biography","origin","members","activity","discography","dates","genres","relationships","website","facts"],album:["history","date","credits","description","genres","producer","label","awards"],release:["history","date","label","producer","credits","country","catalogue","barcode","edition","remaster","mastering"]};
export const labels:Record<string,string>={styles:"Styly",line_map:"Řádky originálu pro překlad (např. 1,2,0,3 · 0 bez času)",translation:"Český překlad / LRC",photo:"Fotografie",dates:"Důležitá data",genres:"Žánry",relationships:"Vztahy",website:"Web",facts:"Zajímavosti",description:"Popis",awards:"Ocenění",country:"Země",catalogue:"Katalogové číslo",barcode:"Čárový kód",edition:"Edice",remaster:"Remaster",mastering:"Mastering",meaning:"Význam",listing:"Skladby",matched:"Propojení",authors:"Autoři",performers:"Účinkující",versions:"Verze",lyrics:"Text / LRC",biography:"Životopis",origin:"Původ",members:"Členové",activity:"Aktivita",discography:"Diskografie",history:"Historie",date:"Rok vydání",credits:"Spolupracovali",label:"Vydavatel",producer:"Producent",notes:"Osobní poznámky",external:"Externí ID",name:"Název",realname:"Jméno",mbid:"MusicBrainz ID"};
type Data=Record<string,string>;
type Hit={mbid:string;name:string;detail:string;credit?:string;year?:string;count?:number;alternative?:boolean};
type ExternalSource={provider:string;external_id:string;state:string;url?:string;retry?:number;data?:Record<string,string>};
type Result={stamp?:string;selected_fields?:{provider:string;external_id:string;field:string;value:string;updated:number}[];provenance?:Record<string,{url?:string;source:string;license?:string;fetched?:number;updated?:number;external_id?:string;modified?:boolean}>;musicbrainz?:boolean;cached_fields?:{provider:string;field:string;value:string;updated:number;expires:number}[];external_ids?:{provider:string;external_id:string;state:string}[];local?:{disc:number;track:number;title:string;year:string;album:string;album_artist:string}[];candidates:Hit[];credit?:{source:string;author?:string;license:string;link?:string;updated:number};automatic:boolean;rows:{language:string;updated:number;source:string;data:Data}[];lyrics?:{text:string;source:string}};
type Props={reading?:boolean;notesOnly?:boolean;manualOnly?:boolean;onSaved?:()=>void;onDirty?:(v:boolean)=>void;track:string;elapsed?:number;edit?:boolean;initialKind?:Kind;direct?:boolean;onMatched?:()=>void;reload?:number};
const shown=(key:string,value:string)=>key==="date"?value.slice(0,4):value;
export function Article(props:Props){
  const [kind,select]=useState<Kind>(props.initialKind||"track"),[open,toggle]=useState(false);
  if(props.direct)return <Page key={props.track+props.initialKind} {...props} kind={props.initialKind||"track"}/>;
  return <details onToggle={e=>toggle(e.currentTarget.open)} style={{overflowWrap:"anywhere"}}>
    <summary>Hudební encyklopedie a text</summary>
    {open&&<><select aria-label="Typ záznamu" value={kind} onChange={e=>select(e.target.value as Kind)}>
      {Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
      <Page key={props.track+kind} {...props} kind={kind}/></>}
  </details>;
}
function Page({reading,notesOnly,track,elapsed,edit,kind,onMatched,reload,manualOnly,onSaved,onDirty}:Props&{kind:Kind}){
  const url="/info/"+track+"/"+kind;
  const [result,set]=useState<Result>(),[msg,say]=useState(""),[lang,language]=useState("cs"),[data,draft]=useState<Data>({});
  const [mbid,id]=useState(""),[choice,preview]=useState<{data:Data;confirm:number}>(),[busy,wait]=useState(false);
  const local=(r?:Result,l=lang)=>{
    const row=r?.rows.find(x=>x.language===l&&x.source==="manual");
    const data:Data={};
    if(l==="und")for(const item of r?.selected_fields||[])data[item.field]=item.value;
    for(const source of [...(r?.rows||[])].reverse())if(source.language===l)
      for(const [k,v] of Object.entries(source.data))if(typeof v==="string")data[k]=v;
    return {data,updated:row?.updated||0};
  };
  useEffect(()=>{let active=true;api<Result>(url).then(r=>{if(active){set(r);list(r.candidates||[]);const preferred=notesOnly?"cs":r.rows.find(x=>x.language==="cs")?.language||r.rows.find(x=>x.language!=="und")?.language||(r.selected_fields?.length||r.rows.length?"und":"cs");
      language(preferred);draft(local(r,preferred).data);}}).catch(e=>say(e instanceof Error?e.message:String(e)));return ()=>{active=false;};},[url,reload]);
  const [variant,selectVariant]=useState("");
  const variants=[...new Set(result?.rows.map(r=>r.language).filter(l=>l!=="und"))];
  const merged=Object.assign({},...(result?.rows||[]).filter(r=>!variant||r.language==="und"||r.language===variant).reverse().map(r=>r.data)) as Data;
  const [remote,setRemote]=useState(""),[hits,list]=useState<Hit[]>([]),[external,setExternal]=useState<ExternalSource[]>([]);
  const [wikiHits,setWikiHits]=useState<{id:string;name:string;description:string;language:string}[]>([]);
  useEffect(()=>{
    if(!external.length)return;
    const timer=window.setTimeout(()=>setExternal([]),300000);
    return ()=>window.clearTimeout(timer);
  },[external]);
  useEffect(()=>{
    if(!result?.cached_fields?.length)return;
    const delay=Math.min(...result.cached_fields.map(f=>f.expires*1000))-Date.now();
    const timer=window.setTimeout(()=>set(old=>old?{...old,cached_fields:old.cached_fields?.filter(f=>f.expires*1000>Date.now())}:old),Math.max(1,delay+10));
    return ()=>window.clearTimeout(timer);
  },[result]);
  const text=merged.lyrics||result?.lyrics?.text||remote;
  const credit=result?.credit;
  async function load(action:"lyrics"|"search"|"enrich"|"external"|"discography"){
    wait(true);say("");
    try{
      if(action==="lyrics"){
        const r=await api<{text?:string;instrumental?:boolean}>(url+"/lyrics","POST");
        setRemote(r.text||"");if(r.instrumental)say("Instrumentální skladba.");
      }else if(action==="search"){
        preview(undefined);list([]);
        const r=await api<Hit[]>(url+"/search","POST");
        list(r);if(!r.length)say("Žádná shoda. Můžete zadat ID ručně.");
      }else if(action==="external"||action==="discography"){
        setExternal([]);
        const r=await api<{sources:ExternalSource[]}>(url+"/"+action,"POST");
        setExternal(r.sources);if(!r.sources.length)say("Chybí potvrzené ID podporovaného a zapnutého zdroje.");
      }else{
        const r=await api<{message:string}>(url+"/enrich","POST");
        set(await api<Result>(url));say(r.message);
      }
    }catch(e){say(e instanceof Error?e.message:String(e));}finally{wait(false);}
  }
  const lines=useMemo(()=>timedLines(text),[text]);
  const active=lines.filter(x=>x.time<=(elapsed??-1)).length-1;
  async function submit(match=false,selected=mbid){
    wait(true);say("");
    try{
      if(match){
        const r=await api<{data:Data;confirm:number}>(url+"/match","POST",{mbid:selected,confirm:selected===mbid?choice?.confirm||0:0});
        if(!choice||selected!==mbid){id(selected);preview(r);return;}
        preview(undefined);list([]);setExternal([]);
      }else {
        const previous=local(result);
        const changes=Object.fromEntries(Object.entries(data).filter(([k,v])=>previous.data[k]!==v&&(k!=="date"||v!==shown(k,previous.data[k]||""))));
        if(changes.date&&!/^[1-9][0-9]{3}$/.test(changes.date))throw Error("Zadejte čtyřmístný rok.");
        if("line_map" in changes||"translation" in changes){
          changes.line_map=data.line_map||"";changes.translation=data.translation||"";
        }
        await api(url,"PUT",{language:lang,data:result?.stamp?changes:data,revision:previous.updated,stamp:result?.stamp});
      }
      const fresh=await api<Result>(url);set(fresh);draft(local(fresh).data);say("Uloženo");if(match)onMatched?.();else{onDirty?.(false);onSaved?.();}
    }catch(e){say(e instanceof Error?e.message:String(e));preview(undefined);}finally{wait(false);}
  }
  const album=result?.local?.[0];
  const rank=(h:Hit)=>{
    const reasons=[];
    if(album&&["release","album"].includes(kind)){
      if(album.album.toLowerCase()===h.name.toLowerCase())reasons.push("název");
      if(h.credit&&album.album_artist?.toLowerCase()===h.credit.toLowerCase())reasons.push("interpret");
      if(h.year&&String(album.year)===h.year)reasons.push("rok");
      if(h.count===result?.local?.length)reasons.push("počet skladeb");
    }
    return reasons;
  };
  const manualForm=edit&&result&&<section className="manual-fields">
      <select aria-label="Jazyk" value={lang} disabled={busy} onChange={async e=>{const code=e.target.value;if(onDirty&&JSON.stringify(data)!==JSON.stringify(local(result)?.data||{})&&!await confirmAction("Zahodit neuložené údaje?"))return;onDirty?.(false);language(code);draft(local(result,code)?.data||{});}}>
        {[...new Set(["cs","und","en","de","fr","es","it","pl","sk","ja",...variants])].map(l=><option key={l} value={l}>{l==="und"?"Bez určení jazyka":l==="cs"?"Čeština":l==="en"?"English":l}</option>)}</select>
      {(notesOnly?["notes"]:[...fields[kind],...["name","realname","genres","styles","listing"].filter(k=>k in data&&!fields[kind].includes(k)),"external","notes"]).filter(k=>!["translation","line_map"].includes(k)||lang==="cs").map(k=>k==="date"&&(kind==="album"||kind==="release")?
        (data[k]?<p key={k}>Rok ze staršího článku · {shown(k,data[k])} (katalogový rok upravíte v údajích alba)</p>:null)
        :<label key={k} style={{display:"block"}}>{labels[k]}
        <textarea disabled={busy} style={{width:"100%"}} maxLength={k==="date"?4:undefined} value={shown(k,data[k]||"")} onChange={e=>{draft({...data,[k]:e.target.value});onDirty?.(true);}}/></label>)}
      <button disabled={busy} onClick={()=>submit()}>Uložit ruční údaje</button>
      <button disabled={busy} onClick={()=>{draft(local(result)?.data||{});onDirty?.(false);}}>Vrátit zápis</button></section>;
  const sources=result?.provenance&&Object.keys(result.provenance).length>0&&<details><summary>Zdroje údajů</summary>
      {Object.entries(result.provenance).map(([field,m])=><p key={field}>{labels[field.split(":")[1]]||field} ({field.split(":")[0]}) · {m.url?.startsWith("https://")?<a href={m.url} target="_blank" rel="noreferrer">{m.source}</a>:m.source}
        {m.external_id&&" · ID "+m.external_id}{m.modified&&" · ručně upraveno"}{m.license&&" · "+m.license}
        {(m.fetched||m.updated)? " · "+(m.fetched?"načteno ":"záznam ")+new Date((m.fetched||m.updated||0)*1000).toLocaleDateString("cs-CZ"):""}</p>)}</details>;
  if(manualOnly)return <div className="article">{manualForm}{sources}{msg&&<p role="status">{msg}</p>}</div>;
  return <div className="article" style={{paddingBlock:12}}>
    {variants.length>1&&<select aria-label="Jazyk článku" value={variant} onChange={e=>selectVariant(e.target.value)}>
      <option value="">Preferovat češtinu</option>{variants.map(l=><option key={l}>{l}</option>)}</select>}
    {kind==="artist"&&result&&<img key={credit?.updated||0} src={"/api/v1/info/"+track+"/photo/local?v="+(credit?.updated||0)} style={{maxWidth:"100%",maxHeight:180}} alt="" onError={e=>e.currentTarget.hidden=true}/>}
    {kind==="release"&&credit&&<img src={"/api/v1/tracks/"+track+"/artwork?v="+credit.updated} style={{maxWidth:"100%",maxHeight:180}} alt="Obal alba"/>}
    {Object.entries(merged).filter(([k,v])=>typeof v==="string"&&v.trim()&&(fields[kind].includes(k)||["name","styles","genres","realname"].includes(k))&&!["lyrics","translation","line_map","wiki","listing"].includes(k)&&(!reading||!["mbid","external","notes","matched"].includes(k))).map(([k,v])=>
      ["members","discography"].includes(k)?<details key={k}><summary>{labels[k]}</summary><p style={{whiteSpace:"pre-line"}}>{v}</p></details>:
      <section key={k}><b>{labels[k]||k}</b><p style={{whiteSpace:"pre-wrap"}}>{shown(k,v).slice(0,excerpt(v))}</p>
      {shown(k,v).length>excerpt(v)&&<details><summary>Číst dál</summary><p style={{whiteSpace:"pre-wrap"}}>{v.slice(excerpt(v))}</p></details>}</section>)}
    {result?.selected_fields?.filter(f=>!merged[f.field]&&f.field!=="listing").map(f=><section key={f.field}>
      <b>{labels[f.field]||f.field}</b><p style={{whiteSpace:"pre-wrap"}}>{shown(f.field,f.value)}</p>
      {!reading&&<small><a target="_blank" rel="noreferrer" href={f.provider==="iTunes"?"https://itunes.apple.com/lookup?id="+f.external_id:f.provider==="TheAudioDB"?"https://www.theaudiodb.com/"+(kind==="artist"?"artist":"album")+"/"+f.external_id:"https://www.discogs.com/"+(kind==="artist"?"artist":kind==="album"?"master":"release")+"/"+f.external_id}>{f.provider==="Discogs"?"Data provided by Discogs":f.provider}</a> · {new Date(f.updated*1000).toLocaleDateString("cs")}</small>}
    </section>)}
    {result?.cached_fields?.filter(f=>!merged[f.field]&&!result.selected_fields?.some(x=>x.field===f.field)&&f.expires>Date.now()/1000).map(f=><section key={f.provider+f.field}><b>{labels[f.field]||f.field}</b><p style={{whiteSpace:"pre-wrap"}}>{shown(f.field,f.value)}</p>{!reading&&<p className="muted">Discogs · {new Date(f.updated*1000).toLocaleString("cs")} · <a href={"https://www.discogs.com/"+(kind==="artist"?"artist":kind==="album"?"master":"release")+"/"+(result.external_ids?.find(x=>x.provider==="Discogs")?.external_id||"")} target="_blank" rel="noreferrer">Data provided by Discogs</a></p>}</section>)}
    {!reading&&result&&kind!=="track"&&(!!result.external_ids?.length||(kind==="artist"&&merged.mbid))&&<section>
      <b>Potvrzená externí ID</b>
      <p className="muted">{(result.external_ids||[]).map(x=>x.provider+" · "+x.external_id).join(" · ")}</p>
      {result.external_ids?.some(x=>x.provider!=="Wikidata")&&<button disabled={busy} onClick={()=>load("external")}>Načíst údaje podle potvrzených ID</button>}
      {kind==="artist"&&(merged.mbid||result.external_ids?.some(x=>["Discogs","TheAudioDB"].includes(x.provider)))&&
        <button disabled={busy} onClick={()=>load("discography")}>Externí diskografie · až 100 záznamů</button>}
      {external.map((source,i)=><div key={source.provider+source.external_id+i} className="external-preview">
        <h3>{source.provider} · {source.state==="ready"?"načteno":source.state}</h3>
        {source.data?.discography&&<p>Výběr ze zdroje může být neúplný. Alba se do knihovny nepřidají.</p>}
        {source.data&&Object.entries(source.data).map(([key,value])=><section key={key}>
          <b>{labels[key]||key}</b><p style={{whiteSpace:"pre-wrap"}}>{shown(key,value).slice(0,12000)}</p></section>)}
        {source.url&&<p className="muted"><a href={source.url} target="_blank" rel="noreferrer">{source.provider==="Discogs"?"Data provided by Discogs.":"Zdroj a úplný záznam u poskytovatele"}</a>
          {" · údaje se zobrazují nejvýše pět minut a nepřepisují ruční ani uložené údaje"}</p>}
      </div>)}
    </section>}
    {!reading&&result&&kind==="track"&&!text&&<><p className="muted">Na vyžádání odešle Core do LRCLIB název skladby, interpreta, album a délku. Text zůstane jen v otevřeném detailu.</p>
      <button disabled={busy} onClick={()=>load("lyrics")}>Vyhledat text v LRCLIB</button></>}
    {!reading&&text&&<><h3>Text · {merged.lyrics?"ručně":result?.lyrics?.source||"LRCLIB"}</h3>
      {lines.length&&elapsed!==undefined?<div aria-live="polite">{lines.slice(Math.max(active-1,0),active+3).map((line,i)=>
        <p key={i} className={line===lines[active]?"":"muted"}>{line===lines[active]?<strong>{line.text}</strong>:line.text}</p>)}</div>:
        <p style={{whiteSpace:"pre-wrap"}}>{lines.length?lines.map(x=>x.text).join("\n"):text}</p>}</>}
    {result&&!text&&!Object.keys(merged).some(k=>!["mbid","external","notes","matched"].includes(k))&&!result.selected_fields?.length&&!result.cached_fields?.length&&<p>Článek zatím není uložen. Použijte Získat údaje.</p>}
    {!reading&&sources}
    {!reading&&(credit||merged.wiki||!!result?.rows.length)&&<footer><details><summary>Zdroje a licence</summary>{credit&&<p className="muted"><a href={credit.source} target="_blank" rel="noreferrer">Externí obrázek</a> · {credit.author} {credit.link?<a href={credit.link} target="_blank" rel="noreferrer">{credit.license}</a>:credit.license} · zmenšeno do JPEG, místní obrázek má přednost</p>}
    {merged.wiki&&<p><a href={merged.wiki} target="_blank" rel="noreferrer">Wikipedia · autoři a historie článku</a> · zkrácený úvod · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a></p>}
    {!reading&&result?.rows.map(r=><p key={r.source+r.language} className="muted">{r.source==="manual"?"Ručně":r.source} · {r.language} · {new Date(r.updated*1000).toLocaleString("cs")}</p>)}
    </details></footer>}
    {edit&&result&&<>{manualForm}
      {(kind==="artist"||kind==="album")&&<details><summary>Nezávislé propojení Wikidata / Wikipedia</summary><button disabled={busy} onClick={async()=>{wait(true);try{setWikiHits(await api<typeof wikiHits>(url+"/wikidata-search","POST"));}catch(e){say(String(e));}finally{wait(false);}}}>Vyhledat kandidáty</button>{wikiHits.map(h=><p key={h.id}>{h.name} · {h.description} · <a href={"https://www.wikidata.org/wiki/"+h.id} target="_blank" rel="noreferrer">{h.id}</a> <button disabled={busy} onClick={async()=>{wait(true);try{const r=await api<{message:string}>(url+"/wikidata-confirm/"+h.id,"POST");set(await api<Result>(url));setWikiHits([]);say(r.message);}catch(e){say(String(e));}finally{wait(false);}}}>Potvrdit identitu</button></p>)}</details>}
      {((merged.mbid&&(result.musicbrainz||kind==="release"))||result.external_ids?.some(x=>x.provider==="Wikidata"))&&kind!=="track"&&<button disabled={busy} onClick={()=>load("enrich")}>
        {kind==="release"?"Získat obal z Cover Art Archive":kind==="artist"?"Načíst životopis a fotografii z Wikimedia":"Načíst historii alba z Wikipedie"}</button>}
      {result.musicbrainz&&<details open={hits.length>0||undefined}><summary>Propojit s MusicBrainz</summary>
      <p>Vyhledání odešle název a interpreta. Náhled podle ID uložíte až potvrzením.</p>
      <button disabled={busy} onClick={()=>load("search")}>Vyhledat podle knihovny</button>
      {!!hits.length&&<div className="data-wrap"><table className="data-grid"><thead><tr><th>Výsledek</th><th>Údaje</th><th>Shoda</th></tr></thead><tbody>
      {[...hits].sort((a,b)=>rank(b).length-rank(a).length).map(h=><tr key={h.mbid}><td><button disabled={busy||choice?.data.mbid===h.mbid} onClick={()=>submit(true,h.mbid)}>{h.name}</button></td>
        <td>{h.detail||h.mbid}{h.alternative&&" · zkrácený dotaz"}</td><td>{rank(h).join(", ")||"—"}</td></tr>)}</tbody></table></div>}
      <input placeholder="MusicBrainz UUID" disabled={busy} value={mbid} onChange={e=>{id(e.target.value.trim());preview(undefined);}}/>
      {choice&&Object.entries(choice.data).filter(([k])=>k!=="listing").map(([k,v])=><p key={k}>{labels[k]} · {shown(k,v)}</p>)}
      {choice&&<>{choice.data.listing&&<div className="compare"><section><b>Místní skladby</b>{result?.local?.map((t,i)=><p key={i}>{t.disc?t.disc+".":""}{t.track||"—"} {t.title}</p>)}</section>
        <section><b>MusicBrainz</b>{choice.data.listing.split("\n").map((v,i)=><p key={i}>{v}</p>)}</section></div>}
        <button disabled={busy} onClick={async()=>{wait(true);try{
          await api(url+"/match","DELETE",{mbid,confirm:choice.confirm});preview(undefined);id("");say("Náhled zamítnut");
        }catch(e){say(e instanceof Error?e.message:String(e));}finally{wait(false);}}}>Zamítnout náhled</button></>}
      <button disabled={busy||!mbid} onClick={()=>submit(true)}>{choice?"Potvrdit shodu":"Načíst náhled"}</button></details>}</>}
    <p role="status">{busy?"Načítám…":msg}</p>
  </div>;
}
