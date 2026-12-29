import {DynamicRange} from "./DynamicRange";
import {CatalogSort} from "./CatalogSort";
import {readView,saveView,updateRoute,pushView} from "./context";
import {tracks as trackCount,decimal,albumTime,disks} from "./format";
import {confirmGenres} from "./confirm";
import {confirmAction} from "./confirm";
import type {Context} from "./Studio";
import {Fragment,useEffect,useRef,useState} from "react";
import {api,clock,type Track} from "./api";
import {SourceDialog} from "./SourcePanel";
import {Article} from "./Article";
import {Editor,adjacent,rememberFinding,type Finding} from "./Management";
import {DiscJoin} from "./DiscJoin";
import {Icon} from "./Icon";
import "./workspace.css";

const roots={artists:"Interpreti",albums:"Alba",tracks:"Skladby",genres:"Žánry"};
type Root=keyof typeof roots;
type Kind="artist"|"album"|"release"|"genre";
type Row={artist_key?:string;identity_hint?:string;since?:number;albums?:number;album_type?:string;folder?:string;discs?:number;medium?:string;catalog_number?:string;label?:string;compilation?:number;bits?:number;sample_rate?:number;id:string;name:string;artist?:string;album?:string;cover?:string;covers?:string;duration:number;n?:number;editions?:number;
  default_release?:string;year?:string;edition?:string;track?:number;disc?:number;genre?:string;codec?:string;dr?:string;album_dr?:string;sub?:string};
type Item=Row&{kind:Kind};
type Place={scope?:Scope;root:Root;path:Item[];q:string;letter:string;offset:number;sort:string;desc:boolean;focus:string};
type Page={items:Row[];total:number};
type Props={rowActions:(row:Row)=>React.ReactNode;bulkActions:(ids:string[])=>React.ReactNode;reviewAt:(review:NonNullable<Context["review"]>)=>void;backToChecks:()=>void;entry?:Context;overview:{artists:number;albums:number;tracks:number}|null;index:string;revision:number;update:()=>void;
  leave:(to:"home"|"manage"|"genres"|"tracks"|"ingest")=>void};
const start=(root:Root,path:Item[]=[]):Place=>({root,path,q:"",letter:"",offset:0,sort:"",desc:false,focus:""});
const limit=50;
const count=(n:number)=>n.toLocaleString("cs-CZ");
const title=(r:Row)=>[r.year?.slice(0,4),r.edition||r.folder?.split("/").at(-1),r.codec,r.discs?disks(r.discs):""].filter(Boolean).join(" · ")||r.name;
const names={artist:"Interpret",album:"Album",release:"Nosič",genre:"Žánr",year:"Rok vydání"};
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
const fields={year:"Rok vydání",title:"Název",artist:"Interpret",album:"Album",album_artist:"Interpret alba",genre:"Žánr",disc:"Disk",track:"Číslo skladby",composer:"Skladatel",lyricist:"Textař",conductor:"Dirigent",orchestra:"Orchestr",soloist:"Sólista",producer:"Producent"};
type Field=keyof typeof fields;
type Detail=Track&{artist_key?:string;artist_name?:string;album_id:string;release_id:string;edition?:string;cover_source?:string;roles?:{role:string;person:string;name:string}[];composer?:string;lyricist?:string;conductor?:string;orchestra?:string;soloist?:string;producer?:string;size:number;year?:string;issues?:string};
function Profile({id,dirty}:{id:string;dirty:(v:boolean)=>void}){
  const [active,show]=useState(false);
  return active?<Article track={"person-"+id} direct initialKind="artist" edit manualOnly onDirty={dirty}/>:<button onClick={()=>show(true)}>Společný profil osoby</button>;
}
function TrackForm({row,done,dirty,highlight}:{highlight?:string;row:Detail;done:()=>void;dirty:(v:boolean)=>void}){
  const [changes,change]=useState<Partial<Record<Field,string>>>({});
  const [busy,wait]=useState(false),[error,say]=useState("");
  const original=(k:Field)=>k==="year"?String(row.year||"").slice(0,4):(k==="track"||k==="disc")&&!row[k]?"":String(row[k]??"");
  async function save(){
    wait(true);say("");
    try{
      const body={ids:[row.id],changes};
      const preview=await api<{token:string;rows:{before:Record<Field,unknown>}[]}>("/manage/edit","POST",body);
      if(!await confirmGenres(preview))return;
      const keys=Object.keys(changes) as Field[];
      if(keys.some(k=>String(preview.rows[0].before[k]??"")!==String(row[k]??"")))throw Error("Údaje se změnily. Obnovte výběr.");
      if(keys.some(k=>["album","artist","album_artist"].includes(k))&&!await confirmAction("Změna může přesunout skladbu k jinému albu nebo interpretovi. Pokračovat?"))return;
      await api("/manage/edit","POST",{...body,confirm:preview.token});
      dirty(false);done();
    }catch(e){say(String(e));}finally{wait(false);}
  }
  return <form onSubmit={e=>{e.preventDefault();void save();}}>
    <h3>Základní metadata</h3>
    {(Object.keys(fields) as Field[]).map(k=><label className={highlight===k?"finding":""} key={k}>{fields[k]}<input list={k==="genre"?"studio-genres":undefined} maxLength={k==="year"?4:300} disabled={busy} value={changes[k]??original(k)}
      onChange={e=>{const next={...changes,[k]:e.target.value};if(next[k]===original(k))delete next[k];change(next);dirty(!!Object.keys(next).length);}}/></label>)}
    {(Object.keys(changes) as Field[]).map(k=><p key={k}>{fields[k]} · {original(k)||"—"} → <b>{changes[k]||"—"}</b></p>)}
    {error&&<p role="alert">{error}</p>}
    <div className="ws-bar"><button className="ws-primary" disabled={busy||!Object.keys(changes).length}>Uložit změny</button>
      <button type="button" disabled={busy} onClick={()=>{change({});dirty(false);say("");}}>Vrátit úpravy</button></div>
    <h3>Technické údaje</h3>
    <dl>{Object.entries({"Formát":row.codec,"Délka":clock(row.duration),"Rozlišení":row.bits&&row.bits+" bit","Vzorkování":row.sample_rate&&row.sample_rate/1000+" kHz",
      "Kanály":row.channels,"DR":row.dr,"Původ DR":row.dr_source==="tag"?"Tag":row.dr_source?"Měření Resoneth":"—","Velikost":row.size&&decimal(row.size/1048576)+" MiB"}).map(([k,v])=><div key={k} className={highlight==="duration"&&k==="Délka"?"finding":""}><dt>{k}</dt><dd>{v||"—"}</dd></div>)}</dl>
    <small>Zdroj obalu · {row.cover_source||"nezjištěn"}</small>
    {row.issues&&<p>{row.issues}</p>}
  </form>;
}

