import React,{useEffect,useLayoutEffect,useState,useCallback,useMemo,useRef} from "react";
import {api,endpoint,clock,record,type Track,type Player,type Queue,type Now} from "./api";
import {Artwork,Pager,usePolling,type Action} from "./ui";
import {Icon} from "./Icon";
import {sourceFormat,outputFormat,progressAt} from "./audio";
import {followTarget,followIndex,type FollowSample} from "./queueFollow";

const blankNow:Now={online:false,track:null,cursor:0,total:0,mode:"sequential"};
const tabs=["artist","album","track","search"] as const;
type Tab=typeof tabs[number];
type Scope="all"|"artist"|"album"|"genre"|"selection";
type Quick={scope:Scope;value:string;artist?:string;track?:Track;addOnly?:boolean};
type Page<T>={items:T[];total:number};
const emptyPage={items:[],total:0};
const labels={artist:"Interpret",album:"Album",track:"Skladba",search:"Knihovna"};
const size=30;

export function Playback({player,players,run,busy}:{player:Player;players:Player[];run:Action;busy:boolean}){
  const base=endpoint(player.id);
  const [stateRefresh,setStateRefresh]=useState(0);
  const {value:now,error,receivedAt}=usePolling(useCallback(()=>api<Now>(base+"/now-playing"),[base]),500,blankNow,stateRefresh);
  const [queuePage,setQueuePage]=useState(0);
  const [expanded,setExpanded]=useState(false);
  const [queueLoading,setQueueLoading]=useState(false);
  const offset=expanded?0:queuePage*size;
  const loadQueue=async():Promise<Queue>=>{
    if(!expanded)return api<Queue>(base+"/queue?limit="+size+"&offset="+offset);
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
  const moveState=useRef<{active:boolean;generation:number;revision:number;settling?:boolean;pending:{id:string;to?:number}[]}>({active:false,generation:0,revision:0,pending:[]});
  const queueRef=useRef(queue);
  const drag=useRef<{id:string;pointer:number;target:number|null;from:number;x:number;y:number;frame:number;rows:HTMLElement;ghost:HTMLElement;height:number}|null>(null);
  const [dragFrom,setDragFrom]=useState<number|null>(null);
  
  const [scrollTop,setScrollTop]=useState(0);
  const [viewport,setViewport]=useState(600);
  const rowsRef=useRef<HTMLDivElement>(null);
  useEffect(()=>{const el=rowsRef.current;if(!el)return;const observer=new ResizeObserver(()=>setViewport(el.clientHeight));observer.observe(el);setViewport(el.clientHeight);return()=>observer.disconnect();},[]);
  const anchor=useRef<{id?:string;position:number;inset:number;expanded:boolean;page:number;base:string}|null>(null);
  useEffect(()=>{anchor.current=null;if(rowsRef.current)rowsRef.current.scrollTop=0;setScrollTop(0);},[base]);
  const [dragTarget,setDragTarget]=useState<number|null>(null);
  const [dragId,setDragId]=useState<string|null>(null);
  const endDrag=()=>{const d=drag.current;if(d){cancelAnimationFrame(d.frame);d.ghost.remove();}drag.current=null;setDragTarget(null);setDragId(null);setDragFrom(null);};
  useEffect(()=>()=>{const d=drag.current;if(d){cancelAnimationFrame(d.frame);d.ghost.remove();drag.current=null;}},[]);
  const showQueue=(q:Queue)=>{queueRef.current=q;setQueue(q);};
  const toggleExpanded=()=>{const el=rowsRef.current;const top=el?.scrollTop??0;const index=Math.min(Math.max(0,queue.items.length-1),Math.floor(top/48));const item=queue.items[index];const position=item?.position??offset;const page=Math.floor(position/size);anchor.current={id:item?.entry_id,position,inset:top%48,expanded:!expanded,page,base};setQueueLoading(true);setQueuePage(page);setExpanded(!expanded);setMoveError("");};
  useLayoutEffect(()=>{const a=anchor.current,el=rowsRef.current;if(!a||!el||a.base!==base||a.expanded!==expanded||a.page!==queuePage||queueLoading)return;const first=queue.items[0]?.position??offset;if(first!==offset|| (expanded&&queue.items.length!==queue.total))return;const found=a.id?queue.items.findIndex(t=>t.entry_id===a.id):-1;const index=found>=0?found:Math.max(0,Math.min(queue.items.length-1,a.position-offset));el.scrollTop=index*48+a.inset;setScrollTop(el.scrollTop);anchor.current=null;},[queue,queueLoading,expanded,queuePage,base,offset]);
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
  const [quick,setQuick]=useState<Quick|null>(null);
  const [operation,setOperation]=useState("replace");
  const [mode,setMode]=useState("sequential");
  const [start,setStart]=useState(true);
  const [transfer,setTransfer]=useState("");
  const [infoPage,setInfoPage]=useState(0);
  const [albums,setAlbums]=useState<Page<{album:string;album_artist:string;tracks:number}>>(emptyPage);
  const [albumTracks,setAlbumTracks]=useState<Page<Track>>(emptyPage);
  const [infoError,setInfoError]=useState("");
  const [infoLoading,setInfoLoading]=useState(false);
  const track=now.track;
  const artist=track?.artist||track?.album_artist||"";
  const albumArtist=track?.album_artist??"";
  const album=track?.album??"";
  const entry=track?.entry_id??track?.id;
  const duration=now.duration??track?.duration??0;
  const playing=now.state==="play";
  const protectedCursor=now.queue_unlocked?-1:now.cursor;
  const online=player.online&&now.online&&!error;
  const degraded=online&&now.mpd!=="ok";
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
    anchor.current=null;pendingFollow.current=target;
    if(!expanded)setQueuePage(Math.floor(target/size));
  },[base,online,degraded,now.cursor,now.state,now.queue_unlocked,entry,expanded]);
  useLayoutEffect(()=>{
    const position=pendingFollow.current,el=rowsRef.current;
    if(position===null||!el||queueLoading||drag.current||moveState.current.active)return;
    if(!expanded&&Math.floor(position/size)!==queuePage)return;
    if(now.revision!==undefined&&queue.revision!==now.revision)return;
    const index=followIndex(position,offset,queue.items,queue.total,expanded);
    if(index===null)return;
    el.scrollTop=index*48;setScrollTop(el.scrollTop);pendingFollow.current=null;
  },[queue,queueLoading,expanded,queuePage,offset,base,online,degraded,now.revision,now.cursor,now.state,now.queue_unlocked,entry,viewport]);

  useEffect(()=>{let done=false;const generation=moveState.current.generation;if(moveState.current.active)return;setQueueLoading(true);loadQueue().then(q=>{
    if(!done&&!moveState.current.active&&generation===moveState.current.generation){showQueue(q);if(!expanded&&queuePage>0&&queuePage*size>=q.total)setQueuePage(Math.max(0,Math.ceil(q.total/size)-1));}
  }).catch(e=>{if(!done)setMoveError(String(e));}).finally(()=>{if(!done)setQueueLoading(false);});return()=>{done=true;};},[base,queuePage,expanded,now.revision,now.total,refresh]);
  useEffect(()=>{
    if(tab!=="search")return;
    setSearchError("");
    if(!hasSearch){setLibrary(emptyPage);setResultKey("");setSearchLoading(false);return;}
    let done=false;setSearchLoading(true);
    const timer=setTimeout(()=>{api<Page<Track>>("/library?limit="+size+"&offset="+searchPage*size+"&q="+encodeURIComponent(searchTerm)).then(data=>{
      if(!done){setLibrary(data);setResultKey(searchKey);setSearchLoading(false);}
    }).catch(e=>{if(!done){setSearchError(String(e));setResultKey(searchKey);setSearchLoading(false);}});},200);
    return()=>{done=true;clearTimeout(timer);};
  },[tab,searchTerm,hasSearch,searchPage,searchKey]);
  useEffect(()=>{setInfoPage(0);},[tab,artist,albumArtist,album]);
  useEffect(()=>{
    if(tab!=="artist"&&tab!=="album")return;
    if(!artist||!track)return;
    let done=false;setInfoLoading(true);setInfoError("");
    const params=new URLSearchParams({artist:tab==="artist"?artist:albumArtist,limit:String(size),offset:String(infoPage*size)});
    const request=tab==="artist"?api<Page<{album:string;album_artist:string;tracks:number}>>("/library/albums?"+params).then(v=>{if(!done)setAlbums(v);}):
      api<Page<Track>>("/library?"+params+"&album="+encodeURIComponent(album)).then(v=>{if(!done)setAlbumTracks(v);});
    request.catch(e=>{if(!done)setInfoError(String(e));}).finally(()=>{if(!done)setInfoLoading(false);});
    return()=>{done=true;};
  },[tab,artist,albumArtist,album,infoPage]);
  useEffect(()=>{
    if(!quick)return;
    const onKey=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!busy)setQuick(null);};
    window.addEventListener("keydown",onKey);return()=>window.removeEventListener("keydown",onKey);
  },[quick,busy]);

  const changeTab=(next:Tab)=>{setTab(next);localStorage.setItem("resoneth.player.tab",next);record("panel."+next,"playback",player.id);};
  const send=(action:string,data:object={})=>run("transport."+action,async()=>{try{await api(base+"/transport","POST",{action,...data});}finally{setStateRefresh(n=>n+1);}});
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
      }catch(e){state.pending=[];setMoveError("Změnu fronty se nepodařilo potvrdit. Obnovuji frontu: "+String(e));}
      finally{
        state.settling=true;setSettling(true);
        try{const actual=await loadQueue();showQueue(actual);if(!expanded&&queuePage>0&&offset>=actual.total)setQueuePage(Math.max(0,Math.ceil(actual.total/size)-1));}
        catch(e){setMoveError("Frontu nelze ověřit. Obnovuji stav: "+String(e));setRefresh(n=>n+1);}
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
    setQuick({...q,addOnly});setOperation(addOnly?"append":"replace");
    setMode(q.scope==="all"?"random":"sequential");setStart(!addOnly);
    record("queue.quick_open","playback",player.id);
  };
  const openSearchAdd=(t:Track)=>openQuick({scope:"selection",value:t.title,track:t},true);
  const format=outputFormat(now);
  const searchRow=(t:Track)=><div key={t.id} className="track-row">
    <button className="track-main" disabled={queueDisabled} title="Vložit jako následující skladbu" onClick={()=>add(t,"insert")}>
      <span className="index"><Icon name="list"/></span><span><b>{t.title}</b><small>{t.artist} · {t.album}</small></span>
    </button><span className="track-time">{clock(t.duration)}</span>
    <div className="row-actions"><button title="Přidat skladbu, album nebo interpreta" aria-label={"Přidat do fronty: "+t.title} disabled={disabled} onClick={()=>openSearchAdd(t)}><Icon name="plus"/></button></div>
  </div>;
  const firstVisible=expanded?Math.max(0,Math.floor(scrollTop/48)-12):0;
  const lastVisible=expanded?Math.min(queue.items.length,Math.ceil((scrollTop+viewport)/48)+12):queue.items.length;
  const visible=queue.items.slice(firstVisible,lastVisible);
  const pinned=dragId?queue.items.find(t=>t.entry_id===dragId):undefined;
  if(pinned&&!visible.some(t=>t.entry_id===dragId))visible.push(pinned);
  return <div className="playback">
    <section className="hero">
      <Artwork track={track}/>
      <div className="now">
        <div className="statusline"><span className={"dot "+(degraded?"degraded":online?"online":"")}/>
          {!online?"Offline":degraded?(now.audio==="RUNNING"?"Zvuk běží · ovládání MPD nedostupné (poslední známý stav)":"Ovládání MPD nedostupné"):playing?"Přehrává se":now.state==="pause"?"Pozastaveno":"Zastaveno"}
        </div>
        <h1 title={track?.title}>{track?.title??"Připraveno k přehrávání"}</h1>
        <h2>{track?<button className="text-button" disabled={disabled||!artist} title="Quick Play interpreta" onClick={()=>openQuick({scope:"artist",value:artist})}>{track.artist||artist}</button>:"Vyberte hudbu z knihovny"}</h2>
        {track&&<p className="album"><button className="text-button" disabled={disabled||!album||!albumArtist} title="Quick Play alba" onClick={()=>openQuick({scope:"album",value:album,artist:albumArtist})}>{album}</button>
          {track.genre&&<> · <button className="text-button" disabled={disabled} title="Quick Play žánru" onClick={()=>openQuick({scope:"genre",value:track.genre})}>{track.genre}</button></>}</p>}
        {track&&<div className="audio-info"><span>{sourceFormat(track)}</span></div>}
        <Timeline key={entry??"empty"} elapsed={now.elapsed??0} duration={duration} receivedAt={receivedAt} playing={playing&&online&&!degraded} disabled={disabled||!track||!duration||!(playing||now.state==="pause")} onSeek={position=>send("seek",{position})}/>
        <div className="transport">
          <button title="Předchozí skladba" aria-label="Předchozí skladba" disabled={disabled||now.cursor===0} onClick={()=>send("previous")}><Icon name="previous"/></button>
          <button className="play" title={playing?"Pauza":"Přehrát"} aria-label={playing?"Pauza":"Přehrát"} disabled={disabled||!track} onClick={()=>send(playing?"pause":"play")}><Icon name={playing?"pause":"play"}/></button>
          <button title="Další skladba" aria-label="Další skladba" disabled={disabled||now.cursor+1>=now.total} onClick={()=>send("next")}><Icon name="next"/></button>
          <button title="Zastavit" aria-label="Zastavit" disabled={disabled||!track} onClick={()=>send("stop")}><Icon name="stop"/></button>
          <button title="Náhodné přehrávání fronty" aria-label="Náhodné přehrávání fronty" aria-pressed={queue.mode==="random"} className={queue.mode==="random"?"chosen":""} disabled={queueDisabled||!queue.total} onClick={()=>run("queue.mode",()=>update({operation:"mode",mode:queue.mode==="random"?"sequential":"random"}))}><Icon name="shuffle"/></button>
          <div className="spacer"/>{track&&<>
            <button title="Líbí" aria-label="Líbí" aria-pressed={track.preference===1} className={track.preference===1?"chosen":""} disabled={busy} onClick={()=>run("rating.like",()=>api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===1?0:1}))}><Icon name="like"/></button>
            <button title="Nelíbí" aria-label="Nelíbí" aria-pressed={track.preference===-1} className={track.preference===-1?"chosen":""} disabled={busy} onClick={()=>run("rating.dislike",()=>api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===-1?0:-1}))}><Icon name="dislike"/></button>
          </>}
        </div>
        {players.some(p=>p.id!==player.id&&p.online)&&<div className="transfer"><select aria-label="Cílový přehrávač" value={transfer} onChange={e=>setTransfer(e.target.value)}><option value="">Přesunout do…</option>{players.filter(p=>p.id!==player.id&&p.online).map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><button disabled={disabled||!transfer||!track} onClick={()=>run("player.transfer",()=>api(base+"/transfer","POST",{target_id:transfer}))}>Přesunout</button></div>}
        {(error||now.storage==="not_mounted"||(now.error&&!degraded))&&<p className="warning">{error?"Core je nedostupný":now.storage==="not_mounted"?"Hudební úložiště není připojeno":now.error}</p>}
      </div>
    </section>
    <div className="panels">
      <section className="panel queue-panel">
        <div className="panel-head"><h2>Fronta <small>{queue.total.toLocaleString("cs")}</small></h2>
          {!expanded&&<Pager page={queuePage} total={queue.total} size={size} onChange={p=>{if(moveState.current.active||drag.current)return;record("queue.page","playback",player.id);anchor.current=null;pendingFollow.current=null;if(rowsRef.current)rowsRef.current.scrollTop=0;setScrollTop(0);setQueuePage(p);}}/>}
          <button disabled={moving||queueLoading||!!dragId} onClick={toggleExpanded}>{queueLoading?"Načítám…":expanded?"Sbalit":"Rozbalit"}</button>
          <small className="queue-saving" role="status" style={{visibility:moving?"visible":"hidden"}}>Ukládám…</small>
          <button title="Vyprázdnit frontu" aria-label="Vyprázdnit frontu" disabled={disabled||!queue.total} onClick={()=>{if(confirm("Vyprázdnit frontu a zastavit přehrávání?"))void run("queue.clear",async()=>{await update({operation:"clear"});setQueuePage(0);});}}><Icon name="trash"/></button>
        </div>
        {moveError&&<p className="warning" role="alert">{moveError}</p>}
        <div className="rows queue-rows" ref={rowsRef} onWheel={()=>{pendingFollow.current=null;}} onTouchStart={()=>{pendingFollow.current=null;}} onPointerDown={()=>{pendingFollow.current=null;}} onScroll={e=>setScrollTop(e.currentTarget.scrollTop)}>{!queue.items.length&&<p className="muted placeholder">Fronta je prázdná.</p>}<div className="queue-virtual" style={{height:queue.items.length*48+(queue.items.length?Math.max(0,viewport-48):0)}}>{visible.map(t=><div key={t.entry_id} data-queue-position={t.position} className={"track-row "+(!now.queue_unlocked&&t.position===now.cursor?"current":"")+(dragId===t.entry_id?" dragging":"")+(dragTarget!==null&&dragTarget===t.position&&dragFrom!==dragTarget?(dragTarget> (dragFrom??0)?" drop-after":" drop-before"):"")} style={{top:((t.position??offset)-offset)*48,transform:dragFrom!==null&&dragTarget!==null&&t.entry_id!==dragId?`translateY(${dragFrom<dragTarget&&(t.position??0)>dragFrom&&(t.position??0)<=dragTarget?-48:dragFrom>dragTarget&&(t.position??0)>=dragTarget&&(t.position??0)<dragFrom?48:0}px)`:undefined}}>
          <button type="button" className="drag-handle" title="Přetáhnout skladbu" aria-label={"Přetáhnout skladbu: "+t.title} disabled={moveDisabled||(t.position??0)<=protectedCursor||!t.entry_id} onPointerDown={e=>{
            if(e.button!==0||!t.entry_id||moveState.current.settling||drag.current)return;
            const row=e.currentTarget.closest<HTMLElement>(".track-row"),rows=row?.closest<HTMLElement>(".rows");if(!row||!rows)return;
            e.preventDefault();e.currentTarget.setPointerCapture(e.pointerId);
            const ghost=document.createElement("div");ghost.className="queue-drag-ghost";ghost.textContent=t.title+" · "+(t.artist||"");document.body.appendChild(ghost);
            const height=row.getBoundingClientRect().height;const from=t.position??0;
            drag.current={id:t.entry_id,pointer:e.pointerId,target:from,from,x:e.clientX,y:e.clientY,frame:0,rows,ghost,height};setDragId(t.entry_id);setDragFrom(from);dragFrame();
          }} onPointerMove={e=>{const d=drag.current;if(!d||d.pointer!==e.pointerId)return;d.x=e.clientX;d.y=e.clientY;}} onPointerUp={e=>{const d=drag.current;if(!d||d.pointer!==e.pointerId)return;const target=d.target;endDrag();if(target!==null)moveTrack(d.id,target);}} onPointerCancel={endDrag} onLostPointerCapture={endDrag}><span aria-hidden="true">⠿</span></button>
          <button className="track-main" disabled={disabled} onClick={()=>send("select",{entry_id:t.entry_id})}><span className="index">{(t.position??0)+1}</span><span><b>{t.title}</b><small>{t.artist} · {t.album}</small></span></button>
          <span className="track-time">{clock(t.duration)}</span><div className="row-actions">
            <button title="Posunout výše" aria-label="Posunout výše" disabled={moveDisabled||(t.position??0)<=Math.max(protectedCursor+1,offset)} onClick={()=>moveTrack(t.entry_id,(t.position??0)-1)}><Icon name="up"/></button>
            <button title="Posunout níže" aria-label="Posunout níže" disabled={moveDisabled||(t.position??0)<=protectedCursor||(t.position??0)>=Math.min(queue.total-1,offset+queue.items.length-1)} onClick={()=>moveTrack(t.entry_id,(t.position??0)+1)}><Icon name="down"/></button>
            <button title="Odstranit z fronty" aria-label={"Odstranit z fronty: "+t.title} disabled={moveDisabled||!!dragId||(t.position??0)<=protectedCursor} onClick={()=>removeTrack(t.entry_id)}><Icon name="close"/></button>
          </div></div>)}</div>
        </div>
      </section>
      <section className="panel detail-panel">
        <div className="panel-tabs" aria-label="Informace a vyhledávání">{tabs.map(t=><button key={t} aria-pressed={tab===t} className={tab===t?"active":""} onClick={()=>changeTab(t)}>{t==="search"&&<Icon name="search"/>}{labels[t]}</button>)}</div>
        {tab==="search"?<>
          <div className="search-head"><div className="search-input"><Icon name="search"/><input placeholder="Interpret, album, skladba…" aria-label="Hledání v knihovně" value={query} onChange={e=>{setQuery(e.target.value.slice(0,200));setSearchPage(0);}} onBlur={()=>record("library.search","playback",player.id)}/>{query&&<button title="Vymazat hledání" aria-label="Vymazat hledání" onClick={()=>{setQuery("");setSearchPage(0);}}><Icon name="close"/></button>}</div>{hasSearch&&resultKey===searchKey&&!searchLoading&&!searchError&&<Pager page={searchPage} total={library.total} size={size} onChange={p=>{record("library.page","playback",player.id);setSearchPage(p);}}/>}</div>
          <div className="rows">{!hasSearch?<p className="placeholder muted">Zadejte název skladby, interpreta nebo alba.</p>:searchLoading||resultKey!==searchKey?<p className="placeholder muted">Vyhledávání…</p>:searchError?<p className="warning">{searchError}</p>:library.items.length?library.items.map(searchRow):<p className="placeholder muted">Žádné odpovídající skladby.</p>}</div>
        </>:!track?<p className="placeholder muted">Vyberte skladbu z knihovny.</p>:tab==="track"?<div className="rows info-content">
          <h2>{track.title}</h2><p className="muted">{track.artist} · {track.album}</p>
          <dl><dt>Formát souboru</dt><dd>{sourceFormat(track)}</dd><dt>Délka</dt><dd>{clock(track.duration)}</dd><dt>Žánr</dt><dd>{track.genre||"—"}</dd><dt>Disk / skladba</dt><dd>{track.disc||"—"} / {track.track||"—"}</dd><dt>Dynamický rozsah</dt><dd>{track.dr||"—"}</dd><dt>Výstup ALSA</dt><dd>{format||"—"}</dd></dl>
        </div>:<>
          <div className="panel-head info-head"><div><h2>{tab==="artist"?artist:album}</h2><small>{tab==="artist"?"Alba v knihovně":albumArtist}</small></div><Pager page={infoPage} total={tab==="artist"?albums.total:albumTracks.total} size={size} onChange={setInfoPage}/></div>
          <div className="rows">{infoError?<p className="warning">{infoError}</p>:infoLoading?<p className="placeholder muted">Načítání…</p>:tab==="artist"?albums.items.map(a=><div className="track-row" key={a.album+"\u0000"+a.album_artist}><div className="track-main"><span><b>{a.album||"Bez názvu"}</b><small>{a.album_artist} · {a.tracks} skladeb interpreta</small></span></div><button title="Přidat album do fronty" aria-label={"Přidat album "+a.album} disabled={disabled||!a.album} onClick={()=>openQuick({scope:"album",value:a.album,artist:a.album_artist},true)}><Icon name="plus"/></button></div>):albumTracks.items.map(searchRow)}</div>
        </>}
      </section>
    </div>
    {quick&&<div className="overlay" onClick={()=>{if(!busy)setQuick(null);}}>
      <form className="dialog" role="dialog" aria-modal="true" aria-label="Přidat do fronty" onClick={e=>e.stopPropagation()} onSubmit={e=>{e.preventDefault();void run("queue.quick_play",async()=>{
        const t=quick.track;
        const body=quick.scope==="selection"&&t?{track_ids:[t.id]}:{scope:quick.scope,value:quick.value,album_artist:quick.artist??""};
        await update({...body,operation,mode,start});if(operation==="replace")setQueuePage(0);setQuick(null);
      });}}>
        <h2>{quick.addOnly?"Přidat do fronty":quick.value||"Celá knihovna"}</h2>
        {quick.track&&<label>Rozsah<select value={quick.scope} onChange={e=>{
          const scope=e.target.value as Scope,t=quick.track!;
          setQuick({...quick,scope,value:scope==="artist"?(t.artist||t.album_artist):scope==="album"?t.album:t.title,artist:t.album_artist});
        }}><option value="selection">Skladba · {quick.track.title}</option><option value="album" disabled={!quick.track.album||!quick.track.album_artist}>Celé album · {quick.track.album}</option><option value="artist" disabled={!quick.track.artist&&!quick.track.album_artist}>Celý interpret · {quick.track.artist||quick.track.album_artist}</option></select></label>}
        {!quick.track&&quick.addOnly&&<p>{quick.value}</p>}
        <label>Fronta<select value={operation} onChange={e=>setOperation(e.target.value)}>{!quick.addOnly&&<option value="replace">Nahradit</option>}<option value="insert">Vložit za aktuální skladbu</option><option value="append">Přidat na konec</option></select></label>
        {!quick.addOnly&&<><label>Režim<select value={mode} onChange={e=>setMode(e.target.value)}><option value="sequential">Sekvenční</option><option value="random">Náhodný</option></select></label><label className="check"><input type="checkbox" checked={start} onChange={e=>setStart(e.target.checked)}/>Spustit přehrávání ihned</label></>}
        <div className="dialog-actions"><button type="button" disabled={busy} onClick={()=>{setQuick(null);record("queue.quick_cancel","playback",player.id);}}>Zrušit</button><button className="primary" disabled={queueDisabled} type="submit">{quick.addOnly?"Přidat":"Potvrdit"}</button></div>
      </form>
    </div>}
  </div>;
}

