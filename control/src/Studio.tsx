import React,{useCallback,useEffect,useRef,useState} from "react";
import {api,clock,endpoint,record,type Player,type Queue,type Job,type Track} from "./api";
import {Pager,usePolling,type Action} from "./ui";
import {Devices} from "./Devices";
import {Icon} from "./Icon";
import "./studio.css";

const sections = {home:"Přehled",artists:"Interpreti",albums:"Alba",releases:"Vydání",tracks:"Skladby",
  genres:"Žánry",history:"Historie",playlists:"Playlisty",jobs:"Indexace",devices:"Zařízení"};
type Section=keyof typeof sections;
type Overview={tracks:number;artists:number;albums:number;releases:number;seconds:number;dr:number;problems:number;
  missing:number;events:number;listened:number;favorites:number;full:boolean;listening:{name:string;reason:string;n:number;seconds:number}[];formats:{codec:string;n:number}[]};
type Genre={main:string;sub:string;alias:string;n:number};
type List={id:string;name:string;n:number;revision:number};
type Row={id:string;name:string;artist:string;album:string;duration:number;cover?:string;n?:number;editions?:number;
  folder?:string;year?:string;edition?:string;compilation?:number;soundtrack?:number;discs?:number;tag_conflict?:number;dr_conflict?:number;
  disc?:number;track?:number;dr?:string;album_dr?:string;codec?:string;preference?:number;since?:number;issues?:string;
  event_id?:string;ended?:number;player?:string;reason?:string;elapsed?:number;item_id?:string;position?:number};
type Detail=Track&{path:string;size:number;year:string;edition:string;raw_tags:Record<string,string>|null;genres:Genre[];
  issues:string;events:number;last:number;listened:number;since:number};
type Page={items:Row[];total:number;revision?:number};
type Props={selected?:Player;players:Player[];run:Action;busy:boolean};
type Location={section:Section;page:number;label?:string;params:Record<string,string>};
const initial=(section:Section,label?:string,params:Record<string,string>={}):Location=>({section,label,page:0,params});
const size=36;
const num=(n:number)=>n.toLocaleString("cs-CZ");
const date=(n:number)=>new Date(n*1000).toLocaleString("cs-CZ");
const dr=(v?:string|null)=>v?"DR "+v.replace(/^DR\s*/i,""):"—";
const reasons:Record<string,string>={completed:"Dohráno",skip:"Přeskočeno",stop:"Zastaveno",change:"Změna",unknown:"Neznámé"};
const states:Record<string,string>={running:"Probíhá",cancelling:"Zastavování",completed:"Dokončeno",partial:"Neúplné",
  failed:"Selhání",empty:"Prázdný zdroj",interrupted:"Přerušeno",cancelled:"Zrušeno"};
function cover(id:string){
  return <span className="s-cover"><Icon name="wave"/><img loading="lazy" alt="" src={"/api/v1/tracks/"+id+"/artwork"} onError={e=>e.currentTarget.hidden=true}/></span>;
}

