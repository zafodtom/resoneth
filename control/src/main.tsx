import {pushView,canPop} from "./context";
import type {Context,Row} from "./Studio";
import {Target} from "./Players";
import React,{useEffect,useState,useCallback,useRef} from "react";
import {createRoot} from "react-dom/client";
import {api,record,endpoint,type Now,type Player} from "./api";
import {usePolling,type Action} from "./ui";
import {Playback} from "./Playback";
const Studio=React.lazy(()=>import("./Studio"));
import {Icon} from "./Icon";
import "./style.css";
const saved=localStorage.getItem("resoneth.last");
if(location.pathname==="/"&&!location.search&&!history.state&&saved&&/^\/(overview|library|studio|tools|playlists|history|system)$/.test(saved))
  history.replaceState(null,"",saved);
function App(){
  useEffect(()=>{
    function tooltip(event:Event){
      const target=(event.target as Element).closest<HTMLElement>("button,a[aria-label],select[aria-label],[role=button]");
      if(!target||(target.title&&target.title!==target.dataset.autoHint))return;
      const hint=target.getAttribute("aria-label")||target.textContent?.trim()||"";
      target.title=target.dataset.autoHint=hint.length<=160?hint:"";
    }
    document.addEventListener("pointerover",tooltip);
    document.addEventListener("focusin",tooltip);
    return ()=>{document.removeEventListener("pointerover",tooltip);document.removeEventListener("focusin",tooltip);};
  },[]);
  const pages=[
    ["overview","Přehled","grid"],["player","Přehrávač","play"],["library","Knihovna","list"],
    ["studio","Studio","edit"],["tools","Nástroje","tools"],["playlists","Playlisty","rows"],
    ["history","Historie","history"],["system","Systém","system"]
  ] as const;
  const route=()=>pages.find(([id])=>location.pathname==="/"+id)?.[0]??"player";
  const [view,setView]=useState(route);
  const [visit,revisit]=useState(0);
  const [menu,toggleMenu]=useState(false);
  useEffect(()=>{localStorage.setItem("resoneth.last",location.pathname);toggleMenu(false);},[view,visit]);
  const studio=view==="studio", library=view==="library";
  const readSlug=()=>new URLSearchParams(location.search).get("player")||localStorage.getItem("resoneth.player.slug")||"";
  const [slug,setSlug]=useState(readSlug);
  useEffect(()=>{const pop=()=>{
    if(!canPop())return;
    edit(undefined);revisit(n=>n+1);setView(route());setSlug(readSlug());
  };window.addEventListener("popstate",pop);return ()=>window.removeEventListener("popstate",pop);},[]);
  useEffect(()=>{if(slug)localStorage.setItem("resoneth.player.slug",slug);},[slug]);
  const {value:players,error:connectionError,receivedAt:playersAt}=usePolling(useCallback(()=>api<Player[]>("/players"),[]),3000,[]);
  const selected=players.find(p=>p.slug===slug)||(!slug?players[0]:undefined);
  const [playbackStatus,setPlaybackStatus]=useState<{id:string;status:Pick<Player,"online"|"state"|"mpd">}>();
  const onStatus=useCallback((id:string,status:Pick<Player,"online"|"state"|"mpd">)=>setPlaybackStatus(old=>old?.id===id&&old.status.online===status.online&&old.status.state===status.state&&old.status.mpd===status.mpd?old:{id,status}),[]);
  const headerPlayers=view==="player"&&selected&&playbackStatus?.id===selected.id?players.map(p=>p.id===selected.id?{...p,...playbackStatus.status}:p):players;
  const headerSelected=headerPlayers.find(p=>p.id===selected?.id);
  useEffect(()=>{if(selected&&!slug){setSlug(selected.slug);const u=new URL(location.href);u.searchParams.set("player",selected.slug);history.replaceState(history.state,"",u);}},[selected?.slug,slug]);
  useEffect(()=>{api<{enabled:boolean}>("/analytics").then(s=>localStorage.setItem("resoneth.analytics",s.enabled?"1":"0")).catch(()=>localStorage.removeItem("resoneth.analytics"));},[]);
  const titlePlayer=selected?.id;
  useEffect(()=>{
    let cancelled=false;let timer:ReturnType<typeof setTimeout>;
    document.title="Resoneth – Open High Fidelity";
    if(!titlePlayer||view==="player")return;
    const load=async()=>{try{
      const now=await api<Now>(endpoint(titlePlayer)+"/now-playing");
      if(cancelled)return;
      const state=!now.online?"Nedostupný":now.state==="play"?"▶":now.state==="pause"?"Ⅱ":"■";
      document.title=[state,now.track?.title,now.track?.artist,"Resoneth"].filter(Boolean).join(" · ");
    }catch{if(!cancelled)document.title="Resoneth – Nedostupný";}
    finally{if(!cancelled)timer=setTimeout(load,3000);}};
    void load();return()=>{cancelled=true;clearTimeout(timer);};
  },[titlePlayer,view]);
  const [notice,setNotice]=useState("");
  const [noticePlayer,setNoticePlayer]=useState<string|undefined>();
  const [busy,setBusy]=useState(false);
  const busyRef=useRef(false);
  const run:Action=async(name,fn)=>{if(busyRef.current)return;busyRef.current=true;setBusy(true);setNotice("");setNoticePlayer(studio?undefined:selected?.id);record(name,studio?"studio":"playback",selected?.id);try{await fn();}catch(e){setNotice(e instanceof Error?e.message:String(e));}finally{busyRef.current=false;setBusy(false);}};
  const suffix=slug?"?player="+encodeURIComponent(slug):"";
  const move=(path:string)=>{
    const u=new URL(path,location.origin);if(slug)u.searchParams.set("player",slug);
    pushView(u);revisit(n=>n+1);setView(route());
  };
  const navigate=(e:React.MouseEvent<HTMLAnchorElement>,path:string)=>{if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(location.pathname!==path)move(path);};
  const target=(p:Player,open=false)=>{
    setSlug(p.slug);
    const url=new URL(open?"/":location.href,location.origin);url.searchParams.set("player",p.slug);
    if(open){pushView(url);setView("player");}else history.replaceState(history.state,"",url);
    record("player.select","playback",p.id);
  };
  type Active={done:number;total?:number;state:string};
  const {value:importJob,error:progressError}=usePolling<{scan?:Active;dr?:Active;job?:string;draft?:string;state?:string;target?:string;progress?:{done:number;total:number;file:string}}>(useCallback(()=>api<{state?:string;target?:string;progress?:{done:number;total:number;file:string}}>("/import/progress"),[]),5000,{});
  const progressPath="/tools?section=ingest&"+new URLSearchParams(importJob.job?{job:importJob.job}:{draft:importJob.draft||""});
  const [editor,edit]=useState<Context>();
  const [find,requestFind]=useState(0);
  const lens=useRef<HTMLButtonElement>(null);
  useEffect(()=>{
    function shortcut(e:KeyboardEvent){
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!document.querySelector('[aria-modal=true],dialog[open]')){
        e.preventDefault();lens.current?.click();
      }
    }
    document.addEventListener("keydown",shortcut);
    return ()=>document.removeEventListener("keydown",shortcut);
  },[]);
  return <>
