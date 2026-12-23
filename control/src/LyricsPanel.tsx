import {useEffect,useMemo,useRef,useState} from "react";
import {api} from "./api";
import {progressAt} from "./audio";
import {timedLines,activeLine,translatedLines} from "./lyrics";

type Lyrics={lyrics?:{text:string;source:string};rows:{language:string;data:{lyrics?:string;translation?:string;line_map?:string}}[]};
type Props={track:string;elapsed:number;received:number;playing:boolean;duration:number;seek?:(n:number)=>void};

export function LyricsPanel({track,elapsed,received,playing,duration,seek}:Props){
  const url="/info/"+track+"/track";
  const [data,set]=useState<Lyrics>(),[error,say]=useState(""),[remote,show]=useState("");
  const [mode,choose]=useState("original"),[follow,resume]=useState(true),[busy,wait]=useState(false);
  const [time,tick]=useState(elapsed);
  const box=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    let alive=true;
    api<Lyrics>(url).then(r=>{if(alive)set(r);}).catch(e=>{if(alive)say(String(e));});
    return ()=>{alive=false;};
  },[url]);
  const originals=data?.rows.filter(r=>r.data.lyrics)||[];
  const [lang,change]=useState("");
  const original=originals.find(r=>r.language===lang)||originals[0];
  const text=original?.data.lyrics||data?.lyrics?.text||remote;
  const translation=data?.rows.find(r=>r.language==="cs")?.data.translation||"";
  const lines=useMemo(()=>timedLines(text),[text]);
  const mapping=data?.rows.find(r=>r.language==="cs")?.data.line_map||"";
  const cz=useMemo(()=>translatedLines(translation,lang&&lang!==originals[0]?.language?"":mapping,lines),[translation,mapping,lines,lang]);
  useEffect(()=>{
    const update=()=>tick(progressAt(elapsed,duration||Infinity,performance.now()-received,playing));
    update();
    if(playing&&(lines.length||cz.length)){
      const handle=setInterval(update,100);
      return ()=>clearInterval(handle);
    }
  },[elapsed,received,duration,playing,lines,cz]);
  const index=activeLine(lines,time),translated=activeLine(cz,time);
  useEffect(()=>{
    if(!follow)return;
    const el=box.current?.querySelector<HTMLElement>('[aria-current="true"]');
    if(el&&box.current)box.current.scrollTop=el.offsetTop-box.current.clientHeight*.38;
  },[index,translated,follow,mode,text]);
  function render(value:string,list:typeof lines,i:number){
    return list.length?list.map((line,n)=><button key={n} aria-current={n===i} disabled={!seek||!Number.isFinite(line.time)}
      onClick={()=>{resume(true);seek?.(Math.max(0,Math.min(duration,line.time)));}}>{line.text||" "}</button>)
      :<p style={{whiteSpace:"pre-wrap"}}>{value}</p>;
  }
  return <div className="lyrics-panel">
    <div className="lyrics-controls">
      {originals.length>1&&<select aria-label="Jazyk originálu" value={original.language} onChange={e=>change(e.target.value)}>
        {originals.map(x=><option key={x.language}>{x.language}</option>)}</select>}
      {translation&&<select aria-label="Zobrazení textu" value={mode} onChange={e=>choose(e.target.value)}>
        <option value="original">Originál</option><option value="cs">Čeština</option><option value="both">Obojí</option></select>}
      {!!(lines.length||cz.length)&&<button aria-pressed={follow} onClick={()=>resume(!follow)}>{follow?"Pozastavit sledování":"Zpět na aktuální řádek"}</button>}
      {!text&&data&&<><details><summary aria-label="Informace o LRCLIB">ⓘ LRCLIB</summary>
        Core odešle název skladby, interpreta, album a délku. Text zůstane jen v této záložce.</details>
        <button disabled={busy} onClick={async()=>{
          wait(true);say("");
          try{
            const r=await api<{text?:string;instrumental?:boolean}>(url+"/lyrics","POST");
            show(r.text||"");say(r.instrumental?"Instrumentální skladba.":r.text?"":"Text nenalezen.");
          }catch(e){say(String(e));}finally{wait(false);}
        }}>Vyhledat text v LRCLIB</button></>}
    </div>
    {error&&<p role="status">{error}</p>}
    <div className="rows lyrics-scroll" ref={box} tabIndex={0} onWheel={()=>resume(false)} onTouchMove={()=>resume(false)}
      onPointerDown={e=>{if(e.target===box.current)resume(false);}}
      onKeyDown={e=>{if(["ArrowUp","ArrowDown","PageDown","PageUp","Home","End"].includes(e.key))resume(false);}}>
      {mode!=="cs"&&<section>{render(text,lines,index)}</section>}
      {mode!=="original"&&<section>{render(translation,cz,translated)}</section>}
    </div>
  </div>;
}
