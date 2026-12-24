import {useEffect,useRef,useState,type ReactNode} from "react";
import {api} from "./api";
import {Icon} from "./Icon";

export type Hit={id:string;name:string;detail:string;release?:string;revision?:number};
const sections={artists:"Interpreti",albums:"Alba",tracks:"Skladby",people:"Osoby a role",genres:"Žánry",playlists:"Playlisty"};
export type Category=keyof typeof sections;
type Results=Record<Category,{total:number;items:Hit[]}>;
const roles:Record<string,string>={composer:"Skladatel",lyricist:"Textař",conductor:"Dirigent",soloist:"Sólista",producer:"Producent",orchestra:"Orchestr"};
const memory={q:"",scroll:0,expanded:"",offset:0};
export function Find({open,actions,close,request}:{open:(section:Category,r:Hit,role?:string)=>void;actions:(section:Category,r:Hit)=>ReactNode;close:()=>void;request:number}){
  const [query,type]=useState(memory.q),[expanded,expand]=useState(memory.expanded),[offset,page]=useState(memory.offset);
  const [result,set]=useState<Results>(),[error,say]=useState("");
  const input=useRef<HTMLInputElement>(null),root=useRef<HTMLDivElement>(null);
  useEffect(()=>{input.current?.focus();input.current?.select();},[request]);
  const change=(name="",at=0)=>{
    memory.expanded=name;memory.offset=at;memory.scroll=0;
    expand(name);page(at);
  };
  useEffect(()=>{
    let live=true;
    set(undefined);say("");
    if(!query.trim())return;
    const timer=setTimeout(async()=>{
      try{
        const data=await api<Results>("/studio/find?"+new URLSearchParams({q:query,section:expanded,offset:String(offset),limit:expanded?"50":"5"}));
        if(live)set(data);
      }catch(e){if(live)say(String(e));}
    },230);
    return ()=>{live=false;clearTimeout(timer);};
  },[query,expanded,offset,request]);
  useEffect(()=>{if(result&&root.current)root.current.scrollTop=memory.scroll;},[result]);
  return <section className="find" onKeyDown={e=>{
    if(e.key==="Escape"){e.preventDefault();if(expanded)change();else close();return;}
    if(e.key!=="ArrowDown"&&e.key!=="ArrowUp"&&!(e.key==="Enter"&&e.target===input.current))return;
    const buttons=Array.from(root.current!.querySelectorAll<HTMLButtonElement>(".find-title"));
    if(!buttons.length)return;
    e.preventDefault();
    if(e.key==="Enter"){buttons[0].click();return;}
    const i=buttons.indexOf(document.activeElement as HTMLButtonElement)+(e.key==="ArrowUp"?-1:1);
    if(i<0)input.current?.focus();else buttons[Math.min(i,buttons.length-1)].focus();
  }}>
    <div className="s-tools"><Icon name="search"/><input ref={input} type="search" aria-label="Hledat všude" maxLength={150} placeholder="Interpret, album, skladba, skladatel…" value={query} onChange={e=>{memory.q=e.target.value;type(memory.q);change();}}/>
      {expanded&&<button onClick={()=>change()}>Všechny oddíly</button>}</div>
    <div className="find-results" ref={root} onScroll={e=>{if(result)memory.scroll=e.currentTarget.scrollTop;}}>
      {error?<p role="alert">{error}</p>:!query.trim()?<p>Začněte psát. Šipkami vyberete výsledek, Enter jej otevře.</p>:!result?<p>Hledám…</p>:
        !Object.values(result).some(g=>g.total)?<p>Žádná shoda v knihovně.</p>:
        (Object.keys(result) as Category[]).map(k=>{
          const g=result[k];
          if(!g.total)return null;
          return <section key={k}>
            <div className="s-tools"><h2>{sections[k]} · {g.total}</h2>
            {!expanded&&g.total>5&&<button onClick={()=>change(k)}>Zobrazit vše</button>}
            {expanded&&<><button disabled={!offset} onClick={()=>change(k,offset-50)}>Předchozí</button>
              <span>{offset+1}–{offset+g.items.length}</span><button disabled={offset+50>=g.total} onClick={()=>change(k,offset+50)}>Další</button></>}</div>
            {g.items.map(r=><div className="find-hit" key={r.id}>
              <button className="find-title" onClick={()=>open(k,r)}>{r.name}{r.detail&&k!=="people"&&<small>{r.detail}</small>}</button>
              {k==="people"&&r.detail.split(",").map(role=><button key={role} onClick={()=>open(k,r,role)}>{roles[role]||role}</button>)}
              {actions(k,r)}
            </div>)}
          </section>;
        })}
    </div>
  </section>;
}
