"use strict";
// Demonstration only: no network requests or real player commands.
const seek=document.getElementById("seek"), elapsed=document.getElementById("elapsed"), statusLabel=document.getElementById("status"), feedback=document.getElementById("feedback"), play=document.querySelector('[data-action="play"]');
let playing=false;
function setPlaying(value){playing=value;play.querySelectorAll("svg").forEach((icon,i)=>icon.toggleAttribute("hidden",i!==(value?1:0)));play.setAttribute("aria-label",value?"Pozastavit":"Přehrát");statusLabel.textContent=(value?"Přehrává se":"Pozastaveno")+" · ukázka";}
function showTime(){const n=Number(seek.value);elapsed.textContent=Math.floor(n/60)+":"+String(n%60).padStart(2,"0");}
seek.addEventListener("input",showTime);
document.querySelectorAll("button[data-action]").forEach(button=>button.addEventListener("click",()=>{
 const action=button.dataset.action;
 if(action==="play")setPlaying(!playing);
 else if(action==="stop"){setPlaying(false);statusLabel.textContent="Zastaveno · ukázka";seek.value=0;showTime();}
 else if(action==="prev"||action==="next"){seek.value=0;showTime();}
 else if(action==="shuffle"||action==="like"||action==="dislike"){
 const active=button.getAttribute("aria-pressed")!=="true";button.setAttribute("aria-pressed",String(active));
 if(active&&action!=="shuffle")document.querySelector('[data-action="'+(action==="like"?"dislike":"like")+'"]').setAttribute("aria-pressed","false");
 }
 feedback.textContent=action==="random"?"DEMO: fronta nebyla změněna":"DEMO: "+button.getAttribute("aria-label");
}));
