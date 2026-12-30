import {decimal} from "./format";

const fields=[
 ["bits","Bitová hloubka",[1,8,16,20,24,32].map(n=>[String(n),n+" bit"])],
 ["rate","Vzorkovací frekvence",[22050,32000,44100,48000,88200,96000,176400,192000,352800,384000,2822400,5644800,11289600,22579200].map(n=>[String(n),decimal(n/1000,3)+" kHz"])],
 ["dr","Dynamický rozsah",Array.from({length:31},(_,n)=>[String(n),"DR "+n])],
] as const;
export type Technical={bits?:string;rate?:string;dr?:string};
export function TechnicalFilters({values,change}:{values:Technical;change:(field:keyof Technical,value:string)=>void}){
 return <>{fields.map(([field,label,choices])=><select key={field} className="catalog-technical" aria-label={label} value={values[field]||""} onChange={e=>change(field,e.target.value)}>
  <option value="">{field==="bits"?"Bit":field==="rate"?"kHz":"DR"}</option>
  {values[field]&&!choices.some(([id])=>id===values[field])&&<option value={values[field]}>{values[field]}</option>}
  {choices.map(([id,text])=><option key={id} value={id}>{text}</option>)}
 </select>)}</>;
}

export function FormatFilter({formats,value,change,loading=false,error=false}:{formats?:{codec:string}[];value:string;change:(v:string)=>void;loading?:boolean;error?:boolean}){
 const options=[...new Set([...(formats||[]).map(f=>f.codec).filter(Boolean),value].filter(Boolean))];
 return <select aria-label="Formát" value={value} disabled={!options.length} onChange={e=>change(e.target.value)}>
  <option value="">{loading?"Načítám…":error?"Nedostupné":options.length?"Formáty":"Bez formátů"}</option>
  {options.map(codec=><option key={codec}>{codec}</option>)}
 </select>;
}
