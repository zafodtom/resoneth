export const decimal=(n?:number|null,digits=1)=>n==null||!Number.isFinite(n)?"—":n.toLocaleString("cs-CZ",{maximumFractionDigits:digits});
export function quantity(n:number|undefined,forms:[string,string,string]){
  return n==null?"—":decimal(n)+" "+forms[n===1?0:n>=2&&n<=4?1:2];
}
export const tracks=(n?:number)=>quantity(n,["skladba","skladby","skladeb"]);
export const albums=(n?:number)=>quantity(n,["album","alba","alb"]);
export const artists=(n?:number)=>quantity(n,["interpret","interpreti","interpretů"]);
export const filesCount=(n?:number)=>quantity(n,["soubor","soubory","souborů"]);
export const disks=(n?:number)=>n?quantity(n,["disk","disky","disků"]):"Disk neurčen";
export function albumTime(n?:number|null){
  if(n==null)return "—";
  const minutes=Math.floor(n/60);
  return minutes<1?decimal(n)+" s":[minutes>=60?Math.floor(minutes/60)+" h":"",minutes%60+" min"].filter(Boolean).join(" ");
}
const labels:Record<string,string>={duration:"Délka",genre:"Žánr",title:"Název",artist:"Interpret",track:"Číslo skladby",collision:"Kolize čísel",disc:"Disk",gap:"Mezera",album:"Album",cover:"Obal",duplicate:"Duplicita"};
export const reason=(key:string)=>key.split(",").map(k=>labels[k]||k).join(", ");
