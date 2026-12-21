import type {Track} from "./api";
export type FollowSample={base:string;cursor:number;state?:string;unlocked:boolean;entry?:string};
export function followTarget(previous:FollowSample|null,current:FollowSample):number|null{
  const changedPlayer=!previous||previous.base!==current.base;
  if(current.unlocked&&(changedPlayer||!previous.unlocked))return 0;
  if(current.state==="play"&&(changedPlayer||previous.state!=="play"||previous.unlocked||previous.cursor!==current.cursor||previous.entry!==current.entry))return current.cursor;
  return null;
}
export function followIndex(position:number,offset:number,items:Pick<Track,"position">[],total:number,expanded:boolean):number|null{
  if(!total)return position===0?0:null;
  if(items[0]?.position!==offset||(expanded&&items.length!==total))return null;
  const index=items.findIndex(t=>t.position===position);
  return index<0?null:index;
}
