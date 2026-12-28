// Store view state only. Forms, provider payloads and transport commands never enter history.
export function readView<T>(key:string,fallback:T):T{
  try{return JSON.parse(sessionStorage.getItem("resoneth.view."+key)??"null")??fallback;}catch{return fallback;}
}
export function saveView(key:string,value:unknown){
  try{sessionStorage.setItem("resoneth.view."+key,JSON.stringify(value));}catch{/* storage disabled */}
}
export function updateRoute(key:string,value:unknown,params:Record<string,string>={}){
  const url=new URL(location.href);
  for(const [name,v] of Object.entries(params)){
    if(v)url.searchParams.set(name,v);else url.searchParams.delete(name);
  }
  history.replaceState({...history.state,[key]:value},"",url);
}
let index:number=history.state?.index??0;
let returning=false;
export function pushView(url:string|URL=location.href){
  history.pushState({index:++index},"",url);
}
export function canPop(){
  const target=history.state?.index??0;
  if(returning){returning=false;return false;}
  if(!window.dispatchEvent(new Event("resoneth-leave",{cancelable:true}))){
    if(index!==target){returning=true;history.go(index-target);}
    return false;
  }
  index=target;
  return true;
}
