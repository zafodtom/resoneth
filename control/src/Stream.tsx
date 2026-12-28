import React,{useEffect,useLayoutEffect,useRef,useState} from "react";
import {api} from "./api";

export type Page<T>={items:T[];total:number;revision?:number};
export type Bookmark={scroll:number;heights:number[]};
export const bookmark=():Bookmark=>({scroll:0,heights:[]});
const size=60;

// Keep measured space for batches outside the viewport. Only visible batches own rows and images.
function Batch<T>({url,index,mark,render,loaded}:{
  url:string;index:number;mark:Bookmark;render:(data:Page<T>)=>React.ReactNode;
  loaded:(page:Page<T>)=>void;
}){
  const element=useRef<HTMLDivElement>(null);
  const [visible,setVisible]=useState(false);
  const [data,setData]=useState<Page<T>>();
  const [error,warn]=useState("");
  const [attempt,retry]=useState(0);
  const receive=useRef(loaded);
  receive.current=loaded;
  useEffect(()=>{
    const target=element.current!;
    const observer=new IntersectionObserver(([entry])=>setVisible(entry.isIntersecting),
      {root:target.parentElement,rootMargin:"600px 0px"});
    observer.observe(target);
    return ()=>observer.disconnect();
  },[]);
  useEffect(()=>{
    if(!visible){setData(undefined);return;}
    let current=true;
    warn("");
    api<Page<T>>(url+"&limit="+size+"&offset="+index*size).then(page=>{
      if(current){setData(page);receive.current(page);}
    }).catch(e=>{if(current)warn(String(e));});
    return ()=>{current=false;};
  },[visible,index,url,attempt]);
  useLayoutEffect(()=>{
    if(!data)return;
    const target=element.current!;
    const measure=()=>{if(target.offsetHeight>0)mark.heights[index]=target.offsetHeight;};
    measure();
    const observer=new ResizeObserver(measure);
    observer.observe(target);
    return ()=>observer.disconnect();
  },[data,mark,index]);
  return <div ref={element} style={data?undefined:{height:mark.heights[index]||80}}>
    {error?<button onClick={()=>retry(n=>n+1)}>{error} · Zkusit znovu</button>:
      data?render(data):visible?"Načítám…":null}
  </div>;
}

export function Stream<T>({url,mark,render,header}:{
  url:string;mark:Bookmark;render:(data:Page<T>)=>React.ReactNode;header?:React.ReactNode;
}){
  const [pages,setPages]=useState(Math.max(1,mark.heights.length));
  const [total,setTotal]=useState<number>();
  const [changed,reset]=useState(false);
  const root=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{const el=root.current!;el.scrollTop=mark.scroll;let hidden=false;const observer=new ResizeObserver(()=>{if(!el.clientHeight){hidden=true;return;}if(hidden){hidden=false;el.scrollTop=mark.scroll;}});observer.observe(el);return ()=>observer.disconnect();},[mark]);
  return <>
    {changed&&<small role="status">Seznam se zkrátil. Zobrazuji začátek.</small>}
    <small>{total===undefined?"Načítám…":"Celkem "+total.toLocaleString("cs-CZ")}</small>
    <div className="s-stream" ref={root} onScroll={e=>{if(e.currentTarget.clientHeight){
        mark.scroll=e.currentTarget.scrollTop;
        const state=history.state;
        if(state?.catalog){state.catalog.loc.mark=mark;history.replaceState(state,"");}
      }}}>
      {header&&<div className="s-stream-header">{header}</div>}
      {Array.from({length:pages},(_,i)=><Batch key={i} index={i} url={url} mark={mark} render={render}
        loaded={page=>{
          setTotal(page.total);
          const max=Math.max(1,Math.ceil(page.total/size));
          if(mark.heights.length>max){
            mark.heights.length=max;mark.scroll=0;reset(true);
            if(root.current)root.current.scrollTop=0;
          }
          setPages(n=>Math.min(max,Math.max(n,i+2)));
        }}/>)}
    </div>
  </>;
}
