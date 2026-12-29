import {useEffect,useState} from "react";
import {api} from "./api";
import {decimal,tracks} from "./format";
import {Icon} from "./Icon";
type Kind="artist"|"album"|"track";
export type Tip={id:string;name:string;artist:string;album?:string;album_id?:string;cover?:string;portrait?:number;year?:string;dr?:string|null;albums?:number;n?:number};
const labels={artist:"Tip na interpreta",album:"Tip na album",track:"Tip na skladbu"};
const cached=new Map<Kind,{day:number;tip:Tip|null}>();
export function TipCard({kind,open,queue}:{kind:Kind;open:(tip:Tip)=>void;queue:(tip:Tip)=>React.ReactNode}){
 const day=Math.floor(Date.now()/86400000);
 const saved=cached.get(kind);
 const [tip,setTip]=useState<Tip|null>(saved?.day===day?saved.tip:null);
 const [revision,next]=useState(0),[busy,wait]=useState(saved?.day!==day),[error,warn]=useState("");
 const [failed,imageFailed]=useState(false);
 useEffect(()=>{
  if(!revision&&cached.get(kind)?.day===day)return;
  let live=true;wait(true);warn("");
  const q=revision&&tip?"?exclude="+encodeURIComponent(tip.id):"";
  api<Tip|null>("/studio/tips/"+kind+q).then(row=>{if(live){cached.set(kind,{tip:row,day});setTip(row);imageFailed(false);}}).catch(e=>{if(live)warn(String(e));}).finally(()=>{if(live)wait(false);});
  return()=>{live=false;};
 },[kind,revision,day]);
 const image=tip?.cover&&(kind==="artist"&&tip.portrait?"/api/v1/info/"+tip.cover+"/photo/local":kind!=="artist"?"/api/v1/tracks/"+tip.cover+"/artwork":"");
 return <section className="panel studio-panel tip-card" aria-label={labels[kind]}>
  <div className="s-tools"><h2>{labels[kind]}</h2><button title="Další tip" aria-label={"Další tip · "+kind} disabled={busy} onClick={()=>next(n=>n+1)}><Icon name="refresh"/></button></div>
  {error&&<p role="alert">{error}</p>}
  {tip?<div className="s-album-tip"><span className="s-cover"><Icon name={kind==="artist"?"users":"wave"}/>{image&&!failed&&<img alt="" src={image} onError={()=>imageFailed(true)}/>}</span>
   <button className="s-tip-title" onClick={()=>open(tip)}><strong>{tip.name}</strong><small>{kind==="artist"?[decimal(tip.albums,0)+" alb",tracks(tip.n)].join(" · "):kind==="album"?[tip.artist,tip.year?.slice(0,4),tracks(tip.n)].filter(Boolean).join(" · "):[tip.artist,tip.album,"DR "+(tip.dr?.replace(/^DR\s*/i,"")||"—")].filter(Boolean).join(" · ")}</small></button>{queue(tip)}</div>:<p className="muted">{busy?"Načítám…":error?"Tip nedostupný.":"Žádný dostupný tip."}</p>}
 </section>;
}
