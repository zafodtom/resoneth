import {useEffect,useRef,useState} from "react";
import {api,clock,type Track} from "./api";
import {Article} from "./Article";
import {Editor} from "./Management";
import {Icon} from "./Icon";
import "./workspace.css";

const roots={artists:"Interpreti",albums:"Alba",releases:"Vydání",tracks:"Skladby",compilations:"Kompilace",genres:"Žánry"};
type Root=keyof typeof roots;
type Kind="artist"|"album"|"release"|"genre";
type Row={id:string;name:string;artist?:string;album?:string;cover?:string;covers?:string;duration:number;n?:number;editions?:number;
  default_release?:string;year?:string;edition?:string;track?:number;disc?:number;genre?:string;codec?:string;dr?:string;album_dr?:string;sub?:string};
type Item=Row&{kind:Kind};
type Place={root:Root;path:Item[];q:string;letter:string;offset:number;sort:string;desc:boolean;focus:string};
type Page={items:Row[];total:number};
type Props={overview:{artists:number;albums:number;releases:number;tracks:number}|null;index:string;revision:number;update:()=>void;
  leave:(to:"home"|"jobs"|"discovery"|"manage"|"genres"|"history"|"playlists"|"system")=>void};
const start=(root:Root,path:Item[]=[]):Place=>({root,path,q:"",letter:"",offset:0,sort:"",desc:false,focus:""});
const limit=50;
const count=(n:number)=>n.toLocaleString("cs-CZ");
const title=(r:Row)=>[r.year,r.edition].filter(Boolean).join(" · ")||r.name;
const names={artist:"Interpret",album:"Album",release:"Vydání",genre:"Žánr"};
function useRead<T>(url:string,revision:number){
  const key=url+"|"+revision;
  const [result,set]=useState<{key:string;value?:T;error?:string}>();
  useEffect(()=>{
    let live=true;
    if(url)api<T>(url).then(value=>{if(live)set({key,value});}).catch(e=>{if(live)set({key,error:String(e)});});
    return ()=>{live=false;};
  },[key]);
  return result?.key===key?result:{key};
}
function Art({src}:{src?:string}){
  return <span className="ws-art"><Icon name="wave"/>{src&&<img key={src} loading="lazy" src={src} alt="" onError={e=>e.currentTarget.hidden=true}/>}</span>;
}
const artwork=(r:Row)=>{const id=r.cover||r.covers?.split(",")[0];return id?"/api/v1/tracks/"+encodeURIComponent(id)+"/artwork":undefined;};
const fields={title:"Název",artist:"Interpret",album:"Album",album_artist:"Interpret alba",genre:"Žánr",disc:"Disk",track:"Číslo skladby"};
type Field=keyof typeof fields;
type Detail=Track&{size:number;year?:string;issues?:string};
function TrackForm({row,done,dirty}:{row:Detail;done:()=>void;dirty:(v:boolean)=>void}){
  const [changes,change]=useState<Partial<Record<Field,string>>>({});
  const [busy,wait]=useState(false),[error,say]=useState("");
  const original=(k:Field)=>String(row[k]??"");
  async function save(){
    wait(true);say("");
    try{
      const body={ids:[row.id],changes};
      const preview=await api<{token:string;rows:{before:Record<Field,unknown>}[]}>("/manage/edit","POST",body);
      const keys=Object.keys(changes) as Field[];
      if(keys.some(k=>String(preview.rows[0].before[k]??"")!==original(k)))throw Error("Údaje se změnily. Obnovte výběr.");
      if(keys.some(k=>["album","artist","album_artist"].includes(k))&&!window.confirm("Změna může přesunout skladbu k jinému albu nebo interpretovi. Pokračovat?"))return;
      await api("/manage/edit","POST",{...body,confirm:preview.token});
      dirty(false);done();
    }catch(e){say(String(e));}finally{wait(false);}
  }
  return <form onSubmit={e=>{e.preventDefault();void save();}}>
    <h3>Základní metadata</h3>
    {(Object.keys(fields) as Field[]).map(k=><label key={k}>{fields[k]}<input maxLength={300} disabled={busy} value={changes[k]??original(k)}
      onChange={e=>{const next={...changes,[k]:e.target.value};if(next[k]===original(k))delete next[k];change(next);dirty(!!Object.keys(next).length);}}/></label>)}
    {(Object.keys(changes) as Field[]).map(k=><p key={k}>{fields[k]} · {original(k)||"—"} → <b>{changes[k]||"—"}</b></p>)}
    {error&&<p role="alert">{error}</p>}
    <div className="ws-bar"><button className="ws-primary" disabled={busy||!Object.keys(changes).length}>Uložit změny</button>
      <button type="button" disabled={busy} onClick={()=>{change({});dirty(false);say("");}}>Vrátit úpravy</button></div>
    <h3>Technické údaje</h3>
    <dl>{Object.entries({"Formát":row.codec,"Délka":clock(row.duration),"Rozlišení":row.bits&&row.bits+" bit","Vzorkování":row.sample_rate&&row.sample_rate/1000+" kHz",
      "Kanály":row.channels,"DR":row.dr,"Velikost":row.size&&(row.size/1048576).toFixed(1)+" MB"}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v||"—"}</dd></div>)}</dl>
    {row.issues&&<p>{row.issues}</p>}
  </form>;
}

