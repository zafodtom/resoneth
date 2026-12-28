import {useCallback,useEffect,useRef,useState} from "react";
import {api,endpoint,type Player,type Now} from "./api";
import {Icon} from "./Icon";
import {usePolling,type Action} from "./ui";

function State({player}:{player:Player}){
  const icon=!player.online||player.mpd&&player.mpd!=="ok"?"offline":player.state==="play"?"play":player.state==="pause"?"pause":"stop";
  const label=player.online&&player.mpd&&player.mpd!=="ok"?"Ovládání nedostupné":{offline:"Offline",play:"Hraje",pause:"Pauza",stop:"Zastaveno"}[icon];
  return <span className={"player-state "+icon} title={label} role="img" aria-label={label}><Icon name={icon}/></span>;
}

export function Target({players,selected,change,error}:{players:Player[];selected?:Player;change:(p:Player)=>void;error:string}){
  const menu=useRef<HTMLDetailsElement>(null);
  useEffect(()=>{
    function outside(e:PointerEvent){if(menu.current&&!menu.current.contains(e.target as Node))menu.current.open=false;}
    document.addEventListener("pointerdown",outside);
    return ()=>document.removeEventListener("pointerdown",outside);
  },[]);
  return <details className="zone target" ref={menu} onKeyDown={e=>{
    if(e.key==="Escape"){e.currentTarget.open=false;e.currentTarget.querySelector("summary")?.focus();}
  }} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))e.currentTarget.open=false;}}>
    <summary aria-label={"Přehrávač · "+(selected?.name||"Vybrat")} data-slug={selected?.slug}>
      <strong>{selected?.name||"Vybrat zařízení"}</strong>{selected&&<State player={selected}/>}{error&&<small title="Poslední známý stav" aria-label="Stav může být zastaralý">?</small>}<Icon name="down"/>
    </summary>
    <div>{players.map(p=><button key={p.id} aria-pressed={p.id===selected?.id} onClick={()=>{
      change(p);menu.current!.open=false;menu.current!.querySelector("summary")?.focus();
    }}>{p.name}<State player={p}/>{error&&" · neaktuální"}</button>)}</div>
  </details>;
}

export function PlayerCard({player,run,busy,open}:{player:Player;run:Action;busy:boolean;open:()=>void}){
  const base=endpoint(player.id);
  const [revision,refresh]=useState(0);
  const {value,error}=usePolling<Now|null>(useCallback(()=>player.online?api<Now>(base+"/now-playing"):Promise.resolve(null),[base,player.online]),6000,null,revision);
  const playing=value?.state==="play";
  const locked=busy||!player.online||!value?.online||!!error||value.mpd!=="ok"||!value.track;
  return <section className="panel player-card">
    <button className="card-title" onClick={open}>{player.name}<State player={player}/></button>
    <p>{!player.online?"Offline":error?"Stav není dostupný":!value?"Načítám…":value.track?[value.track.artist,value.track.title].filter(Boolean).join(" · "):"Prázdná fronta"}</p>
    <div className="s-tools">{(["previous",playing?"pause":"play","next","stop"] as const).map((action,i)=>
      <button key={action} aria-label={player.name+" · "+["Předchozí",playing?"Pauza":"Přehrát","Další","Zastavit"][i]}
        disabled={locked||!!value&&((i===0&&value.cursor===0)||(i===2&&value.cursor+1>=value.total))}
        onClick={()=>run("transport."+action,async()=>{await api(base+"/transport","POST",{action});refresh(n=>n+1);})}><Icon name={action}/></button>)}</div>
  </section>;
}
