export function timedLines(text:string){
  const offset=Number(text.match(/\[offset:([+-]?\d+)\]/i)?.[1]||0)/1000;
  return text.split(/\r?\n/).flatMap(line=>{
    const stamp=/\[(\d{1,4}):([0-5]\d(?:\.\d{1,3})?)\]/g;
    return Array.from(line.matchAll(stamp),m=>({time:Number(m[1])*60+Number(m[2])-offset,text:line.replace(stamp,"").trim()}));
  }).sort((a,b)=>a.time-b.time);
}

// One explicit original line number per translated line. Zero means untimed.
export function translatedLines(text:string,map:string,original:ReturnType<typeof timedLines>){
  const timed=timedLines(text);
  if(timed.length||!map.trim())return timed;
  const rows=text.split(/\r?\n/),numbers=map.trim().split(/[,\s]+/).map(Number);
  if(numbers.length!==rows.length||numbers.some(n=>!Number.isInteger(n)||n<0||n>original.length))return [];
  return rows.map((text,i)=>({text,time:numbers[i]?original[numbers[i]-1].time:Infinity}));
}
export function activeLine(list:ReturnType<typeof timedLines>,time:number){
  let active=-1;
  for(let i=0;i<list.length;i++)
    if(list[i].time<=time&&(active<0||list[i].time>=list[active].time))active=i;
  return active;
}
