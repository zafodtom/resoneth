import React,{useEffect,useState} from "react";
import {api,endpoint,type Player} from "./api";

type Options={enabled:boolean;idle:number;minutes:number;while_playing:boolean};
type Slide={title:string;author:string;category:string;license:string;source:string;license_url:string;id:string};
type Data={options:Options;photo:Slide|null;status:"off"|"loading"|"ok"|"error"};
const status={off:"Vypnuto",loading:"Připravuji snímek…",ok:"Připraveno",error:"Stažení se nezdařilo. Core to zkusí znovu za 5 minut."};

function Settings({player}:{player:Player}){
  const url=endpoint(player.id)+"/ambient";
  const [data,setData]=useState<Data>();
  const [draft,setDraft]=useState<Options>();
  const [saving,setSaving]=useState(false);
  const [notice,setNotice]=useState("");
  const [revision,reload]=useState(0);
  useEffect(()=>{
    let active=true;
    let timer:number;
    async function read(){
      try{
        const result=await api<Data>(url);
        if(active){
          setData(result);
          setDraft(old=>old??result.options);
        }
      }catch{if(active)setNotice("Nastavení se nepodařilo načíst.");}
      finally{if(active)timer=window.setTimeout(read,15000);}
    }
    void read();
    return ()=>{active=false;window.clearTimeout(timer);};
  },[url,revision]);
  if(!draft||!data)return <p>{notice||"Načítám…"}</p>;
  const edit=(change:Partial<Options>)=>{setDraft({...draft,...change});setNotice("");};
  const item=data.photo;
  return <form className="ambient-options" onSubmit={async e=>{
    e.preventDefault();
    setSaving(true);
    try{
      const saved=await api<Options>(url,"PUT",draft);
      setDraft(saved);setNotice("Uloženo. Displej načte změnu do 30 sekund.");reload(n=>n+1);
    }catch{setNotice("Změnu se nepodařilo uložit. Zkontroluj spojení s Core.");}
    finally{setSaving(false);}
  }}>
    <fieldset disabled={saving}>
      <label className="check"><input type="checkbox" checked={draft.enabled} onChange={e=>edit({enabled:e.target.checked})}/>Zapnout spořič na tomto přehrávači</label>
      <label>Nečinnost (sekundy) <input type="number" min={15} max={3600} required value={draft.idle||""} onChange={e=>edit({idle:Number(e.target.value)})}/></label>
      <label>Střídání fotografií (minuty) <input type="number" min={5} max={1440} required value={draft.minutes||""} onChange={e=>edit({minutes:Number(e.target.value)})}/></label>
      <label className="check"><input type="checkbox" checked={draft.while_playing} onChange={e=>edit({while_playing:e.target.checked})}/>Zobrazovat i při přehrávání</label>
      <button className="primary" type="submit">Uložit pro {player.name}</button>
    </fieldset>
    <span role="status">{notice}</span>
    <small>{status[data.status]}</small>
    {item&&<div>
      <img width="260" alt="" src={"/api/v1"+url+"/"+item.id}/>
      <p>{item.category} · <a target="_blank" rel="noreferrer" href={item.source}>{item.title}</a></p>
      <small>{item.author} · {item.license_url?<a href={item.license_url} target="_blank" rel="noreferrer">{item.license}</a>:item.license} · ořez 800 × 480</small>
    </div>}
  </form>;
}

export function Ambient({players,selected}:{players:Player[];selected?:Player}){
  const [id,choose]=useState("");
  const player=players.find(p=>p.id===(id||selected?.id))??players[0];
  if(!player)return null;
  return <section className="panel studio-panel"><h2>Touch · Ambient</h2>
    <label>Dotykový displej <select value={player.id} onChange={e=>choose(e.target.value)}>
      {players.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
    </select></label>
    <p className="muted">Po zapnutí Core stahuje fotografie z Wikimedia Commons. Střídá přírodu, vesmír a techniku. První dotyk pouze probudí displej.</p>
    <Settings key={player.id} player={player}/>
  </section>;
}