type AlbumChanges=Partial<Record<"album"|"album_artist"|"genre"|"year",string>>;
function AlbumForm({album,summary,close,dirty,saved}:{album:Row;summary:Row;close:()=>void;dirty:(dirty:boolean)=>void;saved:(c:AlbumChanges)=>void}){
  const [changes,set]=useState<AlbumChanges>({}),[error,say]=useState(""),[busy,wait]=useState(false);
  const fields={album:album.name,album_artist:album.artist||"",genre:summary.genre||"",year:summary.year?.slice(0,4)||""};
  async function save(){
    wait(true);say("");
    try{
      const items:Row[]=[];
      const query="/studio/catalog?view=tracks&limit=100&album="+encodeURIComponent(album.id);
      for(let offset=0;offset<(summary.n||0);offset+=100){
        const result=await api<Page>(query+"&offset="+offset);
        if(result.total!==summary.n)throw Error("Obsah alba se změnil. Znovu otevřete album.");
        items.push(...result.items);
      }
      const body={ids:items.map(x=>x.id),changes,album_scope:album.id};
      const preview=await api<{token:string;rows:{before:Record<string,string>}[]}>("/manage/edit","POST",body);
      if(!await confirmGenres(preview))return;
      const lines=Object.entries(changes).map(([field,value])=>{
        const values=new Set(preview.rows.map(r=>r.before[field]));
        return ({album:"Album",album_artist:"Interpret alba",genre:"Žánr",year:"Rok vydání"} as Record<string,string>)[field]+" · "+
          (values.size>1?"různé hodnoty":Array.from(values)[0]||"—")+" → "+value;
      });
      if(!await confirmAction("Změnit celé album ("+items.length+" skladeb)?\n"+lines.join("\n")))return;
      await api("/manage/edit","POST",{...body,confirm:preview.token});
      saved(changes);
    }catch(e){say(String(e));}finally{wait(false);}
  }
  return <form onSubmit={e=>{e.preventDefault();void save();}}>
    <h2>Upravit album</h2><p>Celé album · {summary.n} skladeb</p>
    {(["album","album_artist","genre","year"] as const).map(field=><label key={field}>
      {{album:"Název",album_artist:"Interpret alba",genre:"Žánr",year:"Rok vydání"}[field]}
      <input list={field==="genre"?"studio-genres":undefined} maxLength={field==="year"?4:300} disabled={busy} value={changes[field]??fields[field]}
        placeholder={field==="genre"?"Různé nebo prázdné":""} onChange={e=>{
          const next={...changes,[field]:e.target.value};
          if(next[field]===fields[field])delete next[field];
          set(next);dirty(!!Object.keys(next).length);
        }}/></label>)}
    {error&&<p role="alert">{error}</p>}
    <div className="ws-bar"><button className="ws-primary" disabled={busy||!Object.keys(changes).length}>Uložit album</button>
    <button type="button" disabled={busy} onClick={close}>Zrušit</button></div>
  </form>;
}

let lastPlace:Place|undefined;
const positions=new Map<string,number>();

function TreePages({url,revision,render,selected}:{url:string;revision:number;render:(row:Row,index:number)=>React.ReactNode;selected?:Row}){
  const [offset,next]=useState(0);
  const [items,set]=useState<Row[]>([]);
  const loaded=useRef(0);
  const marker=useRef<HTMLSpanElement>(null);
  const page=useRead<Page>(url+"&limit="+limit+"&offset="+offset,revision);
  useEffect(()=>{next(0);},[revision]);
  useEffect(()=>{
    if(!page.value)return;
    const batch=page.value;
    if(offset===0)loaded.current=Math.min(loaded.current,batch.total);
    set(old=>[...new Map([...old.slice(0,offset),...batch.items,...old.slice(offset+limit,batch.total)].map(r=>[r.id,r])).values()]);
    if(offset+batch.items.length<loaded.current&&batch.items.length){next(offset+batch.items.length);return;}
    loaded.current=offset+batch.items.length;
    if(!marker.current||!batch.items.length||offset+batch.items.length>=batch.total)return;
    const observer=new IntersectionObserver(entries=>{
      if(entries.some(e=>e.isIntersecting))next(offset+batch.items.length);
    },{rootMargin:"120px"});
    observer.observe(marker.current);
    return ()=>observer.disconnect();
  },[page.value,offset]);
  return <>{selected&&!items.some(r=>r.id===selected.id)&&render(selected,0)}
    {items.map(render)}
    {page.error&&<p role="alert">{page.error}</p>}
    <span ref={marker} style={{display:"block",height:1}}/></>;
}

