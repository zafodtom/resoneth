import {readView,saveView,pushView,updateRoute} from "./context";
import {tracks,disks,decimal,reason,albumTime} from "./format";
import {SourceDialog} from "./SourcePanel";
import {DynamicRange} from "./DynamicRange";
import {ImportWorkspace} from "./Import";
import {confirmAction} from "./confirm";
import {Find} from "./Find";
import {Playlists,selectPlaylist,type List} from "./Playlists";
import {PlayerCard} from "./Players";
import {Workspace} from "./Workspace";
import {Discovery} from "./Discovery";
import {Communication} from "./Communication";
import {System} from "./System";
import {Article} from "./Article";
import {Management} from "./Management";
import React,{useCallback,useEffect,useLayoutEffect,useRef,useState} from "react";
import {api,clock,endpoint,record,type Player,type Queue,type Job,type Track} from "./api";
import {Genres,title,type Genre} from "./Genres";
import {Stream,bookmark,type Bookmark,type Page} from "./Stream";
import {ScanProgress,duration} from "./ScanProgress";
import {usePolling,type Action} from "./ui";
import {Devices,CoreSettings} from "./Devices";
import {Icon} from "./Icon";
import {createPortal} from "react-dom";
import "./studio.css";

const sections = {find:"Vyhledávání",tools:"Nástroje",ingest:"Import alb",dr:"Dynamický rozsah",home:"Přehled",workspace:"Editor knihovny",artists:"Interpreti",albums:"Alba",releases:"Vydání",tracks:"Skladby",
  genres:"Žánry",history:"Historie",playlists:"Playlisty",jobs:"Indexace",devices:"Zařízení",discovery:"Externí zdroje",manage:"Kontrola knihovny",duplicates:"Duplicity",system:"Systém",communication:"Diagnostika komunikace",statistics:"Statistiky poslechu"};
type Section=keyof typeof sections;
type SelectionKind="track"|"artist"|"release"|"person"|"genre"|"playlist";
type Overview={tracks:number;artists:number;albums:number;releases:number;seconds:number;dr:number;problems:number;
  missing:number;events:number;listened:number;favorites:number;full:boolean;listening:{name:string;reason:string;n:number;seconds:number}[];formats:{codec:string;n:number}[]};

export type Row={id:string;name:string;artist:string;album:string;duration:number;cover?:string;covers?:string;default_release?:string;n?:number;editions?:number;
  bits?:number;sample_rate?:number;unknown_disc?:number;folder?:string;year?:string;edition?:string;compilation?:number;soundtrack?:number;discs?:number;tag_conflict?:number;dr_conflict?:number;
  disc?:number;track?:number;dr?:string;album_dr?:string;codec?:string;preference?:number;since?:number;issues?:string;
  event_id?:string;ended?:number;player?:string;reason?:string;elapsed?:number;item_id?:string;position?:number};
type Detail=Track&{path:string;size:number;year:string;edition:string;raw_tags:Record<string,string>|null;genres:Genre[];
  issues:string;events:number;last:number;listened:number;since:number};
type Kind="artist"|"album"|"release"|"track";
export type Review={items:import("./Management").Finding[];index:number};
export type Context={review?:Review;track:string;kind:Kind;name?:string;row?:Row};
type Props={find:number;found:()=>void;navigate:(path:string)=>void;openPlayer:(p:Player)=>void;area:"overview"|"library"|"studio"|"tools"|"playlists"|"history"|"system";library:boolean;editor?:Context;onEdit:(track:string,kind:Kind,row?:Row,review?:Review)=>void;onClose:()=>void;visible:boolean;selected?:Player;players:Player[];run:Action;busy:boolean};
type Location={section:Section;mark:Bookmark;label?:string;params:Record<string,string>};
const initial=(section:Section,label?:string,params:Record<string,string>={}):Location=>({section,label,mark:bookmark(),params});

const num=(n:number)=>n.toLocaleString("cs-CZ");
const date=(n:number)=>new Date(n*1000).toLocaleString("cs-CZ");
const dr=(v?:string|null)=>v?"DR "+v.replace(/^DR\s*/i,""):"—";
const reasons:Record<string,string>={completed:"Dohráno",skip:"Přeskočeno",stop:"Zastaveno",change:"Změna",unknown:"Neznámé"};
const states:Record<string,string>={running:"Probíhá",cancelling:"Zastavování",completed:"Dokončeno",partial:"Neúplné",
  failed:"Selhání",empty:"Prázdný zdroj",interrupted:"Přerušeno",cancelled:"Zrušeno"};
function cover(id:string){
  return <span className="s-cover"><Icon name="wave"/><img loading="lazy" alt="" src={"/api/v1/tracks/"+id+"/artwork"} onError={e=>e.currentTarget.hidden=true}/></span>;
}

