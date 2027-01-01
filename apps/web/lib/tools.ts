/** Calls a tool that needs no account. The body may hold a birth date, so it never goes into the address. */
import type {Guard} from "./guards.ts";
import {object} from "./accounts.ts";

export type ToolReply<T>={ok:true;data:T}|{ok:false;message:string;field:string};
const lost="Chưa kết nối được máy chủ. Bạn hãy thử lại.";

export async function callTool<T>(tool:string,body:object,guard:Guard<T>,signal?:AbortSignal,send:typeof fetch=fetch):Promise<ToolReply<T>> {
  const late=AbortSignal.timeout(8000);
  try {
    const response=await send("/v1/tools/"+tool,{
      method:"POST",cache:"no-store",redirect:"error",credentials:"same-origin",
      headers:{"Content-Type":"application/json","X-Tuvi-Preview":"1"},
      body:JSON.stringify(body),signal:signal?AbortSignal.any([signal,late]):late,
    });
    const data:unknown=await response.json();
    if (response.status===200 && guard(data)) return {ok:true,data};
    if (response.status===422 && object(data) && typeof data.message==="string") {
      return {ok:false,message:data.message,field:typeof data.field==="string"?data.field:"body"};
    }
  } catch { /* the caller shows one message for all of these */ }
  return {ok:false,message:lost,field:"body"};
}
