import React,{useEffect,useState,useCallback,useRef} from "react";
import {createRoot} from "react-dom/client";
import {api,record,type Player} from "./api";
import {usePolling,type Action} from "./ui";
import {Playback} from "./Playback";
const Studio=React.lazy(()=>import("./Studio"));
import {Icon} from "./Icon";
import "./style.css";
function App(){
  const pages=[
    ["overview","Přehled","grid"],["player","Přehrávač","play"],["library","Knihovna","list"],
    ["studio","Studio","edit"],["tools","Nástroje","tools"],["playlists","Playlisty","rows"],
    ["history","Historie","history"],["system","Systém","system"]
  ] as const;
  const route=()=>pages.find(([id])=>location.pathname==="/"+id)?.[0]??"player";
  const [view,setView]=useState(route);
  const studio=view==="studio", library=view==="library";
  const readSlug=()=>new URLSearchParams(location.search).get("player")||localStorage.getItem("resoneth.player.slug")||"";
  const [slug,setSlug]=useState(readSlug);
  useEffect(()=>{const pop=()=>{setView(route());setSlug(readSlug());};window.addEventListener("popstate",pop);return ()=>window.removeEventListener("popstate",pop);},[]);
  useEffect(()=>{if(slug)localStorage.setItem("resoneth.player.slug",slug);},[slug]);
  const {value:players,error:connectionError}=usePolling(useCallback(()=>api<Player[]>("/players"),[]),3000,[]);
  const selected=players.find(p=>p.slug===slug)||(!slug?players[0]:undefined);
  useEffect(()=>{if(selected&&!slug){setSlug(selected.slug);history.replaceState(null,"","?player="+encodeURIComponent(selected.slug));}},[selected?.slug,slug]);
  useEffect(()=>{api<{enabled:boolean}>("/analytics").then(s=>localStorage.setItem("resoneth.analytics",s.enabled?"1":"0")).catch(()=>localStorage.removeItem("resoneth.analytics"));},[]);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const busyRef=useRef(false);
  const run:Action=async(name,fn)=>{if(busyRef.current)return;busyRef.current=true;setBusy(true);setNotice("");record(name,studio?"studio":"playback",selected?.id);try{await fn();}catch(e){setNotice(e instanceof Error?e.message:String(e));}finally{busyRef.current=false;setBusy(false);}};
  const suffix=slug?"?player="+encodeURIComponent(slug):"";
  const move=(path:string)=>{history.pushState(null,"",path+suffix);setView(route());};
  const navigate=(e:React.MouseEvent<HTMLAnchorElement>,path:string)=>{if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(location.pathname!==path)move(path);};
  const status=(p:Player)=>!p.online?"⊘ Nedostupný":p.state==="play"?"▶ Hraje":p.state==="pause"?"Ⅱ Pauza":"■ Stop";
  const [editor,edit]=useState<{track:string;kind:"artist"|"album"|"track"|"release"}>();
  return <>
<header className="top">
<a className="brand" href={"/"+suffix} onClick={e=>navigate(e,"/")}>
<span className="mark"><Icon name="wave"/></span>
<span>resoneth<small>Open High Fidelity</small>
</span>
</a>
<nav aria-label="Hlavní navigace">
{pages.map(([id,label,icon])=>{
  const path=id==="player"?"/":"/"+id;
  return <a key={id} href={path+suffix} onClick={e=>{if(id==="studio")edit(undefined);navigate(e,path);}}
    className={view===id?"active":""} aria-current={view===id?"page":undefined}><Icon name={icon}/>{label}</a>;
})}
</nav>
{(library||view==="player"||view==="overview"||view==="playlists")&&<label className="zone">
<span className={"dot "+(selected?.online&&!connectionError?"online":"")} role="img" aria-label={connectionError?"Core nedostupný":selected?.online?"Online":selected?"Offline":"Žádné zařízení"}/>
<span className="zone-field"><small aria-hidden="true">Přehrávač</small>
<select aria-label="Přehrávač" value={selected?.slug??""} onChange={e=>{setSlug(e.target.value);history.replaceState(null,"","?player="+encodeURIComponent(e.target.value));record("player.select",studio?"studio":"playback",players.find(p=>p.slug===e.target.value)?.id);}}>
<option value="" disabled>Vyberte zařízení</option>{players.map(p=>
<option key={p.id} value={p.slug}>{p.name} · {status(p)}
</option>)}
</select></span>
</label>}
</header>
  <main className={view!=="player"?"studio-main":"playback-main"}>{connectionError&&<div role="alert" className="alert">Core je nedostupný. {connectionError}
</div>}{notice&&<div role="alert" className="alert">
<span>{notice}
</span>
<button aria-label="Zavřít" onClick={()=>setNotice("")}><Icon name="close"/></button>
</div>}
  {view!=="player"&&<React.Suspense fallback="Načítám…"><Studio key={view} area={view} visible library={library} selected={selected} run={run} busy={busy} players={players}
    editor={studio?editor:undefined} onEdit={(track,kind)=>{edit({track,kind});move("/studio");}} onClose={()=>edit(undefined)}/></React.Suspense>}
  {view==="player"&&(selected?<Playback key={selected.id} player={selected} players={players} run={run} busy={busy} onTransferred={(target,warning)=>{setSlug(target.slug);history.replaceState(null,"",location.pathname+"?player="+encodeURIComponent(target.slug));if(warning)setNotice(warning);}}/>:<section className="empty">
<h1>Žádný přehrávač</h1>
<p>Nejprve připojte Player Agent pomocí párovacího kódu v části Systém → Zařízení.</p>
<a className="primary" href="/system" onClick={e=>navigate(e,"/system")}>Otevřít Systém</a>
</section>)}
</main>
</>;
}
createRoot(document.getElementById("root")!).render(<App/>);