export default function Studio(props:Props){
  const {selected,run,busy}=props;
  const [loc,setLoc]=useState(initial("home"));
  const [stack,setStack]=useState<Location[]>([]);
  const {section,page,params,label}=loc;
  const [refresh,tick]=useState(0);
  const update=()=>tick(n=>n+1);
  const [message,say]=useState("");
  const act=(name:string,fn:()=>Promise<unknown>,note="Uloženo")=>run(name,async()=>{
    say("");await fn();update();say(note);
  });
  const [detail,show]=useState<Detail|null>(null);
  const [tiles,setTiles]=useState(localStorage.getItem("studio.layout")!=="list");
  const [listId,choose]=useState("");
  const [newName,nameList]=useState("");
  const [genre,editGenre]=useState<Genre|null>(null);
  const [query,search]=useState("");
  const go=(next:Location,child=false)=>{
    record("studio."+next.section,"studio",selected?.id);
    setStack(child?[...stack,loc]:[]);setLoc(next);show(null);say("");search(next.params.q||"");
    window.scrollTo(0,0);
  };
  const filter=(field:string,value:string)=>{
    const next={...params};
    if(value)next[field]=value;else delete next[field];
    setLoc({...loc,params:next,page:0});
  };
  useEffect(()=>{
    if(query===(params.q||""))return;
    const timer=setTimeout(()=>filter("q",query),260);
    return ()=>clearTimeout(timer);
  },[query,loc]);
  const {value:info,error:infoError,accept:acceptInfo}=usePolling(useCallback(()=>api<Overview>("/studio/overview"),[]),30000,null,refresh);
  const {value:jobs,error:jobError}=usePolling(useCallback(()=>api<(Job&{started:number})[]>("/studio/jobs"),[]),section==="jobs"?2000:15000,[],refresh);
  const recent=jobs[0];
  const running=recent&&["running","cancelling"].includes(recent.state);
  const lastState=useRef(false);
  useEffect(()=>{if(lastState.current&&!running)update();lastState.current=!!running;},[running]);
  const {value:genres,error:genreError}=usePolling(useCallback(()=>api<Genre[]>("/studio/genres"),[]),60000,[],refresh);
  const {value:lists,error:listError}=usePolling(useCallback(()=>api<List[]>("/studio/playlists"),[]),30000,[],refresh);
  const list=lists.find(l=>l.id===listId);
  const playlist=section==="playlists";
  const history=section==="history";
  const grouped=["albums","releases","artists"].includes(section);
  const grid=tiles&&grouped;
  const sort=params.sort||(history?"recent":params.release?"disc":"name");
  const desc=params.desc??(history?"true":"false");
  const paging="limit="+size+"&offset="+page*size;
  const url=playlist?(list?"/studio/playlists/"+list.id+"?"+paging:""):
    grouped||history||section==="tracks"?"/studio/catalog?"+new URLSearchParams({...params,view:section,sort,desc})+"&"+paging:"";
  const [result,setResult]=useState<{url:string;data?:Page;error?:string}>({url:""});
  useEffect(()=>{
    if(!url)return;
    let valid=true;
    api<Page>(url).then(data=>{
      if(!valid)return;
      if(page&&data.total<=page*size)setLoc(l=>({...l,page:Math.max(0,Math.ceil(data.total/size)-1)}));
      else setResult({url,data});
    }).catch(e=>{if(valid)setResult({url,error:String(e)});});
    return ()=>{valid=false;};
  },[url,refresh]);
  const data=url===result.url?result.data:undefined;
  const error=infoError||jobError||genreError||listError||(url===result.url&&result.error);
  const changeList=(action:string,value="",target=list)=>{
    if(!target)return;
    const revision=playlist&&data?data.revision:target.revision;
    void act("playlist."+action,async()=>{
      await api("/studio/playlists/"+target.id,"PUT",{revision,action,value});
      if(action==="delete")choose("");
    },action==="append"?"Přidáno do playlistu "+target.name:"Playlist aktualizován");
  };
  const appendQueue=async(player:Player,ids:string[])=>{
    const path=endpoint(player.id)+"/queue";
    const q=await api<Queue>(path+"?limit=1");
    await api(path,"POST",{revision:q.revision,operation:"append",track_ids:ids});
  };
  const enqueue=(ids:string[])=>selected&&act("studio.enqueue",()=>appendQueue(selected,ids),"Přidáno do fronty · "+selected.name);
  const enqueueList=async()=>{
    if(!list||!selected||!data)return;
    await act("playlist.queue",async()=>{
      const ids:string[]=[];
      for(let offset=0;offset<data.total;offset+=100){
        const part=await api<Page>("/studio/playlists/"+list.id+"?limit=100&offset="+offset);
        if(part.revision!==data.revision)throw Error("Playlist se změnil. Obnovte seznam.");
        ids.push(...part.items.filter(t=>!t.since).map(t=>t.id));
      }
      if(!ids.length)throw Error("Žádné dostupné skladby");
      await appendQueue(selected,ids);
    },"Dostupné skladby přidány do fronty");
  };
  const open=(row:Row)=>{
    if(section==="artists")go(initial("albums",row.name,{artist:row.id}),true);
    else if(section==="albums")go(initial("releases",row.artist+" · "+row.name,{album:row.id}),true);
    else if(section==="releases")go(initial("tracks",row.name+" · "+row.folder,{release:row.id}),true);
    else void run("studio.detail",async()=>show(await api<Detail>("/studio/tracks/"+row.id)));
  };
  const listSelect=<select aria-label="Playlist" value={list?.id||""} onChange={e=>{choose(e.target.value);if(playlist)setLoc({...loc,page:0});}}>
    <option value="">Vybrat playlist</option>{lists.map(l=><option key={l.id} value={l.id}>{l.name} ({l.n})</option>)}</select>;
  const pager=data&&<Pager page={page} total={data.total} size={size} onChange={page=>{setLoc({...loc,page});window.scrollTo(0,0);}}/>;
  const sortOptions={name:"Název",artist:"Interpret",duration:"Délka",...(grouped?{count:"Počet skladeb"}:{disc:"Disk a číslo"}),...(history?{recent:"Datum"}:{})};
  const scan=<div className="s-tools"><button className="primary" disabled={busy||running}
    onClick={()=>act("library.scan",()=>api("/library/scan","POST"),"Indexace spuštěna")}>Spustit indexaci</button>
    {running&&<button disabled={busy||recent.state!=="running"} onClick={()=>act("library.cancel",()=>api("/studio/jobs/"+recent.id+"/cancel","POST"),"Zastavuji…")}>Zastavit</button>}
    {recent&&<small>{states[recent.state]} · {num(recent.scanned)} souborů · {recent.errors} chyb</small>}</div>;

  return <div className="studio s-shell">
    <aside aria-label="Sekce Studia">{(Object.keys(sections) as Section[]).map(k=><React.Fragment key={k}>
      {k==="artists"&&<small>Knihovna</small>}{k==="history"&&<small>Poslech</small>}{k==="jobs"&&<small>Správa</small>}
      <button aria-current={section===k?"page":undefined} onClick={()=>go(initial(k))}>{sections[k]}</button>
    </React.Fragment>)}</aside>
    <div className="s-content">
      <div className="s-tools s-head">{stack.length>0&&<button aria-label="Zpět" onClick={()=>{
        const prev=stack[stack.length-1];go(prev);setStack(stack.slice(0,-1));
      }}><Icon name="left"/></button>}
      <h1>{sections[section]}</h1><button onClick={update}>Obnovit</button></div>
      {label&&<h2>{label}</h2>}
      {error&&<p role="alert">{error}</p>}
      {message&&<p role="status">{message}</p>}
      {section==="home"&&info&&<>
        <div className="s-stats">{([
          ["Skladby",info.tracks,"tracks"],["Alba",info.albums,"albums"],["Vydání",info.releases,"releases"],["Interpreti",info.artists,"artists"],
          ["Oblíbené",info.favorites,"tracks","liked"],["Chybí DR",info.tracks-info.dr,"tracks","no_dr"],
          ["Kontrola tagů",info.problems,"tracks","issues"],["Nedostupné",info.missing,"tracks","missing"]
        ] as [string,number,Section,string?][]).map(([title,n,k,status])=>
          <button key={title} onClick={()=>go(initial(k,undefined,status?{status}:{}),true)}><strong>{num(n)}</strong>{title}</button>)}</div>
        <section className="panel studio-panel"><h2>{num(Math.round(info.seconds/3600))} hodin hudby</h2>
          <div className="s-tools">{info.formats.map(f=><button key={f.codec} onClick={()=>go(initial("tracks",undefined,{codec:f.codec}),true)}>{f.codec} · {num(f.n)}</button>)}</div>
          <p>Poslech · {num(info.events)} událostí · {num(Math.round(info.listened/60))} minut</p>
          <p>Zařízení online · {props.players.filter(p=>p.online).length} / {props.players.length}</p>
        </section>
        <section className="panel studio-panel"><h2>Poslední indexace</h2>{scan}</section>
      </>}
      {section==="devices"&&<Devices {...props}/>}
      {section==="jobs"&&<>
        <section className="panel studio-panel"><h2>Nastavení knihovny</h2>
          <label><input type="checkbox" checked={!!info?.full} disabled={!info||busy||running}
            onChange={e=>{
              if(!info)return;
              const full=e.target.checked;
              void act("library.settings",async()=>{
                acceptInfo({...info,full});
                try{await api("/studio/settings","PUT",{full});}
                catch(error){acceptInfo(info);throw error;}
              });
            }}/> Znovu číst tagy i u nezměněných souborů</label>
          <p className="muted">Hudba je pouze pro čtení. Úplná indexace doplní původní tagy u skladeb z verze 0.2.</p>{scan}
        </section>
        {jobs.map(j=><section className="panel s-job" key={j.id}><b>{states[j.state]}</b> · {date(j.started)}
          <small>{num(j.scanned)} zpracováno · {num(j.changed)} načteno · {j.errors} chyb</small></section>)}
      </>}
      {section==="genres"&&<>
        <p>Aliasy sjednocují žánry v katalogu. Původní tagy zůstávají v souborech.</p>
        {genre&&<form className="s-tools" onSubmit={e=>{e.preventDefault();void act("genre.map",async()=>{await api("/studio/genres","PUT",genre);editGenre(null);});}}>
          <b>{genre.alias}</b><input required maxLength={100} aria-label="Hlavní žánr" value={genre.main} onChange={e=>editGenre({...genre,main:e.target.value})}/>
          <input maxLength={100} aria-label="Podžánr" placeholder="Podžánr" value={genre.sub} onChange={e=>editGenre({...genre,sub:e.target.value})}/>
          <button disabled={busy}>Uložit</button><button type="button" onClick={()=>editGenre(null)}>Zrušit</button></form>}
        <div className="s-table"><table><thead><tr><th>Alias</th><th>Hlavní žánr / podžánr</th><th>Skladby</th><th/></tr></thead>
          <tbody>{genres.map(g=><tr key={g.alias}><td>{g.alias}</td><td><button onClick={()=>go(initial("tracks",undefined,{genre:g.sub||g.main}),true)}>{[g.main,g.sub].filter(Boolean).join(" / ")}</button></td><td>{g.n}</td>
            <td><button onClick={()=>{editGenre(g);window.scrollTo(0,0);}}>Upravit vazbu</button></td></tr>)}</tbody></table></div>
      </>}
      {playlist&&<>
        <form className="s-tools" onSubmit={e=>{e.preventDefault();void act("playlist.create",async()=>{
          const res=await api<{id:string}>("/studio/playlists","POST",{name:newName});choose(res.id);nameList("");setLoc(initial("playlists"));
        });}}><input required maxLength={100} placeholder="Nový playlist" aria-label="Nový playlist" value={newName} onChange={e=>nameList(e.target.value)}/><button disabled={busy}>Vytvořit</button></form>
        <div className="s-tools">{listSelect}{list&&<>
          <button disabled={busy||!selected||!data?.total} onClick={enqueueList}>Přidat do fronty</button>
          <button disabled={busy} onClick={()=>{const name=prompt("Název playlistu",list.name);if(name)changeList("rename",name);}}>Přejmenovat</button>
          <button disabled={busy} onClick={()=>{if(confirm("Smazat playlist „"+list.name+"“?"))changeList("delete");}}>Smazat playlist</button></>}</div>
        <small>Skladby přidáte z jejich detailu v katalogu.</small>
      </>}
      {history&&info&&<details><summary>Statistiky podle zařízení · {num(info.events)} událostí</summary>
        {info.listening.map((r,i)=><p key={i}>{r.name} · {reasons[r.reason]||r.reason} · {num(r.n)}× · {num(Math.round(r.seconds/60))} minut</p>)}
      </details>}
      {url&&!playlist&&<div className="s-tools">
        <input type="search" placeholder="Hledat v knihovně" aria-label="Hledat" maxLength={200} value={query} onChange={e=>search(e.target.value)}/>
        <select aria-label="Filtr" value={params.status||"all"} onChange={e=>filter("status",e.target.value)}>
          {Object.entries({all:"Vše",liked:"Oblíbené",disliked:"Nelíbí",available:"Dostupné",missing:"Nedostupné",issues:"Kontrola tagů",no_dr:"Bez DR"}).map(([v,n])=><option key={v} value={v}>{n}</option>)}
        </select>
        <select aria-label="Žánr" value={params.genre||""} onChange={e=>filter("genre",e.target.value)}>
          <option value="">Všechny žánry</option>{Array.from(new Set(genres.flatMap(g=>[g.main,g.sub]).filter(Boolean))).map(g=><option key={g}>{g}</option>)}
        </select>
        <select aria-label="Formát" value={params.codec||""} onChange={e=>filter("codec",e.target.value)}>
          <option value="">Formáty</option>{info?.formats.map(f=><option key={f.codec}>{f.codec}</option>)}
        </select>
        <select aria-label="Řadit podle" value={sort} onChange={e=>filter("sort",e.target.value)}>
          {Object.entries(sortOptions).map(([v,n])=><option key={v} value={v}>{n}</option>)}
        </select>
        <button aria-label="Otočit řazení" onClick={()=>filter("desc",desc==="true"?"false":"true")}>{desc==="true"?"↓":"↑"}</button>
        {grouped&&<button onClick={()=>{localStorage.setItem("studio.layout",tiles?"list":"tiles");setTiles(!tiles);}}>{tiles?"Seznam":"Dlaždice"}</button>}
      </div>}
      {url&&!data&&!error&&<p>Načítám…</p>}
      {data&&<>
        {pager}
        {!data.total?<p className="muted">Žádné položky.</p>:grid?<div className="s-tiles">
          {data.items.map(r=><button key={r.id} onClick={()=>open(r)}>
            {r.cover?cover(r.cover):<span className="s-initial">{r.name[0]}</span>}
            <b>{r.name}</b>{r.cover&&<small>{r.artist}</small>}<small>{summary(r)}</small>
          </button>)}
        </div>:<div className="s-table"><table>
          <thead><tr><th>{grouped?"Název":"Skladba"}</th><th>{grouped?"Obsah":history?"Poslech":"Album"}</th><th>Délka</th><th>{playlist?"Pořadí":grouped?"":"Formát / DR"}</th></tr></thead>
          <tbody>{data.items.map(r=><tr key={r.event_id||r.item_id||r.id}>
            <td><button className="s-title" onClick={()=>open(r)}>{r.track? (r.disc||1)+"."+r.track+" · ":""}{r.name}
              {r.preference===1?" ♥":r.preference===-1?" −":""}</button>
              {section!=="artists"&&<small>{r.artist}</small>}
              {!!r.since&&<em>Nedostupné</em>}{r.issues&&<em>Kontrola · {r.issues}</em>}</td>
            <td>{grouped?summary(r):history?<>{date(r.ended!)}<small>{r.player} · {reasons[r.reason!]||r.reason} · {clock(r.elapsed)}</small></>:r.album}</td>
            <td>{clock(r.duration)}</td>
            <td>{playlist?<div className="s-tools">{(["up","down","remove"] as const).map((action,i)=>
              <button key={action} aria-label={["Nahoru","Dolů","Odebrat"][i]} disabled={busy||(i===0&&!r.position)||(i===1&&r.position===data.total-1)}
                onClick={()=>changeList(action,r.item_id)}><Icon name={action==="remove"?"trash":action}/></button>)}</div>:
              !grouped&&<>{r.codec}<small>{dr(r.dr)}</small></>}</td>
          </tr>)}</tbody>
        </table></div>}
        {data.total>size&&pager}
      </>}
      {detail&&<section className="panel studio-panel s-detail" role="region" aria-label="Detail skladby">
        <div className="s-tools"><h2>{detail.title}</h2><button onClick={()=>show(null)}>Zavřít</button></div>
        <p>{detail.artist} · {detail.album} · {detail.year} {detail.edition}</p>
        <div className="s-tools">{[1,-1].map(value=><button key={value} disabled={busy} aria-pressed={detail.preference===value}
          onClick={()=>{const preference=detail.preference===value?0:value;void act("studio.rate",async()=>{
            await api("/tracks/"+detail.id+"/preference","PUT",{value:preference});show({...detail,preference});
          });}}>{value===1?"Líbí":"Nelíbí"}</button>)}
          <button disabled={busy||!selected||!!detail.since} onClick={()=>enqueue([detail.id])}>{detail.since?"Nedostupné":"Do fronty"}</button>
          {!playlist&&<>{listSelect}<button disabled={busy||!list} onClick={()=>changeList("append",detail.id)}>Přidat do playlistu</button></>}
        </div>
        <dl>{Object.entries({
          "Album interpret":detail.album_artist,"Disk / skladba":[detail.disc||"—",detail.track||"—"].join(" / "),
          "Žánr":detail.genres.map(g=>[g.main,g.sub].filter(Boolean).join(" / ")).join(", "),
          "Formát":[detail.codec,detail.sample_rate&&detail.sample_rate+" Hz",detail.bits&&detail.bits+" bit",detail.channels&&detail.channels+" kan."].filter(Boolean).join(" · "),
          "DR skladby / vydání (tag)":dr(detail.dr)+" / "+dr(detail.album_dr),
          "Délka":clock(detail.duration),"Soubor":detail.path,"Velikost":num(detail.size)+" B","Kontrola":detail.issues,
          "Poslech":detail.events+"× · "+clock(detail.listened),"Naposledy":detail.last&&date(detail.last)
        }).map(([k,v])=><React.Fragment key={k}><dt>{k}</dt><dd>{v||"—"}</dd></React.Fragment>)}</dl>
        <details><summary>Původní tagy</summary>{detail.raw_tags?<dl>{Object.entries(detail.raw_tags).map(([k,v])=>
          <React.Fragment key={k}><dt>{k}</dt><dd>{v||"—"}</dd></React.Fragment>)}</dl>:<p>Pro doplnění spusťte úplnou indexaci.</p>}</details>
      </section>}
    </div>
  </div>;
}

function summary(r:Row){
  return [r.folder,r.year,r.edition,r.n+" skl.",r.editions!>1&&r.editions+" vyd.",r.discs!>1&&r.discs+" disků",
    !!r.compilation&&"Kompilace",!!r.soundtrack&&"Soundtrack",!!r.tag_conflict&&"Rozpor roku nebo edice",r.dr_conflict?"Rozpor DR":r.album_dr&&dr(r.album_dr)].filter(Boolean).join(" · ");
}
