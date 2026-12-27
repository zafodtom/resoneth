export function countLabel(n:number,one:string,few:string,many:string){
  return n+" "+(n===1?one:n>=2&&n<=4?few:many);
}
export function displayError(e:unknown){return e instanceof Error?e.message:String(e);}
export function providerText(value?:string|null){
  const text=(value??"").trim();
  if(!text||/^(none|null|undefined)$/i.test(text))return "";
  if(/^\[\s*['"].*['"]\s*\]$/.test(text))return text.slice(1,-1).split(/,\s*/).map(v=>v.trim().replace(/^['"]|['"]$/g,"")).filter(Boolean).join(" · ");
  return text;
}
