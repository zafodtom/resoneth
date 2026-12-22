import {useEffect,useState} from "react";
import {api} from "./api";
import {Article} from "./Article";

type Job={enrich?:boolean;automatic?:boolean;state:string;active:boolean;linked:number;review:number;skipped:number;error?:string;
  total:number;items:{id:string;track:string;title:string;artist:string}[]};

export function Discovery(){
  const [job,set]=useState<Job>(),[offset,page]=useState(0),[message,say]=useState(""),
    [revision,refresh]=useState(0),[busy,wait]=useState(false),[automatic,enable]=useState(false);
  useEffect(()=>{
    let live=true,timer=0;
    async function read(){
      try{
        const result=await api<Job>("/discovery?offset="+offset);
        if(!live)return;
        set(result);
        if(result.active)timer=window.setTimeout(read,2500);
      }catch(e){if(live)say(String(e));}
    }
    void read();
    return ()=>{live=false;clearTimeout(timer);};
  },[offset,revision]);
  async function change(action:string){
    wait(true);say("");
    try{await api("/discovery/"+action,"POST");refresh(x=>x+1);}
    catch(e){say(String(e));}finally{wait(false);}
  }
  return <section className="panel studio-panel">
    <h2>Identifikace vydání</h2>
    <p>Core odešle MusicBrainz názvy alb a interpretů u nepropojených vydání. Skladby porovná místně. Pozastavení dokončí rozpracované vydání.</p>
    {job&&<>
      <label><input type="checkbox" checked={automatic} disabled={job.active} onChange={e=>enable(e.target.checked)}/>
        V nové dávce automaticky propojit jednoznačné shody včetně interpreta, alba a skladeb</label>
      <p className="muted">Doplnění článků a obrázků použije už propojená ID pro Wikimedia a Cover Art Archive. Místní údaje zůstanou zachované.</p>
      <div className="s-tools">
        {job.active?<button disabled={busy} onClick={()=>change("pause")}>Pozastavit</button>:<>
          <button disabled={busy} onClick={()=>change(automatic?"start":"suggest")}>{automatic?"Spustit automatické propojení":"Vyhledat k potvrzení"}</button>
          <button disabled={busy} onClick={()=>change("enrich")}>Doplnit chybějící články a obrázky</button>
          {job.state==="paused"&&<button disabled={busy} onClick={()=>change("resume")}>Pokračovat v původním režimu</button>}</>}
        <button onClick={()=>refresh(x=>x+1)}>Obnovit seznam</button>
      </div>
      {job.state!=="idle"&&<p role="status">{job.state==="done"?"Dokončeno":job.state==="paused"?"Pozastaveno":"Probíhá"} · {job.enrich?"doplněno":job.automatic?"automaticky propojeno":"propojeno ručně v dávce"} {job.linked} · k revizi {job.review} · přeskočeno {job.skipped} {job.error}</p>}
      <h3>K ruční kontrole ({job.total})</h3>
      {job.items.map(item=><div key={item.id}><strong>{item.artist} · {item.title}</strong>
        <Article track={item.track} initialKind="release" edit/></div>)}
      <div className="s-tools">
        {offset>0&&<button onClick={()=>page(offset-10)}>Předchozí</button>}
        {offset+10<job.total&&<button onClick={()=>page(offset+10)}>Další</button>}
      </div>
    </>}
    {message&&<p role="alert">{message}</p>}
  </section>;
}
