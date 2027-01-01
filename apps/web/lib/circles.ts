/** Comparing two people or a group. Every seat agreed, and the server asks again on every read. */
import {accountRequests,AccountRequestError,hasId,object,ok} from "./accounts.ts";
import type {Palace} from "./shares.ts";

export const contexts={tinh_yeu:"Tình yêu",doi_tac:"Đối tác",quan_ly:"Quản lý và cộng sự",
  dong_nghiep:"Đồng nghiệp",gia_dinh:"Gia đình",ban_be:"Bạn bè"} as const;
export type Context=keyof typeof contexts;
/** The roles of each context, as in src/application/circle.py. */
export const roles:Record<Context,string[]>={tinh_yeu:["nguoi_yeu"],doi_tac:["doi_tac"],quan_ly:["quan_ly","cong_su"],
  dong_nghiep:["dong_nghiep"],gia_dinh:["cha_me","con","anh_chi_em","vo_chong","nguoi_than"],ban_be:["ban"]};
export const roleNames:Record<string,string>={nguoi_yeu:"Người yêu",doi_tac:"Đối tác",quan_ly:"Quản lý",cong_su:"Cộng sự",
  dong_nghiep:"Đồng nghiệp",cha_me:"Cha hoặc mẹ",con:"Con",anh_chi_em:"Anh chị em",vo_chong:"Vợ hoặc chồng",
  nguoi_than:"Người thân",ban:"Bạn"};
export const mostSeats=(context:Context)=>context==="tinh_yeu"?2:5;
/** Words that stand on every page about work between unequal people. */
export const noHiring="Không dùng kết quả này để tuyển người, trả lương hay sa thải.";
export const atWork=(context:Context)=>context==="quan_ly" || context==="doi_tac";

export const statusNames={ready:"Đang xem được",waiting:"Đang chờ người được mời",declined:"Một người đã từ chối",
  withdrawn:"Một người đã rút",expired:"Lời mời đã hết hạn",closed:"Vòng đã đóng"} as const;
export type Status=keyof typeof statusNames;
export const stateNames={invited:"đang chờ trả lời",accepted:"đã nhận",declined:"đã từ chối",
  withdrawn:"đã rút",expired:"lời mời hết hạn"} as const;
export const topicNames:Record<string,string>={luc_hut:"Lực hút",bat_dong:"Bất đồng",hoa_giai:"Hòa giải",
  vai_tro:"Vai trò",thoi_diem:"Thời điểm",gan_bo:"Gắn bó",hop_tac:"Hợp tác",song_chung:"Sống chung",ap_luc:"Áp lực",
  giao_tiep:"Giao tiếp",boi_canh:"Theo bối cảnh của vòng"};
const relationNames:Record<string,string>={cung_can:"Cùng Can",can_hop:"Can hợp",can_xung:"Can xung",cung_chi:"Cùng Chi",
  luc_hop:"Lục hợp",tam_hop:"Cùng nhóm tam hợp",luc_xung:"Lục xung",luc_hai:"Lục hại",tuong_hinh:"Tương hình",
  tu_hinh:"Tự hình"};

export type Seat={seat:number;role:string;state:keyof typeof stateNames;mine:boolean;label:string|null;
  name:string|null;expires_at:string|null};
export type Chart={seat:number;name:string;palaces:Palace[]};
export type ReadPalace=Omit<Palace,"id">;
type Sound={name:string;element:string};
export type Elements={a:Sound;b:Sound;kind:"hoa"|"sinh"|"khac";by:"a"|"b"|null};
type Relation={a:string;b:string;relations:string[]};
export type Pair={a:number;b:number;stem:Relation;branch:Relation;element:Elements;
  topics:{id:string;a:ReadPalace[];b:ReadPalace[]}[]};
export type Circle={id:string;context:Context;created_at:string;mine:boolean;status:Status;seats:Seat[];
  charts:Chart[];pairs:Pair[];score:null;score_note:string};
export type CircleItem={id:string;context:Context;created_at:string;mine:boolean;size:number;status:Status};
export type Invitation={context:Context;role:string;label:string|null;expires_at:string;notice_version:string};
export type Made={id:string;invitations:{seat:number;token:string;expires_at:string}[]};
export type NewSeat={role:string;profile_id:string}|{role:string;label:string};

export const relationText=(codes:string[])=>codes.length===0?"Không thuộc quan hệ nào trong bảng":
  codes.map(code=>relationNames[code]??code).join(", ");
export function soundText({a,b,kind,by}:Elements) {
  if (kind==="hoa") return `Cùng hành ${a.element}`;
  const [from,to]=by==="b"?[`${b.element} (B)`,`${a.element} (A)`]:[`${a.element} (A)`,`${b.element} (B)`];
  return `${from} ${kind==="sinh"?"sinh":"khắc"} ${to}`;
}

