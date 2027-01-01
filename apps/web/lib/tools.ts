/** Calls a tool that needs no account. The body may hold a birth date, so it never goes into the address. */
import type {Guard} from "./guards.ts";
import {object} from "./accounts.ts";

/** ended: the session of the customer is over. */
export type ToolReply<T>={ok:true;data:T}|{ok:false;message:string;field:string;ended?:true};
const lost="Chưa kết nối được máy chủ. Bạn hãy thử lại.";

export const callTool=<T>(tool:string,body:object,guard:Guard<T>,signal?:AbortSignal,send:typeof fetch=fetch)=>
  ask("/v1/tools/"+tool,"X-Tuvi-Preview",body,guard,signal,send);
/** The same tool on a saved chart. The server reads the birth itself. */
export const callSavedTool=<T>(profile:string,tool:string,body:object,guard:Guard<T>,signal?:AbortSignal,send:typeof fetch=fetch)=>
  ask(`/v1/profiles/${encodeURIComponent(profile)}/tools/${tool}`,"X-Tuvi-Account",body,guard,signal,send);

async function ask<T>(path:string,header:string,body:object,guard:Guard<T>,signal:AbortSignal|undefined,send:typeof fetch):Promise<ToolReply<T>> {
  const late=AbortSignal.timeout(8000);
  try {
    const response=await send(path,{
      method:"POST",cache:"no-store",redirect:"error",credentials:"same-origin",
      headers:{"Content-Type":"application/json",[header]:"1"},
      body:JSON.stringify(body),signal:signal?AbortSignal.any([signal,late]):late,
    });
    if (response.status===401) return {ok:false,message:"Phiên đăng nhập đã hết hạn.",field:"body",ended:true};
    const data:unknown=await response.json();
    if (response.status===200 && guard(data)) return {ok:true,data};
    if (response.status===422 && object(data) && typeof data.message==="string") {
      return {ok:false,message:data.message,field:typeof data.field==="string"?data.field:"body"};
    }
  } catch { /* the caller shows one message for all of these */ }
  return {ok:false,message:lost,field:"body"};
}
