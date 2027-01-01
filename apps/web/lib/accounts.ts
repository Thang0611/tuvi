export const accountsEnabled=process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED==="1";
export const purposes=["profile_storage","ai_processing","marketing"] as const;
export type Purpose=typeof purposes[number];
export type Sort="newest"|"oldest"|"name";

/** What a person agrees to when an article is written. Other words need another version in
 *  src/application/profiles.py, and everybody is asked again. */
export const aiNotice="Khi bạn xin một bài luận, máy gửi cho mô hình AI tên cung hoặc chuyên đề và các câu sách khớp với "+
  "lá số của bạn ở đó, có thể thêm vài câu của những cung mà sách dặn phải xem cùng. Khi bạn hỏi về lá số, máy gửi thêm câu "+
  "hỏi và nhiều nhất ba câu bạn hỏi trước đó cùng lời đáp. Máy che trước phần lớn ngày tháng, số dài, địa chỉ thư và "+
  "đường dẫn trong câu hỏi, nhưng có thể sót. Máy không nhận ra tên người, nên bạn đừng viết tên ai. Bài viết xong được gửi cho một mô hình AI thứ hai "+
  "đọc lại. Tên, email, ngày giờ sinh, mã hồ sơ và các dòng dữ kiện của lá số không được gửi. Nhưng câu sách khớp vì vị trí "+
  "sao, can hoặc chi của năm sinh, bản mệnh, Cục, giới tính hay cung an Thân, nên người có phần mềm lập lá số có thể dò ngược "+
  "ra gần đúng ngày giờ sinh của bạn. Trang này là bản thử và có thể gửi qua một dịch vụ trung gian, không phải hãng làm ra "+
  "mô hình. Bên cung cấp đứng sau dịch vụ đó có thể giữ lại nội dung, nên hãy chỉ nhập ngày sinh giả. Tắt quyền này lúc nào "+
  "cũng được, khi đó bài đã viết và phần hỏi đáp cũng ẩn đi.";

export type Account={id:string;email:string};
export type Consents={notice_versions:Record<Purpose,string>;choices:Record<Purpose,boolean>};
/** pinned: the chart of the customer. group: their own word for who it belongs to, empty when there is none. */
export type Profile={id:string;name:string;birth_date:string;created_at:string;pinned:boolean;group:string};
export type ProfileDetail=Profile & {chart:unknown};
export type History={items:Profile[];page:number;has_more:boolean;groups:string[]};
/** paid: sections that were bought for the profile and go with it. */
export type Impact={readings:number;paid:number;chat:number;pairs:number;pdfs:number};
export type Receipt={id:string;status:"pending"|"completed"};

const messages:Record<number,string>={
  0:"Chưa kết nối được với máy chủ. Hãy kiểm tra mạng rồi thử lại.",
  401:"Phiên đã hết hạn hoặc thông tin đăng nhập chưa đúng.",
  402:"Phần này cần được mua trước.",
  403:"Yêu cầu chưa được phép. Hãy kiểm tra quyền đồng ý hoặc mật khẩu.",
  404:"Hồ sơ hoặc bản nháp không còn khả dụng.",
  409:"Dữ liệu đã thay đổi. Hãy tải lại và thử tiếp.",
  410:"Mã hoặc bản nháp đã hết hạn.",
  422:"Thông tin chưa hợp lệ. Hãy kiểm tra các trường đã nhập.",
  429:"Bạn đã thử nhiều lần. Vui lòng chờ rồi thử lại.",
};

