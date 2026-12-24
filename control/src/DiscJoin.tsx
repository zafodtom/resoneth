import {useState} from "react";
import {api} from "./api";

type Edition={id:string;folder:string;edition?:string;year?:string;title:string;n:number;first_disc:number;last_disc:number};
type Preview={token:string;source:Edition;target:Edition;disc:number;conflicts:{name:string;source:string;target:string}[]};
function label(e:Edition){
  return [e.title,e.edition,e.year,e.folder,(e.first_disc||"—")+"–"+(e.last_disc||"—")+" CD",e.n+" skl.",e.id.slice(0,8)].filter(Boolean).join(" · ");
}
export function DiscJoin({target,allow,done}:{target:string;allow:()=>boolean;done:(backup:string)=>void}){
  const [rows,setRows]=useState<Edition[]>([]),[source,select]=useState(""),[disc,number]=useState(2);
  const [preview,set]=useState<Preview>(),[choices,choose]=useState<Record<string,string>>({});
  const [busy,wait]=useState(false),[error,say]=useState("");
  const endpoint="/manage/discs/"+encodeURIComponent(target);
  function reset(){set(undefined);choose({});say("");}
  async function load(){
    reset();wait(true);
    try{
      const data=await api<Edition[]>(endpoint);
      setRows(data);select("");
      number(Math.max(1,data.find(r=>r.id===target)?.last_disc||0)+1);
    }catch(e){say(String(e));}finally{wait(false);}
  }
  async function submit(){
    if(!allow())return;
    wait(true);say("");
    try{
      if(!preview)set(await api<Preview>(endpoint,"POST",{source,disc}));
      else{
        const result=await api<{backup:string}>(endpoint,"POST",{source,disc,confirm:preview.token,choices});
        reset();setRows([]);select("");done(result.backup);
      }
    }catch(e){reset();say(String(e));}finally{wait(false);}
  }
  const dest=rows.find(r=>r.id===target);
  return <details className="disc-join" onToggle={e=>{if(e.currentTarget.open&&!busy)void load();}}>
    <summary>Připojit další CD k tomuto vydání</summary>
    {dest&&<p>Cílové vydání · {label(dest)}</p>}
    {dest&&rows.length===1&&<p>Žádné další vydání tohoto alba.</p>}
    {dest&&rows.length>1&&<>
      <label>Připojit celé vydání<select disabled={busy} value={source} onChange={e=>{reset();select(e.target.value);}}>
        <option value="">Vyberte jedno CD</option>
        {rows.filter(r=>r.id!==target).map(r=><option key={r.id} disabled={r.first_disc!==r.last_disc} value={r.id}>{label(r)}</option>)}
      </select></label>
      <label>Nové číslo disku<input type="number" disabled={busy} min={1} max={9999} value={disc||""} onChange={e=>{reset();number(Number(e.target.value));}}/></label>
      {preview&&<>
        <p>{label(preview.source)} → CD {preview.disc} · {preview.source.n+preview.target.n} skladeb celkem</p>
        {preview.target.first_disc===0&&<p>Skladby bez čísla disku v cílovém vydání dostanou číslo 1.</p>}
        <p>Zdrojové vydání se sloučí s cílovým. Skladby převezmou číslo disku a název cílového alba. Údaje bez konfliktu se přenesou. Core před zápisem zálohuje databázi. Hudební soubory se nezmění.</p>
        {preview.conflicts.map(f=><fieldset key={f.name}><legend>{f.name}</legend>
          {(["target","source"] as const).map(side=><label key={side}>
            <input type="radio" name={f.name} disabled={busy} checked={choices[f.name]===side} onChange={()=>choose({...choices,[f.name]:side})}/>
            {side==="target"?"Cílové":"Připojované"} · {f[side]}
          </label>)}
        </fieldset>)}
      </>}
      <button title={preview?"Zálohovat a sloučit CD":"Náhled sloučení"} disabled={busy||!source||!Number.isInteger(disc)||disc<1||disc>9999||!!preview?.conflicts.some(f=>!choices[f.name])} onClick={()=>void submit()}>
        {preview?"Zálohovat a sloučit CD":"Náhled sloučení"}</button>
      {preview&&<button disabled={busy} onClick={reset}>Zrušit</button>}
    </>}
    {error&&<p role="alert">{error}</p>}
  </details>;
}
