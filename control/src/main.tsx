import React,{useEffect,useState,useCallback,useRef} from "react";
import {createRoot} from "react-dom/client";
import {api,record,type Player} from "./api";
import {usePolling,type Action} from "./ui";
import {Playback} from "./Playback";
const Studio=React.lazy(()=>import("./Studio"));
import {Icon} from "./Icon";
import "./style.css";
function App(){
  const [studio,setStudio]=useState(location.pathname==="/studio");
  const [studioVisited,setStudioVisited]=useState(studio);
  useEffect(()=>{const pop=()=>{const next=location.pathname==="/studio";setStudio(next);if(next)setStudioVisited(true);setSlug(new URLSearchParams(location.search).get("player")??"");};window.addEventListener("popstate",pop);return ()=>window.removeEventListener("popstate",pop);},[]);
  const [slug,setSlug]=useState(new URLSearchParams(location.search).get("player")??"");
  const {value:players,error:connectionError}=usePolling(useCallback(()=>api<Player[]>("/players"),[]),3000,[]);
  const selected=players.find(p=>p.slug===slug)||(!slug?players[0]:undefined);
  useEffect(()=>{if(selected&&!slug){setSlug(selected.slug);history.replaceState(null,"","?player="+encodeURIComponent(selected.slug));}},[selected?.slug,slug]);
  useEffect(()=>{api<{enabled:boolean}>("/analytics").then(s=>localStorage.setItem("resoneth.analytics",s.enabled?"1":"0")).catch(()=>localStorage.removeItem("resoneth.analytics"));},[]);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const busyRef=useRef(false);
  const run:Action=async(name,fn)=>{if(busyRef.current)return;busyRef.current=true;setBusy(true);setNotice("");record(name,studio?"studio":"playback",selected?.id);try{await fn();}catch(e){setNotice(e instanceof Error?e.message:String(e));}finally{busyRef.current=false;setBusy(false);}};
  const suffix=selected?"?player="+encodeURIComponent(selected.slug):"";
  const navigate=(e:React.MouseEvent<HTMLAnchorElement>,next:boolean)=>{if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(next===studio)return;history.pushState(null,"",(next?"/studio":"/")+suffix);if(next)setStudioVisited(true);setStudio(next);};
  return <>
<header className="top">
<a className="brand" href={"/"+suffix} onClick={e=>navigate(e,false)}>
<span className="mark"><Icon name="wave"/></span>
<span>resoneth<small>Open High Fidelity</small>
</span>
</a>
<nav aria-label="Hlavní navigace">
<a className={!studio?"active":""} aria-current={!studio?"page":undefined} href={"/"+suffix} onClick={e=>navigate(e,false)}><Icon name="play"/>Přehrávač</a>
<a className={studio?"active":""} aria-current={studio?"page":undefined} href={"/studio"+suffix} onClick={e=>navigate(e,true)}><Icon name="grid"/>Studio</a>
</nav>
<label className="zone">
<span className={"dot "+(selected?.online&&!connectionError?"online":"")} role="img" aria-label={connectionError?"Core nedostupný":selected?.online?"Online":selected?"Offline":"Žádné zařízení"}/>
<span className="zone-field"><small aria-hidden="true">Přehrávač</small>
<select aria-label="Přehrávač" value={selected?.slug??""} onChange={e=>{setSlug(e.target.value);history.replaceState(null,"","?player="+encodeURIComponent(e.target.value));record("player.select",studio?"studio":"playback",players.find(p=>p.slug===e.target.value)?.id);}}>
<option value="" disabled>Vyberte zařízení</option>{players.map(p=>
<option key={p.id} value={p.slug}>{p.name}{p.online?"":" (offline)"}
</option>)}
</select></span>
</label>
</header>
  <main className={studio?"studio-main":"playback-main"}>{connectionError&&<div role="alert" className="alert">Core je nedostupný. {connectionError}
</div>}{notice&&<div role="alert" className="alert">
<span>{notice}
</span>
<button aria-label="Zavřít" onClick={()=>setNotice("")}><Icon name="close"/></button>
</div>}
  {studioVisited&&<div hidden={!studio} style={studio?{display:"contents"}:undefined}><React.Suspense fallback="Načítám Studio…"><Studio visible={studio} selected={selected} run={run} busy={busy} players={players}/></React.Suspense></div>}{!studio&&(selected?<Playback key={selected.id} player={selected} players={players} run={run} busy={busy} onTransferred={(target,warning)=>{setSlug(target.slug);history.replaceState(null,"",location.pathname+"?player="+encodeURIComponent(target.slug));if(warning)setNotice(warning);}}/>:<section className="empty">
<h1>Žádný přehrávač</h1>
<p>Nejprve připojte Player Agent pomocí párovacího kódu ve Studiu.</p>
<a className="primary" href="/studio" onClick={e=>navigate(e,true)}>Otevřít Studio</a>
</section>)}
</main>
</>;
}
createRoot(document.getElementById("root")!).render(<App/>);
