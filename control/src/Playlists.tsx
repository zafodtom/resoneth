import {updateRoute} from "./context";
import {tracks} from "./format";
import {confirmAction} from "./confirm";
import {useEffect,useRef,useState,type ReactNode} from "react";
import {api,clock} from "./api";
import {Icon} from "./Icon";
import type {Action} from "./ui";

export type List={id:string;name:string;n:number;revision:number;description:string;custom_cover?:number;covers?:string};
type Item={id:string;item_id:string;artist:string;album:string;name:string;duration:number;since?:number};
type Props={loaded:boolean;lists:List[];run:Action;busy:boolean;refresh:()=>void;error:string;queue:(list:List)=>ReactNode;favorites:(status:string)=>void};
const base="/studio/playlists";
const fold=(s:string)=>s.toLocaleLowerCase().normalize("NFD").replace(/\p{M}/gu,"");
let last=sessionStorage.getItem("resoneth.playlist")||"";
export function selectPlaylist(id:string){last=id;}
export function Playlists({loaded,lists,run,busy,refresh,error,queue,favorites}:Props){
  const [id,select]=useState(()=>new URLSearchParams(location.search).get("playlist")||last),[q,search]=useState("");
  const list=lists.find(l=>l.id===id)||(!id?lists[0]:undefined);
  const [pending,saving]=useState("");
  useEffect(()=>{
    if(loaded&&!pending&&!error&&id&&!list){select("");last="";sessionStorage.removeItem("resoneth.playlist");updateRoute("playlist","",{playlist:""});}
    if(pending&&list?.id===pending){saving("");form(undefined);}
    if(pending&&error){saving("");form(undefined);}
  },[pending,list,error,loaded,id]);
  const [edit,form]=useState<{action:string;name:string;description:string;cover?:string;source?:List}>();
  const dialog=useRef<HTMLDialogElement>(null);
  const [failure,warn]=useState("");
  useEffect(()=>{if(edit&&!dialog.current?.open)dialog.current?.showModal();},[!!edit]);
  useEffect(()=>{if(list){last=list.id;updateRoute("playlist",last,{playlist:last});sessionStorage.setItem("resoneth.playlist",last);}},[list?.id]);
  const write=(action:string,data:object,source?:List,committed?:()=>void)=>run("playlist."+action,async()=>{
    warn("");
    try{
      const result=await api<{id:string}>(source?base+"/"+source.id+(action==="delete"?"":"/batch"):base,source?"PUT":"POST",
        source?{...data,revision:source.revision,action}:data);
      if(action==="create"||action==="copy"){
        saving(result.id);select(result.id);search("");selectPlaylist(result.id);
        sessionStorage.setItem("resoneth.playlist",result.id);
      }else{
        form(undefined);select(action==="delete"?"":result.id);
        if(action==="delete")sessionStorage.removeItem("resoneth.playlist");
      }
      committed?.();refresh();
    }catch(e){warn(String(e));}
  });
  const start=(action:string,source?:List)=>{
    warn("");form({source,action,name:(source?.name||"")+(action==="copy"?" – kopie":""),description:source?.description||""});
  };
  return <div className="studio s-shell playlist-shell">
    <aside aria-label="Moje playlisty">
      <button onClick={()=>start("create")}><Icon name="plus"/> Nový playlist</button>
      <input type="search" placeholder="Hledat playlist" aria-label="Hledat playlist" value={q} onChange={e=>search(e.target.value)}/>
      <button onClick={()=>favorites("liked")}><Icon name="like"/> Oblíbené</button>
      <button onClick={()=>favorites("disliked")}><Icon name="dislike"/> Nelíbí se</button>
      {lists.filter(l=>fold(l.name).includes(fold(q))).map(l=><button key={l.id} aria-current={list?.id===l.id?"page":undefined} disabled={busy||!!pending} onClick={()=>{warn("");select(l.id);}}>
        <span className="list-cover">{l.custom_cover?<img src={"/api/v1"+base+"/"+l.id+"/cover?v="+l.revision} alt=""/>:l.covers?l.covers.split(",").map((t,i)=><img key={i} loading="lazy" src={"/api/v1/tracks/"+t+"/artwork"} alt="" onError={e=>e.currentTarget.hidden=true}/>):<Icon name="rows"/>}</span>
        <span><span>{l.name}</span><small>{tracks(l.n)}</small></span></button>)}
    </aside>
    <div className="s-content">
      {(error||failure)&&!edit&&<p role="alert">{error||failure}</p>}
      <div className="s-tools s-head"><h1>{list?.name||"Playlisty"}</h1><button onClick={refresh}><Icon name="refresh"/> Obnovit</button></div>
      {list?<>{list.description&&<p>{list.description}</p>}
        <div className="s-tools">{queue(list)}
          <button disabled={busy} onClick={()=>start("details",list)}>Upravit</button>
          <button disabled={busy} onClick={()=>start("copy",list)}>Duplikovat</button>
          <button disabled={busy} onClick={async()=>{if(await confirmAction("Smazat playlist „"+list.name+"“?"))void write("delete",{},list);}}>Smazat</button>
        </div>
        <Contents key={list.id+":"+list.revision} list={list} busy={busy} save={(action,ids,committed)=>write(action,{ids},list,committed)}/>
      </>:<p>Vytvořte nebo vyberte playlist.</p>}
    </div>
    {edit&&<dialog ref={dialog} className="entity-dialog" aria-label="Playlist" onCancel={e=>{if(busy||pending)e.preventDefault();else form(undefined);}}>
      <form className="list-form" onSubmit={e=>{e.preventDefault();if(!pending)void write(edit.action,{name:edit.name,description:edit.description,cover:edit.cover},edit.source);}}>
        <h2>{edit.action==="copy"?"Kopie playlistu":edit.source?"Upravit playlist":"Nový playlist"}</h2>
        <label>Název<input required autoFocus maxLength={100} value={edit.name} onChange={e=>form({...edit,name:e.target.value})}/></label>
        <label>Popis<input maxLength={500} value={edit.description} onChange={e=>form({...edit,description:e.target.value})}/></label>
        <label>Vlastní obal · do 4 MiB<input type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
          const file=e.target.files?.[0];if(!file)return;
          if(file.size>4194304){warn("Obal je větší než 4 MiB.");e.target.value="";return;}
          const reader=new FileReader();
          reader.onload=()=>{warn("");form(old=>old&&old.source===edit.source?{...old,cover:String(reader.result).split(",")[1]}:old);};
          reader.onerror=()=>warn("Soubor nelze načíst.");reader.readAsDataURL(file);
        }}/></label>
        {(edit.cover||edit.source?.custom_cover===1&&edit.cover!=="" )&&<>
          <img alt="Náhled obalu" style={{width:96,height:96,objectFit:"cover"}} src={edit.cover?"data:image/jpeg;base64,"+edit.cover:"/api/v1"+base+"/"+edit.source?.id+"/cover"}/>
          <button type="button" onClick={()=>form({...edit,cover:""})}>Použít mozaiku</button></>}
        {failure&&<p role="alert">{failure}</p>}
        <div className="s-tools"><button disabled={busy||!!pending||!edit.name.trim()}>{pending||busy?"Ukládám playlist…":"Uložit"}</button><button type="button" disabled={busy||!!pending} onClick={()=>form(undefined)}>Zrušit</button></div>
      </form></dialog>}
  </div>;
}

