import {confirmAction} from "./confirm";
import React,{useEffect,useState} from "react";
import {api} from "./api";
import {Icon} from "./Icon";
import {usePolling} from "./ui";

export type Node={main:string;sub:string;n:number;managed:number};
export type Genre=Node&{alias:string;assigned:number};
export const title=(g:Node)=>[g.main,g.sub].filter(Boolean).join(" / ");
const tree=()=>api<Node[]>("/studio/genre-tree");
type Props={library:boolean;
  genres:Genre[];refresh:number;busy:boolean;open:(g:Node)=>void;
  queue:(g:Node)=>React.ReactNode;
  save:(name:string,fn:()=>Promise<unknown>,note?:string)=>Promise<void>;
};

export function Genres({library,genres,refresh,busy,open,queue,save}:Props){
  const [tab,setTab]=useState("Procházet");
  const [query,search]=useState("");
  const [only,setOnly]=useState(false);
  const [sort,order]=useState("name");
  const [chosen,select]=useState<string[]>([]);
  const [main,setMain]=useState("");
  const [sub,setSub]=useState("");
  const [preview,count]=useState<number|null>(null);
  const [error,warn]=useState("");
  const {value:nodes,error:treeError}=usePolling(tree,60000,[],refresh);
  const [counts,summary]=useState<{mapped:number;pending:number}>();
  useEffect(()=>{if(!library)api<{mapped:number;pending:number}>("/studio/genre-summary").then(summary).catch(e=>warn(String(e)));},[refresh,library]);
  const mapping=tab==="Přiřadit žánry";
  const structure=tab==="Struktura";
  const matches=(value:string)=>value.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase());
  const rows=genres.filter(g=>(!only||!g.assigned)&&matches(g.alias+" "+title(g)))
    .sort((a,b)=>sort==="count"?b.n-a.n:a.alias.localeCompare(b.alias,"cs"));
  const mains=nodes.filter(n=>!n.sub&&(!mapping||n.managed));
  const subs=nodes.filter(n=>n.main===main&&n.sub&&n.managed);
  useEffect(()=>{
    count(null);warn("");
    if(!chosen.length)return;
    let valid=true;
    const id=setTimeout(()=>api<{n:number}>("/studio/genres/preview","POST",{aliases:chosen})
      .then(r=>{if(valid)count(r.n);}).catch(e=>{if(valid)warn(String(e));}),160);
    return ()=>{valid=false;clearTimeout(id);};
  },[chosen,refresh]);
  const apply=async(reset:boolean)=>{
    if(!await confirmAction((reset?"Obnovit podle tagů":"Přiřadit "+[main,sub].filter(Boolean).join(" / "))+" · "+preview+" skladeb?\n"+chosen.join(", ")))return;
    return save("genre.map",async()=>{
    await api("/studio/genres/batch","PUT",{aliases:chosen,main,sub,reset});
    select([]);
  },reset?"Obnoveno podle tagů":"Přiřazení uloženo");};
  return <>
    <div className="s-tools">{!library&&["Procházet","Struktura","Přiřadit žánry"].map(t=>
      <button key={t} aria-pressed={tab===t} onClick={()=>{setTab(t);search("");setSub("");setMain("");}}>{t}</button>)}
      <input type="search" placeholder="Hledat žánr" value={query} onChange={e=>search(e.target.value)}/>
    </div>
    {(treeError||error)&&<p role="alert">{treeError||error}</p>}
    {structure&&<form className="panel studio-panel" onSubmit={e=>{
      e.preventDefault();
      void save("genre.create",async()=>{await api("/studio/genre-tree","POST",{main,sub});setSub("");},"Žánr uložen");
    }}>
      <p>Vytvořte hlavní žánr, třeba Rock. Pro přidání podžánru vyberte Rock a doplňte například Art Rock.</p>
      <div className="s-tools">
        <input required list="main-names" placeholder="Hlavní žánr" maxLength={100} value={main} onChange={e=>setMain(e.target.value)}/>
        <datalist id="main-names">{mains.map(g=><option key={g.main} value={g.main}/>)}</datalist>
        <input placeholder="Podžánr (volitelný)" maxLength={100} value={sub} onChange={e=>setSub(e.target.value)}/>
        <button disabled={busy||!main.trim()}><Icon name="plus"/> Uložit žánr</button>
      </div>
    </form>}
    {mapping&&counts&&<p>Přiřazeno {genres.filter(g=>g.assigned).length} z {genres.length} označení · {counts.mapped} skladeb s přiřazením · {counts.pending} s nepřiřazeným žánrem</p>}
    {mapping?<><p>Zaškrtněte původní názvy z tagů a zvolte společný žánr. Nové cíle přidáte ve Struktuře. Soubory zůstanou beze změny.</p>
      <div className="s-tools">
        <label><input type="checkbox" checked={only} onChange={e=>setOnly(e.target.checked)}/> Jen nepřiřazené</label>
        <select aria-label="Řazení žánrů" value={sort} onChange={e=>order(e.target.value)}><option value="name">Název</option><option value="count">Počet skladeb</option></select>
        <button disabled={!rows.length||rows.length>900} onClick={()=>select(rows.map(g=>g.alias))}>Vybrat zobrazené ({rows.length})</button>
        <button onClick={()=>select([])}>Zrušit výběr</button>
      </div>
      <div className="s-tools s-map">
        <b>Vybráno {chosen.length} · skladeb {chosen.length?preview??"…":0}</b>
        <select aria-label="Hlavní žánr" value={main} onChange={e=>{setMain(e.target.value);setSub("");}}>
          <option value="">Vyberte hlavní žánr</option>{mains.map(n=><option key={n.main}>{n.main}</option>)}</select>
        <select aria-label="Podžánr" value={sub} disabled={!subs.length} onChange={e=>setSub(e.target.value)}>
          <option value="">Bez podžánru</option>{subs.map(n=><option key={n.sub}>{n.sub}</option>)}</select>
        <button className="primary" disabled={busy||!main||!preview} onClick={()=>apply(false)}>Přiřadit</button>
        <button disabled={busy||!preview} onClick={()=>apply(true)}>Obnovit podle tagů</button>
      </div>
      <div className="s-table"><table><thead><tr><th>Původní žánr</th><th>Skladby</th><th>Aktuální přiřazení</th></tr></thead>
        <tbody>{rows.map(g=><tr key={g.alias}><td><label><input type="checkbox" checked={chosen.includes(g.alias)}
          disabled={busy||(!chosen.includes(g.alias)&&chosen.length>=900)}
          onChange={e=>select(e.target.checked?[...chosen,g.alias]:chosen.filter(a=>a!==g.alias))}/> {g.alias}</label></td>
          <td>{g.n}</td><td>{g.assigned?title(g):"Nepřiřazeno"}</td></tr>)}</tbody></table></div>
    </>:<>
      {structure?<div>{mains.filter(n=>matches(n.main)||nodes.some(x=>x.main===n.main&&matches(title(x)))).map(n=>
        <details key={n.main} className="genre-branch"><summary>{n.main} · {n.n} {n.managed?"":" · původní tag"}</summary>
          <div className="s-tools"><button onClick={()=>{setMain(n.main);setSub("");}}>Přidat podžánr</button>
          {!n.managed&&<button disabled={busy} onClick={()=>void save("genre.create",()=>api("/studio/genre-tree","POST",{main:n.main,sub:""}))}>Přidat mezi spravované</button>}
          <button disabled={busy} onClick={async()=>{
            const target=prompt("Nový název nebo existující cílový žánr",n.main)?.trim();
            if(target&&target!==n.main&&await confirmAction("Přesunout všechny vazby a podžánry z "+n.main+" do "+target+"? ("+n.n+" skladeb)"))
              void save("genre.merge",()=>api("/manage/genres","POST",{main:n.main,target}));
          }}>Přejmenovat nebo sloučit</button></div>
          {nodes.filter(x=>x.main===n.main&&x.sub).map(x=><p key={x.sub}>{x.sub} · {x.n}</p>)}</details>)}</div>:<>
      {!library&&<p>Žánry vycházejí z tagů. Podobné názvy můžete sjednotit v části Přiřadit žánry.</p>}
      <div className="s-tree">{nodes.filter(n=>(structure||n.n)&&matches(title(n))).map(n=>
        <div className="s-tools" key={JSON.stringify([n.main,n.sub])}>
          <button className={n.sub?"sub":""} disabled={!n.n} onClick={()=>open(n)}>{n.sub?"↳ "+title(n):n.main} · {n.n}</button>
          {n.n>0&&queue(n)}
        </div>)}</div></>}
    </>}
  </>;
}
