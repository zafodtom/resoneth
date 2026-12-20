import React,{useEffect,useState,useCallback} from "react";
import {api,endpoint,clock,record,type Track,type Player,type Queue,type Now} from "./api";
import {Artwork,Pager,usePolling,type Action} from "./ui";
const blankNow:Now={online:false,track:null,cursor:0,total:0,mode:"sequential"};
export function Playback({player,players,run,busy}:{player:Player;players:Player[];run:Action;busy:boolean}){
  const base=endpoint(player.id);
  const {value:now,error}=usePolling(useCallback(()=>api<Now>(base+"/now-playing"),[base]),1800,blankNow);
  const [queuePage,setQueuePage]=useState(0);
  const [queue,setQueue]=useState<Queue>({revision:0,cursor:0,total:0,items:[],mode:"sequential"});
  const [refresh,setRefresh]=useState(0);
  const [query,setQuery]=useState("");const [searchPage,setSearchPage]=useState(0);
  const [library,setLibrary]=useState<{items:Track[];total:number}>({items:[],total:0});
  const [searchError,setSearchError]=useState("");
  const [quick,setQuick]=useState<{scope:string;value:string;artist?:string}|null>(null);
  const [operation,setOperation]=useState("replace");const [mode,setMode]=useState("sequential");const [start,setStart]=useState(true);
  const [transfer,setTransfer]=useState("");
  const [seek,setSeek]=useState<number|null>(null);
  useEffect(()=>{let done=false;api<Queue>(base+"/queue?limit=30&offset="+queuePage*30).then(q=>{if(!done)setQueue(q);}).catch(()=>{});return()=>{done=true;};},[base,queuePage,now.revision,now.cursor,now.total,refresh]);
  useEffect(()=>{let done=false;const timer=setTimeout(()=>{api<{items:Track[];total:number}>("/library?limit=30&offset="+searchPage*30+"&q="+encodeURIComponent(query)).then(data=>{if(!done){setLibrary(data);setSearchError("");}}).catch(e=>{if(!done)setSearchError(String(e));});},200);return()=>{done=true;clearTimeout(timer);};},[query,searchPage,refresh]);
  const disabled=busy||!player.online||now.mpd!=="ok";
  const send=(action:string,data:object={})=>run("transport."+action,async()=>{await api(base+"/transport","POST",{action,...data});setRefresh(n=>n+1);});
  const update=async(body:object)=>{await api(base+"/queue","POST",{revision:queue.revision,...body});setRefresh(n=>n+1);};
  const add=(track:Track,operation:string,start=false)=>run("queue."+operation,()=>update({track_ids:[track.id],operation,start}));
  const changePage=(p:number)=>{record("queue.page","playback",player.id);setQueuePage(p);};
  const track=now.track;
  const duration=now.duration??track?.duration??0;
  const playing=now.state==="play";
  const progress=Math.min(duration,seek??now.elapsed??0);
  return <>
    <section className="hero">
<Artwork track={track}/>
<div className="now">
<div className="statusline">
<span className={"dot "+(player.online?"online":"")}/>{!player.online?"Offline":now.mpd!=="ok"?"MPD nedostupné":playing?"Přehrává se":now.state==="pause"?"Pozastaveno":"Zastaveno"}<span className="muted">{player.name}
</span>
</div>
<h1>{track?.title??"Připraveno k přehrávání"}
</h1>
<h2>{track?.artist??"Vyberte hudbu z knihovny"}
</h2>
<p className="album">{track?.album??""}
</p>
    {track&&<div className="audio-info">
<span>{track.codec} {track.bits?track.bits+" bit":""} {track.sample_rate?(track.sample_rate/1000).toLocaleString("cs")+" kHz":""}
</span>{now.audio==="RUNNING"&&now.format?.rate&&<span>ALSA {now.format.format} · {now.format.rate.split(" ")[0]} Hz</span>}
</div>}
    <div className="timeline">
<input aria-label="Pozice skladby" type="range" min="0" max={duration||1} step="1" value={progress} disabled={disabled||!track||!duration||!(playing||now.state==="pause")} onChange={e=>setSeek(Number(e.target.value))} onPointerUp={()=>{if(seek!==null){void send("seek",{position:seek});setSeek(null);}}} onKeyUp={()=>{if(seek!==null){void send("seek",{position:seek});setSeek(null);}}}/>
<div>
<span>{clock(progress)}
</span>
<span>{clock(duration)}
</span>
</div>
</div>
    <div className="transport">
<button aria-label="Předchozí skladba" disabled={disabled||now.cursor===0} onClick={()=>send("previous")}>⏮</button>
<button className="play" aria-label={playing?"Pauza":"Přehrát"} disabled={disabled||!track} onClick={()=>send(playing?"pause":"play")}>{playing?"Ⅱ":"▶"}
</button>
<button aria-label="Další skladba" disabled={disabled||now.cursor+1>=now.total} onClick={()=>send("next")}>⏭</button>
<button aria-label="Zastavit" disabled={disabled||!track} onClick={()=>send("stop")}>■</button>
<div className="spacer"/>{track&&<>
<button className={track.preference===1?"chosen":""} aria-label="Líbí" onClick={()=>run("rating.like",async()=>{await api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===1?0:1});})}>👍</button>
<button className={track.preference===-1?"chosen":""} aria-label="Nelíbí" onClick={()=>run("rating.dislike",()=>api("/tracks/"+track.id+"/preference","PUT",{value:track.preference===-1?0:-1}))}>👎</button>
</>}
</div>
    <div className="quick">