/** status is 0 when no answer came at all. */
export class AccountRequestError extends Error {
  constructor(readonly status:number) {
    super(messages[status]??"Máy chủ chưa trả lời được. Hãy thử lại sau ít phút.");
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
    typeof value.created_at==="string" && typeof value.pinned==="boolean" && typeof value.group==="string";
}
function isHistory(value:unknown):value is History {
  return object(value) && Array.isArray(value.items) && value.items.every(isProfile) &&
    Number.isInteger(value.page) && typeof value.has_more==="boolean" &&
    Array.isArray(value.groups) && value.groups.every(one=>typeof one==="string");
}
function isConsents(value:unknown):value is Consents {
  if (!object(value)) return false;
  const {notice_versions:notices,choices}=value;
  return object(notices) && object(choices) &&
    purposes.every(p=>typeof notices[p]==="string" && typeof choices[p]==="boolean");
}
function isDetail(value:unknown):value is ProfileDetail {
  return isProfile(value) && "chart" in value;
}
function isImpact(value:unknown):value is Impact {
  return object(value) && [value.readings,value.paid,value.chat,value.pairs,value.pdfs].every(n=>
    typeof n==="number" && Number.isSafeInteger(n) && n>=0);
}
function isReceipt(value:unknown):value is Receipt {
  return object(value) && hasId(value.id) && (value.status==="pending" || value.status==="completed");
}
const accepted=(value:unknown):value is {accepted:true}=>object(value) && value.accepted===true;
export const ok=(value:unknown):value is {ok:true}=>object(value) && value.ok===true;

/** A phone that moves from Wi-Fi to 4G loses what was on its way. A moment later the new connection is there. */
const reconnect=()=>new Promise(resolve=>setTimeout(resolve,400));

type Method="POST"|"GET"|"DELETE"|"PUT"|"PATCH";
/** key names a request that may be sent twice but must count once. */
export type Options={method?:Method;body?:Record<string,unknown>;signal?:AbortSignal;key?:string;
  /** Longest wait in milliseconds. */ wait?:number};
function profilePath(id:string,tail="" ) {
  if (!hasId(id)) throw new AccountRequestError(422);
  return `/v1/profiles/${id}${tail}`;
}

/** Same-origin JSON calls with the session cookie. refuse turns a failed reply into an error. header is what another
 *  site cannot send. */
export function accountRequests(send:typeof fetch,
  refuse:(response:Response)=>Promise<AccountRequestError>=async response=>new AccountRequestError(response.status),
  header="X-Tuvi-Account") {
  async function request(path:string,{method="GET",body,signal,key,wait=10000}:Options):Promise<Response> {
    const timeout=AbortSignal.timeout(wait);
    const over=signal?AbortSignal.any([signal,timeout]):timeout;
    const once=()=>send(path,{
      method,credentials:"same-origin",cache:"no-store",redirect:"error",referrerPolicy:"no-referrer",signal:over,
      ...(body && {body:JSON.stringify(body),headers:{"Content-Type":"application/json",[header]:"1",
        ...(key && {"Idempotency-Key":key})}}),
    });
    let response:Response;
    try {
      response=await once().catch(async failure=>{
        // Only reading may be done twice without asking anybody.
        if (method!=="GET" || over.aborted) throw failure;
        await reconnect();
        if (over.aborted) throw failure;
        return once();
      });
    } catch {
      throw new AccountRequestError(0);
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

/** What went wrong with Google, in words that say what to do next. */
export const googleWords:Record<string,string>={
  GOOGLE_EXPIRED:"Lần đăng nhập này đã hết hạn hoặc đã dùng rồi. Bạn hãy bắt đầu lại.",
  GOOGLE_EMAIL:"Trang này chưa nhận địa chỉ thư của tài khoản Google đó.",
  GOOGLE_EMAIL_KNOWN:"Địa chỉ thư này đã có tài khoản ở đây. Bạn hãy đăng nhập bằng mật khẩu, rồi liên kết Google trong trang Hồ sơ. "+
    "Trang không tự gộp hai tài khoản.",
  GOOGLE_TAKEN:"Tài khoản Google này, hoặc tài khoản của bạn ở đây, đã liên kết với bên khác. Hãy bỏ liên kết cũ trước.",
  GOOGLE_SIGNED_IN:"Bạn đang đăng nhập. Hãy nhập mật khẩu để liên kết, hoặc đăng xuất rồi vào bằng Google.",
  GOOGLE_UNAVAILABLE:"Google chưa trả lời. Bạn hãy thử lại sau ít phút hoặc dùng mật khẩu.",
  REAUTH_FAILED:"Mật khẩu chưa đúng.",
};
async function googleRefusal(response:Response) {
  const data:unknown=await response.json().catch(()=>null);
  const failure=new AccountRequestError(response.status);
  const words=object(data) && typeof data.code==="string"?googleWords[data.code]:undefined;
  if (words) failure.message=words;
  return failure;
}
const isReady=(value:unknown):value is {ready:true}=>object(value) && value.ready===true;
const isLinked=(value:unknown):value is {linked:boolean}=>object(value) && typeof value.linked==="boolean";
const isGoogleStart=(value:unknown):value is {url:string}=>object(value) && typeof value.url==="string" && value.url.startsWith("https://");

export function accountClient(send:typeof fetch=fetch) {
  const {request,json}=accountRequests(send);
  const {json:googleJson}=accountRequests(send,googleRefusal);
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
    /** The password shows that whoever holds the code is the one who signed up. */
    verify:(email:string,code:string,password:string,signal?:AbortSignal)=>
      json("/v1/auth/verify",{method:"POST",body:{email,code,password},signal},ok),
    recover:(email:string,signal?:AbortSignal)=>
      json("/v1/auth/recovery",{method:"POST",body:{email},signal},accepted),
    reset:(email:string,code:string,password:string,signal?:AbortSignal)=>
      json("/v1/auth/reset",{method:"POST",body:{email,code,password},signal},ok),
    /** Where there is no Google this answers 404, and no button is shown. */
    async googleReady(signal?:AbortSignal) {
      try {
        await json("/v1/auth/google",{signal},isReady);
        return true;
      } catch {
        return false;
      }
    },
    google:(signal?:AbortSignal)=>json("/v1/auth/google",{method:"POST",body:{},signal},isGoogleStart),
    /** With a password Google is linked to the account that is signed in. */
    googleFinish:(code:string,state:string,password:string|null,signal?:AbortSignal)=>
      googleJson("/v1/auth/google/finish",{method:"POST",body:{code,state,...(password!==null && {password})},signal,wait:14000},isAccount),
    googleLinked:(signal?:AbortSignal)=>json("/v1/me/google",{signal},isLinked),
    googleUnlink:(password:string,signal?:AbortSignal)=>
      googleJson("/v1/me/google",{method:"DELETE",body:{password},signal},isLinked),
    logout:(signal?:AbortSignal)=>json("/v1/sessions",{method:"DELETE",body:{},signal},ok),
    consents:(signal?:AbortSignal)=>json("/v1/me/consents",{signal},isConsents),
    saveConsent:(purpose:Purpose,granted:boolean,signal?:AbortSignal)=>
      json("/v1/me/consents",{method:"PUT",body:{purpose,granted},signal},isConsents),
    claim:(preview_id:string,name:string,signal?:AbortSignal)=>
      json("/v1/profiles/claim",{method:"POST",body:{preview_id,name},signal},isProfile),
    history:(search:string,sort:Sort,page:number,signal?:AbortSignal,group="")=>search.trim() || group?
      json("/v1/me/history/search",{method:"POST",body:{search,sort,page,...(group && {group})},signal},isHistory):
      json(`/v1/me/history?sort=${sort}&page=${page}`,{signal},isHistory),
    async profile(id:string,signal?:AbortSignal) {
      return json(profilePath(id),{signal},isDetail);
    },
    async rename(id:string,name:string,signal?:AbortSignal) {
      return json(profilePath(id),{method:"PATCH",body:{name},signal},isProfile);
    },
    async place(id:string,pinned:boolean,group:string,signal?:AbortSignal) {
      return json(profilePath(id,"/place"),{method:"PUT",body:{pinned,group},signal},isProfile);
    },
    async impact(id:string,signal?:AbortSignal) {
      return json(profilePath(id,"/impact"),{signal},isImpact);
    },
    async exportProfile(id:string,password:string,signal?:AbortSignal):Promise<Blob> {
      const response=await request(profilePath(id,"/export"),{method:"POST",body:{password},signal,wait:30000});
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