<header className="top">
<a className="brand" href={"/"+suffix} onClick={e=>navigate(e,"/")}>
<span className="mark"><Icon name="wave"/></span>
<span>resoneth<small>Open High Fidelity</small>
</span>
</a>
<nav aria-label="Hlavní navigace" className={menu?"expanded":""} onKeyDown={e=>{if(e.key==="Escape")toggleMenu(false);}}>
<button className="compact-menu" aria-expanded={menu} onClick={()=>toggleMenu(v=>!v)}><Icon name="rows"/>{pages.find(([id])=>id===view)?.[1]}</button>
{pages.map(([id,label,icon])=>{
  const path=id==="player"?"/":"/"+id;
  return <a key={id} href={path+suffix} onClick={e=>{toggleMenu(false);if(id==="studio")edit(undefined);navigate(e,path);}}
    className={view===id?"active":""} aria-current={view===id?"page":undefined}><Icon name={icon}/>{label}</a>;
})}
<button ref={lens} className="global-find" title="Hledat všude (Ctrl+K)" aria-label="Globální vyhledávání" onClick={()=>{toggleMenu(false);requestFind(n=>n+1);if(!library){move("/library");history.replaceState({...history.state,origin:true},"");}}}><Icon name="search"/></button>
</nav>
{<Target players={headerPlayers} selected={headerSelected} change={target} error={connectionError}/>}
{(importJob.state||importJob.scan||importJob.dr)&&<div className="active-tasks" aria-live="polite">
{progressError&&<span>Poslední známý stav</span>}
{([["jobs","Indexace",importJob.scan],["dr","Měření DR",importJob.dr]] as const).map(([section,name,job])=>job&&
 <a key={section} href={"/tools?section="+section} onClick={e=>navigate(e,"/tools?section="+section)}>
 {job.state==="cancelling"?"Zastavuji indexaci":name} · {job.done}{job.total?" / "+job.total:""}</a>)}
{importJob.state&&<a href={progressPath} title={importJob.progress?.file||importJob.target} onClick={e=>navigate(e,progressPath)} aria-live="polite">
 Import · {importJob.progress?importJob.progress.done+"/"+importJob.progress.total:({analyzing:"Analýza",staging:"Kopírování",waiting_safe:"Čeká",publishing:"Publikace",recovery_required:"Vyžaduje obnovu",rolling_back:"Obnova"} as Record<string,string>)[importJob.state]||importJob.state}
 </a>}</div>}