type Scope={genre?:string;sub?:string;year?:string};
function ArtistBranch({artist,scope,path,revision,move,children}:{
  children?:React.ReactNode;artist:Row;scope:Scope;path:Item[];revision:number;move:(place:Place)=>void
}){
  const [expanded,toggle]=useState(path[0]?.id===artist.id);
  const active=path[0]?.kind==="artist"&&path[0]?.id===artist.id;
  useEffect(()=>{if(active)toggle(true);},[active]);
  const target:Item={...artist,kind:"artist"};
  const open=(items:Item[])=>move({...start("artists",items),scope});
  const params=new URLSearchParams({view:"albums",artist:artist.id,...scope});
  return <div className="branch-node">
    <div><button aria-expanded={expanded} aria-label={(expanded?"Sbalit ":"Rozbalit ")+artist.name} onClick={()=>toggle(!expanded)}>{expanded?"⌄":"›"}</button>
      <button aria-current={path.at(-1)?.id===artist.id} onClick={()=>{toggle(true);open([target]);}}>{artist.name}{artist.identity_hint&&<small> · {artist.identity_hint}</small>}</button></div>
    {expanded&&<section><TreePages url={"/studio/catalog?"+params} revision={revision} selected={path[0]?.id===artist.id&&path[1]?.kind==="album"?path[1]:undefined}
      render={r=><Fragment key={r.id}><button aria-expanded={active&&path[1]?.id===r.id} aria-current={active&&path[1]?.id===r.id} onClick={()=>open([target,{...r,kind:"album"}])}>{r.name}</button>{active&&path[1]?.id===r.id&&children}</Fragment>}/></section>}
  </div>;
}
export function Workspace({rowActions,bulkActions,entry,overview,index,revision,update,leave,reviewAt,backToChecks}:Props){
  const review=entry?.review;
  const issue=review?.items[review.index];
  const [here,set]=useState<Place>(()=>{
    if(issue||entry?.kind==="track")return {...start("tracks"),focus:issue?.id||entry!.track};
    if(entry?.row){
      if(entry.kind==="artist")return start("artists",[{...entry.row,kind:"artist"}]);
      const row=entry.row;
      return start("artists",[{id:row.artist_key||row.artist||"",name:row.artist||"",kind:"artist",duration:0},{...row,kind:"album",default_release:row.id}]);
    }
    return history.state?.place||lastPlace||readView("place",start("artists"));
  });
  useEffect(()=>{
    if(!entry||entry.kind!=="track")return;
    let live=true;
    async function resolve(){
      try{
        const t=await api<Detail>("/studio/tracks/"+encodeURIComponent(entry!.track));
        const artist=t.artist_name||t.album_artist||t.artist;
        const path:Item[]=[{id:t.artist_key||artist,name:artist,kind:"artist",duration:0},{id:t.album_id,name:t.album,artist,kind:"album",default_release:t.release_id,duration:0}];
        let offset=0;
        for(;;){
          const p=await api<Page>("/studio/catalog?"+new URLSearchParams({view:"tracks",release:t.release_id,sort:"disc",limit:String(limit),offset:String(offset)}));
          if(!live)return;
          if(p.items.some(r=>r.id===t.id)||offset+limit>=p.total)break;
          offset+=limit;
        }
        if(live&&!dirty.current&&!articleDirty.current)set(old=>old.root==="tracks"&&old.focus===t.id?{...start("artists",path),focus:t.id,offset}:old);
      }catch(e){if(live)say("Kontext skladby nelze načíst: "+String(e));}
    }
    void resolve();return ()=>{live=false;};
  },[entry?.track,entry?.kind]);
  const [past,back]=useState<Place[]>([]),[future,forward]=useState<Place[]>([]);
  const [picked,pick]=useState<string[]>([]),[tab,show]=useState<string>(entry?"list":history.state?.wsTab||readView("wsTab","list")),[notice,say]=useState("");
  const [query,search]=useState(here.q),[narrow,panel]=useState(false);
  const [renaming,rename]=useState(false);
  const [request,fetchData]=useState(0),[articleVersion,refreshArticle]=useState(0);

  const [treeSearch,setTreeSearch]=useState({q:"",letter:""});
  const [person,setPerson]=useState<{track:string;name:string}>();
  const [explicitRelease,chooseRelease]=useState("");
  const dirty=useRef(false),articleDirty=useRef(false),catalogChanged=useRef(false);
  function closeSources(){
    fetchData(0);
    if(catalogChanged.current){catalogChanged.current=false;renew(n=>n+1);update();}
  }
  const scroll=useRef<HTMLDivElement>(null);
  const [pane,setPane]=useState("center");
  useEffect(()=>{
    if(review)return;
    lastPlace=here;
    saveView("place",here);saveView("wsTab",tab);
    updateRoute("place",here,{track:here.focus});
    updateRoute("wsTab",tab);
  },[here,review,tab]);
  useEffect(()=>{
    const guard=(e:Event)=>{if(!allow())e.preventDefault();};
    window.addEventListener("resoneth-leave",guard);
    return()=>window.removeEventListener("resoneth-leave",guard);
  },[]);
  const [detailVersion,renew]=useState(0);
  const [stepping,waitStep]=useState(false);
  const mounted=useRef(false);
  useEffect(()=>{mounted.current=true;return ()=>{mounted.current=false;};},[]);
  async function step(delta:number){
    if(!issue||!review||!allow())return;
    const index=review.index+delta;
    if(issue.field==="duplicate"||(review.items[index]&&!detailVersion)){
      reviewAt(rememberFinding(review.items,index));return;
    }
    waitStep(true);
    try{
      const data=await api<{items:Finding[];index:number;offset:number}>(adjacent(issue,delta));
      if(!mounted.current||!allow())return;
      if(!data.items[data.index]){say(delta>0?"Poslední nález":"První nález");return;}
      reviewAt(rememberFinding(data.items,data.index,data.offset));
    }catch(e){if(mounted.current)say(String(e));}finally{if(mounted.current)waitStep(false);}
  }
  const repaired=useRead<{total:number}>(issue&&issue.field!=="duplicate"?"/manage/review?"+new URLSearchParams({track:issue.id,field:issue.field}):"",revision+detailVersion);
  useEffect(()=>{
    function before(e:BeforeUnloadEvent){if(dirty.current||articleDirty.current){e.preventDefault();e.returnValue=true;}}
    function protect(e:MouseEvent){
      if((dirty.current||articleDirty.current)&&(e.target as Element)?.closest?.(".top a,.global-find")&&!allow()){e.preventDefault();e.stopPropagation();}
    }
    window.addEventListener("beforeunload",before);
    document.addEventListener("click",protect,true);
    return ()=>{window.removeEventListener("beforeunload",before);document.removeEventListener("click",protect,true);};
  },[]);
  const {root,path,offset,focus,letter}=here;
  const current=path.at(-1),kind=current?.kind;
  const [branch,expand]=useState("artists"),[group,setGroup]=useState<Scope>({});
  const treeFilter={...treeSearch,...group};
  const years=useRead<{year:string}[]>(branch==="years"?"/studio/years":"",revision);
  const nodes=useRead<{main:string;sub:string}[]>("/studio/genre-tree",revision);
  const groups:Scope[]=branch==="years"?years.value||[]:(nodes.value||[]).map(g=>({genre:g.main,sub:g.sub}));
  const releaseId=kind==="release"?current?.id:current?.default_release;
  const edition=useRead<Page>(releaseId&&(kind==="album"||kind==="release")?"/studio/catalog?view=albums&album="+encodeURIComponent(releaseId):"",revision).value?.items[0];
  const discs=useRead<{disc:number;n:number;seconds:number}[]>(releaseId?"/studio/discs/"+releaseId:"",revision).value;
  const header=edition||current;
  const view=kind==="artist"||kind==="genre"?"albums":kind==="album"||kind==="release"?"tracks":root;
  const tracks=view==="tracks";
  const sort=here.sort||(tracks&&current?"disc":"name");
  const params=new URLSearchParams({view,sort,desc:String(here.desc),q:here.q,letter,offset:String(offset),limit:String(limit)});
  if(kind==="artist"&&here.scope)for(const [k,v] of Object.entries(here.scope))params.set(k,v);
  for(const entry of path){
    if(entry.kind==="genre"&&!tracks){params.set("genre",entry.name);params.set("sub",entry.sub||"");}
    else if(entry.kind==="album"&&kind==="album")params.set("release",entry.default_release!);
    else if(entry.kind!=="genre"&&(entry.kind!=="artist"||kind==="artist"))params.set(entry.kind,entry.id);
  }
  const page=useRead<Page>(view==="genres"?"":"/studio/catalog?"+params,revision);
  const genres=useRead<{main:string;sub:string;n:number}[]>(view==="genres"?"/studio/genre-tree":"",revision);
  const genreRows=genres.value?.map(g=>({id:JSON.stringify([g.main,g.sub]),name:g.main,sub:g.sub,n:g.n,duration:0}))
    .filter(g=>(g.name+" "+g.sub).toLowerCase().includes(here.q.toLowerCase()));
  const data:Page|undefined=genreRows?{items:genreRows.slice(offset,offset+limit),total:genreRows.length}:page.value;
  const rows=data?.items||[];
  const tableTracks=tracks&&tab!=="editions";
  const artists=<TreePages key={JSON.stringify(treeFilter)} url={"/studio/catalog?"+new URLSearchParams({view:"artists",...treeFilter})}
    revision={revision} selected={path[0]?.kind==="artist"?path[0]:undefined} render={r=><ArtistBranch key={r.id} artist={r} scope={group} path={path} revision={revision} move={move}>
      {tableTracks&&<section aria-label="Skladby alba">{rows.map((row,i)=><Fragment key={row.id}>
        {sort==="disc"&&row.disc!==rows[i-1]?.disc&&<small>{row.disc?"CD "+row.disc:"Bez čísla disku"}</small>}
        <button aria-current={focus===row.id?"page":undefined} onClick={()=>open(row)}>{row.track||"—"} · {row.name}</button>
      </Fragment>)}
      {offset>0&&<button onClick={()=>filter({offset:offset-limit})}>Předchozí skladby</button>}
      {offset+limit<(data?.total||0)&&<button onClick={()=>filter({offset:offset+limit})}>Další skladby</button>}</section>}
    </ArtistBranch>}/>;

  const detail=useRead<Detail>(focus?"/studio/tracks/"+encodeURIComponent(focus):"",detailVersion);
  const resolved=useRead<{track:string;release_id?:string}>(current&&kind!=="genre"?"/info/resolve?"+new URLSearchParams({kind:current.kind,value:current.id}):"",revision);
  const track=resolved.value?.track;
  const activeRelease=useRead<{track:string}>(releaseId&&(kind==="album"||kind==="release")?"/info/resolve?kind=release&value="+encodeURIComponent(releaseId):"",revision).value?.track;
  const scrollKey=JSON.stringify([root,path.map(x=>x.id),offset,here.q,letter,sort,here.desc,tab]);
  useEffect(()=>{if(data&&scroll.current)scroll.current.scrollTop=positions.get(scrollKey)||0;},[scrollKey,data]);
  useEffect(()=>{
    if(!focus||!data?.items.some(r=>r.id===focus))return;
    document.querySelector('.ws-tree [aria-current="page"]')?.scrollIntoView({block:"nearest"});
    scroll.current?.querySelector('tr[aria-selected="true"]')?.scrollIntoView({block:"nearest"});
  },[focus,scrollKey,data]);
  const artist=useRead<{selected_fields?:{field:string;value:string}[];rows:{data:Record<string,string>}[]}>(kind==="artist"&&track?"/info/"+track+"/artist":"",revision+articleVersion);
  const bio=Object.assign(Object.fromEntries((artist.value?.selected_fields||[]).map(f=>[f.field,f.value])),...(artist.value?.rows||[]).slice().reverse().map(x=>x.data)) as Record<string,string>;
  function allow(){
    if(!dirty.current&&!articleDirty.current)return true;
    say("Nejprve uložte nebo vraťte rozpracované úpravy.");
    return false;
  }
  function move(next:Place,mode:"back"|"forward"|"new"="new"){
    if(!allow())return;
    if(mode==="new")pushView();setPane("center");
    renew(n=>n+1);back(mode==="back"?past.slice(0,-1):[...past.slice(-49),here]);
    forward(mode==="back"?[...future,here]:mode==="forward"?future.slice(0,-1):[]);
    rename(false);fetchData(0);chooseRelease("");set(next);search(next.q);pick([]);show("list");say("");panel(false);
  }
  function filter(change:Partial<Place>){
    if(!allow()){search(here.q);return;}
    rename(false);set({...here,offset:0,focus:"",...change});if(!("offset" in change))pick([]);say("");
  }
  useEffect(()=>{
    if(query===here.q)return;
    const timer=setTimeout(()=>filter({q:query}),300);
    return ()=>clearTimeout(timer);
  },[query,here]);
  function selectTab(next:string){
    if(tab===next)return;
    if(!allow())return;
    rename(false);show(next);
    if(next==="editions"||tab==="editions"){search("");set({...here,q:"",letter:"",offset:0,sort:"",desc:false});}
  }
  function getData(specific=false){
    if(dirty.current||articleDirty.current){say("Nejprve uložte nebo zrušte úpravy.");return;}
    chooseRelease(specific?"release":"");fetchData(n=>n+1);
  }
  function editAlbum(){
    if(!allow())return;
    set({...here,focus:""});pick([]);show("list");rename(true);
  }
  function open(row:Row,pageOffset=offset){
    if(renaming){if(!allow())return;rename(false);}
    if(tableTracks){if(row.id===focus&&tab==="list")return;if(allow()){pushView();show("list");set({...here,offset:pageOffset,focus:row.id});pick([]);say("");}return;}
    const type:Kind=tab==="editions"?"release":view==="artists"?"artist":view==="genres"?"genre":"album";
    move({...start(root,[...path,{...row,kind:type}]),scope:here.scope});
  }
  function saved(){fetchData(0);renew(n=>n+1);pick([]);say("Uloženo v Core");update();}
  const display=(r:Row)=>tab==="editions"?title(r):r.sub?r.name+" / "+r.sub:r.name;
  const changeSort=(field:string,label:string)=>view==="genres"||tab==="editions"?label:<CatalogSort field={field} label={label} sort={sort} desc={here.desc} change={(sort,desc)=>filter({sort,desc})}/>;
  const error=page.error||detail.error||genres.error||resolved.error||artist.error;
  const listing=tab==="list"||tab==="editions";
  async function genreEdit(row:Row,value:string){
    const genre=value.trim();
    if(genre===row.genre)return;
    if(dirty.current||articleDirty.current){say("Nejdříve uložte nebo zrušte rozpracované úpravy.");return;}
    try{
      const body={ids:[row.id],changes:{genre}};
      const preview=await api<{token:string;rows:{before:{genre:string}}[]}>("/manage/edit","POST",body);
      if(!await confirmGenres(preview))return;
      if((preview.rows[0].before.genre||"")!==(row.genre||""))throw Error("Žánr se mezitím změnil. Obnovte seznam.");
      await api("/manage/edit","POST",{...body,confirm:preview.token});saved();
    }catch(e){say(String(e));}
  }
  const navigate=(dest:Parameters<Props["leave"]>[0])=>{if(allow())leave(dest);};
  return <section className="ws" data-pane={pane} aria-label="Editor knihovny">
    <div className="ws-bar ws-mainbar">
      <div className="ws-panes">{Object.entries({tree:"Strom",center:"Katalog",inspector:"Detail"}).map(([v,label])=><button key={v} aria-pressed={pane===v} onClick={()=>{setPane(v);panel(v==="tree");}}>{label}</button>)}</div>
      {review&&issue&&<>
        <button onClick={()=>{if(allow())backToChecks();}}>Zpět ke kontrole</button>
        {[-1,1].map(delta=><button key={delta} disabled={stepping||(issue.field==="duplicate"&&!review.items[review.index+delta])} onClick={()=>void step(delta)}>{delta<0?"Předchozí":"Další"} nález</button>)}
      </>}
      <button onClick={()=>navigate("home")}><Icon name="left"/>Přehled</button>
      <button onClick={()=>move(start("tracks"))}>Všechny skladby</button>

      <strong>Studio <span> / Editor knihovny</span></strong>
      <input type="search" placeholder="Filtrovat tabulku…" aria-label="Filtrovat tabulku" value={query} onChange={e=>search(e.target.value)}/>
      <datalist id="studio-genres">{(nodes.value||[]).map(g=><option key={g.main+"/"+g.sub} value={g.sub||g.main}/>)}</datalist>
    </div>
    <aside className="ws-tree" aria-label="Strom knihovny">
      <button className="ws-mobile" onClick={()=>panel(!narrow)}>{narrow?"Skrýt strom":"Procházet knihovnu"}</button>
      <div className={narrow?"":"ws-collapse"}>
        <div className="tree-filter"><input aria-label="Hledat interprety podle katalogu" type="search" maxLength={200} placeholder="Hledat ve stromu…" value={treeSearch.q} onChange={e=>setTreeSearch({...treeSearch,q:e.target.value})}/>
          <div className="ws-letters">{"#ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").map(c=><button key={c} aria-pressed={treeSearch.letter===c} onClick={()=>setTreeSearch({...treeSearch,letter:treeSearch.letter===c?"":c})}>{c}</button>)}</div></div>
        {Object.entries({artists:"Interpreti",genres:"Žánry",years:"Rok vydání"}).map(([k,label])=><div key={k}>
          <button className="ws-node" aria-expanded={branch===k} onClick={()=>{expand(branch===k?"":k);setGroup({});}}><Icon name={branch===k?"down":"right"}/>{label}</button>
          {branch===k&&<div className="ws-branch">{k==="artists"?artists:groups.map(g=>{
            const active=JSON.stringify(group)===JSON.stringify(g);
            return <div key={JSON.stringify(g)}><button aria-expanded={active} onClick={()=>setGroup(active?{}:g)}>{active?"⌄":"›"} {g.year==="?"?"Neznámý rok":g.year||[g.genre,g.sub].filter(Boolean).join(" / ")}</button>{active&&artists}</div>;
          })}</div>}
        </div>)}
      </div>
    </aside>
    <div className="ws-center">
      <div className="ws-bar ws-crumb"><button aria-label="Zpět v editoru" disabled={!past.length} onClick={()=>move(past.at(-1)!,"back")}><Icon name="left"/></button>
        <button aria-label="Vpřed v editoru" disabled={!future.length} onClick={()=>move(future.at(-1)!,"forward")}><Icon name="right"/></button>
        <button onClick={()=>move(start(root))}>{roots[root]}</button>
        {path.map((r,i)=><button key={r.kind} onClick={()=>move(start(root,path.slice(0,i+1)))}>› {r.kind==="release"?title(r):r.name}</button>)}{focus&&detail.value&&<span>› {detail.value.title}</span>}</div>
      {current&&<div className="ws-hero">
        <Art src={kind==="artist"&&track?"/api/v1/info/"+track+"/photo/local":artwork(header||current)}/>
        <div><small>{names[current.kind]}</small><h1>{current.name}</h1>
          {kind==="artist"?<><p>{[bio.origin,bio.activity].filter(Boolean).join(" · ")}</p><p className="ws-bio">{bio.biography}</p></>:<p>{[current.artist,header?.year?.slice(0,4),header?.genre].filter(Boolean).join(" · ")}</p>}
          <span>{[header?.n!=null?trackCount(header.n):"Načítám souhrn…",releaseId&&disks(header?.discs),albumTime(header?.duration),header?.codec,header?.bits&&header.bits+" bit",header?.sample_rate&&decimal(header.sample_rate/1000,3)+" kHz",header?.album_dr&&"DR "+header.album_dr].filter(Boolean).join(" · ")}</span>
          {kind==="album"&&releaseId&&<DynamicRange key={releaseId} album={releaseId} onMeasured={update}/>}
          {kind==="album"&&header?.album_type&&<label>Typ alba <select value={header.album_type} onChange={e=>{
            if(!allow())return;
            void api("/studio/albums/"+current.id+"/type?kind="+e.target.value,"PUT",{}).then(saved).catch(e=>say(String(e)));
          }}><option value="album">Album</option><option value="compilation">Kompilace</option><option value="various">Various Artists</option><option value="soundtrack">Soundtrack / OST</option></select></label>}
          {header&&<p>{[header.folder,header.medium,header.label,header.catalog_number,header.edition].filter(Boolean).join(" · ")}</p>}
          {kind!=="genre"&&<div className="ws-bar ws-actions">
            <button className="ws-primary" disabled={!track||(kind==="album"&&!!releaseId&&!activeRelease)} onClick={()=>getData()} title="Vyhledá názvy u dostupných zdrojů a načte propojené údaje"><Icon name="refresh"/>Získat údaje</button>
            {kind==="album"&&header?.n&&header.n<=200&&<button onClick={editAlbum}><Icon name="edit"/>Upravit album</button>}

          </div>}
        </div></div>}
      <div className="ws-bar ws-tabs">
        <button aria-pressed={tab==="list"} onClick={()=>selectTab("list")}>{kind==="artist"?"Diskografie":roots[view]}</button>
        {current&&kind!=="genre"&&<>
          <button aria-pressed={tab==="article"} onClick={()=>selectTab("article")}>Encyklopedie</button>
        </>}
        {(kind==="album"||kind==="release")&&<button aria-pressed={tab==="art"} onClick={()=>selectTab("art")}>Obaly a média</button>}

        {kind==="genre"&&<button onClick={()=>navigate("genres")}>Spravovat žánry</button>}
      </div>
      {error&&<p role="alert">{error}</p>}
      {listing?<>{data&&<div className="ws-bar ws-count">
        <span>Celkem {count(data.total)}</span>
        {tableTracks&&discs&&discs.length>1&&discs.map(d=><span key={d.disc}>{d.disc?"CD "+d.disc:"Bez čísla"} · {d.n} skl. · {clock(d.seconds)}</span>)}
        {!!picked.length&&bulkActions(picked)}{tableTracks&&rows.length>0&&<button onClick={()=>{if(!allow())return;rename(false);set({...here,focus:""});pick([...new Set([...picked,...rows.map(r=>r.id)])]);}}>Vybrat stránku</button>}
        {tableTracks&&<button disabled={!picked.length} onClick={()=>pick([])}>Zrušit výběr ({picked.length})</button>}
        <button aria-label="Předchozí stránka" disabled={!offset} onClick={()=>filter({offset:offset-limit})}>‹</button>
        <button aria-label="Další stránka" disabled={offset+limit>=data.total} onClick={()=>filter({offset:offset+limit})}>›</button>
      </div>}
      <div className="ws-scroll" ref={scroll} key={scrollKey} onScroll={e=>{
        if(positions.size>150)positions.clear();positions.set(scrollKey,e.currentTarget.scrollTop);
      }}>
        {!data&&!error&&<p>Načítám…</p>}{data&&!rows.length&&<p>Žádné položky.</p>}
        {!!rows.length&&<table><thead><tr>{tableTracks&&<th>{changeSort("disc","#")}</th>}
          <th>{changeSort("name","Název")}</th>{view!=="genres"&&view!=="artists"&&<th>{changeSort("artist","Interpret")}</th>}
          {view==="albums"&&tab!=="editions"&&<th>{changeSort("year","Rok")}</th>}
          {tableTracks&&<th>{changeSort("album","Album")}</th>}
          {view==="artists"&&<th>{changeSort("albums","Alb")}</th>}
          <th>{tableTracks?changeSort("duration","Délka"):changeSort("count","Skladby")}</th>
          {view!=="genres"&&<th>{tableTracks?"Žánr":changeSort("duration","Délka")}</th>}
          {tableTracks&&<><th>{changeSort("dr","DR")}</th><th>Fronta</th></>}</tr></thead>
          <tbody>{rows.map((r,i)=><Fragment key={r.id}>
            {tableTracks&&sort==="disc"&&discs&&discs.length>1&&rows[i-1]?.disc!==r.disc&&<tr className="disc-header">
              <td colSpan={8}>{r.disc?"CD "+r.disc:"Bez čísla disku"} · {trackCount(discs.find(d=>d.disc===r.disc)?.n)} · {clock(discs.find(d=>d.disc===r.disc)?.seconds)}</td>
            </tr>}
            <tr onClick={()=>open(r)} aria-selected={focus===r.id||picked.includes(r.id)}>
            {tableTracks&&<td><input aria-label={"Vybrat "+r.name} type="checkbox" checked={picked.includes(r.id)} onClick={e=>e.stopPropagation()} onChange={e=>{
              if(!allow())return;rename(false);set({...here,focus:""});pick(e.target.checked?[...picked,r.id]:picked.filter(id=>id!==r.id));
            }}/> {r.disc&&r.disc>1?r.disc+".":""}{r.track||"—"}</td>}
            <td><button className="ws-name" title={r.folder||r.name}>{!tableTracks&&view!=="genres"&&<Art src={artwork(r)}/>}{display(r)}</button></td>
            {view!=="genres"&&view!=="artists"&&<td>{r.artist}</td>}
            {view==="albums"&&tab!=="editions"&&<td>{r.year?.slice(0,4)||"—"}</td>}
            {tableTracks&&<td>{r.album}</td>}
            {view==="artists"&&<td>{r.albums}</td>}
            <td>{tableTracks?clock(r.duration):r.n}</td>{view!=="genres"&&<td>{tableTracks?<input list="studio-genres" className="genre-edit" aria-label={"Žánr · "+r.name} key={r.id+r.genre} defaultValue={r.genre||""} placeholder="—" maxLength={300}
              onClick={e=>e.stopPropagation()} onKeyDown={e=>{
                if(e.key==="Enter"){e.preventDefault();void genreEdit(r,e.currentTarget.value);e.currentTarget.blur();}
                if(e.key==="Escape")e.currentTarget.blur();
              }} onBlur={e=>e.currentTarget.value=r.genre||""} title="Enter uloží žánr · Esc zruší"/>:clock(r.duration)}</td>}
            {tableTracks&&<><td>{r.dr?"DR "+r.dr.replace(/^DR\s*/i,""):"—"}</td><td onClick={e=>e.stopPropagation()}><div className="catalog-actions">{rowActions(r)}</div></td></>}</tr></Fragment>)}</tbody></table>}
      </div></>:tab!=="sources"&&track&&current&&current.kind!=="genre"&&<div className="ws-scroll ws-body">
        {tab==="article"||tab==="meta"||tab==="notes"?<Article key={track+current.kind+tab} track={track} initialKind={current.kind} direct edit={tab!=="article"} reading={tab==="article"} notesOnly={tab==="notes"}
          reload={tab==="article"?articleVersion:undefined} manualOnly={tab!=="article"} onDirty={v=>articleDirty.current=v} onSaved={()=>{articleDirty.current=false;say("Uloženo v Core");refreshArticle(n=>n+1);}} onMatched={update}/>:<Editor ids={[activeRelease||track]} edition artworkOnly done={saved}/>}
        {tab==="art"&&releaseId&&<DiscJoin key={releaseId} target={releaseId} allow={allow} done={backup=>{
          saved();refreshArticle(n=>n+1);show("list");back([]);forward([]);
          set({...here,offset:0,focus:"",path:path.map(r=>r.kind==="album"?{...r,editions:Math.max(1,(r.editions||1)-1)}:r)});
          say("CD připojeno · záloha "+backup);
        }}/>}
      </div>}
      {person&&<SourceDialog key={person.track} name={person.name} track={person.track} kind="artist" request={1} close={()=>setPerson(undefined)} onArticle={()=>refreshArticle(n=>n+1)}/>}
      {request>0&&(explicitRelease==="track"&&focus?
        <SourceDialog name={detail.value?.title||"Skladba"} track={focus} kind="track" request={request}
          close={closeSources} onArticle={()=>{catalogChanged.current=true;refreshArticle(n=>n+1);}}/>:
        track&&current&&current.kind!=="genre"&&<SourceDialog key={track+current.kind+explicitRelease} name={current.name} request={request}
          editionTrack={kind==="album"&&!explicitRelease?activeRelease:undefined} track={explicitRelease?activeRelease||track:track} kind={explicitRelease?"release":current.kind}
          release={releaseId||resolved.value?.release_id} close={closeSources} onArticle={()=>{catalogChanged.current=true;refreshArticle(n=>n+1);}}/>)}
    </div>
    <div className="ws-inspector" aria-label="Inspektor">
      {issue&&<div className="finding" role="status"><strong>{repaired.value?.total===0?"Vyřešeno":issue.reason}</strong>
        <p>{issue.title} · {issue.album}</p>
        <button onClick={()=>{if(allow()){pick([...new Set(review!.items.filter(r=>r.release_id===issue.release_id&&r.field===issue.field).map(r=>r.id))]);}}}>Upravit shodné nálezy na stránce</button>
        {issue.field==="cover"&&<Editor ids={[issue.id]} edition artworkOnly done={saved}/>}
      </div>}
      {(renaming||(kind==="album"&&!!header?.n&&header.n<=200&&!picked.length&&!focus))&&current&&header?<AlbumForm key={current.id+":"+detailVersion} album={current} summary={header} dirty={v=>dirty.current=v}
        close={()=>{dirty.current=false;rename(false);renew(n=>n+1);}}
        saved={changes=>{
          dirty.current=false;rename(false);
          set({...here,path:[...path.slice(0,-1),{...current,name:changes.album||current.name,artist:changes.album_artist||current.artist}]});
          saved();
        }}/>:picked.length?<><h2>Výběr · {picked.length}</h2><Editor key={JSON.stringify(picked)} ids={picked} expanded done={saved}/></>:focus?<>
        <small className="focus-label">Vybraná skladba · {detail.value?.track||"—"}</small>
        <h2>{detail.value?.title||"Skladba"}</h2>
        <button disabled={!detail.value} onClick={()=>{if(dirty.current||articleDirty.current){say("Nejprve uložte změny.");return;}chooseRelease("track");fetchData(n=>n+1);}}><Icon name="refresh"/>Získat údaje</button>
        {detail.value?.artist&&<details><summary>Interpret · {detail.value.artist}</summary>
          <button onClick={()=>{if(allow())setPerson({track:focus,name:detail.value!.artist});}}>Získat údaje pro interpreta · {detail.value.artist}</button>
          <Article track={focus} key={focus+"artist"} direct reading initialKind="artist" reload={articleVersion}/></details>}
        {detail.value?.roles?.filter(r=>r.role!=="artist"&&r.role!=="album_artist").map((r,i)=><details key={r.person+r.role+i}>
          <summary>{fields[r.role as Field]} · {r.name}</summary>
          <Profile id={r.person} dirty={v=>articleDirty.current=v}/>
        </details>)}
        {detail.value&&<TrackForm highlight={issue?.id===focus?(["gap","collision"].includes(issue.field)?"track":issue.field):undefined} key={focus+":"+detailVersion} row={detail.value} dirty={v=>dirty.current=v} done={saved}/>}
        <Article track={focus} key={focus} direct initialKind="track" reload={articleVersion} edit
          onDirty={v=>articleDirty.current=v} onSaved={()=>{articleDirty.current=false;say("Uloženo v Core");}}/>
      </>:<>{!current&&<><h2>{roots[root]}</h2><p>{data?.total??"—"} položek</p></>}
        {current&&<><h2>{current.name}</h2><p>{[header?.artist,header?.year?.slice(0,4),header?.label,header?.catalog_number,header?.genre].filter(Boolean).join(" · ")}</p>
          {kind==="artist"&&<p>{[bio.origin,bio.activity,bio.genres,bio.members].filter(Boolean).join(" · ")}</p>}
          <p>{kind==="artist"?"Alba":"Skladby"} · {data?.total??"—"} </p>
          </>}
      </>}
      {!focus&&!picked.length&&current&&current.kind!=="genre"&&track&&<>
          {kind==="album"&&track&&current.artist&&<details><summary>Interpret alba · {current.artist}</summary>
            <button onClick={()=>{if(allow())setPerson({track:"credit-"+track,name:current.artist!});}}>Získat údaje pro interpreta · {current.artist}</button>
            <Article track={"credit-"+track} direct reading initialKind="artist" reload={articleVersion}/></details>}
        {kind==="album"&&activeRelease&&<button onClick={()=>getData(true)}>Údaje o nosiči</button>}
        <Article track={track} key={current.id} initialKind={current.kind} direct edit manualOnly
          reload={articleVersion} onDirty={v=>articleDirty.current=v} onSaved={()=>{articleDirty.current=false;say("Uloženo v Core");refreshArticle(n=>n+1);}}/>
      </>}
    </div>
    <div className="ws-bar ws-status"><strong role="status">{notice||index}</strong>{overview&&<span>{count(overview.tracks)} skladeb · {count(overview.albums)} alb · {count(overview.artists)} interpretů</span>}</div>
  </section>;
}
