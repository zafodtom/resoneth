export type Track = {id:string;title:string;artist:string;album:string;album_artist:string;genre:string;codec:string;duration:number|null;sample_rate:number|null;bits:number|null;channels:number|null;disc?:number;track?:number;dr?:string|null;album_dr?:string|null;dr_source?:string;album_dr_source?:string;preference?:number;entry_id?:string;position?:number;year?:string;edition?:string;path?:string};
export type Player = {touch?:boolean;created?:number;id:string;slug:string;name:string;online:boolean;state?:string;mpd?:string;storage?:string;audio?:string};
export type Now = {queue_unlocked?:boolean;online:boolean;state?:string;mpd?:string;storage?:string;audio?:string;error?:string;elapsed?:number;duration?:number;format?:Record<string,string>;track:Track|null;cursor:number;total:number;mode:string;revision?:number};
export type Queue = {revision:number;cursor:number;total:number;items:Track[];mode:string};
export type Job = {id:string;state:string;scanned:number;changed:number;errors:number;message:string;total?:number;ended?:number;elapsed:number};
// Share only concurrent reads. Writes invalidate reads both before and after the mutation.
const pending=new Map<string,Promise<unknown>>();
export function api<T>(path:string,method="GET",body:unknown={}):Promise<T>{
  if(method!=="GET"){
    pending.clear();
    return request<T>(path,method,body).finally(()=>pending.clear());
  }
  if(path.startsWith("/studio/album-tip"))return request<T>(path,method,body);
  const old=pending.get(path);
  if(old)return old as Promise<T>;
  const read:Promise<T>=request<T>(path,method,body).finally(()=>{if(pending.get(path)===read)pending.delete(path);});
  pending.set(path,read);
  return read;
}
async function request<T>(path:string,method="GET",body:unknown={}):Promise<T>{
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),method==="GET"?30000:90000);
  try{
  const response=await fetch("/api/v1"+path,{method,signal:controller.signal,headers:method==="GET"?{}:{"Content-Type":"application/json","X-Resoneth":"1"},...(method==="GET"?{}:{body:JSON.stringify(body)})});
  if(!response.ok){const data=await response.json().catch(()=>({})); throw new Error(typeof data.detail==="string"?data.detail:"HTTP "+response.status);}
  return await response.json();
  }catch(error){
    if(controller.signal.aborted||error instanceof Error&&/HTTP (504|408)/.test(error.message))
      throw Error("Časový limit vypršel. Výsledek není potvrzený. Obnovte stav nebo zopakujte náhled.");
    if(error instanceof TypeError)throw Error("Spojení se službou selhalo. Zkuste to znovu.");
    throw error;
  }finally{clearTimeout(timer);}
}
export const endpoint=(id:string)=>"/players/"+encodeURIComponent(id);
export function clock(seconds:number|null|undefined){if(seconds==null)return "—";const n=Math.max(0,Math.floor(seconds));return (n>=3600?Math.floor(n/3600)+":"+String(Math.floor(n/60)%60).padStart(2,"0"):Math.floor(n/60))+":"+String(n%60).padStart(2,"0");}
function id(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");}
const session=id();
export function record(action:string,screen:"playback"|"studio",playerId?:string){
  // No network or local identifier until opt-in. Events have fixed action names, no user text.
  if(localStorage.getItem("resoneth.analytics")!=="1")return;
  let client=localStorage.getItem("resoneth.client");if(!client){client=id();localStorage.setItem("resoneth.client",client);}
  void api("/analytics/events","POST",[{id:id(),timestamp:Date.now()/1000,client_id:client,session_id:session,player_id:playerId??null,action,screen,ui_version:"0.9.0-alpha.17"}]).catch(()=>{});
}