export function Workspace({overview,index,revision,update,leave}:Props){
  const [here,set]=useState(()=>start("artists"));
  const [past,back]=useState<Place[]>([]),[future,forward]=useState<Place[]>([]);
  const [picked,pick]=useState<string[]>([]),[tab,show]=useState("list"),[notice,say]=useState("");
  const [query,search]=useState(""),[narrow,panel]=useState(false);
  const dirty=useRef(false);
  const [detailVersion,renew]=useState(0);
  useEffect(()=>{
    function before(e:BeforeUnloadEvent){if(dirty.current){e.preventDefault();e.returnValue=true;}}
    function protect(e:MouseEvent){
      if(dirty.current&&(e.target as Element)?.closest?.(".top a")&&!allow()){e.preventDefault();e.stopPropagation();}
    }
    window.addEventListener("beforeunload",before);
    document.addEventListener("click",protect,true);
    return ()=>{window.removeEventListener("beforeunload",before);document.removeEventListener("click",protect,true);};
  },[]);
  const {root,path,offset,focus,letter}=here;
  const current=path.at(-1),kind=current?.kind;
  const view=kind==="artist"||kind==="genre"?"albums":kind==="album"||kind==="release"?"tracks":root==="compilations"?"albums":root;
  const tracks=view==="tracks";
  const sort=here.sort||(tracks&&current?"disc":"name");
  const params=new URLSearchParams({view,sort,desc:String(here.desc),q:here.q,letter,offset:String(offset),limit:String(limit)});
  if(root==="compilations")params.set("compilation","true");
  for(const entry of path){
    if(entry.kind==="genre"){params.set("genre",entry.name);params.set("sub",entry.sub||"");}
    else if(entry.kind==="album"&&kind==="album")params.set("release",entry.default_release!);
    else if(entry.kind!=="artist"||kind==="artist")params.set(entry.kind,entry.id);
  }
  if(tab==="editions"){params.set("view","releases");params.delete("release");params.set("album",current?.id||"");params.set("sort","name");}
  const page=useRead<Page>(view==="genres"?"":"/studio/catalog?"+params,revision);
  const genres=useRead<{main:string;sub:string;n:number}[]>(view==="genres"?"/studio/genre-tree":"",revision);
  const genreRows=genres.value?.map(g=>({id:JSON.stringify([g.main,g.sub]),name:g.main,sub:g.sub,n:g.n,duration:0}))
    .filter(g=>(g.name+" "+g.sub).toLowerCase().includes(here.q.toLowerCase()));
  const data:Page|undefined=genreRows?{items:genreRows.slice(offset,offset+limit),total:genreRows.length}:page.value;
  const rows=data?.items||[];
  const tableTracks=tracks&&tab!=="editions";
  const detail=useRead<Detail>(focus?"/studio/tracks/"+encodeURIComponent(focus):"",detailVersion);
  const resolved=useRead<{track:string}>(current&&kind!=="genre"?"/info/resolve?"+new URLSearchParams({kind:current.kind,value:current.id}):"",revision);
  const track=resolved.value?.track;
  const artist=useRead<{rows:{data:Record<string,string>}[]}>(kind==="artist"&&track?"/info/"+track+"/artist":"",revision);
  const bio=Object.assign({},...(artist.value?.rows||[]).slice().reverse().map(x=>x.data)) as Record<string,string>;
  function allow(){if(dirty.current&&!window.confirm("Zahodit neuložené úpravy skladby?"))return false;dirty.current=false;return true;}
  function move(next:Place,mode:"back"|"forward"|"new"="new"){
    if(!allow())return;
    renew(n=>n+1);back(mode==="back"?past.slice(0,-1):[...past.slice(-49),here]);
    forward(mode==="back"?[...future,here]:mode==="forward"?future.slice(0,-1):[]);
    set(next);search(next.q);pick([]);show("list");say("");panel(false);
  }
  function filter(change:Partial<Place>){
    if(!allow()){search(here.q);return;}
    set({...here,offset:0,focus:"",...change});pick([]);say("");
  }
  useEffect(()=>{
    if(query===here.q)return;
    const timer=setTimeout(()=>filter({q:query}),300);
    return ()=>clearTimeout(timer);
  },[query,here]);
  function selectTab(next:string){
    if(tab===next)return;
    if(!allow())return;
    show(next);pick([]);search("");set({...here,focus:"",q:"",letter:"",offset:0,sort:"",desc:false});
  }
  function open(row:Row){
    if(tableTracks){if(row.id===focus)return;if(allow()){set({...here,focus:row.id});pick([]);say("");}return;}
    const type:Kind=tab==="editions"||view==="releases"?"release":view==="artists"?"artist":view==="genres"?"genre":"album";
    move(start(root,[...path,{...row,kind:type}]));
  }
  function saved(){renew(n=>n+1);pick([]);say("Uloženo v Core");update();}
  const display=(r:Row)=>tab==="editions"||view==="releases"?title(r):r.sub?r.name+" / "+r.sub:r.name;
  const changeSort=(field:string,label:string)=>view==="genres"||tab==="editions"?label:<button onClick={()=>filter({sort:field,desc:sort===field&&!here.desc})}>{label} {sort===field?(here.desc?"↓":"↑"):""}</button>;
  const error=page.error||detail.error||genres.error||resolved.error||artist.error;
  const listing=tab==="list"||tab==="editions";
  const navigate=(dest:Parameters<Props["leave"]>[0])=>{if(allow())leave(dest);};
  return <section className="ws" aria-label="Editor knihovny">
    <div className="ws-bar ws-mainbar">
      <button onClick={()=>navigate("home")}><Icon name="left"/>Přehled</button>
      <strong>Studio <span> / Editor knihovny</span></strong>
      <button onClick={()=>navigate("discovery")}>Externí služby</button>
      <button onClick={()=>navigate("manage")}>Kontrola knihovny</button>
      <button onClick={()=>navigate("playlists")}>Playlisty</button>
      <button onClick={()=>navigate("history")}>Historie</button>
      <button onClick={()=>navigate("system")}>Systém</button>
    </div>
    <aside className="ws-tree" aria-label="Strom knihovny">
      <button className="ws-mobile" onClick={()=>panel(!narrow)}>{narrow?"Skrýt strom":"Procházet knihovnu"}</button>
      <div className={narrow?"":"ws-collapse"}>
        {listing&&<><input aria-label="Hledat v aktuální větvi" type="search" maxLength={200} placeholder="Hledat ve větvi…" value={query} onChange={e=>search(e.target.value)}/>
          {view!=="genres"&&<div className="ws-letters">{"#ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").map(c=><button key={c} aria-pressed={letter===c} onClick={()=>filter({letter:letter===c?"":c})}>{c}</button>)}</div>}</>}
        {(Object.keys(roots) as Root[]).map(k=><div key={k}>
          <button className="ws-node" aria-expanded={root===k} onClick={()=>move(start(k))}><Icon name={root===k?"down":"right"}/>{roots[k]}<small>{overview&&k!=="genres"&&k!=="compilations"?count(overview[k]):""}</small></button>
          {root===k&&<div className="ws-branch">{path.map((r,i)=><button key={r.kind+r.id} onClick={()=>move(start(root,path.slice(0,i+1)))}>⌄ {r.kind==="release"?title(r):r.name}</button>)}
            {listing&&rows.map(r=><button key={"item"+r.id} aria-current={focus===r.id?"true":undefined} onClick={()=>open(r)}>{tableTracks?"♪ ":"› "}{display(r)}</button>)}
          </div>}
        </div>)}
      </div>
    </aside>
    <div className="ws-center">
      <div className="ws-bar ws-crumb"><button aria-label="Zpět v editoru" disabled={!past.length} onClick={()=>move(past.at(-1)!,"back")}><Icon name="left"/></button>
        <button aria-label="Vpřed v editoru" disabled={!future.length} onClick={()=>move(future.at(-1)!,"forward")}><Icon name="right"/></button>
        <button onClick={()=>move(start(root))}>{roots[root]}</button>
        {path.map((r,i)=><button key={r.kind} onClick={()=>move(start(root,path.slice(0,i+1)))}>› {r.kind==="release"?title(r):r.name}</button>)}</div>
      {current&&<div className="ws-hero">
        <Art src={kind==="artist"&&track?"/api/v1/info/"+track+"/photo/local":artwork(current)}/>
        <div><small>{names[current.kind]}</small><h1>{current.name}</h1>
          {kind==="artist"?<><p>{[bio.origin,bio.activity].filter(Boolean).join(" · ")}</p><p className="ws-bio">{bio.biography}</p></>:<p>{[current.artist,current.year,current.edition].filter(Boolean).join(" · ")}</p>}
          <span>{current.n} skladeb {current.duration>0&&" · "+clock(current.duration)}</span>
        </div></div>}
      <div className="ws-bar ws-tabs">
        <button aria-pressed={tab==="list"} onClick={()=>selectTab("list")}>{kind==="artist"?"Diskografie":roots[view]}</button>
        {kind==="album"&&<button aria-pressed={tab==="editions"} onClick={()=>selectTab("editions")}>Vydání ({current?.editions})</button>}
        {current&&kind!=="genre"&&<>
          <button aria-pressed={tab==="meta"} onClick={()=>selectTab("meta")}>Metadata a poznámky</button>
          <button aria-pressed={tab==="article"} onClick={()=>selectTab("article")}>Encyklopedie</button>
        </>}
        {(kind==="album"||kind==="release")&&<button aria-pressed={tab==="art"} onClick={()=>selectTab("art")}>Obaly a média</button>}
        {kind==="genre"&&<button onClick={()=>navigate("genres")}>Spravovat žánry</button>}
      </div>
      {error&&<p role="alert">{error}</p>}
      {listing?<>{data&&<div className="ws-bar ws-count">
        <span>Celkem {count(data.total)}</span>
        {tableTracks&&<button disabled={!picked.length} onClick={()=>pick([])}>Zrušit výběr ({picked.length})</button>}
        <button aria-label="Předchozí stránka" disabled={!offset} onClick={()=>filter({offset:offset-limit})}>‹</button>
        <button aria-label="Další stránka" disabled={offset+limit>=data.total} onClick={()=>filter({offset:offset+limit})}>›</button>
      </div>}
      <div className="ws-scroll" key={params.toString()}>
        {!data&&!error&&<p>Načítám…</p>}{data&&!rows.length&&<p>Žádné položky.</p>}
        {!!rows.length&&<table><thead><tr>{tableTracks&&<th>{changeSort("disc","#")}</th>}
          <th>{changeSort("name","Název")}</th>{view!=="genres"&&view!=="artists"&&<th>{changeSort("artist","Interpret")}</th>}
          <th>{tableTracks?changeSort("duration","Délka"):changeSort("count","Skladby")}</th>
          {view!=="genres"&&<th>{tableTracks?changeSort("codec","Formát"):changeSort("duration","Délka")}</th>}
          {tableTracks&&<th>{changeSort("dr","DR")}</th>}</tr></thead>
          <tbody>{rows.map(r=><tr key={r.id} onClick={()=>open(r)} aria-selected={focus===r.id||picked.includes(r.id)}>
            {tableTracks&&<td><input aria-label={"Vybrat "+r.name} type="checkbox" checked={picked.includes(r.id)} onClick={e=>e.stopPropagation()} onChange={e=>{
              if(!allow())return;set({...here,focus:""});pick(e.target.checked?[...picked,r.id]:picked.filter(id=>id!==r.id));
            }}/> {r.track||"—"}</td>}
            <td><button className="ws-name">{!tableTracks&&view!=="genres"&&<Art src={artwork(r)}/>}{display(r)}</button></td>
            {view!=="genres"&&view!=="artists"&&<td>{r.artist}</td>}
            <td>{tableTracks?clock(r.duration):r.n}</td>{view!=="genres"&&<td>{tableTracks?r.codec:clock(r.duration)}</td>}
            {tableTracks&&<td>{r.dr||"—"}</td>}</tr>)}</tbody></table>}
      </div></>:track&&current&&current.kind!=="genre"&&<div className="ws-scroll ws-body">
        {tab==="article"||tab==="meta"?<Article key={track+current.kind+tab} track={track} initialKind={current.kind} direct edit
          manualOnly={tab==="meta"} onDirty={v=>dirty.current=v} onSaved={saved} onMatched={update}/>:<Editor ids={[track]} edition artworkOnly done={saved}/>}
      </div>}
    </div>
    <div className="ws-inspector" aria-label="Inspektor">
      {picked.length?<><h2>Výběr · {picked.length}</h2><Editor key={JSON.stringify(picked)} ids={picked} expanded done={saved}/></>:focus?<>
        <h2>{detail.value?.title||"Skladba"}</h2>
        {detail.value&&<TrackForm key={focus+":"+detailVersion} row={detail.value} dirty={v=>dirty.current=v} done={saved}/>}
        <Article track={focus} key={focus} edit/>
      </>:<><h2>{current?.name||roots[root]}</h2>{kind==="artist"&&<><h3>Základní informace</h3><dl><div><dt>Země</dt><dd>{bio.origin||"—"}</dd></div><div><dt>Aktivní</dt><dd>{bio.activity||"—"}</dd></div></dl></>}<h3>V knihovně</h3>
        <dl><div><dt>{listing?roots[tab==="editions"?"releases":view]:roots[view]}</dt><dd>{data?.total??"—"}</dd></div>
        {current&&<><div><dt>Skladby</dt><dd>{current.n}</dd></div><div><dt>Délka</dt><dd>{clock(current.duration)}</dd></div></>}</dl>
        <h3>Rychlé operace</h3>
        {current&&kind!=="genre"&&<button onClick={()=>selectTab("article")}>Údaje a externí zdroje</button>}
        {current&&kind!=="genre"&&<button onClick={()=>selectTab("meta")}>Upravit metadata</button>}
        <button onClick={()=>navigate("discovery")}>Identifikace vydání</button>
        <button onClick={()=>navigate("jobs")}>Indexace knihovny</button>
        <p>{tracks?"Kliknutím na skladbu otevřete její metadata. Zaškrtnutím vyberete skladby pro společnou úpravu.":"Vyberte položku v tabulce nebo ve stromu."}</p></>}
    </div>
    <div className="ws-bar ws-status"><strong role="status">{notice||index}</strong>{overview&&<span>{count(overview.tracks)} skladeb · {count(overview.albums)} alb · {count(overview.artists)} interpretů · {count(overview.releases)} vydání</span>}</div>
  </section>;
}
