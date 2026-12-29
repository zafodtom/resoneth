import {confirmAction} from "./confirm";
import {LyricsPanel} from "./LyricsPanel";
import {Article} from "./Article";
import React,{useEffect,useLayoutEffect,useState,useCallback,useMemo,useRef} from "react";
import {api,endpoint,clock,record,type Track,type Player,type Queue,type Now} from "./api";
import {Artwork,Pager,usePolling,type Action} from "./ui";
import {Icon} from "./Icon";
import {sourceFormat,outputFormat,progressAt,trackDuration} from "./audio";
import {followTarget,followIndex,type FollowSample} from "./queueFollow";

const SourceDialog=React.lazy(()=>import("./SourcePanel").then(m=>({default:m.SourceDialog})));
const lastState=new Map<string,Now>();
const blankNow:Now={online:false,track:null,cursor:0,total:0,mode:"sequential"};
const tabs=["artist","album","track","lyrics","search"] as const;
type Tab=typeof tabs[number];
type Scope="all"|"artist"|"album"|"genre"|"selection";
type Edition={album:string;album_artist:string;tracks:number;anchor?:string;year?:string;edition?:string};
type Quick={anchor?:string;scope:Scope;value:string;artist?:string;track?:Track;addOnly?:boolean};
type Page<T>={items:T[];total:number};
const emptyPage={items:[],total:0};
const labels={artist:"Interpret",album:"Album",track:"Skladba",lyrics:"Text",search:"Hledat"};
const size=30;

