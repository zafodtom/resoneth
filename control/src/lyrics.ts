export function timedLines(text:string){
  const offset=Number(text.match(/\[offset:([+-]?\d+)\]/i)?.[1]||0)/1000;
  return text.split(/\r?\n/).flatMap(line=>{
    const stamp=/\[(\d{1,4}):([0-5]\d(?:\.\d{1,3})?)\]/g;
    return Array.from(line.matchAll(stamp),m=>({time:Number(m[1])*60+Number(m[2])-offset,text:line.replace(stamp,"").trim()}));
  }).sort((a,b)=>a.time-b.time);
}
