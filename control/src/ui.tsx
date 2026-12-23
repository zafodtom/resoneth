import React,{useEffect,useState,useRef} from "react";
import {Icon} from "./Icon";
import type {Track} from "./api";
export type Action=(name:string,fn:()=>Promise<unknown>)=>Promise<void>;
export function usePolling<T>(load:()=>Promise<T>,period:number,initial:T,refresh=0){
  const [value,setValue]=useState<T>(initial);
  const [error,setError]=useState("");
  const [receivedAt,setReceivedAt]=useState(0);
  const generation=useRef(0);
  const accept=(next:T)=>{generation.current++;setValue(next);setReceivedAt(performance.now());setError("");};
  useEffect(()=>{
    if(period<=0)return;
    let done=false;let timer:ReturnType<typeof setTimeout>;
    async function tick(){if(document.hidden)return;active=true;const epoch=generation.current;try{const next=await load();if(!done&&epoch===generation.current){setValue(next);setReceivedAt(performance.now());setError("");}}catch(e){if(!done&&epoch===generation.current)setError(String(e));}finally{active=false;if(!done&&!document.hidden)timer=setTimeout(tick,period);}}
    let active=false;
    const wake=()=>{clearTimeout(timer);if(!document.hidden&&!active)void tick();};
    document.addEventListener("visibilitychange",wake);
    wake();return()=>{done=true;clearTimeout(timer);document.removeEventListener("visibilitychange",wake);};
  },[load,period,refresh]);
  return {value,error,receivedAt,accept};
}
export function Artwork({track}:{track:Track|null}){
  const [failed,setFailed]=useState(false);
  useEffect(()=>setFailed(false),[track?.id]);
  return <div className="artwork">{track&&!failed?<img src={"/api/v1/tracks/"+track.id+"/artwork"} alt={track.album} onError={()=>setFailed(true)}/>:<div className="record-art" aria-label="Obal není dostupný">
<i/>
<span>resoneth</span>
</div>}
</div>;
}
export function Pager({page,total,size,onChange}:{page:number;total:number;size:number;onChange:(page:number)=>void}){
  return <div className="pager">
<button disabled={page===0} aria-label="Předchozí stránka" onClick={()=>onChange(page-1)}><Icon name="left"/></button>
<span>{total?Math.min(page*size+1,total):0}–{Math.min((page+1)*size,total)} / {total}
</span>
<button disabled={(page+1)*size>=total} aria-label="Další stránka" onClick={()=>onChange(page+1)}><Icon name="right"/></button>
</div>;
}