export function Playback({studio,player,players,run,busy,onTransferred,onStatus}:{studio:(id:string,kind:"artist"|"album"|"track")=>void;player:Player;players:Player[];run:Action;busy:boolean;onTransferred:(player:Player,warning?:string|null)=>void;onStatus:(id:string,status:Pick<Player,"online"|"state"|"mpd">)=>void}){
  const base=endpoint(player.id);
  const [stateRefresh,setStateRefresh]=useState(0);
  const {value:now,error,receivedAt,accept}=usePolling(useCallback(()=>api<Now>(base+"/now-playing"),[base]),500,lastState.get(player.id)??blankNow,stateRefresh);
  useLayoutEffect(()=>{if(receivedAt&&!error)lastState.set(player.id,now);},[player.id,receivedAt,now,error]);
  const [transition,setTransition]=useState(false);
  const [queueLoading,setQueueLoading]=useState(true);
  const [queueKnown,setQueueKnown]=useState(false);
  const offset=0;
  const loadQueue=async():Promise<Queue>=>{
    const first=await api<Queue>(base+"/queue?limit=200&offset=0");
    const items=first.items.slice();
    for(let i=200;i<first.total;i+=800){
      const pages=await Promise.all(Array.from({length:Math.min(4,Math.ceil((first.total-i)/200))},(_,j)=>api<Queue>(base+"/queue?limit=200&offset="+(i+j*200))));
      for(const page of pages){if(page.revision!==first.revision||page.total!==first.total)throw Error("Fronta se během načítání změnila.");items.push(...page.items);}
    }
    return {...first,items};
  };
  const [queue,setQueue]=useState<Queue>({revision:0,cursor:0,total:0,items:[],mode:"sequential"});
  const [refresh,setRefresh]=useState(0);
  const [moving,setMoving]=useState(false);
  const [settling,setSettling]=useState(false);
  const [moveError,setMoveError]=useState("");
  const [queueError,setQueueError]=useState("");
  const moveState=useRef<{active:boolean;generation:number;revision:number;settling?:boolean;pending:{id:string;to?:number}[]}>({active:false,generation:0,revision:0,pending:[]});
  const queueRef=useRef(queue);
  const drag=useRef<{id:string;pointer:number;target:number|null;from:number;x:number;y:number;frame:number;rows:HTMLElement;ghost:HTMLElement;height:number}|null>(null);
  const [dragFrom,setDragFrom]=useState<number|null>(null);
  
  const [scrollTop,setScrollTop]=useState(0);
  const [viewport,setViewport]=useState(600);
  const rowsRef=useRef<HTMLDivElement>(null);
  useEffect(()=>{const el=rowsRef.current;if(!el)return;const observer=new ResizeObserver(()=>setViewport(el.clientHeight));observer.observe(el);setViewport(el.clientHeight);return()=>observer.disconnect();},[]);
  const [panel,choosePanel]=useState("play");
  const restored=useRef(false);
  useLayoutEffect(()=>{
    if(!queueKnown||!rowsRef.current?.clientHeight||restored.current)return;
    restored.current=true;
    const saved=Number(sessionStorage.getItem(base+".scroll."+queue.revision));
    if(saved>0){rowsRef.current.scrollTop=saved;setScrollTop(rowsRef.current.scrollTop);}
  },[base,queueKnown,queue.revision,panel]);
  const [dragTarget,setDragTarget]=useState<number|null>(null);
  const [dragId,setDragId]=useState<string|null>(null);
  const endDrag=()=>{const d=drag.current;if(d){cancelAnimationFrame(d.frame);d.ghost.remove();}drag.current=null;setDragTarget(null);setDragId(null);setDragFrom(null);};
  useEffect(()=>()=>{const d=drag.current;if(d){cancelAnimationFrame(d.frame);d.ghost.remove();drag.current=null;}},[]);
  const showQueue=(q:Queue)=>{queueRef.current=q;setQueue(q);setQueueKnown(true);};
  const [query,setQuery]=useState("");
  const [searchPage,setSearchPage]=useState(0);
  const [library,setLibrary]=useState<Page<Track>>(emptyPage);
  const searchTerm=query.trim();
  const hasSearch=/[\p{L}\p{N}]/u.test(searchTerm);
  const [resultKey,setResultKey]=useState("");
  const searchKey=JSON.stringify([searchTerm,searchPage]);
  const [searchError,setSearchError]=useState("");
  const [searchLoading,setSearchLoading]=useState(false);
  const [tab,setTab]=useState<Tab>(()=>{const s=localStorage.getItem("resoneth.player.tab") as Tab;return tabs.includes(s)?s:"track";});
  const [saveList,setSaveList]=useState<{revision:number;total:number;name:string}|null>(null);
  const [choices,setChoices]=useState<{name:string;id:string;revision:number}[]>([]);
  const [listDestination,setDestination]=useState("");
  const existing=choices.find(l=>l.id===listDestination);
  useEffect(()=>{
    if(!saveList)return;
    let live=true;
    api<typeof choices>("/studio/playlists").then(r=>{if(live)setChoices(r);}).catch(e=>{if(live)setSaveError(String(e));});
    return ()=>{live=false;};
  },[!!saveList]);
  const [savedList,setSavedList]=useState("");
  const [saveError,setSaveError]=useState("");
  useEffect(()=>{if(!savedList)return;const timer=window.setTimeout(()=>setSavedList(""),3500);return ()=>window.clearTimeout(timer);},[savedList]);
  const [target,setTarget]=useState(player.id);
  const [quick,setQuick]=useState<Quick|null>(null);
  const [operation,setOperation]=useState("replace");
  const [mode,setMode]=useState("sequential");
  const [start,setStart]=useState(true);
  const movePlayback=(id:string)=>run("player.transfer",async()=>{
    const destination=players.find(p=>p.id===id&&p.id!==player.id&&p.online);
    if(!destination||!track?.entry_id||now.revision===undefined||
       (now.state!=="play"&&now.state!=="pause"&&now.state!=="stop"))return;
    const target=await api<Player & {queue_revision:number;queue_total:number}>(endpoint(destination.id)+"/status");
    if(!target.online||target.mpd!=="ok")
      throw Error("Cílový přehrávač není dostupný.");
    try{
      const result=await api<{warning?:string|null}>(base+"/transfer","POST",{
        target_id:destination.id,source_revision:now.revision,target_revision:target.queue_revision,
        entry_id:track.entry_id,state:now.state
      });
      onTransferred(destination,result.warning);

    }finally{setStateRefresh(n=>n+1);}
  });
  const [infoPage,setInfoPage]=useState(0);
  const [albums,setAlbums]=useState<Page<Edition>>(emptyPage);
  const [albumTracks,setAlbumTracks]=useState<Page<Track>>(emptyPage);
  const [infoError,setInfoError]=useState("");
  const [infoLoading,setInfoLoading]=useState(false);
  const track=now.track;
  const artist=track?.artist||track?.album_artist||"";
  const albumArtist=track?.album_artist??"";
  const album=track?.album??"";
  const entry=track?.entry_id??track?.id;
  const duration=trackDuration(now);
  const playing=now.state==="play";
  const protectedCursor=now.queue_unlocked?-1:now.cursor;
  const online=!!receivedAt&&now.online&&!error;
  useEffect(()=>{
    if(!receivedAt)return;
    document.title=[!now.online?"Nedostupný":now.state==="play"?"▶":now.state==="pause"?"Ⅱ":"■",now.track?.title,now.track?.artist,"Resoneth"].filter(Boolean).join(" · ");
  },[receivedAt,now]);
  const degraded=online&&now.mpd!=="ok";
  useLayoutEffect(()=>{if(receivedAt&&!error)onStatus(player.id,{online,state:now.state,mpd:now.mpd});},[player.id,online,now.state,now.mpd,onStatus,!!receivedAt,error]);
  const moveDisabled=busy||!online||degraded||queueLoading||settling;
  const disabled=busy||!online||degraded||moving;
  const queueDisabled=disabled||queueLoading;
  const follow=useRef<FollowSample|null>(null);
  const pendingFollow=useRef<number|null>(null);
  // Both effects run in declaration order before paint, including same-page advances.
  useLayoutEffect(()=>{
    if(!online||degraded){pendingFollow.current=null;follow.current=null;return;}
    const current={base,cursor:now.cursor,state:now.state,unlocked:!!now.queue_unlocked,entry};
    const previous=follow.current;
    follow.current=current;
    if(previous?.base!==base||now.state!=="play")pendingFollow.current=null;
    const target=followTarget(previous,current);
    if(target===null)return;
    if(drag.current||moveState.current.active){pendingFollow.current=null;return;}
    pendingFollow.current=target;
  },[base,online,degraded,now.cursor,now.state,now.queue_unlocked,entry]);
  useLayoutEffect(()=>{
    const position=pendingFollow.current,el=rowsRef.current;
    if(position===null||!el||queueLoading||drag.current||moveState.current.active)return;
    if(now.revision!==undefined&&queue.revision!==now.revision)return;
    const index=followIndex(position,offset,queue.items,queue.total,true);
    if(index===null)return;
    el.scrollTop=index*48;setScrollTop(el.scrollTop);pendingFollow.current=null;
  },[queue,queueLoading,offset,base,online,degraded,now.revision,now.cursor,now.state,now.queue_unlocked,entry,viewport]);

  useEffect(()=>{let done=false;const generation=moveState.current.generation;if(moveState.current.active)return;setQueueLoading(true);loadQueue().then(q=>{
    if(!done&&!moveState.current.active&&generation===moveState.current.generation){showQueue(q);setQueueError("");}
  }).catch(e=>{if(!done&&!moveState.current.active&&generation===moveState.current.generation)setQueueError(String(e));}).finally(()=>{if(!done)setQueueLoading(false);});return()=>{done=true;};},[base,now.revision,now.total,refresh,error]);
  useEffect(()=>{
    if(tab!=="search")return;
    setSearchError("");
    if(!hasSearch){setLibrary(emptyPage);setResultKey("");setSearchLoading(false);return;}
    let done=false;setSearchLoading(true);
    const timer=setTimeout(()=>{api<Page<Track>>("/library?limit="+size+"&offset="+searchPage*size+"&q="+encodeURIComponent(searchTerm)).then(data=>{
      if(!done){setLibrary(data);setResultKey(searchKey);setSearchLoading(false);}
    }).catch(e=>{if(!done){setSearchError(String(e));setResultKey(searchKey);setSearchLoading(false);}});},200);
    return()=>{done=true;clearTimeout(timer);};
  },[tab,searchTerm,hasSearch,searchPage,searchKey,error]);
  useEffect(()=>{setInfoPage(0);},[tab,artist,albumArtist,album]);
  useEffect(()=>{
    if(tab!=="artist"&&tab!=="album")return;
    if(!artist||!track)return;
    let done=false;setInfoLoading(true);setInfoError("");
    const params=new URLSearchParams({artist:tab==="artist"?artist:albumArtist,artist_track:track.id,limit:String(size),offset:String(infoPage*size)});
    const request=tab==="artist"?api<Page<Edition>>("/library/albums?by_release=true&"+params).then(v=>{if(!done)setAlbums(v);}):
      api<Page<Track>>("/library?limit="+size+"&offset="+infoPage*size+"&edition_track="+encodeURIComponent(track.id)).then(v=>{if(!done)setAlbumTracks(v);});
    request.catch(e=>{if(!done)setInfoError(String(e));}).finally(()=>{if(!done)setInfoLoading(false);});
    return()=>{done=true;};
  },[tab,artist,albumArtist,album,infoPage,track?.id,error]);
  useEffect(()=>{
    if(!quick)return;
    const onKey=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!busy)setQuick(null);};
    window.addEventListener("keydown",onKey);return()=>window.removeEventListener("keydown",onKey);
  },[quick,busy]);

  const changeTab=(next:Tab)=>{setTab(next);localStorage.setItem("resoneth.player.tab",next);record("panel."+next,"playback",player.id);};
  const send=(action:string,data:object={})=>run("transport."+action,async()=>{const changing=["next","previous","select"].includes(action);if(changing)setTransition(true);try{const result=await api<Now>(base+"/transport","POST",{action,...data});if(changing&&"track" in result)accept(result);}finally{setStateRefresh(n=>n+1);if(changing)setTransition(false);}});
  const update=async(body:object)=>{if(queueLoading)throw Error("Fronta se načítá.");await api(base+"/queue","POST",{revision:queue.revision,...body});setRefresh(n=>n+1);setStateRefresh(n=>n+1);};
  const moveTrack=(id:string|undefined,to:number)=>{
    const state=moveState.current,q=queueRef.current;
    if(!id||moveDisabled||state.settling)return;
    const from=q.items.findIndex(t=>t.entry_id===id),target=to-offset;
    if(from<0||target<0||target>=q.items.length||to<=protectedCursor||(q.items[from].position??0)<=protectedCursor||from===target)return;
    const items=q.items.slice();items.splice(target,0,items.splice(from,1)[0]);
    showQueue({...q,items:items.map((t,i)=>({...t,position:offset+i}))});
    enqueueEdit(id,to);
  };
  const removeTrack=(id:string|undefined)=>{
    const q=queueRef.current,state=moveState.current;
    if(!id||moveDisabled||state.settling||drag.current)return;
    const index=q.items.findIndex(t=>t.entry_id===id);
    if(index<0||(q.items[index].position??0)<=protectedCursor)return;
    showQueue({...q,total:q.total-1,items:q.items.filter(t=>t.entry_id!==id).map((t,i)=>({...t,position:offset+i}))});
    enqueueEdit(id);
  };
  const enqueueEdit=(id:string,to?:number)=>{
    const state=moveState.current,q=queueRef.current;
    state.pending.push({id,to});setMoveError("");record(to===undefined?"queue.remove":"queue.move","playback",player.id);
    if(state.active)return;
    state.active=true;state.generation++;state.revision=q.revision;setMoving(true);
    void (async()=>{
      try{
        while(state.pending.length){
          const next=state.pending.shift()!;
          const result=await api<Queue>(base+"/queue","POST",{revision:state.revision,operation:next.to===undefined?"remove":"move",move_id:next.id,move_to:next.to});
          state.revision=result.revision;
        }
      }catch(e){state.pending=[];setMoveError("Změnu fronty se nepodařilo potvrdit: "+String(e));}
      finally{
        state.settling=true;setSettling(true);
        try{const actual=await loadQueue();showQueue(actual);setQueueError("");}
        catch(e){setQueueError("Frontu nelze ověřit: "+String(e));setRefresh(n=>n+1);}
        state.active=false;state.settling=false;setSettling(false);state.generation++;setMoving(false);
      }
    })();
  };
  const dragPosition=(_x:number,y:number)=>{
    const el=rowsRef.current;if(!el)return null;
    const rect=el.getBoundingClientRect();
    const pos=offset+Math.floor((y-rect.top+el.scrollTop)/48);
    return Number.isInteger(pos)&&pos>protectedCursor&&pos>=offset&&pos<offset+queue.items.length?pos:null;
  };
  const dragFrame=()=>{
    const d=drag.current;if(!d)return;
    const rect=d.rows.getBoundingClientRect();
    const edge=56;
    if(d.x>=rect.left&&d.x<=rect.right&&d.y>=rect.top-edge&&d.y<=rect.bottom+edge){
      const speed=d.y<rect.top+edge?-Math.min(24,(rect.top+edge-d.y)/3):d.y>rect.bottom-edge?Math.min(24,(d.y-rect.bottom+edge)/3):0;
      if(speed)d.rows.scrollTop+=speed;
    }
    d.ghost.style.transform=`translate3d(${d.x+12}px,${d.y+12}px,0)`;
    const target=dragPosition(d.x,Math.max(rect.top+1,Math.min(rect.bottom-1,d.y)));
    d.target=d.x>=rect.left&&d.x<=rect.right&&d.y>=rect.top-edge&&d.y<=rect.bottom+edge?target:null;
    setDragTarget(d.target);
    d.frame=requestAnimationFrame(dragFrame);
  };
  const add=(t:Track,op:string,play=false)=>run("queue."+op,()=>update({track_ids:[t.id],operation:op,start:play}));
  const openQuick=(q:Quick,addOnly=false)=>{
    setTarget(player.id);setQuick({...q,addOnly});setOperation(addOnly?"append":"replace");
    setMode(q.scope==="all"?"random":"sequential");setStart(false);
    record("queue.quick_open","playback",player.id);
  };
  const openSearchAdd=(t:Track)=>openQuick({scope:"selection",value:t.title,track:t},true);
  const format=outputFormat(now);
  const searchRow=(t:Track)=><div key={t.id} className="track-row">
    <button className="track-main" disabled={queueDisabled} title="Vložit jako následující skladbu" onClick={()=>add(t,"insert")}>
      <span className="index"><Icon name="list"/></span><span><b title={t.title}>{t.title}</b><small title={[t.artist,t.album,String(t.year??"").slice(0,4),t.edition,sourceFormat(t),t.path].filter(Boolean).join(" · ")}>{[t.artist,t.album,String(t.year??"").slice(0,4),t.edition,sourceFormat(t)].filter(Boolean).join(" · ")}</small></span>
    </button><span className="track-time">{clock(t.duration)}</span>
    <div className="row-actions"><button title="Přidat skladbu, album nebo interpreta" aria-label={"Přidat do fronty: "+t.title} disabled={disabled} onClick={()=>openSearchAdd(t)}><Icon name="plus"/></button></div>
  </div>;
  const firstVisible=Math.max(0,Math.floor(scrollTop/48)-12);
  const lastVisible=Math.min(queue.items.length,Math.ceil((scrollTop+viewport)/48)+12);
  const visible=queue.items.slice(firstVisible,lastVisible);
  const pinned=dragId?queue.items.find(t=>t.entry_id===dragId):undefined;
  if(pinned&&!visible.some(t=>t.entry_id===dragId))visible.push(pinned);
  const [acquire,openSources]=useState(false),[revision,reloadArticle]=useState(0);
  useEffect(()=>openSources(false),[entry,tab]);
  const actions=track&&<div className="info-actions">
    <button aria-label="Získat údaje" onClick={()=>openSources(true)}><Icon name="refresh"/></button>
    <button aria-label="Otevřít ve Studiu" onClick={()=>studio(track.id,tab==="album"||tab==="artist"?tab:"track")}><Icon name="edit"/></button>
  </div>;
  return <div className="playback" data-panel={panel}>
    <div className="mobile-tabs">{Object.entries({play:"Přehrávání",queue:"Fronta",detail:"Informace"}).map(([k,label])=><button key={k} aria-pressed={k===panel} onClick={()=>choosePanel(k)}>{label}</button>)}</div>
    {acquire&&track&&tab!=="search"&&tab!=="lyrics"&&<React.Suspense fallback="Načítám…">
      <SourceDialog key={track.id+tab} track={track.id} kind={tab} request={1}
        name={tab==="artist"?artist:tab==="album"?album:track.title}
        onArticle={()=>reloadArticle(n=>n+1)} close={()=>openSources(false)}/>
    </React.Suspense>}
    <section className={"hero"+(transition?" transitioning":"")} aria-busy={transition}>
      <Artwork track={track}/>
      <div className="now">
        <h1 title={track?.title}>{track?.title??(error?"Stav přehrávače není dostupný":!receivedAt?"Načítám přehrávač…":!now.online?"Přehrávač offline":"Připraveno k přehrávání")}</h1>
        <h2>{track?<button className="text-button" disabled={disabled||!artist} title="Přehrát nebo přidat skladby interpreta" onClick={()=>openQuick({scope:"artist",value:artist,anchor:track.id})}>{track.artist||artist}</button>:receivedAt&&now.online&&!error?"Vyberte hudbu z knihovny":""}</h2>
        {track&&<p className="album"><button className="text-button" disabled={disabled||!album||!albumArtist} title="Přehrát nebo přidat album" onClick={()=>openQuick({scope:"album",value:album,artist:albumArtist,anchor:track.id})}>{album}</button>
          {track.genre&&<> · <button className="text-button" disabled={disabled} title="Přehrát nebo přidat skladby žánru" onClick={()=>openQuick({scope:"genre",value:track.genre})}>{track.genre}</button></>}</p>}
        <div className="audio-info">{track&&<span>{sourceFormat(track)} · DR {track.dr?.replace(/^DR\s*/i,"")||"—"}</span>}
        <div className="statusline"><span className={"dot "+(degraded?"degraded":online?"online":"")}/>
          {error?"Stav se nepodařilo obnovit":!receivedAt?"Zjišťuji stav…":!online?"Offline":degraded?(now.audio==="RUNNING"?"Zvuk běží · ovládání MPD nedostupné (poslední známý stav)":"Ovládání MPD nedostupné"):playing?"Přehrává se":now.state==="pause"?"Pozastaveno":"Zastaveno"}
        </div>
        </div>
        <Timeline key={entry??"empty"} elapsed={now.state==="stop"||now.queue_unlocked?0:now.elapsed??0} duration={duration} receivedAt={receivedAt} playing={playing&&online&&!degraded} frozen={transition} disabled={disabled||!track||!duration||!(playing||now.state==="pause")} onSeek={position=>send("seek",{position})}/>
        <div className="transport">
          <button title="Předchozí skladba" aria-label="Předchozí skladba" disabled={disabled||now.cursor===0} onClick={()=>send("previous")}><Icon name="previous"/></button>
          <button className="play" title={playing?"Pauza":"Přehrát"} aria-label={playing?"Pauza":"Přehrát"} disabled={disabled||!track} onClick={()=>send(playing?"pause":"play")}><Icon name={playing?"pause":"play"}/></button>
          <button title="Další skladba" aria-label="Další skladba" disabled={disabled||now.cursor+1>=now.total} onClick={()=>send("next")}><Icon name="next"/></button>
          <button title="Zastavit" aria-label="Zastavit" disabled={disabled||!track} onClick={()=>send("stop")}><Icon name="stop"/></button>
          <button title="Náhodné přehrávání fronty" aria-label="Náhodné přehrávání fronty" aria-pressed={queue.mode==="random"} className={queue.mode==="random"?"chosen":""} disabled={queueDisabled||!queue.total} onClick={()=>run("queue.mode",()=>update({operation:"mode",mode:queue.mode==="random"?"sequential":"random"}))}><Icon name="shuffle"/></button>
          {players.some(p=>p.id!==player.id&&p.online)&&<label className="move-player" title="Přesunout přehrávání na jiné zařízení; přepíše cílovou frontu.">
            <Icon name="transfer"/>
            <select aria-label="Cílový přehrávač" value="" disabled={queueDisabled||settling||!track?.entry_id||(!playing&&now.state!=="pause"&&now.state!=="stop")}
              onChange={e=>{if(e.target.value)void movePlayback(e.target.value);}}>
              <option value="" disabled>Přesunout · nahradí frontu cíle</option>
              {players.filter(p=>p.id!==player.id&&p.online).map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
            </select></label>}
          <div className="spacer"/>{track&&<>
            <button title="Líbí" aria-label="Líbí" aria-pressed={track.preference===1} className={track.preference===1?"chosen":""} disabled={busy} onClick={()=>run("rating.like",()=>api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===1?0:1}))}><Icon name="like"/></button>
            <button title="Nelíbí" aria-label="Nelíbí" aria-pressed={track.preference===-1} className={track.preference===-1?"chosen":""} disabled={busy} onClick={()=>run("rating.dislike",()=>api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===-1?0:-1}))}><Icon name="dislike"/></button>
          </>}
        </div>
        {(error||now.storage==="not_mounted"||(now.error&&!degraded))&&<p className="warning">{error?"Poslední stav může být zastaralý":now.storage==="not_mounted"?"Hudební úložiště není připojeno":now.error}</p>}
      </div>
    </section>
    <div className="panels">
      <section className="panel queue-panel">
        <div className="panel-head"><h2>Fronta <small>{queueKnown?queue.total.toLocaleString("cs"):"—"}</small></h2>
          <div className="queue-head-actions">
          <small className="queue-saving" role="status" style={{visibility:moving||queueLoading?"visible":"hidden"}}>{moving?"Ukládám…":"Načítám…"}</small>
          <button className="sample" title="100 náhodných skladeb" aria-label="100 náhodných skladeb" disabled={queueDisabled}
            onClick={async()=>{if(!queue.total||await confirmAction("Nahradit frontu až 100 náhodnými skladbami bez spuštění?"))void run("queue.sample",()=>update({operation:"replace",scope:"random_sample",start:false}));}}><Icon name="sample"/></button>
          <button title="Uložit frontu jako playlist" aria-label="Uložit frontu jako playlist" disabled={busy||moving||queueLoading||!queue.total} className="queue-save-button" onClick={()=>{setSavedList("");setSaveError("");setDestination("");setChoices([]);setSaveList({revision:queue.revision,total:queue.total,name:""});}}><Icon name="save"/></button>
          
          <button title="Vyprázdnit frontu" aria-label="Vyprázdnit frontu" disabled={queueDisabled||!queue.total} onClick={async()=>{if(await confirmAction("Vyprázdnit frontu a zastavit přehrávání?"))void run("queue.clear",async()=>{await update({operation:"clear"});});}}><Icon name="trash"/></button>
          </div>
        </div>
        {queueError&&<p className="warning" role="alert">{queueError}</p>}
        {moveError&&<p className="warning" role="alert">{moveError} <button aria-label="Zavřít upozornění fronty" onClick={()=>setMoveError("")}><Icon name="close"/></button></p>}

        <div className="rows queue-rows" ref={rowsRef} onWheel={()=>{pendingFollow.current=null;}} onTouchStart={()=>{pendingFollow.current=null;}} onPointerDown={()=>{pendingFollow.current=null;}} onScroll={e=>{setScrollTop(e.currentTarget.scrollTop);if(queueKnown&&e.currentTarget.clientHeight)sessionStorage.setItem(base+".scroll."+queue.revision,String(e.currentTarget.scrollTop));}}>{!queue.items.length&&<p className="muted placeholder">{queueLoading?"Načítám frontu…":!queueKnown?"Fronta není dostupná.":"Fronta je prázdná."}</p>}<div className="queue-virtual" style={{height:queue.items.length*48+(queue.items.length?Math.max(0,viewport-48):0)}}>{visible.map(t=><div key={t.entry_id} data-queue-position={t.position} className={"track-row "+(!now.queue_unlocked&&t.position===now.cursor?"current":"")+(dragId===t.entry_id?" dragging":"")+(dragTarget!==null&&dragTarget===t.position&&dragFrom!==dragTarget?(dragTarget> (dragFrom??0)?" drop-after":" drop-before"):"")} style={{top:((t.position??offset)-offset)*48,transform:dragFrom!==null&&dragTarget!==null&&t.entry_id!==dragId?`translateY(${dragFrom<dragTarget&&(t.position??0)>dragFrom&&(t.position??0)<=dragTarget?-48:dragFrom>dragTarget&&(t.position??0)>=dragTarget&&(t.position??0)<dragFrom?48:0}px)`:undefined}}>
          <button type="button" className="drag-handle" title="Přetáhnout skladbu" aria-label={"Přetáhnout skladbu: "+t.title} disabled={moveDisabled||(t.position??0)<=protectedCursor||!t.entry_id} onPointerDown={e=>{
            if(e.button!==0||!t.entry_id||moveState.current.settling||drag.current)return;
            const row=e.currentTarget.closest<HTMLElement>(".track-row"),rows=row?.closest<HTMLElement>(".rows");if(!row||!rows)return;
            e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);
            const ghost=document.createElement("div");ghost.className="queue-drag-ghost";ghost.textContent=t.title+" · "+(t.artist||"");document.body.appendChild(ghost);
            const height=row.getBoundingClientRect().height;const from=t.position??0;
            drag.current={id:t.entry_id,pointer:e.pointerId,target:from,from,x:e.clientX,y:e.clientY,frame:0,rows,ghost,height};setDragId(t.entry_id);setDragFrom(from);dragFrame();
          }} onPointerMove={e=>{const d=drag.current;if(!d||d.pointer!==e.pointerId)return;d.x=e.clientX;d.y=e.clientY;}} onPointerUp={e=>{const d=drag.current;if(!d||d.pointer!==e.pointerId)return;const target=d.target;endDrag();if(target!==null)moveTrack(d.id,target);}} onPointerCancel={endDrag} onLostPointerCapture={endDrag}><span aria-hidden="true">⠿</span></button>
          <button className="track-main" disabled={disabled} onClick={()=>send("select",{entry_id:t.entry_id})}><span className="index">{(t.position??0)+1}</span><span><b title={t.title}>{t.title}</b><small title={[t.artist,t.album].filter(Boolean).join(" · ")}>{t.artist} · {t.album}</small></span></button>
          <span className="track-time">{clock(t.duration)}</span><div className="row-actions">
            <button title="Odstranit z fronty" aria-label={"Odstranit z fronty: "+t.title} disabled={moveDisabled||!!dragId||(t.position??0)<=protectedCursor} onClick={()=>removeTrack(t.entry_id)}><Icon name="close"/></button>
          </div></div>)}</div>
        </div>
      </section>
      <section className="panel detail-panel">
        <div className="panel-tabs" aria-label="Informace a vyhledávání">{tabs.map(t=><button key={t} aria-pressed={tab===t} className={tab===t?"active":""} onClick={()=>changeTab(t)}>{t==="search"&&<Icon name="search"/>}{labels[t]}</button>)}</div>
        {tab==="search"?<>
          <div className="search-head"><div className="search-input"><Icon name="search"/><input placeholder="Interpret, album, skladba…" aria-label="Hledání v knihovně" value={query} onChange={e=>{setQuery(e.target.value.slice(0,200));setSearchPage(0);}} onBlur={()=>record("library.search","playback",player.id)}/>{query&&<button title="Vymazat hledání" aria-label="Vymazat hledání" onClick={()=>{setQuery("");setSearchPage(0);}}><Icon name="close"/></button>}</div>{hasSearch&&resultKey===searchKey&&!searchLoading&&!searchError&&<Pager page={searchPage} total={library.total} size={size} onChange={p=>{record("library.page","playback",player.id);setSearchPage(p);}}/>}</div>
          <div className="rows">{!hasSearch?<p className="placeholder muted">Zadejte název skladby, interpreta nebo alba.</p>:searchLoading||resultKey!==searchKey?<p className="placeholder muted">Vyhledávání…</p>:searchError?<p className="warning">{searchError}</p>:library.items.length?library.items.map(searchRow):<p className="placeholder muted">Žádné odpovídající skladby.</p>}</div>
        </>:!track?<p className="placeholder muted">Vyberte skladbu z knihovny.</p>:tab==="lyrics"?<LyricsPanel key={entry} track={track.id} elapsed={now.elapsed??0} received={receivedAt} duration={duration}
          playing={playing&&online&&!degraded&&!transition} seek={!disabled&&duration&&(playing||now.state==="pause")?position=>send("seek",{position}):undefined}/>:tab==="track"?<div className="rows info-content">
          <div className="info-title"><h2>{track.title}</h2>{actions}</div><p className="muted">{track.artist} · {track.album}</p>
          <Article reload={revision} direct reading key={track.id} track={track.id}/>
          <details><summary>Technické údaje</summary><dl><dt>Formát souboru</dt><dd>{sourceFormat(track)}</dd><dt>Délka</dt><dd>{clock(track.duration)}</dd><dt>Žánr</dt><dd>{track.genre||"—"}</dd><dt>Disk / skladba</dt><dd>{track.disc||"—"} / {track.track||"—"}</dd><dt>Dynamický rozsah</dt><dd>{track.dr||"—"}{track.dr_source&&track.dr_source!=="tag"?" (měření Resoneth)":""}</dd><dt>Výstup ALSA</dt><dd>{format||"—"}</dd></dl></details>
        </div>:<div className="rows info-content">
          <div className="info-title"><h2>{tab==="artist"?artist:album}</h2>{actions}</div><Article reload={revision} reading key={track.id+tab} track={track.id} direct initialKind={tab}/>
          {tab==="album"&&<details><summary>Údaje o nosiči</summary><Article reload={revision} track={track.id} direct reading initialKind="release"/></details>}
          <details className="related"><summary>{tab==="artist"?"Alba v knihovně":"Skladby alba"}</summary>
          <div className="panel-head info-head"><Pager page={infoPage} total={tab==="artist"?albums.total:albumTracks.total} size={size} onChange={setInfoPage}/></div>
          <div className="rows">{infoError?<p className="warning">{infoError}</p>:infoLoading?<p className="placeholder muted">Načítání…</p>:tab==="artist"?albums.items.map(a=><div className="track-row" key={a.anchor||a.album+"\u0000"+a.album_artist}><div className="track-main"><span><b>{a.album||"Bez názvu"}</b><small>{a.album_artist} {[String(a.year??"").slice(0,4),a.edition].filter(Boolean).join(" · ")} · {a.tracks} skladeb interpreta</small></span></div><button title="Přidat album do fronty" aria-label={"Přidat album "+a.album} disabled={disabled||!a.album} onClick={()=>openQuick({scope:"album",value:a.album,artist:a.album_artist,anchor:a.anchor},true)}><Icon name="plus"/></button></div>):albumTracks.items.map(searchRow)}</div></details>
        </div>}
      </section>
    </div>
    {savedList&&<div className="queue-toast" role="status"><Icon name="check"/><span>{savedList}</span><button aria-label="Zavřít oznámení" onClick={()=>setSavedList("")}><Icon name="close"/></button></div>}
    {saveList&&<div className="overlay"><form className="dialog" role="dialog" aria-modal="true" aria-label="Uložit frontu jako playlist" onSubmit={e=>{e.preventDefault();const snapshot=saveList;setSaveError("");void run("queue.save_playlist",async()=>{try{if(existing)await api("/studio/playlists/"+existing.id+"/batch","PUT",{action:"queue",revision:existing.revision,device_id:player.id,queue_revision:snapshot.revision,duplicates:true});
        else await api("/studio/playlists/from-queue","POST",{device_id:player.id,revision:snapshot.revision,name:snapshot.name,duplicates:true});setSaveList(null);setSavedList("Playlist uložen · "+(existing?.name||snapshot.name.trim()));}catch(e){setSaveError(e instanceof Error?e.message:String(e));}});}}>
      <h2>Uložit frontu jako playlist</h2>
      <label>Cíl<select disabled={busy} value={listDestination} onChange={e=>{setDestination(e.target.value);setSaveError("");}}>
        <option value="">Nový playlist</option>{choices.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
      {!existing&&<label>Název playlistu<input autoFocus required maxLength={100} value={saveList.name} aria-invalid={!!saveError} aria-describedby={saveError?"queue-save-error":undefined} onChange={e=>{setSaveError("");setSaveList({...saveList,name:e.target.value});}}/></label>}
      {saveError&&<p id="queue-save-error" className="queue-save-error" role="alert">{saveError}</p>}
      {queue.revision!==saveList.revision&&<p role="alert">Fronta se změnila. Otevřete dialog znovu.</p>}
      <div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>setSaveList(null)}>Zrušit</button><button type="submit" className="primary" disabled={busy||(!existing&&!saveList.name.trim())||queue.revision!==saveList.revision}>Uložit playlist</button></div>
      </form></div>}
    {quick&&<div className="overlay" onClick={()=>{if(!busy)setQuick(null);}}>
      <form className="dialog" role="dialog" aria-modal="true" aria-label="Přidat do fronty" onClick={e=>e.stopPropagation()} onSubmit={e=>{e.preventDefault();void run("queue.quick_play",async()=>{
        const t=quick.track;
        const body=quick.scope==="selection"&&t?{track_ids:[t.id]}:{scope:quick.scope,value:quick.value,album_artist:quick.artist??"",artist_track:quick.scope==="artist"?quick.anchor||t?.id:undefined,edition_track:quick.scope==="album"?quick.anchor||t?.id:undefined};
        if(!players.some(p=>p.id===target&&p.online))throw Error("Cílový přehrávač je nedostupný.");
        if(target!==player.id){
          const dest=endpoint(target)+"/queue";
          const {revision}=await api<Queue>(dest+"?limit=1");
          await api(dest,"POST",{...body,operation,mode,start,revision});setQuick(null);return;
        }
        await update({...body,operation,mode,start});if(operation==="replace"&&rowsRef.current){rowsRef.current.scrollTop=0;setScrollTop(0);}setQuick(null);
      });}}>
        <h2>{quick.addOnly?"Přidat do fronty":quick.value||"Celá knihovna"}</h2>
        <label>Cíl této akce<select value={target} onChange={e=>setTarget(e.target.value)}>{players.map(p=><option key={p.id} value={p.id} disabled={!p.online}>{p.name}{!p.online&&" · offline"}</option>)}</select></label>
        {quick.track&&<label>Rozsah<select value={quick.scope} onChange={e=>{
          const scope=e.target.value as Scope,t=quick.track!;
          setQuick({...quick,scope,value:scope==="artist"?(t.artist||t.album_artist):scope==="album"?t.album:t.title,artist:t.album_artist});
        }}><option value="selection">Skladba · {quick.track.title}</option><option value="album" disabled={!quick.track.album||!quick.track.album_artist}>Celé album · {quick.track.album}</option><option value="artist" disabled={!quick.track.artist&&!quick.track.album_artist}>Celý interpret · {quick.track.artist||quick.track.album_artist}</option></select></label>}
        {!quick.track&&quick.addOnly&&<p>{quick.value}</p>}
        <label>Fronta<select value={operation} onChange={e=>setOperation(e.target.value)}><option value="replace">Vyčistit a přidat</option><option value="insert">Vložit za aktuální skladbu</option><option value="append">Přidat na konec</option></select></label>
        {!quick.addOnly&&<><label>Režim<select value={mode} onChange={e=>setMode(e.target.value)}><option value="sequential">Sekvenční</option><option value="random">Náhodný</option></select></label><label className="check"><input type="checkbox" checked={start} onChange={e=>setStart(e.target.checked)}/>Spustit přehrávání ihned</label></>}
        <div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>{setQuick(null);record("queue.quick_cancel","playback",player.id);}}>Zrušit</button><button className="primary" disabled={queueDisabled} type="submit">{quick.addOnly?"Přidat":"Potvrdit"}</button></div>
      </form>
    </div>}
  </div>;
}