</header>
  <main className={view!=="player"?"studio-main":"playback-main"}>{connectionError&&<div role="alert" className="alert">Core je nedostupný. {connectionError}
</div>}{notice&&(!noticePlayer||noticePlayer===selected?.id)&&<div role="alert" className="alert">
<span>{notice}
</span>
<button aria-label="Zavřít" onClick={()=>setNotice("")}><Icon name="close"/></button>
</div>}
  {view!=="player"&&<React.Suspense fallback="Načítám…"><Studio key={view+visit} find={library?find:0} found={()=>requestFind(0)} area={view} visible library={library} selected={selected} run={run} busy={busy} players={players}
    navigate={move} openPlayer={p=>target(p,true)} editor={studio?editor??(!history.state?.place&&new URLSearchParams(location.search).get("track")?{kind:"track",track:new URLSearchParams(location.search).get("track")!}:undefined):undefined} onEdit={(track,kind,row,review)=>{edit({track,kind,row,review});move("/studio");}} onClose={()=>edit(undefined)}/></React.Suspense>}
  {view==="player"&&(selected?<Playback studio={(track,kind)=>void run("studio.detail",async()=>{
    if(kind==="track")edit({track,kind});
    else{
      const data=await api<{album_id:string;artist:string;artist_key?:string;roles?:{role:string;person:string}[]}>("/studio/tracks/"+track);
      const credit=data.roles?.find(r=>r.role==="artist");
      const artistKey=credit?"person:"+credit.person:data.artist||data.artist_key||"";
      const query:Record<string,string>=kind==="album"?{view:"albums",album:data.album_id}:{view:"artists",artist:artistKey};
      const {items}=await api<{items:Row[]}>("/studio/catalog?"+new URLSearchParams(query));
      const row=kind==="artist"?items.find(r=>r.id===artistKey):items[0];
      if(!row)throw Error("Záznam už v knihovně není.");
      edit({track,kind,row});
    }
    move("/studio");
  })} key={selected.id} player={selected} players={players} onStatus={onStatus} run={run} busy={busy} onTransferred={(target,warning)=>{setSlug(target.slug);history.replaceState(history.state,"",location.pathname+"?player="+encodeURIComponent(target.slug));if(warning){setNoticePlayer(target.id);setNotice(warning);}}}/>:!playersAt?<p role="status">Načítám přehrávače…</p>:<section className="empty">
<h1>Žádný přehrávač</h1>
<p>Nejprve připojte Player Agent pomocí párovacího kódu v části Systém → Zařízení.</p>
<a className="primary" href="/system" onClick={e=>navigate(e,"/system")}>Otevřít Systém</a>
</section>)}
</main>
</>;
}
createRoot(document.getElementById("root")!).render(<App/>);