// Keep the animation clock local: queue and metadata need not render every frame.
function Timeline({elapsed,duration,receivedAt,playing,disabled,onSeek}:{elapsed:number;duration:number;receivedAt:number;playing:boolean;disabled:boolean;onSeek:(position:number)=>Promise<void>}){
  const [seek,setSeek]=useState<number|null>(null);
  const [tick,setTick]=useState(()=>performance.now());
  const sampleTime=useMemo(()=>receivedAt,[elapsed,playing]);
  useEffect(()=>{if(!playing)return;const timer=setInterval(()=>setTick(performance.now()),100);return()=>clearInterval(timer);},[playing]);
  const progress=seek??progressAt(elapsed,duration,Math.max(0,tick-sampleTime),playing);
  const commitSeek=()=>{if(seek!==null)void onSeek(seek).finally(()=>setSeek(null));};
  return <div className="timeline">
    <input aria-label="Pozice skladby" type="range" min="0" max={duration||1} step="0.1" value={progress} disabled={disabled} onChange={e=>setSeek(Number(e.target.value))} onPointerUp={commitSeek} onPointerCancel={()=>setSeek(null)} onKeyUp={commitSeek}/>
    <div><span>{clock(progress)}</span><span>{clock(duration)}</span></div>
  </div>;
}
