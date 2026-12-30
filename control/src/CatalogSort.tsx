type Props={field:string;label:string;sort:string;desc:boolean;change:(sort:string,desc:boolean)=>void};

// The page owner invalidates its cursor and selection when the sort changes.
export function CatalogSort({field,label,sort,desc,change}:Props){
  const active=field===sort;
  return <button type="button" className="s-sort-head" onClick={()=>change(field,active&&!desc)}>
    {label}{active?(desc?" ↓":" ↑"):""}
  </button>;
}

export const trackFields={name:"Skladba",artist:"Interpret",album:"Album",duration:"Délka",codec:"Formát",dr:"DR"};
type Ordering=Omit<Props,"field"|"label">;
export function SortControls({fields,sort,desc,change}:Ordering&{fields:Record<string,string>}){
 return <div className="catalog-order">
  <select aria-label="Řadit podle" value={sort} onChange={e=>change(e.target.value,false)}>
   {Object.entries(fields).map(([v,n])=><option key={v} value={v}>{n}</option>)}
  </select>
  <button type="button" aria-label="Otočit řazení" title={desc?"Sestupně":"Vzestupně"} onClick={()=>change(sort,!desc)}>{desc?"↓":"↑"}</button>
 </div>
}
export function TrackHead(props:Ordering){
 return <>{Object.entries(trackFields).map(([field,label])=><th key={field} aria-sort={props.sort===field?(props.desc?"descending":"ascending"):undefined}>
  <CatalogSort field={field} label={label} {...props}/>
 </th>)}</>
}
export function TrackCols(){
 return <colgroup>{["36px","","","","76px","92px","64px","110px"].map((width,i)=><col key={i} style={{width}}/>)}</colgroup>
}
