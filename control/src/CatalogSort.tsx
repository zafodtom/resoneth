type Props={field:string;label:string;sort:string;desc:boolean;change:(sort:string,desc:boolean)=>void};

// The page owner invalidates its cursor and selection when the sort changes.
export function CatalogSort({field,label,sort,desc,change}:Props){
  const active=field===sort;
  return <button type="button" className="s-sort-head" onClick={()=>change(field,active&&!desc)}>
    {label}{active?(desc?" ↓":" ↑"):""}
  </button>;
}