let lastDay=-1;
let lastTip:Row|null=null,lastOverview:Overview|null=null;
const memory=new Map<string,{loc:Location;stack:Location[];listId:string}>();
export default function Studio(props:Props){
  const {selected,run,busy,library}=props;
  const initialSection:Section=({overview:"home",library:"albums",studio:"workspace",tools:"tools",playlists:"playlists",history:"history",system:"system"} as const)[props.area];
  const stored=memory.get(props.area)??readView<ReturnType<typeof memory.get>>(props.area,undefined);
  const direct=new URLSearchParams(location.search);
  const requested=direct.get("section") as Section;
  const allowed:Record<Props["area"],Section[]>={
    overview:["home"],history:["history","statistics"],library:["artists","albums","releases","tracks","genres"],
    studio:["workspace","artists","albums","releases","tracks"],system:["system","devices","discovery","communication"],
    playlists:["playlists","tracks"],tools:["tools","ingest","manage","jobs","duplicates","dr","genres","discovery"]
  };
  const lastSection=localStorage.getItem("resoneth.section."+props.area) as Section;
  const target=props.area==="library"&&direct.has("release")?initial("tracks",undefined,{release:direct.get("release")!}):
    allowed[props.area].includes(requested)?initial(requested):undefined;
  const previous=props.editor?undefined:window.history.state?.catalog as typeof stored??
    (target?{loc:target,stack:[],listId:""}:stored);
  const [acquire,fetchSources]=useState(false);
  const [articleVersion,reloadArticle]=useState(0);
  const [entity,inspect]=useState<Context|undefined>();
  const [toList,openList]=useState<{ids:string[];kind:SelectionKind}|null>(null);
  const close=()=>{fetchSources(false);inspect(undefined);if(!library)props.onClose();};
  const [loc,setLoc]=useState(previous?.loc??initial(allowed[props.area].includes(lastSection)?lastSection:initialSection));
  const [stack,setStack]=useState<Location[]>(previous?.stack??[]);
  const {section,params,label}=loc;
  const [tip,setTip]=useState<Row|null>(lastTip);
  const [tipRevision,newTip]=useState(0);
  const consumedTip=useRef(0);
  const [tipLoading,waitTip]=useState(!lastTip);
  const [tipError,setTipError]=useState("");
  const [day,setDay]=useState(Math.floor(Date.now()/86400000));
  useEffect(()=>{const timer=setInterval(()=>setDay(Math.floor(Date.now()/86400000)),60000);return ()=>clearInterval(timer);},[]);
  useEffect(()=>{if(section!=="home"||!props.visible||(lastTip&&lastDay===day&&tipRevision===consumedTip.current))return;let active=true;waitTip(true);setTipError("");const advance=tipRevision!==consumedTip.current;consumedTip.current=tipRevision;api<Row|null>("/studio/album-tip"+(advance?"?next_tip=true":"")).then(row=>{if(active){lastDay=day;lastTip=row;setTip(row);}}).catch(e=>{if(active)setTipError(String(e));}).finally(()=>{if(active)waitTip(false);});return ()=>{active=false;};},[section,props.visible,tipRevision,day]);
  const [refresh,tick]=useState(0);
  const update=()=>tick(n=>n+1);
  const [message,say]=useState("");
  const act=(name:string,fn:()=>Promise<unknown>,note="Uloženo")=>run(name,async()=>{
    say("");await fn();update();say(note);
  });
  const [detail,show]=useState<Detail|null>(null);
  const [sourceTrack,openSource]=useState("");
  const [loadingDetail,indicate]=useState("");
  async function loadDetail(label:string,read:(epoch:number)=>Promise<void>){
    const epoch=++detailEpoch.current;
    const timer=setTimeout(()=>{if(detailEpoch.current===epoch)indicate(label);},180);
    indicate("");say("");
    try{await read(epoch);}
    catch(e){if(detailEpoch.current===epoch)say(e instanceof Error?e.message:String(e));}
    finally{clearTimeout(timer);if(detailEpoch.current===epoch)indicate("");}
  }
  useEffect(()=>{if(detail&&section==="find")document.querySelector(".s-detail")?.scrollIntoView({block:"start"});},[detail,section]);
  const [tiles,setTiles]=useState(localStorage.getItem("studio.layout")!=="list");
  const [listId,choose]=useState(previous?.listId||"");


  const [query,search]=useState(loc.params.q||"");
  useLayoutEffect(()=>{
    function remember(){
      const catalog={loc,stack:stack.slice(-20),listId};
      if(section!=="find"){
        memory.set(props.area,catalog);saveView(props.area,catalog);
        if(section==="history")saveView("history.filters",loc);
        localStorage.setItem("resoneth.section."+props.area,section);
      }
      updateRoute("catalog",catalog,{section:section===initialSection?"":section,release:params.release||""});
    }
    remember();
    window.addEventListener("pagehide",remember);
    return ()=>window.removeEventListener("pagehide",remember);
  },[loc,stack,listId]);
  useEffect(()=>{if(!message)return;const t=setTimeout(()=>say(""),4000);return()=>clearTimeout(t);},[message]);
  const detailEpoch=useRef(0);
  function switchArea(area:Props["area"],next:Location){
    memory.set(area,{loc:next,stack:[],listId:memory.get(area)?.listId||""});
    props.navigate("/"+area);
  }
  const go=(next:Location,child=false)=>{
    if(props.area==="overview"&&next.params.status==="liked"){
      switchArea("playlists",next);return;
    }
    if(props.area==="overview"&&next.section!=="home"){
      switchArea(next.section==="history"?"history":next.section==="devices"?"system":"library",next);
      return;
    }
    if(section==="ingest"&&!window.dispatchEvent(new Event("resoneth-leave",{cancelable:true})))return;
    if(next.section==="history"&&section==="statistics")next=readView("history.filters",next);
    if(next!==stack.at(-1)&&!(next.section==="find"&&window.history.state?.origin))pushView();
    detailEpoch.current++;indicate("");
    record("studio."+next.section,"studio",selected?.id);
    setStack(child?[...stack,loc]:[]);setLoc(next);close();show(null);say("");search(next.params.q||"");
    window.scrollTo(0,0);
  };
  const [findRequest,focusFind]=useState(0);
  useEffect(()=>{
    if(props.find){
      if(section!=="find")go(initial("find"),true);
      focusFind(n=>n+1);props.found();
    }
  },[props.find]);
  const filter=(field:string,value:string)=>{
    const next={...params};
    if(value)next[field]=value;else delete next[field];
    if(field==="genre")delete next.sub;
    setLoc({...loc,params:next,mark:bookmark()});
  };
  useEffect(()=>{
    if(query===(params.q||""))return;
    const timer=setTimeout(()=>filter("q",query),260);
    return ()=>clearTimeout(timer);
  },[query,loc]);
  const {value:info,error:infoError,accept:acceptInfo}=usePolling(useCallback(()=>api<Overview>("/studio/overview"),[]),["workspace","tools","jobs","home","history","dr","albums","releases","tracks","artists"].includes(section)?30000:0,lastOverview,refresh);
  useEffect(()=>{if(info)lastOverview=info;},[info]);
  const {value:jobs,error:jobError}=usePolling(useCallback(()=>api<(Job&{started:number})[]>("/studio/jobs"),[]),section==="jobs"?2000:["workspace","tools"].includes(section)?15000:0,[],refresh);
  const recent=jobs[0];
  const running=recent&&["running","cancelling"].includes(recent.state);
  const lastState=useRef(false);
  useEffect(()=>{if(lastState.current&&!running)update();lastState.current=!!running;},[running]);
  const {value:genres,error:genreError,receivedAt:genresAt}=usePolling(useCallback(()=>api<Genre[]>("/studio/genres"),[]),["artists","tracks","albums","releases","genres","history"].includes(section)?60000:0,[],refresh);
  const {value:lists,error:listError,receivedAt:listsAt}=usePolling(useCallback(()=>api<List[]>("/studio/playlists"),[props.visible]),section==="playlists"||section==="find"||!!detail||["artists","albums","releases","tracks","history"].includes(section)?30000:0,[],refresh);
  const list=lists.find(l=>l.id===listId);
  const playlist=section==="playlists";
  const history=section==="history";
  const grouped=["albums","releases","artists"].includes(section);
  const grid=tiles&&grouped;
  const sort=params.sort||(history?"recent":params.release?"disc":"name");
  const desc=params.desc??(history?"true":"false");
  const [picked,setPicked]=useState<string[]>([]);
  const bulkTracks=grouped||(!playlist&&!history&&section==="tracks");
  const rowKey=(r:Row)=>section==="albums"?r.default_release!:r.id;
  const columns=history?<colgroup>{[ "48px","29%","22%","22%","80px","80px","64px","96px"].map((width,i)=><col key={i} style={{width}}/>)}</colgroup>:<colgroup>{bulkTracks&&<col style={{width:36}}/>}{!grouped&&!playlist&&<col style={{width:48}}/>}<col/>{section!=="artists"&&<col/>}<col/><col style={{width:104}}/>{!grouped&&<col/>}{!grouped&&!playlist&&<col/>}<col style={{width:118}}/></colgroup>;
  const sortHead=(field:string,label:string)=>playlist?label:<button className="s-sort-head" onClick={()=>setLoc({...loc,params:{...params,sort:field,desc:sort===field&&desc!=="true"?"true":"false"},mark:bookmark()})}>{label}{sort===field?(desc==="true"?" ↓":" ↑"):""}</button>;
  const url=playlist?(list?"/studio/playlists/"+list.id+"?view=items":""):
    grouped||history||section==="tracks"?"/studio/catalog?"+new URLSearchParams({...params,view:section,sort,desc}):"";
  const selectionEpoch=useRef(0);
  useLayoutEffect(()=>{selectionEpoch.current++;setPicked([]);openList(null);return ()=>{selectionEpoch.current++;detailEpoch.current++;};},[url]);
  const error=infoError||jobError||genreError||listError;
  const enqueue=(scope:string,value:string,extra:Record<string,unknown>={},operation:string,target:Player)=>{
    if(!target.online)return;
    void run("studio.enqueue",async()=>{
      say("");
      const path=endpoint(target.id)+"/queue";
      const q=await api<Queue>(path+"?limit=1");
      const next=await api<Queue>(path,"POST",{revision:q.revision,operation,scope,value,...(params.genre&&["catalog_artist","release"].includes(scope)?{genre_main:params.genre,genre_sub:params.sub||""}:{}),...extra});
      say("Fronta aktualizována · "+target.name+" · "+next.total+" skl.");
    });
  };
  const bulkQueue=(operation:string,target:Player)=>enqueue(grouped?(section==="artists"?"catalog_artist":"release"):"selection",grouped?picked[0]:"",grouped?{values:picked}:{track_ids:picked},operation,target);
  const selectAll=async()=>{const epoch=++selectionEpoch.current;const ids:string[]=[];for(let offset=0;;offset+=100){const page=await api<Page<Row>>(url+"&limit=100&offset="+offset);if(epoch!==selectionEpoch.current)return;ids.push(...page.items.filter(r=>!r.since).map(rowKey));if(!page.items.length||offset+page.items.length>=page.total)break;}if(epoch===selectionEpoch.current)setPicked([...new Set(ids)]);};
  const add=(name:string,fn:(operation:string,target:Player)=>void,disabled=false,saveList?:()=>void,direct=false)=>(library||section==="home"||props.area==="playlists"||history)&&<QueueMenu direct={direct} saveList={saveList} players={props.players} selected={selected} name={name} onChoose={fn} disabled={busy||disabled||(!saveList&&!props.players.some(p=>p.online))}/>;
  const queueRow=(row:Row)=><>{grouped&&<button className="entity-info" title="Zobrazit informace" aria-label={"Informace · "+row.name} onClick={()=>void loadDetail("Načítám informace o albu nebo interpretovi…",async epoch=>{
    const kind=section==="artists"?"artist":section==="albums"?"album":"release";
    const {track}=await api<{track:string}>("/info/resolve?"+new URLSearchParams({kind,value:row.id}));
    if(epoch===detailEpoch.current)inspect({track,kind,name:row.name,row});
  })}><Icon name="book"/></button>}
    {add(row.name,(operation,target)=>{
    if(section==="artists")enqueue("catalog_artist",row.id,{},operation,target);
    else if(section==="albums")enqueue("release",row.default_release!,{},operation,target);
    else if(section==="releases")enqueue("release",row.id,{},operation,target);
    else enqueue("selection","",{track_ids:[row.id]},operation,target);
  },!!row.since,library&&rowKey(row)?()=>openList({ids:[rowKey(row)],kind:section==="artists"?"artist":grouped?"release":"track"}):undefined)}
  {history&&<button title="Přidat do playlistu" disabled={busy||!!row.since} onClick={()=>openList({ids:[row.id],kind:"track"})}><Icon name="plus"/></button>}</>;
  const albumId=params.album;
  const [editions,setEditions]=useState<Row[]>([]);
  const [editionError,editionWarn]=useState("");
  useEffect(()=>{
    let valid=true;
    setEditions([]);editionWarn("");
    if(!albumId)return;
    async function load(){
      const rows:Row[]=[];
      while(valid){
        const page=await api<Page<Row>>("/studio/catalog?"+new URLSearchParams({view:"releases",album:albumId,...(params.genre?{genre:params.genre,sub:params.sub||""}:{}),limit:"100",offset:String(rows.length)}));
        rows.push(...page.items);
        if(!page.items.length||rows.length>=page.total)break;
      }
      if(valid)setEditions(rows);
    }
    void load().catch(e=>{if(valid)editionWarn(String(e));});
    return ()=>{valid=false;};
  },[albumId,params.genre,params.sub,refresh]);
  const genreContext:Record<string,string>=params.genre?{genre:params.genre,sub:params.sub||""}:{};
  const open=(row:Row)=>{
    if(section==="artists")go(initial("albums",row.name,{...genreContext,artist:row.id}),true);
    else if(section==="albums")go(initial("tracks",row.artist+" · "+row.name,{...genreContext,album:row.id,release:row.default_release!}),true);
    else if(section==="releases")go(initial("tracks",row.name+" · "+row.folder,{...genreContext,release:row.id}),true);
    else void loadDetail("Načítám detail skladby…",async epoch=>{
      const result=await api<Detail>("/studio/tracks/"+row.id);
      if(epoch===detailEpoch.current)show(result);
    });
  };
  const listSelect=<select aria-label="Playlist" value={list?.id||""} onChange={e=>{choose(e.target.value);if(playlist)setLoc({...loc,mark:bookmark()});}}>
    <option value="">Vybrat playlist</option>{lists.map(l=><option key={l.id} value={l.id}>{l.name} ({l.n})</option>)}</select>;
  const sortOptions={name:"Název",artist:"Interpret",duration:"Délka",...(grouped?{count:"Počet skladeb"}:{disc:"Disk a číslo"}),...(history?{recent:"Datum"}:{})};
  const scan=<div className="s-tools"><button className="primary" disabled={busy||running}
    onClick={()=>act("library.scan",()=>api("/library/scan","POST"),"Indexace spuštěna")}><Icon name="refresh"/> Spustit indexaci</button>
    {running&&<button disabled={busy||recent.state!=="running"} onClick={()=>act("library.cancel",()=>api("/studio/jobs/"+recent.id+"/cancel","POST"),"Zastavuji…")}><Icon name="stop"/> Zastavit</button>}
    {recent&&<><b>{states[recent.state]}</b><ScanProgress job={recent}/></>}</div>;

  const selectionKind=section==="artists"?"artist":grouped?"release":"track";
  const addSelection=(ids:string[],kind:SelectionKind)=>{
    if(!list||!ids.length)return;
    const dest=list;
    void act("playlist.append",async()=>{
      const tracks:string[]=[];
      const epoch=selectionEpoch.current;
      if(kind==="track")tracks.push(...ids);
      else for(const id of ids){
        const filter:Record<string,string>={[kind]:id};
        let revision:number|undefined;
        for(let offset=0;;offset+=100){
          const args=new URLSearchParams({view:"tracks",status:"available",sort:"disc",...genreContext,...filter,limit:"100",offset:String(offset)});
          const page=await api<Page<Row>&{revision?:number}>(kind==="playlist"?"/studio/playlists/"+id+"?limit=100&offset="+offset:"/studio/catalog?"+args);
          if(kind==="playlist"){
            if(!offset)revision=page.revision;
            if(revision!==page.revision)throw Error("Zdrojový playlist se změnil.");
          }
          if(epoch!==selectionEpoch.current)throw Error("Výběr se změnil.");
          tracks.push(...page.items.filter(r=>!r.since).map(r=>r.id));
          if(!page.items.length||offset+page.items.length>=page.total)break;
        }
      }
      if(epoch!==selectionEpoch.current)throw Error("Výběr se změnil.");
      if(!tracks.length)throw Error("Žádné dostupné skladby.");
      await api("/studio/playlists/"+dest.id+"/batch","PUT",{revision:dest.revision,action:"add",ids:[...new Set(tracks)]});
    },"Přidáno do playlistu "+dest.name);
  };
  if(props.area==="playlists"&&playlist)return <Playlists loaded={!!listsAt} lists={lists} busy={busy} run={run} refresh={update} error={listError}
    favorites={status=>go(initial("tracks",undefined,{status}))}
    queue={l=><>{(["sequential","random"] as const).map(mode=><button key={mode} disabled={busy||!selected?.online||!l.n}
      onClick={async()=>{if(selected&&await confirmAction("Nahradit frontu a spustit na "+selected.name+"?"))enqueue("playlist",l.id,{playlist_revision:l.revision,start:true,mode},"replace",selected);}}>
      <Icon name={mode==="random"?"shuffle":"play"}/>{mode==="random"?"Náhodně":"Přehrát"}</button>)}
      {add(l.name,(op,target)=>enqueue("playlist",l.id,{playlist_revision:l.revision},op,target),!l.n,undefined,true)}</>}/>;
  if(!library&&section==="workspace"&&!entity)return <Workspace key={props.editor?.review?JSON.stringify([props.editor.track,props.editor.review.index,props.editor.review.items[props.editor.review.index].field]):undefined} backToChecks={()=>props.navigate("/tools")} reviewAt={review=>props.onEdit(review.items[review.index].id,"track",undefined,review)} entry={props.editor} overview={info} revision={refresh} update={update}
    index={error?"Chyba spojení s Core":recent?"Indexace · "+(states[recent.state]||recent.state):"Bez indexace"}
    leave={dest=>{
      if(dest==="tracks")go(initial("tracks"));
      else if(dest==="ingest")switchArea("tools",initial("ingest"));
      else if(dest==="home")switchArea("overview",initial("home"));
      else switchArea("tools",initial(dest));
    }}/>;
  return <div className={"studio s-shell area-"+props.area}>
    {props.area!=="overview"&&<aside aria-label={library?"Sekce Knihovny":"Sekce Studia"}>{(Object.keys(sections) as Section[]).filter(k=>library?
      ["artists","albums","releases","tracks","genres"].includes(k):props.area==="system"?["system","devices","discovery","communication"].includes(k):props.area==="tools"?["tools","ingest","manage","jobs","duplicates","dr","genres","discovery"].includes(k):props.area==="history"?["history","statistics"].includes(k):props.area==="playlists"?k==="playlists":["workspace","artists","albums","releases","tracks"].includes(k)).map(k=><React.Fragment key={k}>
      {k==="artists"&&<small>{library?"Katalog":"Správa katalogu"}</small>}{k==="jobs"&&<small>Správa</small>}{k==="tracks"&&library&&<>
        <button aria-pressed={params.compilation==="true"} onClick={()=>go(initial("albums","Kompilace",{compilation:"true"}))}>Kompilace</button>
        </>}
      <button aria-current={section===k&&!(library&&(params.compilation==="true"||params.status==="liked"))?"page":undefined} onClick={()=>go(initial(k))}>{k==="discovery"&&props.area==="tools"?"Doplnění údajů":sections[k]}</button>
    </React.Fragment>)}
      {props.area==="playlists"&&(["liked","disliked"] as const).map(status=><button key={status} aria-current={params.status===status?"page":undefined} onClick={()=>go(initial("tracks",undefined,{status}))}>
        <Icon name={status==="liked"?"like":"dislike"}/>{status==="liked"?"Oblíbené":"Nelíbí se"}</button>)}
      </aside>}
    <div className="s-content">
      <div className="s-tools s-head">{stack.length>0&&<button aria-label="Zpět" onClick={()=>{
        const prev=stack[stack.length-1];go(prev);setStack(stack.slice(0,-1));
      }}><Icon name="left"/></button>}
      <h1>{library&&params.compilation==="true"?"Kompilace":props.area==="playlists"?(params.status==="liked"?"Oblíbené":"Nelíbí se"):sections[section]}</h1><button onClick={async()=>{if(section==="home"){
        try{await api("/studio/overview/refresh","POST",{});window.setTimeout(update,3500);}
        catch(e){say(String(e));}
      }update();}}><Icon name="refresh"/> Obnovit</button></div>
      {label&&label!=="Kompilace"&&label!=="Oblíbené"&&<div className="s-tools"><h2>{label}</h2>
        {albumId&&editions.length>1&&<select aria-label="Vydání alba" value={params.release} onChange={e=>filter("release",e.target.value)}>
          {editions.map(r=><option key={r.id} value={r.id}>{summary(r)}</option>)}</select>}
        {params.release&&add("Vydání",(operation,target)=>enqueue("release",params.release,{},operation,target))}
      </div>}
      {editionError&&<p role="alert">{editionError}</p>}
      {running&&section!=="jobs"&&section!=="home"&&<div role="status">Indexace · {recent.scanned} / {recent.total||"…"}</div>}
      {error&&<p role="alert">{error}</p>}
      {message&&!detail&&<p role="status">{message}</p>}
      {section==="home"&&<div className="s-home-top"><section className="panel studio-panel"><div className="s-tools"><h2>Tip na album</h2><button disabled={tipLoading} onClick={()=>newTip(n=>n+1)}>Další tip</button></div>{tip&&tipError&&<small role="alert">{tipError}</small>}{tip?<div className="s-album-tip">{tip.cover&&cover(tip.cover)}<button className="s-tip-title" onClick={()=>go(initial("tracks",tip.artist+" · "+tip.name,{album:tip.id,release:tip.default_release!}),true)}><strong>{tip.name}</strong><small>{tip.artist}</small></button>{add(tip.name,(operation,target)=>enqueue("release",tip.default_release!,{},operation,target))}</div>:<p className="muted">{tipLoading?"Načítám tip…":tipError||"Žádný dostupný tip."}</p>}</section>        <section className="panel studio-panel s-dashboard-summary"><h2>Rychlé akce</h2><div className="s-tools">
          <button onClick={()=>go(initial("albums","Kompilace",{compilation:"true"}),true)}>Kompilace</button>
          <button onClick={()=>go(initial("tracks","Oblíbené",{status:"liked"}),true)}>Oblíbené skladby</button>
          100 náhodných skladeb {add("Náhodný výběr",(op,target)=>enqueue("random_sample","",{},op,target))}
        </div></section></div>}
      {section==="home"&&<>
        <section className="panel studio-panel"><h2>Zařízení</h2>
        <div className="player-cards">{props.players.map(p=><PlayerCard key={p.id} player={p} busy={busy} run={run} open={()=>props.openPlayer(p)}/>)}
        {!props.players.length&&<button onClick={()=>go(initial("devices"))}>Připojit přehrávač</button>}</div></section>

        {!info&&!infoError&&<div role="status" className="loading-panel">Knihovna · načítám alba, skladby a interprety…</div>}
      </>}
      {section==="home"&&info&&<>
        <div className="s-stats">{([
          ["Skladby",info.tracks,"tracks"],["Alba",info.albums,"albums"],["Vydání",info.releases,"releases"],["Interpreti",info.artists,"artists"],
          ["Oblíbené",info.favorites,"tracks","liked"],["Poslechy",info.events,"history"]
        ] as [string,number,Section,string?][]).map(([title,n,k,status])=>
          <button key={title} onClick={()=>go(initial(k,undefined,status?{status}:{}),true)}><strong>{num(n)}</strong>{title}</button>)}</div>
        <section className="panel studio-panel s-dashboard-summary"><h2>{duration(info.seconds)} hudby</h2>
          <div className="s-tools">{info.formats.map(f=><button key={f.codec} onClick={()=>go(initial("tracks",undefined,{codec:f.codec}),true)}>{f.codec} · {num(f.n)}</button>)}</div>
          <div className="s-tools"><button onClick={()=>go(initial("history"),true)}>Poslech · {num(info.events)} událostí · {duration(info.listened)}</button>
          <button onClick={()=>go(initial("devices"),true)}>Zařízení online · {props.players.filter(p=>p.online).length} / {props.players.length}</button></div>
        </section>
      </>}
      {section==="find"&&<Find request={findRequest} close={()=>{
        if(window.history.state?.origin||window.history.state?.index&&stack.length){window.history.back();return;}const prev=stack.at(-1);go(prev||initial("albums"));setStack(stack.slice(0,-1));
      }} open={(k,r,role)=>{
        if(k==="artists")go(initial("albums",r.name,{artist:r.id}),true);
        if(k==="albums")go(initial("tracks",r.name,{album:r.id,release:r.release!}),true);
        if(k==="genres")go(initial("tracks",r.name,{genre:r.id}),true);
        if(k==="people")go(initial("tracks",r.name,{person:r.id,role:role||""}),true);
        if(k==="playlists"){selectPlaylist(r.id);switchArea("playlists",initial("playlists"));}
        if(k==="tracks")void run("studio.detail",async()=>{
          const epoch=++detailEpoch.current;
          const item=await api<Detail>("/studio/tracks/"+r.id);
          if(epoch===detailEpoch.current)show(item);
        });
      }} actions={(k,r)=>{
        const id=k==="albums"?r.release!:r.id;
        const kind:SelectionKind=({artists:"artist",albums:"release",tracks:"track",genres:"genre",people:"person",playlists:"playlist"} as const)[k];
        const scope=({artist:"catalog_artist",release:"release",track:"selection",genre:"mapped_genre",person:"person",playlist:"playlist"} as const)[kind];
        return add(r.name,(op,target)=>enqueue(scope,id,k==="tracks"?{track_ids:[id]}:k==="playlists"?{playlist_revision:r.revision}:{},op,target),false,
          ()=>openList({ids:[id],kind}),true);
      }}/>}

      {(section==="system"||section==="statistics")&&<System key={section+refresh} stats={section==="statistics"}/>}
      {section==="tools"&&<><div className="s-tools">
        <button onClick={()=>props.navigate("/studio")}>Otevřít Studio</button>
        {info&&<>{([["issues","Kontrola tagů",info.problems],["no_dr","Chybí DR",info.tracks-info.dr],["missing","Nedostupné",info.missing]] as const).map(([status,name,n])=>
          <button key={status} onClick={()=>switchArea("library",initial("tracks",name,{status}))}>{name} · {num(n)}</button>)}</>}
        <button onClick={()=>go(initial("jobs"))}>Aktivní indexace · {jobs.filter(j=>["running","cancelling"].includes(j.state)).length}</button>
      </div><div className="task-grid">{([
        ["ingest","rows","Import alb","Příprava a bezpečný import nových alb"],
        ["jobs","refresh","Indexace","Stav a průběh načítání souborů"],
        ["manage","check","Kontrola knihovny","Chybějící údaje a číslování"],
        ["duplicates","rows","Duplicity","Soubory se shodným otiskem"],
        ["dr","wave","Dynamický rozsah","Pokrytí hodnotami DR"],
        ["discovery","search","Doplnění informací","Dávky a neshody k prověření"],
        ["genres","edit","Správa žánrů","Struktura a přiřazení"]
      ] as const).map(([id,icon,label,desc])=><button key={id} onClick={()=>go(initial(id),true)}><Icon name={icon}/><strong>{label}</strong><small>{desc}</small></button>)}</div></>}
      {section==="dr"&&<DynamicRange/>}
      {section==="dr"&&info&&<section className="panel studio-panel"><h2>Pokrytí DR skladeb</h2>
        <p>{num(info.dr)} / {num(info.tracks)} skladeb s údajem DR</p>
        <button onClick={()=>switchArea("library",initial("tracks","Bez DR",{status:"no_dr"}))}>Zobrazit bez DR ({num(info.tracks-info.dr)})</button></section>}
      {section==="ingest"&&<ImportWorkspace openRelease={id=>switchArea("library",initial("tracks",undefined,{release:id}))}/>}
      {section==="communication"&&<Communication key={refresh}/>}
      {section==="discovery"&&<Discovery mode={props.area==="system"?"settings":props.area==="tools"?"batch":"both"}/>}
      {(section==="manage"||section==="duplicates")&&<Management swap={()=>go(initial(section==="manage"?"duplicates":"manage"))} edit={(items,index)=>props.onEdit(items[index].id,"track",undefined,{items,index})} key={section+refresh} duplicates={section==="duplicates"}/>}
      {section==="system"&&<CoreSettings busy={busy} run={run}/>}
      {section==="devices"&&<Devices {...props}/>}
      {section==="jobs"&&<>
        <section className="panel studio-panel"><h2>Nastavení knihovny</h2>
          {scan}<details><summary>Pokročilé nastavení</summary><label><input type="checkbox" checked={!!info?.full} disabled={!info||busy||running}
            onChange={e=>{
              if(!info)return;
              const full=e.target.checked;
              void act("library.settings",async()=>{
                acceptInfo({...info,full});
                try{await api("/studio/settings","PUT",{full});}
                catch(error){acceptInfo(info);throw error;}
              });
            }}/> Znovu číst tagy i u nezměněných souborů</label>
          <p className="muted">Hudba je pouze pro čtení. Po přechodu na alpha.11 spusťte úplnou indexaci pro doplnění disků, rolí a obalů. Ruční úpravy zůstanou zachované. Potom tuto volbu vypněte.</p></details>
        </section>
        {jobs.length>1&&<details><summary>Historie indexace ({jobs.length-1})</summary>{jobs.slice(1).map(j=><section className="panel s-job" key={j.id}><b>{states[j.state]}</b> · {date(j.started)}
          <ScanProgress job={j}/></section>)}</details>}
      </>}
      {section==="genres"&&<Genres library={library} genres={genres} refresh={refresh} busy={busy} save={act}
        open={g=>go(initial("albums",title(g),{genre:g.main,sub:g.sub}),true)}
        queue={g=>add(title(g),(operation,target)=>enqueue("mapped_genre",g.main,{sub:g.sub},operation,target),false,undefined,true)}/>}
      {playlist&&<div className="s-tools">{listSelect}
        {list&&add(list.name,(operation,target)=>enqueue("playlist",list.id,{playlist_revision:list.revision},operation,target),!list.n)}
      </div>}
      {history&&info&&<details><summary>Statistiky podle zařízení · {num(info.events)} událostí</summary>
        {info.listening.map((r,i)=><p key={i}>{r.name} · {reasons[r.reason]||r.reason} · {num(r.n)}× · {num(Math.round(r.seconds/60))} minut</p>)}
      </details>}
      {url&&!playlist&&<div className="s-tools">
        {Object.keys(params).some(k=>!["release","album","artist"].includes(k))&&<button onClick={()=>{search("");setLoc({...loc,params:Object.fromEntries(Object.entries(params).filter(([k])=>["release","album","artist"].includes(k))),mark:bookmark()});}}>Zrušit filtry</button>}
        <input type="search" placeholder="Hledat v knihovně" aria-label="Hledat" maxLength={200} value={query} onChange={e=>search(e.target.value)}/>
        {history&&<>
          <select aria-label="Období" value={params.period||""} onChange={e=>{
            const period=e.target.value,d=new Date();d.setHours(0,0,0,0);
            d.setDate(d.getDate()-Number(period)+1);
            const next={...params};delete next.period;delete next.after;
            if(period){next.after=String(d.getTime()/1000);next.period=period;}
            setLoc({...loc,params:next,mark:bookmark()});
          }}><option value="">Celá historie</option><option value="1">Dnes</option><option value="7">7 dní</option><option value="30">30 dní</option></select>
          <select aria-label="Přehrávač historie" value={params.device||""} onChange={e=>filter("device",e.target.value)}>
            <option value="">Všechny přehrávače</option>{props.players.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <select aria-label="Ukončení" value={params.reason||""} onChange={e=>filter("reason",e.target.value)}>
            <option value="">Všechna ukončení</option>{Object.entries(reasons).map(([v,n])=><option key={v} value={v}>{n}</option>)}</select>
        </>}
        {props.area!=="playlists"&&<select aria-label="Filtr" value={params.status||"all"} onChange={e=>filter("status",e.target.value)}>
          {Object.entries({all:"Vše",liked:"Oblíbené",disliked:"Nelíbí",available:"Dostupné",missing:"Nedostupné",issues:"Kontrola tagů",no_dr:"Bez DR"}).map(([v,n])=><option key={v} value={v}>{n}</option>)}
        </select>}
        <select aria-label="Žánr" disabled={!genresAt||!genres.length} value={params.genre||""} onChange={e=>filter("genre",e.target.value)}>
          <option value="">{genreError?"Žánry nedostupné":!genresAt?"Načítám žánry…":!genres.length?"Bez žánrů":"Všechny žánry"}</option>{Array.from(new Set(genres.map(g=>g.main).filter(Boolean))).map(g=><option key={g}>{g}</option>)}
        </select>
        {params.genre&&genres.some(g=>g.main===params.genre&&g.sub)&&<select aria-label="Podžánr" value={params.sub||""} onChange={e=>filter("sub",e.target.value)}>
          <option value="">Všechny podžánry</option>{Array.from(new Set(genres.filter(g=>g.main===params.genre&&g.sub).map(g=>g.sub))).map(g=><option key={g}>{g}</option>)}
        </select>}
        <select aria-label="Formát" disabled={!info?.formats.length} value={params.codec||""} onChange={e=>filter("codec",e.target.value)}>
          <option value="">{!info?infoError?"Formáty nedostupné":"Načítám formáty…":info.formats.length?"Formáty":"Bez formátů"}</option>{info?.formats.map(f=><option key={f.codec}>{f.codec}</option>)}
        </select>
        {grid&&<><select aria-label="Řadit podle" value={sort} onChange={e=>filter("sort",e.target.value)}>
          {Object.entries(sortOptions).map(([v,n])=><option key={v} value={v}>{n}</option>)}
        </select>
        <button aria-label="Otočit řazení" onClick={()=>filter("desc",desc==="true"?"false":"true")}><Icon name={desc==="true"?"down":"up"}/></button>
        </>}
        {grouped&&<button onClick={()=>{localStorage.setItem("studio.layout",tiles?"list":"tiles");setTiles(!tiles);}}><Icon name={tiles?"rows":"grid"}/> {tiles?"Seznam":"Dlaždice"}</button>}
      </div>}
      {url&&params.genre&&!playlist&&!history&&<div className="s-tools" aria-label="Procházení žánru">{(["artists","albums","tracks"] as const).map(view=><button key={view} aria-pressed={section===view} onClick={()=>{const next={...params};delete next.sort;delete next.desc;delete next.album;delete next.release;setLoc({...loc,section:view,params:next,mark:bookmark()});show(null);}}>{sections[view]}</button>)}</div>}
      {url&&!playlist&&!history&&<div className="s-alpha">{["","#",..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"].map(k=>
        <button key={k} aria-pressed={(params.letter||"")===k} onClick={()=>filter("letter",k)}>{k||"Vše"}</button>)}</div>}
      {url&&!grid&&bulkTracks&&<div className="s-tools"><span>Vybráno: {picked.length}</span>{add("Vybrané skladby",bulkQueue,!picked.length)}<button disabled={busy} onClick={()=>void run("studio.select_all",selectAll)}>Vybrat vše</button><button disabled={!picked.length} onClick={()=>{selectionEpoch.current++;setPicked([]);}}>Zrušit výběr</button>
        <button disabled={busy||!picked.length} onClick={()=>openList({ids:[...picked],kind:selectionKind})}>Do playlistu</button>
        
        </div>}
      {toList&&<Modal title="Přidat výběr do playlistu" close={()=>openList(null)}>{listSelect}<button disabled={busy||!list||!toList.ids.length} onClick={()=>{const selection=toList;openList(null);addSelection(selection.ids,selection.kind);}}>Přidat výběr</button></Modal>}
      {loadingDetail&&<p role="status">{loadingDetail}</p>}
      {entity&&<Modal title={entity.name||"Hudební encyklopedie"} close={close}>
        <button onClick={()=>fetchSources(true)}>Získat údaje</button>
        {acquire&&<SourceDialog track={entity.track} kind={entity.kind} name={entity.name||""} request={1} close={()=>fetchSources(false)} onArticle={()=>reloadArticle(n=>n+1)}/>}
        <Article reload={articleVersion} track={entity.track} initialKind={entity.kind} direct reading/>
        <button onClick={()=>props.onEdit(entity.track,entity.kind,entity.row)}>Upravit ve Studiu</button>
      </Modal>}
      {url&&<Stream<Row> key={url+":"+refresh+":"+grid} url={url} mark={loc.mark} header={!grid?<div className={"s-table"+(history?" s-history-table":"")}><table>{columns}<thead><tr>{bulkTracks&&<th aria-label="Výběr"/>}{!grouped&&!playlist&&<th className="s-track-number">{sortHead("disc","#")}</th>}<th>{sortHead("name",grouped?"Název":"Skladba")}</th>{section!=="artists"&&<th>{sortHead("artist","Interpret")}</th>}<th>{grouped?sortHead("count","Obsah"):history?sortHead("recent","Poslech"):sortHead("album","Album")}</th><th>{sortHead("duration","Délka")}</th>{!grouped&&<th>{playlist?"Pořadí":sortHead("codec","Formát")}</th>}{!grouped&&!playlist&&<th>{sortHead("dr","DR")}</th>}<th>{library?"Fronta":"Detail"}</th></tr></thead></table></div>:undefined} render={data=><>
        {!data.total?<p className="muted">Žádné položky.</p>:grid?<div className="s-tiles">
          {data.items.map(r=><article key={r.id}><button onClick={()=>open(r)}>
            {r.covers?<span className={"s-mosaic s-mosaic-"+r.covers.split(",").length}>{r.covers.split(",").map(id=><React.Fragment key={id}>{cover(id)}</React.Fragment>)}</span>:r.cover?cover(r.cover):<span className="s-initial">{r.name[0]}</span>}
            <b title={r.folder||r.name}>{r.name}</b>{r.cover&&<small>{r.artist}</small>}<small>{summary(r)}</small>
          </button>{queueRow(r)}</article>)}
        </div>:<div className={"s-table"+(history?" s-history-table":"")}><table>{columns}

          <tbody>{data.items.map((r,i)=><React.Fragment key={r.event_id||r.item_id||r.id}>
            {params.release&&sort==="disc"&&(!i||data.items[i-1].disc!==r.disc)&&<tr className="day-row"><td colSpan={9}>{r.disc?"Disk "+r.disc:"Disk neurčen · ke kontrole"}</td></tr>}
            {history&&sort==="recent"&&(!i||new Date(data.items[i-1].ended!*1000).toDateString()!==new Date(r.ended!*1000).toDateString())&&<tr className="day-row"><td colSpan={8}>{new Date(r.ended!*1000).toLocaleDateString("cs-CZ",{weekday:"long",day:"numeric",month:"long",year:"numeric"})}</td></tr>}
            <tr>
            {bulkTracks&&<td><input type="checkbox" aria-label={"Vybrat "+r.name} disabled={!!r.since} checked={picked.includes(rowKey(r))} onChange={e=>{const checked=e.target.checked;setPicked(old=>checked?[...old,rowKey(r)]:old.filter(id=>id!==rowKey(r)));}}/></td>}
            {!grouped&&!playlist&&<td className="s-track-number">{r.track||""}</td>}<td><button className="s-title" title={r.folder||r.name} onClick={()=>open(r)}>{r.name}
              {!!r.preference&&<span className={r.preference===1?"fav-up":"fav-down"} title={r.preference===1?"Líbí":"Nelíbí"}><Icon name={r.preference===1?"like":"dislike"}/></span>}</button>
              {history&&<small>{r.album}</small>}
              
              {!!r.since&&<em>Nedostupné</em>}{r.issues&&<em>Kontrola · {reason(r.issues)}</em>}</td>
            {section!=="artists"&&<td>{r.artist}</td>}<td>{grouped?summary(r):history?<>{sort==="recent"?new Date(r.ended!*1000).toLocaleTimeString("cs-CZ"):date(r.ended!)}
            {!!r.duration&&<progress aria-label="Poslechnuto" max={r.duration} value={Math.min(r.elapsed||0,r.duration)}/>}<small>{r.player} · {reasons[r.reason!]||r.reason} · {clock(r.elapsed)}</small></>:r.album}</td>
            <td>{grouped?albumTime(r.duration):clock(r.duration)}</td>
            {!grouped&&<td>{playlist?(r.position??0)+1:r.codec}</td>}{!grouped&&!playlist&&<td>{dr(r.dr)}</td>}
            <td>{queueRow(r)}</td>
          </tr></React.Fragment>)}</tbody>
        </table></div>}
      </>}/>}
      {detail&&<section className="panel studio-panel s-detail" role="region" aria-label="Detail skladby">
        <div className="s-tools"><h2>{detail.title}</h2><button onClick={()=>show(null)}><Icon name="close"/> Zavřít</button></div>
        <div className="s-detail-summary">{cover(detail.id)}<p>{detail.artist} · {detail.album} · {String(detail.year??"").slice(0,4)} {detail.edition}</p></div>
        <div className="s-tools">{[1,-1].map(value=><button key={value} className={value===1?"rate-up":"rate-down"} disabled={busy} aria-pressed={detail.preference===value}
          onClick={()=>{const preference=detail.preference===value?0:value;void act("studio.rate",async()=>{
            await api("/tracks/"+detail.id+"/preference","PUT",{value:preference});show({...detail,preference});
          });}}><Icon name={value===1?"like":"dislike"}/> {value===1?"Líbí":"Nelíbí"}</button>)}
          {add(detail.title,(operation,target)=>enqueue("selection","",{track_ids:[detail.id]},operation,target),!!detail.since)}
          {!playlist&&<>{listSelect}<button disabled={busy||!list} onClick={()=>addSelection([detail.id],"track")}>Přidat do playlistu</button></>}
        </div>
        <dl>{Object.entries({
          "Album interpret":detail.album_artist,"Disk / skladba":[detail.disc||"—",detail.track||"—"].join(" / "),
          "Žánr":detail.genres.map(g=>[g.main,g.sub].filter(Boolean).join(" / ")).join(", "),
          "Formát":[detail.codec,detail.sample_rate&&num(detail.sample_rate/1000)+" kHz",detail.bits&&detail.bits+" bit",detail.channels&&detail.channels+" kan."].filter(Boolean).join(" · "),
          "DR skladby / vydání":dr(detail.dr)+" / "+dr(detail.album_dr),
          "Původ DR":(detail.dr_source==="tag"?"Tag":detail.dr_source?"Měření Resoneth":"—")+" / "+(detail.album_dr_source==="tag"?"Tag":detail.album_dr_source?"Měření Resoneth":"—"),
          "Délka":clock(detail.duration),"Soubor":detail.path,"Velikost":num(detail.size/1e6)+" MB","Kontrola":reason(detail.issues||""),
          "Poslech":detail.events+"× · "+duration(detail.listened),"Naposledy":detail.last&&date(detail.last)
        }).map(([k,v])=><React.Fragment key={k}><dt>{k}</dt><dd>{v||"—"}</dd></React.Fragment>)}</dl>
        {message&&<small>{message}</small>}
        <button onClick={()=>openSource(detail.id)}>Získat údaje</button>
        {sourceTrack===detail.id&&<SourceDialog track={detail.id} name={detail.title} kind="track" request={1} close={()=>openSource("")} onArticle={()=>reloadArticle(n=>n+1)}/>}
        <Article key={"info"+detail.id} track={detail.id} reload={articleVersion} reading/>
        <button onClick={()=>props.onEdit(detail.id,"track")}>Upravit ve Studiu</button>
      </section>}
    </div>
  </div>;
}

function summary(r:Row){
  return [r.edition,r.folder?.split("/").at(-1)!==r.edition&&r.folder?.split("/").at(-1),String(r.year??"").slice(0,4),tracks(r.n),r.editions!>1&&r.editions+" vyd.",r.folder&&disks(r.discs),!!r.unknown_disc&&"Ověřit disk",r.codec,r.bits&&r.bits+" bit",r.sample_rate&&decimal(r.sample_rate/1000,3)+" kHz",
    !!r.compilation&&"Kompilace",!!r.soundtrack&&"Soundtrack",!!r.tag_conflict&&"Rozpor roku nebo edice",r.dr_conflict?"Rozpor DR":r.album_dr&&dr(r.album_dr)].filter(Boolean).join(" · ");
}

function Modal({title,close,children}:{title:string;close:()=>void;children:React.ReactNode}){
  const ref=useRef<HTMLDialogElement>(null);
  useEffect(()=>{const dialog=ref.current!;dialog.showModal();return ()=>dialog.close();},[]);
  return <dialog className="entity-dialog" ref={ref} onCancel={close} aria-label={title}>
    <div className="s-tools"><h2 style={{flex:1}}>{title}</h2><button onClick={close}>Zavřít</button></div>{children}</dialog>;
}

function QueueMenu({name,onChoose,disabled,selected,players,saveList,direct}:{direct:boolean;saveList?:()=>void;name:string;onChoose:(operation:string,target:Player)=>void;disabled:boolean;selected?:Player;players:Player[]}){
  const [other,choose]=useState("");
  const target=other?players.find(p=>p.id===other):selected;
  useEffect(()=>{setPos(null);},[selected?.id]);
  const trigger=useRef<HTMLButtonElement>(null);
  const menu=useRef<HTMLDivElement>(null);
  const [pos,setPos]=useState<{left:number;top:number}|null>(null);
  useEffect(()=>{
    if(!pos)return;
    menu.current?.querySelector("button")?.focus();
    const close=()=>setPos(null);
    const outside=(e:PointerEvent)=>{if(!menu.current?.contains(e.target as Node)&&!trigger.current?.contains(e.target as Node))close();};
    const key=(e:KeyboardEvent)=>{if(e.key==="Escape"){close();trigger.current?.focus();}};
    document.addEventListener("pointerdown",outside);document.addEventListener("keydown",key);
    window.addEventListener("resize",close);window.addEventListener("scroll",close,true);
    return ()=>{document.removeEventListener("pointerdown",outside);document.removeEventListener("keydown",key);window.removeEventListener("resize",close);window.removeEventListener("scroll",close,true);};
  },[pos]);
  return <>{(saveList||direct)&&<button className="entity-info playlist-add" title="Přidat na konec fronty" aria-label={"Na konec fronty · "+name}
    disabled={disabled||!selected?.online} onClick={()=>selected&&onChoose("append",selected)}><Icon name="plus"/></button>}
    <button ref={trigger} className="s-add" disabled={disabled} aria-label={"Fronta · "+name} title="Operace fronty" aria-expanded={!!pos} onClick={()=>{const r=trigger.current!.getBoundingClientRect();choose("");setPos(pos?null:{left:Math.max(8,Math.min(r.right-240,innerWidth-248)),top:Math.max(8,Math.min(r.bottom+4,innerHeight-255))});}}>{name==="Náhodný výběr"?<Icon name="sample"/>:<Icon name="list"/>}</button>
    {pos&&!disabled&&createPortal(<div ref={menu} className="s-queue-menu" style={pos} role="group" aria-label="Operace fronty">
      <small>Cíl · {target?.name||"Nevybrán"} {!target?.online&&" · offline"}</small>
      <select aria-label="Odeslat do jiného přehrávače" value={other} onChange={e=>choose(e.target.value)}>
        <option value="">Aktivní přehrávač</option>
        <optgroup label="Odeslat do jiného přehrávače">{players.filter(p=>p.id!==selected?.id).map(p=><option key={p.id} disabled={!p.online} value={p.id}>{p.name}{!p.online&&" · offline"}</option>)}</optgroup>
      </select>{[["append","Přidat do fronty"],["insert","Přehrát jako další"],["replace","Vyčistit a přidat"]].map(([value,label])=><button key={value} disabled={!target?.online} onClick={()=>{setPos(null);trigger.current?.focus();if(target?.online)onChoose(value,target);}}>{label}</button>)}
      {saveList&&<button onClick={()=>{setPos(null);saveList();}}>Přidat do playlistu</button>}</div>,document.body)}</>;
}
