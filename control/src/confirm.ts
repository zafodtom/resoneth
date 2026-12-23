export function confirmAction(message:string):Promise<boolean>{
  return new Promise(resolve=>{
    const dialog=document.createElement("dialog");
    dialog.className="action-confirm";
    dialog.setAttribute("aria-label","Potvrzení změny");
    const text=document.createElement("p");
    text.textContent=message;
    dialog.append(text);
    for(const [label,value] of [["Zrušit","cancel"],["Potvrdit","ok"]]){
      const button=document.createElement("button");
      button.textContent=label;
      button.onclick=()=>dialog.close(value);
      dialog.append(button);
    }
    dialog.onclose=()=>{dialog.remove();resolve(dialog.returnValue==="ok");};
    document.body.append(dialog);
    dialog.showModal();
  });
}
