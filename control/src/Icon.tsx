import React from "react";
const paths={
  users:<><circle cx="9" cy="7" r="3"/><path d="M2 21v-3a7 7 0 0 1 14 0v3M17 4a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 5v3"/></>,
  transfer:<path d="M3 7h17m-5-5 5 5-5 5M21 17H4m5 5-5-5 5-5"/> ,
  book:<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14M5 9h4m-4 4h4m6-4h4m-4 4h4"/> ,
  offline:<><circle cx="12" cy="12" r="9"/><path d="M5.5 18.5l13-13"/></>,
  edit:<path d="M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4"/>,
  tools:<path d="M14 3a6 6 0 0 0-5 8L2 18l4 4 7-7a6 6 0 0 0 8-7l-4 4-5-5 4-4z"/>,
  history:<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6m3-5v6l4 2"/>,
  system:<path d="M2 6h5m4 0h11M2 18h11m4 0h5M7 3h4v6H7zM13 15h4v6h-4z"/> ,
  grid:<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>,
  rows:<path d="M3 5h18M3 12h18M3 19h18"/>,
  refresh:<path d="M20 5v6h-6M4 19v-6h6M5 8a8 8 0 0 1 15 3M4 13a8 8 0 0 0 15 3"/>,
  play:<path d="m8 5 12 7-12 7z" fill="currentColor"/>,
  pause:<><path d="M9 5v14M15 5v14" strokeWidth="4"/></>,
  stop:<rect x="6" y="6" width="12" height="12" rx="1" fill="currentColor"/>,
  previous:<><path d="M5 5v14"/><path d="m19 5-12 7 12 7z" fill="currentColor"/></>,
  next:<><path d="M19 5v14"/><path d="m5 5 12 7-12 7z" fill="currentColor"/></>,
  shuffle:<path d="M3 5h2c5 0 9 14 14 14h2m-5-5 5 5-5 3M3 19h2c2 0 4-3 6-7m3-4c2-3 3-3 5-3h2m-5-3 5 3-5 5"/>,
  like:<path d="M7 10v10H3V10zm0 0 5-7c2 0 3 2 2 6h5c2 0 2 1 1 4l-2 7H7"/>,
  dislike:<path d="M7 14V4H3v10zm0 0 5 7c2 0 3-2 2-6h5c2 0 2-1 1-4l-2-7H7"/>,
  plus:<path d="M12 5v14M5 12h14"/>,
  close:<path d="m6 6 12 12M18 6 6 18"/>,
  left:<path d="m14 5-7 7 7 7"/>,
  right:<path d="m10 5 7 7-7 7"/>,
  up:<path d="m6 15 6-6 6 6"/>,
  down:<path d="m6 9 6 6 6-6"/>,
  trash:<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>,
  search:<><circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/></>,
  sample:<><rect x="1.5" y="3" width="21" height="18" rx="2" strokeDasharray="3 2"/><text x="12" y="15.5" textAnchor="middle" fontSize="10" fontWeight="bold" fill="currentColor" stroke="none">100</text></>,
  wave:<path d="M2 12h3l3-7 4 14 4-14 3 7h3"/>,
  check:<path d="m5 12 4 4L19 6"/>,
  save:<path d="M5 3h12l4 4v14H3V3h2zm2 0v7h10V3M7 21v-7h10v7"/>,
  list:<path d="M4 5h10M4 10h10M4 15h7M17 12v8m-4-4h8"/>,
};
export type IconName=keyof typeof paths;
export function Icon({name}:{name:IconName}){
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}
