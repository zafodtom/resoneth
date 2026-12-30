import {TechnicalFilters,FormatFilter} from "./TechnicalFilters";
import type {Genre} from "./Genres";
import {SortControls,TrackHead,TrackCols,trackFields} from "./CatalogSort";
import {readView,saveView,updateRoute} from "./context";
import {tracks} from "./format";
import {confirmAction} from "./confirm";
import {useEffect,useRef,useState,type ReactNode} from "react";
import {api,clock} from "./api";
import {Icon} from "./Icon";
import type {Action} from "./ui";

export type List={system?:boolean;id:string;name:string;n:number;revision:number;description:string;custom_cover?:number;covers?:string};
type Item={id:string;item_id:string;artist:string;album:string;name:string;duration:number;codec?:string;dr?:string;bits?:number;sample_rate?:number;since?:number};
type Props={formats?:{codec:string}[];formatsError?:boolean;loaded:boolean;lists:List[];run:Action;busy:boolean;refresh:()=>void;error:string;queue:(list:List,order:Order)=>ReactNode;open:(id:string)=>void;rowActions:(row:Item)=>ReactNode};
type Order={values?:string[];playlist_sort:string;playlist_desc:boolean;playlist_query:string;playlist_codec:string;playlist_bits:number;playlist_rate:number;playlist_dr:string;playlist_genre:string;playlist_sub:string};
const orderMemory=new Map<string,Order>();
const initial:Order={playlist_sort:"name",playlist_desc:false,playlist_query:"",playlist_codec:"",playlist_bits:0,playlist_rate:0,playlist_dr:"",playlist_genre:"",playlist_sub:""};
const base="/studio/playlists";
const fold=(s:string)=>s.toLocaleLowerCase().normalize("NFD").replace(/\p{M}/gu,"");
let last=sessionStorage.getItem("resoneth.playlist")||"";
export function selectPlaylist(id:string){last=id;}
export function Playlists({formats,formatsError,loaded,lists,run,busy,refresh,error,queue,open,rowActions}:Props){
  const [id,select]=useState(()=>new URLSearchParams(location.search).get("playlist")||last),[q,search]=useState("");
  const [ratings,setRatings]=useState<List[]>([]),[order,sort]=useState(initial);
  useEffect(()=>{let active=true;void api<List[]>("/studio/rating-playlists").then(r=>{if(active)setRatings(r);}).catch(e=>{if(active)warn(String(e));});return()=>{active=false;};},[lists]);
  const all=[...ratings,...lists];
  const list=all.find(l=>l.id===id)||(!id?(lists[0]||ratings[0]):undefined);
  useEffect(()=>sort(orderMemory.get(list?.id||"")||readView("playlist.order."+list?.id,initial)),[list?.id]);
  const setOrder=(next:Order)=>{if(list){orderMemory.set(list.id,next);saveView("playlist.order."+list.id,next);}sort(next);};
  const [pending,saving]=useState("");
  useEffect(()=>{
    if(loaded&&!pending&&!error&&id&&!list&&ratings.length){select("");last="";sessionStorage.removeItem("resoneth.playlist");updateRoute("playlist","",{playlist:""});}
    if(pending&&list?.id===pending){saving("");form(undefined);}
    if(pending&&error){saving("");form(undefined);}
  },[pending,list,error,loaded,id]);
  const [edit,form]=useState<{action:string;name:string;description:string;cover?:string;source?:List;ids?:string[]}>();
  const dialog=useRef<HTMLDialogElement>(null);
  const [failure,warn]=useState("");
  useEffect(()=>{if(edit&&!dialog.current?.open)dialog.current?.showModal();},[!!edit]);
  useEffect(()=>{if(list){last=list.id;updateRoute("playlist",last,{playlist:last});sessionStorage.setItem("resoneth.playlist",last);}},[list?.id]);
  const write=(action:string,data:object,source?:List,committed?:()=>void)=>run("playlist."+action,async()=>{
    warn("");
    try{
      const result=await api<{id:string}>(source?base+"/"+source.id+(action==="delete"?"":"/batch"):base,source?"PUT":"POST",
        source?{...data,...(action==="copy"?{sort:order.playlist_sort,desc:order.playlist_desc,q:order.playlist_query,codec:order.playlist_codec,bits:order.playlist_bits,rate:order.playlist_rate,dr:order.playlist_dr,genre:order.playlist_genre,sub:order.playlist_sub}:{}),revision:source.revision,action}:data);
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
  const start=(action:string,source?:List,ids?:string[])=>{
    warn("");form({source,action,ids,name:(source?.name||"")+(action==="copy"?" – kopie":""),description:source?.description||""});
  };
  return <div className="studio s-shell playlist-shell">
    <aside aria-label="Moje playlisty">
      <button onClick={()=>start("create")}><Icon name="plus"/> Nový playlist</button>
      <input type="search" placeholder="Hledat playlist" aria-label="Hledat playlist" value={q} onChange={e=>search(e.target.value)}/>
      {all.filter(l=>fold(l.name).includes(fold(q))).map(l=><button key={l.id} aria-current={list?.id===l.id?"page":undefined} disabled={busy||!!pending} onClick={()=>{warn("");select(l.id);}}>
        <span className="list-cover">{l.system?<Icon name={l.id==="liked"?"like":"dislike"}/>:l.custom_cover?<img src={"/api/v1"+base+"/"+l.id+"/cover?v="+l.revision} alt=""/>:l.covers?l.covers.split(",").map((t,i)=><img key={i} loading="lazy" src={"/api/v1/tracks/"+t+"/artwork"} alt="" onError={e=>e.currentTarget.hidden=true}/>):<Icon name="rows"/>}</span>
        <span><span>{l.name}</span><small>{tracks(l.n)}</small></span></button>)}
    </aside>
    <div className="s-content">
      {(error||failure)&&!edit&&<p role="alert">{error||failure}</p>}
      <div className="s-tools s-head"><h1>{list?.name||"Playlisty"}</h1><button onClick={refresh}><Icon name="refresh"/> Obnovit</button></div>
      {list?<>{list.description&&<p>{list.description}</p>}
        <div className="s-tools">{queue(list,order)}
          {!list.system&&<button disabled={busy} onClick={()=>start("details",list)}>Upravit</button>}
          <button disabled={busy} onClick={()=>start("copy",list)}>Duplikovat</button>
          {!list.system&&<button disabled={busy} onClick={async()=>{if(await confirmAction("Smazat playlist „"+list.name+"“?"))void write("delete",{},list);}}>Smazat</button>}
        </div>
        <Contents formats={formats} formatsError={formatsError} rowActions={rowActions} queue={queue} open={open} order={order} sort={setOrder} copy={ids=>start("copy",list,ids)} key={list.id+":"+list.revision} list={list} busy={busy} save={(action,ids)=>void write(action,{ids},list)}/>
      </>:<p>Vytvořte nebo vyberte playlist.</p>}
    </div>
    {edit&&<dialog ref={dialog} className="entity-dialog" aria-label="Playlist" onCancel={e=>{if(busy||pending)e.preventDefault();else form(undefined);}}>
      <form className="list-form" onSubmit={e=>{e.preventDefault();if(!pending)void write(edit.action,{name:edit.name,description:edit.description,cover:edit.cover,ids:edit.ids},edit.source);}}>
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

function Contents({formats,formatsError,list,busy,save,open,order,sort,queue,rowActions,copy}:{formats?:{codec:string}[];formatsError?:boolean;copy:(ids:string[])=>void;rowActions:Props["rowActions"];queue:Props["queue"];list:List;busy:boolean;save:(action:string,ids:string[])=>void;open:Props["open"];order:Order;sort:(v:Order)=>void}){
 const [genres,setGenres]=useState<Genre[]>([]);
 useEffect(()=>{let live=true;void api<Genre[]>("/studio/genres").then(x=>{if(live)setGenres(x);}).catch(()=>{});return()=>{live=false;};},[]);
 const [rows,set]=useState<Item[]>([]),[error,warn]=useState(""),[total,count]=useState(0);
 const [picked,pick]=useState<string[]>([]),[offset,page]=useState(0),[loading,load]=useState(true);
 useEffect(()=>{page(0);set([]);pick([]);},[order]);
 useEffect(()=>{
  let live=true;load(true);warn("");
  const timer=setTimeout(async()=>{
   try{
    const query=new URLSearchParams({q:order.playlist_query,sort:order.playlist_sort,desc:String(order.playlist_desc),codec:order.playlist_codec,bits:String(order.playlist_bits),rate:String(order.playlist_rate),dr:order.playlist_dr,genre:order.playlist_genre,sub:order.playlist_sub,offset:String(offset),limit:"100"});
    const result=await api<{items:Item[];revision:number;total:number}>(base+"/"+list.id+"?"+query);
    if(!live)return;
    if(result.revision!==list.revision)throw Error("Playlist se změnil. Obnovte seznam.");
    set(old=>offset?[...old,...result.items]:result.items);count(result.total);
   }catch(e){if(live)warn(String(e));}finally{if(live)load(false);}
  },100);
  return()=>{live=false;clearTimeout(timer);};
 },[order,offset,list.id,list.revision]);
 const ordering={sort:order.playlist_sort,desc:order.playlist_desc,change:(playlist_sort:string,playlist_desc:boolean)=>sort({...order,playlist_sort,playlist_desc})};
 return <>
  <div className="s-tools catalog-controls"><input type="search" maxLength={200} aria-label="Hledat skladby" placeholder="Hledat skladby" value={order.playlist_query} onChange={e=>sort({...order,playlist_query:e.target.value})}/>

  <select aria-label="Žánr" value={order.playlist_genre} onChange={e=>sort({...order,playlist_genre:e.target.value,playlist_sub:""})}><option value="">Všechny žánry</option>{[...new Set(genres.map(g=>g.main).filter(Boolean))].map(g=><option key={g}>{g}</option>)}</select>
  {order.playlist_genre&&genres.some(g=>g.main===order.playlist_genre&&g.sub)&&<select aria-label="Podžánr" value={order.playlist_sub} onChange={e=>sort({...order,playlist_sub:e.target.value})}><option value="">Všechny podžánry</option>{[...new Set(genres.filter(g=>g.main===order.playlist_genre&&g.sub).map(g=>g.sub))].map(g=><option key={g}>{g}</option>)}</select>}
  <FormatFilter formats={formats} error={formatsError} loading={!formats&&!formatsError} value={order.playlist_codec} change={playlist_codec=>sort({...order,playlist_codec})}/>
  <TechnicalFilters values={{bits:order.playlist_bits?String(order.playlist_bits):"",rate:order.playlist_rate?String(order.playlist_rate):"",dr:order.playlist_dr}} change={(field,value)=>sort({...order,["playlist_"+field]:field==="dr"?value:Number(value)})}/>
  <button className="catalog-reset" disabled={!order.playlist_query&&!order.playlist_codec&&!order.playlist_bits&&!order.playlist_rate&&!order.playlist_dr&&!order.playlist_genre&&!order.playlist_sub} onClick={()=>sort({...initial,playlist_sort:order.playlist_sort,playlist_desc:order.playlist_desc})}>Zrušit filtry</button>
  <SortControls fields={trackFields} {...ordering}/>
  </div><div className="s-tools">
  {!!rows.length&&<button onClick={()=>pick(picked.length===rows.length?[]:rows.map(r=>r.item_id))}>{picked.length===rows.length?"Zrušit výběr":"Vybrat načtené"}</button>}
  {!!picked.length&&<div role="group" aria-label="Vybrané skladby">Výběr ({picked.length}) {queue({...list,n:picked.length,name:"Výběr"},{...order,values:picked})}<button disabled={busy} onClick={()=>copy(picked)}>Kopie výběru</button></div>}
  {!list.system&&<button disabled={busy||!picked.length} onClick={()=>save("remove",picked)}>Odebrat výběr ({picked.length})</button>}</div>
  {error?<p role="alert">{error}</p>:loading?<p role="status">Načítám skladby…</p>:!total&&<p>Žádné položky.</p>}
  <div className="data-wrap playlist-rows"><table className="data-grid"><TrackCols/><thead><tr><th aria-label="Výběr"/><TrackHead {...ordering}/><th>Fronta</th></tr></thead>
  <tbody>{rows.map(r=><tr key={r.item_id}><td><input type="checkbox" aria-label={"Vybrat "+r.name} checked={picked.includes(r.item_id)} onChange={e=>pick(e.target.checked?[...picked,r.item_id]:picked.filter(k=>k!==r.item_id))}/></td>
  <td><button className="s-title" onClick={()=>open(r.id)}>{r.name}{r.since&&" · Nedostupné"}</button></td><td>{r.artist}</td><td>{r.album}</td><td>{clock(r.duration)}</td><td>{r.codec||"—"}</td><td className="catalog-dr">{r.dr?"DR "+r.dr.replace(/^DR\s*/i,""):"—"}</td><td><div className="catalog-actions">{rowActions(r)}</div></td></tr>)}</tbody></table>
  {rows.length<total&&<button disabled={loading} onClick={()=>page(rows.length)}>Další skladby</button>}</div>
 </>;
}
