import {decimal} from "./format";

const fields=[
 ["bits","Bitová hloubka",[1,8,16,20,24,32].map(n=>[String(n),n+" bit"])],
 ["rate","Vzorkovací frekvence",[22050,32000,44100,48000,88200,96000,176400,192000,352800,384000,2822400,5644800,11289600,22579200].map(n=>[String(n),decimal(n/1000,3)+" kHz"])],
 ["dr","Dynamický rozsah",Array.from({length:31},(_,n)=>[String(n),"DR "+n])],
] as const;
export type Technical={bits?:string;rate?:string;dr?:string};
export function TechnicalFilters({values,change}:{values:Technical;change:(field:keyof Technical,value:string)=>void}){
 return <>{fields.map(([field,label,choices])=><select key={field} aria-label={label} value={values[field]||""} onChange={e=>change(field,e.target.value)}>
  <option value="">{label}</option>
  {values[field]&&!choices.some(([id])=>id===values[field])&&<option value={values[field]}>{values[field]}</option>}
  {choices.map(([id,text])=><option key={id} value={id}>{text}</option>)}
 </select>)}</>;
}