function Contents({list,busy,save}:{list:List;busy:boolean;save:(action:string,ids:string[],committed?:()=>void)=>void}){
  const [rows,set]=useState<Item[]>([]),[error,warn]=useState(""),[retry,reload]=useState(0);
  const [picked,pick]=useState<string[]>([]),[sorted,sort]=useState(false),[changed,dirty]=useState(false);
  const [limit,more]=useState(100);
  useEffect(()=>{
    let live=true;
    async function read(){
      const items:Item[]=[];
      while(live&&items.length<list.n){
        const r=await api<{items:Item[];revision:number}>(base+"/"+list.id+"?limit=100&offset="+items.length);
        if(!live)return;
        if(r.revision!==list.revision||!r.items.length)throw Error("Playlist se změnil. Obnovte seznam.");
        items.push(...r.items);set(items.slice());
      }
    }
    set([]);warn("");void read().catch(e=>{if(live)warn(String(e));});
    return ()=>{live=false;};
  },[retry,list.id,list.revision,list.n]);
  useEffect(()=>{
    if(!changed)return;
    const block=(e:Event)=>{
      if(!window.confirm("Zahodit neuložené pořadí skladeb?")){e.preventDefault();e.stopPropagation();}
    };
    const leave=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=true;};
    const protect=(e:MouseEvent)=>{if((e.target as Element).closest(".top a,.global-find,.playlist-shell aside button"))block(e);};
    window.addEventListener("resoneth-leave",block);
    window.addEventListener("beforeunload",leave);
    document.addEventListener("click",protect,true);
    return()=>{window.removeEventListener("resoneth-leave",block);window.removeEventListener("beforeunload",leave);document.removeEventListener("click",protect,true);};
  },[changed]);
  const locked=busy||rows.length!==list.n;
  function move(id:string,to:number){
    const from=rows.findIndex(r=>r.item_id===id);
    if(locked||sorted||from<0||from===to||to<0||to>=rows.length)return;
    const next=rows.slice();next.splice(to,0,...next.splice(from,1));set(next);dirty(true);
  }
  const visible=sorted?rows.slice().sort((a,b)=>a.name.localeCompare(b.name,"cs",{sensitivity:"base"})):rows;
  return <>
    <div className="s-tools">
      <button disabled={locked||changed} aria-pressed={sorted} onClick={()=>sort(!sorted)}>{sorted?"Původní pořadí":"Dočasně A–Z"}</button>
      <button disabled={locked||!changed} onClick={()=>save("order",rows.map(r=>r.item_id),()=>dirty(false))}>Uložit pořadí</button>
      {changed&&<button disabled={busy} onClick={()=>{dirty(false);reload(n=>n+1);}}>Vrátit pořadí</button>}
      <button disabled={locked||changed||!picked.length} onClick={()=>save("remove",picked)}>Odebrat výběr ({picked.length})</button>
    </div>
    {error?<p role="alert">{error}</p>:locked&&!busy?<p role="status">Načítám {rows.length} / {list.n}</p>:!rows.length&&<p>Žádné položky.</p>}
    <div className="data-wrap playlist-rows"><table className="data-grid"><thead><tr><th>#</th><th>Skladba</th><th>Interpret</th><th>Album</th><th>Délka</th><th>Posun</th></tr></thead>
      <tbody>{visible.slice(0,limit).map((r,i)=><tr key={r.item_id} draggable={!locked&&!sorted}
        onDragStart={e=>e.dataTransfer.setData("application/x-resoneth-item",r.item_id)}
        onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();move(e.dataTransfer.getData("application/x-resoneth-item"),i);}}>
        <td><input aria-label={"Vybrat "+r.name} type="checkbox" checked={picked.includes(r.item_id)} onChange={e=>pick(e.target.checked?[...picked,r.item_id]:picked.filter(k=>k!==r.item_id))}/> {i+1}</td>
        <td>{r.name}{r.since&&" · Nedostupné"}</td><td>{r.artist}</td><td>{r.album}</td><td>{clock(r.duration)}</td>
        <td>{(["up","down"] as const).map((dir,k)=><button key={dir} aria-label={k?"Dolů":"Nahoru"} disabled={locked||sorted||(k?i===rows.length-1:i===0)} onClick={()=>move(r.item_id,i+(k?1:-1))}><Icon name={dir}/></button>)}</td>
      </tr>)}</tbody></table>
      {rows.length>limit&&<button onClick={()=>more(limit+100)}>Další skladby</button>}
    </div>
  </>;
}
