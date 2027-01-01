/** Links to a cut-down chart. The token is shown once to its owner and then lives only in the link itself. */
import {accountRequests,hasId,object,ok} from "./accounts.ts";

export const shareDays=[1,7,30] as const;
export type Palace={id:string;name:string;branch:string;body:boolean;stars:{name:string;brightness:string|null}[]};
export type Shared={name:string|null;birth_date:string|null;palaces:Palace[]};
export type OpenShare=Shared&{expires_at:string};
export type ShareMade={id:string;token:string;expires_at:string};
export type ShareItem={id:string;profile_id:string;name:string;created_at:string;expires_at:string};
export type ShareChoice={profile_id:string;name:boolean;birth:boolean};

const token=/^[a-f0-9]{64}$/;
const maybe=(value:unknown)=>value===null || typeof value==="string";
function isPalace(value:unknown):value is Palace {
  return object(value) && typeof value.id==="string" && typeof value.name==="string" && typeof value.branch==="string" &&
    typeof value.body==="boolean" && Array.isArray(value.stars) &&
    value.stars.every(star=>object(star) && typeof star.name==="string" && maybe(star.brightness));
}
export function isShared(value:unknown):value is Shared {
  return object(value) && maybe(value.name) && maybe(value.birth_date) && Array.isArray(value.palaces) &&
    value.palaces.length===12 && value.palaces.every(isPalace);
}
const isOpen=(value:unknown):value is OpenShare=>isShared(value) && "expires_at" in value && typeof value.expires_at==="string";
const isMade=(value:unknown):value is ShareMade=>object(value) && hasId(value.id) && typeof value.token==="string" &&
  token.test(value.token) && typeof value.expires_at==="string";
const isList=(value:unknown):value is {items:ShareItem[]}=>object(value) && Array.isArray(value.items) &&
  value.items.every(one=>object(one) && hasId(one.id) && hasId(one.profile_id) && typeof one.name==="string" &&
    typeof one.created_at==="string" && typeof one.expires_at==="string");

/** The part after # never leaves the browser, so no server and no log on the way sees the token. */
export const shareLink=(origin:string,value:string)=>`${origin}/chia-se#${value}`;
export const readToken=(hash:string)=>token.test(hash.slice(1))?hash.slice(1):"";

export function shareClient(send:typeof fetch=fetch) {
  const owner=accountRequests(send),guest=accountRequests(send,undefined,"X-Tuvi-Preview");
  return {
    preview:(choice:ShareChoice,signal?:AbortSignal)=>
      owner.json("/v1/shares/preview",{method:"POST",body:choice,signal},isShared),
    create:(choice:ShareChoice,days:number,signal?:AbortSignal)=>
      owner.json("/v1/shares",{method:"POST",body:{...choice,days},signal},isMade),
    list:async(signal?:AbortSignal)=>(await owner.json("/v1/shares",{signal},isList)).items,
    revoke:(id:string,signal?:AbortSignal)=>owner.json("/v1/shares/"+id,{method:"DELETE",body:{},signal},ok),
    open:(value:string,signal?:AbortSignal)=>
      guest.json("/v1/shares/open",{method:"POST",body:{token:value},signal},isOpen),
  };
}
export const shareApi=shareClient();
