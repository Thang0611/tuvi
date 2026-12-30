export const accountsEnabled=process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED==="1";
export const purposes=["profile_storage","ai_processing","marketing"] as const;
export type Purpose=typeof purposes[number];
export type Sort="newest"|"oldest"|"name";

export type Account={id:string;email:string};
export type Consents={notice_version:string;choices:Record<Purpose,boolean>};
export type Profile={id:string;name:string;birth_date:string;created_at:string};
export type ProfileDetail=Profile & {chart:unknown};
export type History={items:Profile[];page:number;has_more:boolean};
export type Impact={chat:number;pairs:number;pdfs:number};
export type Receipt={id:string;status:"pending"|"completed"};

const messages:Record<number,string>={
  401:"Phiên đã hết hạn hoặc thông tin đăng nhập chưa đúng.",
  403:"Yêu cầu chưa được phép. Hãy kiểm tra quyền đồng ý hoặc mật khẩu.",
  404:"Hồ sơ hoặc bản nháp không còn khả dụng.",
  409:"Dữ liệu đã thay đổi. Hãy tải lại và thử tiếp.",
  410:"Mã hoặc bản nháp đã hết hạn.",
  422:"Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập.",
  429:"Bạn đã thử nhiều lần. Vui lòng chờ rồi thử lại.",
};

export class AccountRequestError extends Error {
  constructor(readonly status:number) {
    super(messages[status]??"Chưa kết nối được với máy chủ. Hãy thử lại.");
  }
}

export const hasId=(value:unknown):value is string=>typeof value==="string" &&
  /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(value);
export const object=(value:unknown):value is Record<string,unknown>=>typeof value==="object" &&
  value!==null && !Array.isArray(value);
function isAccount(value:unknown):value is Account {
  return object(value) && hasId(value.id) && typeof value.email==="string";
}
function isProfile(value:unknown):value is Profile {
  return object(value) && hasId(value.id) && typeof value.name==="string" &&
    typeof value.birth_date==="string" && /^\d{4}-\d{2}-\d{2}$/.test(value.birth_date) &&
    typeof value.created_at==="string";
}
function isHistory(value:unknown):value is History {
  return object(value) && Array.isArray(value.items) && value.items.every(isProfile) &&
    Number.isInteger(value.page) && typeof value.has_more==="boolean";
}
function isConsents(value:unknown):value is Consents {
  if (!object(value) || typeof value.notice_version!=="string" || !object(value.choices)) return false;
  const {choices}=value;
  return purposes.every(p=>typeof choices[p]==="boolean");
}
function isDetail(value:unknown):value is ProfileDetail {
  return isProfile(value) && "chart" in value;
}
function isImpact(value:unknown):value is Impact {
  return object(value) && [value.chat,value.pairs,value.pdfs].every(n=>
    typeof n==="number" && Number.isSafeInteger(n) && n>=0);
}
function isReceipt(value:unknown):value is Receipt {
  return object(value) && hasId(value.id) && (value.status==="pending" || value.status==="completed");
}
const accepted=(value:unknown):value is {accepted:true}=>object(value) && value.accepted===true;
export const ok=(value:unknown):value is {ok:true}=>object(value) && value.ok===true;

type Method="POST"|"GET"|"DELETE"|"PUT"|"PATCH";
export type Options={method?:Method;body?:Record<string,unknown>;signal?:AbortSignal};
function profilePath(id:string,tail="" ) {
  if (!hasId(id)) throw new AccountRequestError(422);
  return `/v1/profiles/${id}${tail}`;
}