const token=/^[a-f0-9]{64}$/;
const known=(table:object,value:unknown)=>typeof value==="string" && Object.hasOwn(table,value);
const list=(value:unknown,each:(one:Record<string,unknown>)=>boolean):boolean=>
  Array.isArray(value) && value.every(one=>object(one) && each(one));
const head=(value:Record<string,unknown>)=>hasId(value.id) && known(contexts,value.context) &&
  typeof value.created_at==="string" && typeof value.mine==="boolean" && known(statusNames,value.status);
export function isCircle(value:unknown):value is Circle {
  return object(value) && head(value) && value.score===null && typeof value.score_note==="string" &&
    list(value.seats,one=>typeof one.seat==="number" && typeof one.role==="string" && known(stateNames,one.state)) &&
    list(value.charts,one=>typeof one.name==="string" && Array.isArray(one.palaces) && one.palaces.length===12) &&
    list(value.pairs,one=>object(one.stem) && object(one.branch) && object(one.element) && Array.isArray(one.topics)) &&
    // Nothing may be compared unless the circle says so.
    (value.status==="ready" || ((value.charts as unknown[]).length===0 && (value.pairs as unknown[]).length===0));
}
const isList=(value:unknown):value is {items:CircleItem[]}=>object(value) &&
  list(value.items,one=>head(one) && typeof one.size==="number");
const isMade=(value:unknown):value is Made=>object(value) && hasId(value.id) &&
  list(value.invitations,one=>typeof one.seat==="number" && typeof one.token==="string" && token.test(one.token) &&
    typeof one.expires_at==="string");
const isInvitation=(value:unknown):value is Invitation=>object(value) && known(contexts,value.context) &&
  typeof value.role==="string" && typeof value.expires_at==="string" && typeof value.notice_version==="string";
const isJoined=(value:unknown):value is {id:string}=>object(value) && hasId(value.id);

const refusals:Record<string,string>={
  TOO_MANY_CIRCLES:"Bạn đã tạo đủ 10 vòng trong hôm nay. Lượt mới mở lại lúc 0 giờ, giờ Việt Nam.",
  DUPLICATE_PROFILE:"Một hồ sơ không thể ngồi hai chỗ trong cùng một vòng.",
  NOT_FOUND:"Không còn mở được. Vòng, lời mời hoặc hồ sơ đã bị xóa, đóng hay hết hạn, hoặc hồ sơ chưa có lá số.",
};
class CircleRefusal extends AccountRequestError {
  constructor(status:number,code:unknown) {
    super(status);
    if (known(refusals,code)) this.message=refusals[code as string]!;
  }
}
const refuse=async(response:Response)=>{
  const body:unknown=await response.json().catch(()=>null);
  return new CircleRefusal(response.status,object(body)?body.code:null);
};

/** The part after # never leaves the browser, so no server and no log on the way sees the token. */
export const inviteLink=(origin:string,value:string)=>`${origin}/loi-moi#${value}`;
export const readInvite=(hash:string)=>token.test(hash.slice(1))?hash.slice(1):"";

function path(id:string,tail="") {
  if (!hasId(id)) throw new AccountRequestError(422);
  return `/v1/circles/${id}${tail}`;
}
export function circleClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  const act=(url:string,method:"POST"|"DELETE",signal?:AbortSignal)=>json(url,{method,body:{},signal},ok);
  return {
    list:async(signal?:AbortSignal)=>(await json("/v1/circles",{signal},isList)).items,
    create:(context:Context,seats:NewSeat[],permitted:boolean,signal?:AbortSignal)=>
      json("/v1/circles",{method:"POST",body:{context,seats,permitted},signal},isMade),
    read:(id:string,signal?:AbortSignal)=>json(path(id),{signal},isCircle),
    remove:(id:string,signal?:AbortSignal)=>act(path(id),"DELETE",signal),
    withdraw:(id:string,signal?:AbortSignal)=>act(path(id,"/withdraw"),"POST",signal),
    swap:(id:string,signal?:AbortSignal)=>act(path(id,"/swap"),"POST",signal),
    look:(value:string,signal?:AbortSignal)=>
      json("/v1/invitations/look",{method:"POST",body:{token:value},signal},isInvitation),
    accept:(value:string,profile_id:string,notice_version:string,signal?:AbortSignal)=>
      json("/v1/invitations/accept",{method:"POST",body:{token:value,profile_id,notice_version},signal},isJoined),
    decline:(value:string,signal?:AbortSignal)=>
      json("/v1/invitations/decline",{method:"POST",body:{token:value},signal},ok),
  };
}
export const circleApi=circleClient();