// Keep the animation clock local: queue and metadata need not render every frame.
function Timeline({elapsed,duration,receivedAt,playing,frozen,disabled,onSeek}:{elapsed:number;duration:number;receivedAt:number;playing:boolean;frozen:boolean;disabled:boolean;onSeek:(position:number)=>Promise<void>}){
  const [seek,setSeek]=useState<number|null>(null);
  const [tick,setTick]=useState(()=>performance.now());
  const sampleTime=useMemo(()=>receivedAt,[elapsed,playing]);
  useEffect(()=>{if(!playing||frozen)return;const timer=setInterval(()=>setTick(performance.now()),100);return()=>clearInterval(timer);},[playing,frozen]);
  const calculated=seek??progressAt(elapsed,duration,Math.max(0,tick-sampleTime),playing);
  const lastProgress=useRef(calculated);
  useLayoutEffect(()=>{if(!frozen)lastProgress.current=calculated;},[calculated,frozen]);
  const progress=frozen?lastProgress.current:calculated;
  const commitSeek=()=>{if(seek!==null)void onSeek(seek).finally(()=>setSeek(null));};
  return <div className="timeline">
    <input aria-label="Pozice skladby" type="range" min="0" max={duration||1} step="0.1" value={progress} disabled={disabled} onChange={e=>setSeek(Number(e.target.value))} onPointerUp={commitSeek} onPointerCancel={()=>setSeek(null)} onKeyUp={commitSeek}/>
    <div><span>{clock(progress)}</span><span>{duration>0?clock(duration):"—"}</span></div>
  </div>;
}