/** Same-origin JSON calls with the session cookie. refuse turns a failed reply into an error. */
export function accountRequests(send:typeof fetch,
  refuse:(response:Response)=>Promise<AccountRequestError>=async response=>new AccountRequestError(response.status)) {
  async function request(path:string,{method="GET",body,signal}:Options):Promise<Response> {
    const timeout=AbortSignal.timeout(10000);
    let response:Response;
    try {
      response=await send(path,{
        method,credentials:"same-origin",cache:"no-store",redirect:"error",referrerPolicy:"no-referrer",
        signal:signal?AbortSignal.any([signal,timeout]):timeout,
        ...(body && {body:JSON.stringify(body),headers:{"Content-Type":"application/json","X-Tuvi-Account":"1"}}),
      });
    } catch {
      throw new AccountRequestError(503);
    }
    if (!response.ok) throw await refuse(response);
    return response;
  }

  async function json<T>(path:string,options:Options,accept:(data:unknown)=>data is T):Promise<T> {
    const response=await request(path,options);
    const data:unknown=await response.json().catch(()=>null);
    if (!accept(data)) throw new AccountRequestError(502);
    return data;
  }
  return {request,json};
}

export function accountClient(send:typeof fetch=fetch) {
  const {request,json}=accountRequests(send);
  return {
    async me(signal?:AbortSignal) {
      try {
        return await json("/v1/me",{signal},isAccount);
      } catch (error) {
        if (error instanceof AccountRequestError && error.status===401) return null;
        throw error;
      }
    },
    login:(email:string,password:string,signal?:AbortSignal)=>
      json("/v1/sessions",{method:"POST",body:{email,password},signal},isAccount),
    register:(email:string,password:string,signal?:AbortSignal)=>
      json("/v1/auth/register",{method:"POST",body:{email,password},signal},accepted),
    verify:(email:string,code:string,signal?:AbortSignal)=>
      json("/v1/auth/verify",{method:"POST",body:{email,code},signal},ok),
    recover:(email:string,signal?:AbortSignal)=>
      json("/v1/auth/recovery",{method:"POST",body:{email},signal},accepted),
    reset:(email:string,code:string,password:string,signal?:AbortSignal)=>
      json("/v1/auth/reset",{method:"POST",body:{email,code,password},signal},ok),
    logout:(signal?:AbortSignal)=>json("/v1/sessions",{method:"DELETE",body:{},signal},ok),
    consents:(signal?:AbortSignal)=>json("/v1/me/consents",{signal},isConsents),
    saveConsent:(purpose:Purpose,granted:boolean,signal?:AbortSignal)=>
      json("/v1/me/consents",{method:"PUT",body:{purpose,granted},signal},isConsents),
    claim:(preview_id:string,name:string,signal?:AbortSignal)=>
      json("/v1/profiles/claim",{method:"POST",body:{preview_id,name},signal},isProfile),
    history:(search:string,sort:Sort,page:number,signal?:AbortSignal)=>search.trim()?
      json("/v1/me/history/search",{method:"POST",body:{search,sort,page},signal},isHistory):
      json(`/v1/me/history?sort=${sort}&page=${page}`,{signal},isHistory),
    async profile(id:string,signal?:AbortSignal) {
      return json(profilePath(id),{signal},isDetail);
    },
    async rename(id:string,name:string,signal?:AbortSignal) {
      return json(profilePath(id),{method:"PATCH",body:{name},signal},isProfile);
    },
    async impact(id:string,signal?:AbortSignal) {
      return json(profilePath(id,"/impact"),{signal},isImpact);
    },
    async exportProfile(id:string,password:string,signal?:AbortSignal):Promise<Blob> {
      const response=await request(profilePath(id,"/export"),{method:"POST",body:{password},signal});
      if (!response.headers.get("Content-Type")?.startsWith("application/json")) throw new AccountRequestError(502);
      return response.blob();
    },
    async deleteProfile(id:string,password:string,signal?:AbortSignal) {
      return json(profilePath(id),{method:"DELETE",body:{password},signal},isReceipt);
    },
    async deletion(id:string,signal?:AbortSignal) {
      return json(profilePath(id,"/deletion"),{signal},isReceipt);
    },
  };
}

export const accountApi=accountClient();