<button disabled={disabled} onClick={()=>{setQuick({scope:"all",value:""});setMode("random");setOperation("replace");setStart(true);}}>Náhodná hudba</button>{track&&<>{[["artist","Interpret",track.album_artist],["album","Album",track.album],["genre","Žánr",track.genre]].map(([scope,label,value])=>
<button key={scope} disabled={disabled||!value} onClick={()=>{setQuick({scope,value,artist:track.album_artist});setOperation("replace");setMode("sequential");setStart(true);}}>{label}
</button>)}
</>}
</div>
    {players.some(p=>p.id!==player.id&&p.online)&&<div className="transfer">
<select aria-label="Cílový přehrávač" value={transfer} onChange={e=>setTransfer(e.target.value)}>
<option value="">Přesunout do…</option>{players.filter(p=>p.id!==player.id&&p.online).map(p=>
<option key={p.id} value={p.id}>{p.name}
</option>)}
</select>
<button disabled={disabled||!transfer||!track} onClick={()=>run("player.transfer",()=>api(base+"/transfer","POST",{target_id:transfer}))}>Přesunout</button>
</div>}
    {(error||now.error||now.storage==="not_mounted")&&<p className="warning">{error||now.error||(now.storage==="not_mounted"?"Hudební úložiště není připojeno":"")}
</p>}
    </div>
</section>
    <div className="panels">
<section className="panel">
<div className="panel-head">
<h2>Fronta <small>{queue.total}
</small>
</h2>
<button disabled={disabled||!queue.total} onClick={()=>{if(confirm("Vyprázdnit frontu a zastavit přehrávání?"))void run("queue.clear",async()=>{await update({operation:"clear"});setQueuePage(0);});}}>Vyprázdnit</button>
</div>
<div className="rows">{queue.items.length===0&&<p className="muted placeholder">Fronta je prázdná.</p>}{queue.items.map(t=>
<div key={t.entry_id} className={"track-row "+(t.position===now.cursor?"current":"")}>
<button className="track-main" disabled={disabled} onClick={()=>send("select",{entry_id:t.entry_id})}>
<span className="index">{(t.position??0)+1}
</span>
<span>
<b>{t.title}
</b>
<small>{t.artist} · {t.album}
</small>
</span>
</button>
<span className="track-time">{clock(t.duration)}
</span>
<div className="row-actions">
<button title="Posunout výše" disabled={disabled||(t.position??0)<=now.cursor+1} onClick={()=>run("queue.move_up",()=>update({operation:"move",move_id:t.entry_id,move_to:(t.position??0)-1}))}>↑</button>
<button title="Posunout níže" disabled={disabled||(t.position??0)<=now.cursor||(t.position??0)>=queue.total-1} onClick={()=>run("queue.move_down",()=>update({operation:"move",move_id:t.entry_id,move_to:(t.position??0)+1}))}>↓</button>
</div>
</div>)}
</div>
<Pager page={queuePage} total={queue.total} size={30} onChange={changePage}/>
</section>
    <section className="panel">
<div className="panel-head">
<h2>Knihovna <small>{library.total}
</small>
</h2>
<input placeholder="Interpret, album, skladba…" aria-label="Hledání v knihovně" value={query} onChange={e=>{setQuery(e.target.value);setSearchPage(0);}} onBlur={()=>record("library.search","playback",player.id)}/>
</div>{searchError&&<p className="warning">{searchError}
</p>}<div className="rows">{library.items.length===0&&<p className="muted placeholder">Žádné skladby. Indexaci lze spustit ve Studiu.</p>}{library.items.map(t=>
<div key={t.id} className="track-row">
<button className="track-main" disabled={disabled} title="Přehrát skladbu v nové frontě" onClick={()=>add(t,"replace",true)}>
<span className="index">▶</span>
<span>
<b>{t.title}
</b>
<small>{t.artist} · {t.album}
</small>
</span>
</button>
<span className="track-time">{clock(t.duration)}
</span>
<div className="row-actions">
<button title="Vložit za aktuální" disabled={disabled} onClick={()=>add(t,"insert")}>↳</button>
<button title="Přidat na konec" disabled={disabled} onClick={()=>add(t,"append")}>＋</button>
</div>
</div>)}
</div>
<Pager page={searchPage} total={library.total} size={30} onChange={p=>{record("library.page","playback",player.id);setSearchPage(p);}}/>
</section>
</div>
    {quick&&<div className="overlay" onClick={()=>setQuick(null)}>
<form className="dialog" onClick={e=>e.stopPropagation()} onSubmit={e=>{e.preventDefault();void run("queue.quick_play",async()=>{await update({scope:quick.scope,value:quick.value,album_artist:quick.artist??"",operation,mode,start});setQueuePage(0);setQuick(null);});}}>
<h2>{quick.value||"Celá knihovna"}
</h2>
<label>Fronta<select value={operation} onChange={e=>setOperation(e.target.value)}>
<option value="replace">Nahradit</option>
<option value="insert">Vložit za aktuální skladbu</option>
<option value="append">Přidat na konec</option>
</select>
</label>
<label>Režim<select value={mode} onChange={e=>setMode(e.target.value)}>
<option value="sequential">Sekvenční</option>
<option value="random">Náhodný</option>
</select>
</label>
<label className="check">
<input type="checkbox" checked={start} onChange={e=>setStart(e.target.checked)}/>Spustit přehrávání ihned</label>
<div className="dialog-actions">
<button type="button" onClick={()=>{setQuick(null);record("queue.quick_cancel","playback",player.id);}}>Zrušit</button>
<button className="primary" disabled={disabled} type="submit">Potvrdit</button>
</div>
</form>
</div>}
  </>;
}
