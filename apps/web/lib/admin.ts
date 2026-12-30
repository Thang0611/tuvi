import {accountRequests,AccountRequestError,hasId,object,ok} from "./accounts.ts";

export const adminEnabled=process.env.NEXT_PUBLIC_ADMIN_ENABLED==="1";

export const roles={
  editor:"Biên tập",
  reviewer:"Duyệt",
  support:"Hỗ trợ",
  finance:"Tài chính",
  admin:"Quản trị",
} as const;
export type Role=keyof typeof roles;
export type StaffMember={email:string;roles:Role[];mfa:boolean};
export type Staff={email:string;roles:Role[];mfa:"enrol"|"required"|"ok";permissions:string[]};
export type Enrolment={secret:string;uri:string};

export const releaseStates={
  checking:"Đang chạy mẫu",
  failed:"Mẫu không đạt",
  recheck:"Cần chạy lại mẫu",
  checked:"Chờ duyệt",
  approved:"Đã duyệt",
  approval_void:"Cần người khác duyệt lại",
  candidate:"Đang thử với một phần khách",
  stable:"Đang phục vụ",
  retired:"Đã thay thế",
} as const;
export type ReleaseState=keyof typeof releaseStates;
type Check={state:"queued"|"running"|"passed"|"failed";done:number;total:number;build:string|null};
export type Release={
  id:string;version:string;state:ReleaseState;review:ReleaseState;source:string;author:string;created_at:string;
  published_at:string|null;check:Check;
};
export type Channel={stable:string;candidate:string|null;percent:number;revision:number;builtin:string};
export type Releases={channel:Channel;approved_samples:number;items:Release[]};
export type RuleChange={table:string;row:string;before:string[];after:string[]};
export type ReleaseDetail=Omit<Release,"check"> & {
  digest:string;build:string;compared_with:string;changes:RuleChange[];
  approval:{by:string;at:string;reason:string;valid:boolean}|null;
  check:Check & {baseline:string|null;finished_at:string|null;changed:number;approved:number;
    failures:{id:string;fields:string[]}[];impact:Record<string,number>};
};
export type RuleTables={version:string;tables:Record<string,Record<string,string[]>>};

export type Day={day:string;requests:number;errors:number;preview:number;chart:number};
export type BackupRun={finished_at:string;ok:boolean;bytes:number|null;seconds:number;detail:string;
  last_success_age_seconds:number|null};
export type Metrics={
  days:number;requests:{total:number;errors:number;error_rate:number|null};daily:Day[];
  events:{rules_version:string;preview:number;chart:number;chart_read:number;period_read:number;
    profile:number;profile_read:number}[];
  routes:{route:string;build:string;requests:number;errors:number;p95_ms:number|null}[];
  operations:{deletions_pending:number;deletion_oldest_seconds:number|null;
    check_oldest_seconds:number|null;backup:BackupRun|null;drill:BackupRun|null};
  alerts:string[];not_available:string[];
};
export type AuditEntry={id:number;at:string;actor:string|null;action:string;object:string;reason:string;request_id:string};
export type DeletionStatus={id:string;status:"pending"|"completed";requested_at:string;completed_at:string|null};

type Guard<T>=(value:unknown)=>value is T;
const text:Guard<string>=(value):value is string=>typeof value==="string";
const flag:Guard<boolean>=(value):value is boolean=>typeof value==="boolean";
const count:Guard<number>=(value):value is number=>Number.isSafeInteger(value) && Number(value)>=0;
const real:Guard<number>=(value):value is number=>typeof value==="number" && Number.isFinite(value);
const id:Guard<string>=hasId;
const maybe=<T>(guard:Guard<T>):Guard<T|null>=>(value):value is T|null=>value===null || guard(value);
const list=<T>(guard:Guard<T>):Guard<T[]>=>(value):value is T[]=>Array.isArray(value) && value.every(guard);
const record=<T>(guard:Guard<T>):Guard<Record<string,T>>=>(value):value is Record<string,T>=>
  object(value) && Object.values(value).every(guard);
const one=<T extends string>(...allowed:T[]):Guard<T>=>(value):value is T=>allowed.includes(value as T);
const shape=<T>(fields:{[K in keyof T]-?:Guard<T[K]>}):Guard<T>=>(value):value is T=>
  object(value) && Object.entries<Guard<unknown>>(fields).every(([key,guard])=>guard(value[key]));
const names=<T extends object>(labels:T)=>Object.keys(labels) as Extract<keyof T,string>[];

const role=one(...names(roles));
const isStaff=shape<Staff>({email:text,roles:list(role),mfa:one("enrol","required","ok"),permissions:list(text)});
const isMembers=shape<{items:StaffMember[]}>({items:list(shape<StaffMember>({email:text,roles:list(role),mfa:flag}))});
const isEnrolment=shape<Enrolment>({secret:text,uri:(value):value is string=>
  text(value) && value.startsWith("otpauth://totp/")});
const check={state:one("queued","running","passed","failed"),done:count,total:count,build:maybe(text)};
const summary={id,version:text,state:one(...names(releaseStates)),review:one(...names(releaseStates)),source:text,author:text,created_at:text,
  published_at:maybe(text)};
const isReleases=shape<Releases>({
  channel:shape<Channel>({stable:text,candidate:maybe(text),percent:count,revision:count,builtin:text}),
  approved_samples:count,items:list(shape<Release>({...summary,check:shape<Check>(check)})),
});
const isDetail=shape<ReleaseDetail>({
  ...summary,digest:text,build:text,compared_with:text,
  changes:list(shape<RuleChange>({table:text,row:text,before:list(text),after:list(text)})),
  approval:maybe(shape<NonNullable<ReleaseDetail["approval"]>>({by:text,at:text,reason:text,valid:flag})),
  check:shape<ReleaseDetail["check"]>({...check,baseline:maybe(text),finished_at:maybe(text),changed:count,
    approved:count,failures:list(shape<{id:string;fields:string[]}>({id:text,fields:list(text)})),impact:record(count)}),
});
const isTables=shape<RuleTables>({version:text,tables:record(record(list(text)))});
const run=maybe(shape<BackupRun>({finished_at:text,ok:flag,bytes:maybe(count),seconds:real,detail:text,
  last_success_age_seconds:maybe(real)}));
const isMetrics=shape<Metrics>({
  days:count,requests:shape<Metrics["requests"]>({total:count,errors:count,error_rate:maybe(real)}),
  daily:list(shape<Day>({day:(value):value is string=>text(value) && /^\d{4}-\d{2}-\d{2}$/.test(value),
    requests:count,errors:count,preview:count,chart:count})),
  events:list(shape<Metrics["events"][number]>({rules_version:text,preview:count,chart:count,chart_read:count,
    period_read:count,profile:count,profile_read:count})),
  routes:list(shape<Metrics["routes"][number]>({route:text,build:text,requests:count,errors:count,p95_ms:maybe(count)})),
  operations:shape<Metrics["operations"]>({deletions_pending:count,deletion_oldest_seconds:maybe(count),
    check_oldest_seconds:maybe(count),backup:run,drill:run}),
  alerts:list(text),not_available:list(text),
});
const isTrail=shape<{items:AuditEntry[]}>({items:list(shape<AuditEntry>({id:count,at:text,actor:maybe(text),
  action:text,object:text,reason:text,request_id:text}))});
const isDeletion=shape<DeletionStatus>({id,status:one("pending","completed"),requested_at:text,completed_at:maybe(text)});

const messages:Record<string,string>={
  MFA_REQUIRED:"Mã một lần đã hết hạn. Hãy nhập mã mới.",
  INVALID_CODE:"Mã chưa đúng hoặc đã dùng. Chờ mã kế tiếp rồi nhập lại.",
  REAUTH_FAILED:"Mật khẩu chưa đúng.",
  ALREADY_ENROLLED:"Tài khoản đã có thiết bị tạo mã. Hãy tải lại trang.",
  OWN_ROLES:"Bạn không đổi được quyền của chính mình. Hãy nhờ một quản trị viên khác.",
  SELF_APPROVAL:"Người soạn không được tự duyệt. Cần một người khác.",
  RELEASE_CHANGED:"Nội dung khác với bản bạn đã đọc. Hãy tải lại rồi xem khác biệt.",
  RELEASE_NOT_READY:"Bản này chưa đủ điều kiện. Cần đạt mẫu với bản dựng hiện tại và còn phê duyệt.",
  CHANNEL_CHANGED:"Người khác vừa đổi bản đang phục vụ. Hãy tải lại.",
  ALREADY_STABLE:"Bản này đang phục vụ rồi.",
  CHECK_RUNNING:"Mẫu đang chạy.",
  VERSION_EXISTS:"Tên phiên bản đã có. Hãy đặt tên khác.",
  NO_CHANGES:"Nội dung giống hệt bảng trong mã nguồn.",
  FORBIDDEN:"Tài khoản không có quyền làm việc này.",
  NOT_FOUND:"Không tìm thấy.",
};

export class AdminRequestError extends AccountRequestError {
  constructor(status:number,readonly code:string,field="") {
    super(status);
    if (code==="RULE_INVALID") this.message=`Phần ${field || "nội dung"} chưa đúng định dạng.`;
    else this.message=messages[code]??this.message;
  }
}

/** Known codes choose the text. Anything else a reply carries is ignored. */
async function refuse(response:Response) {
  const data:unknown=await response.json().catch(()=>null);
  const code=object(data) && text(data.code)?data.code:"";
  const field=object(data) && text(data.field) && /^[\p{L}\p{M}0-9_. ]{1,80}$/u.test(data.field)?data.field:"";
  return new AdminRequestError(response.status,code,field);
}

export function adminClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  function release(ident:string,tail="") {
    if (!hasId(ident)) throw new AccountRequestError(422);
    return `/v1/admin/releases/${ident}${tail}`;
  }
  return {
    me:(signal?:AbortSignal)=>json("/v1/admin/me",{signal},isStaff),
    enrol:(password:string,signal?:AbortSignal)=>
      json("/v1/admin/mfa/enrolment",{method:"POST",body:{password},signal},isEnrolment),
    pass:(code:string,signal?:AbortSignal)=>json("/v1/admin/mfa",{method:"POST",body:{code},signal},ok),
    members:(signal?:AbortSignal)=>json("/v1/admin/staff",{signal},isMembers),
    setRoles:(email:string,next:Role[],reason:string,signal?:AbortSignal)=>
      json("/v1/admin/staff",{method:"PUT",body:{email,roles:next,reason},signal},isMembers),
    releases:(signal?:AbortSignal)=>json("/v1/admin/releases",{signal},isReleases),
    tables:(signal?:AbortSignal)=>json("/v1/admin/releases/tables",{signal},isTables),
    create:(version:string,document:RuleDocument,source:string,signal?:AbortSignal)=>
      json("/v1/admin/releases",{method:"POST",body:{version,document,source},signal},isDetail),
    async release(ident:string,signal?:AbortSignal) {
      return json(release(ident),{signal},isDetail);
    },
    async recheck(ident:string,signal?:AbortSignal) {
      return json(release(ident,"/check"),{method:"POST",body:{},signal},isDetail);
    },
    async approve(ident:string,digest:string,compared_with:string,reason:string,signal?:AbortSignal) {
      return json(release(ident,"/approve"),{method:"POST",body:{digest,compared_with,reason},signal},isDetail);
    },
    async publish(ident:string,percent:number,revision:number,reason:string,signal?:AbortSignal) {
      return json(release(ident,"/publish"),{method:"POST",body:{percent,revision,reason},signal},isDetail);
    },
    rollback:(version:string,revision:number,reason:string,signal?:AbortSignal)=>
      json("/v1/admin/releases/rollback",{method:"POST",body:{version,revision,reason},signal},isReleases),
    metrics:(days:number,signal?:AbortSignal)=>json(`/v1/admin/metrics?days=${days}`,{signal},isMetrics),
    audit:(before:number|null,signal?:AbortSignal)=>
      json("/v1/admin/audit"+(before===null?"":`?before=${before}`),{signal},isTrail),
    async deletion(ident:string,signal?:AbortSignal) {
      if (!hasId(ident)) throw new AccountRequestError(422);
      return json(`/v1/admin/deletions/${ident}`,{signal},isDeletion);
    },
  };
}
export const adminApi=adminClient();

export const tableNames:Record<string,string>={
  options:"Lựa chọn",
  tu_hoa:"Tứ Hóa",
  khoi_viet:"Thiên Khôi, Thiên Việt",
  luu_ha:"Lưu Hà",
  thien_tru:"Thiên Trù",
  thien_quan:"Thiên Quan",
  thien_phuc:"Thiên Phúc",
  brightness:"Độ sáng",
};
export const optionNames:Record<string,string>={tu_hoa:"Bảng Tứ Hóa",hoa_linh:"Chiều Hỏa Tinh, Linh Tinh"};
export const branches=["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"];
export const hoaStars=["Tử Vi","Thiên Cơ","Thái Dương","Vũ Khúc","Thiên Đồng","Liêm Trinh","Thiên Phủ","Thái Âm",
  "Tham Lang","Cự Môn","Thiên Tướng","Thiên Lương","Thất Sát","Phá Quân","Văn Xương","Văn Khúc","Tả Phù","Hữu Bật"];
export const hoaTypes=["Lộc","Quyền","Khoa","Kỵ"];

export type RuleRow={table:string;row:string;values:string[]};
export type RuleOptions={tu_hoa:string;hoa_linh:string};
export type RuleDocument={options:RuleOptions;tables:Record<string,Record<string,string[]|string>>};

/** The document the API expects. Brightness travels as one twelve-letter word. */
export function ruleDocument(options:RuleOptions,rows:RuleRow[]):RuleDocument {
  const tables:RuleDocument["tables"]={};
  for (const {table,row,values} of rows) {
    tables[table]={...tables[table],[row]:table==="brightness"?values.join(""):values};
  }
  return {options,tables};
}

export function changeText({table,before,after}:RuleChange):[string,string] {
  const show=(values:string[])=>{
    if (table==="tu_hoa") return values.map((star,i)=>`${hoaTypes[i]} ${star}`).join(", ");
    return values.join(table==="brightness"?" ":", ") || "Không có";
  };
  return [show(before),show(after)];
}

/** Every calendar day of the range, so a quiet day shows as zero and not as a missing column. */
export function everyDay(daily:Day[],days:number,today:string):Day[] {
  const known=new Map(daily.map(item=>[item.day,item]));
  const last=Date.parse(today+"T00:00:00Z");
  return Array.from({length:days+1},(_,i)=>{
    const day=new Date(last-(days-i)*86400000).toISOString().slice(0,10);
    return known.get(day)??{day,requests:0,errors:0,preview:0,chart:0};
  });
}

/** A round number at or above the largest value, for a scale people can read. */
export function scaleTop(values:number[]):number {
  const most=Math.max(1,...values);
  const power=10**Math.floor(Math.log10(most));
  return ([1,2,5,10].find(step=>step*power>=most)??10)*power;
}

export const alertNames:Record<string,string>={
  DATABASE_DOWN:"Cơ sở dữ liệu không phản hồi",
  REDIS_DOWN:"Hàng đợi Redis không phản hồi",
  WORKER_DOWN:"Worker không xử lý việc",
  BACKUP_MISSING:"Chưa có bản sao lưu nào thành công",
  BACKUP_STALE:"Hơn một giờ chưa có bản sao lưu thành công",
  BACKUP_FAILED:"Lần sao lưu gần nhất bị lỗi",
  DRILL_MISSING:"Chưa có lần diễn tập phục hồi nào thành công",
  DRILL_STALE:"Hơn tám ngày chưa diễn tập phục hồi thành công",
  DRILL_FAILED:"Lần diễn tập phục hồi gần nhất bị lỗi",
  DELETION_QUEUE_SLOW:"Có yêu cầu xóa chờ quá năm phút",
  CHECK_QUEUE_SLOW:"Có lượt chạy mẫu chờ quá năm phút",
  ERROR_RATE_HIGH:"Tỷ lệ lỗi máy chủ trên 1%",
};
export const missingNames:Record<string,string>={
  orders:"đơn hàng",deliveries:"giao luận giải",ai_cost:"chi phí AI",feedback:"phản hồi của khách",
};
export const actionNames:Record<string,string>={
  "mfa.enrol":"Đăng ký thiết bị tạo mã",
  "mfa.pass":"Nhập mã một lần",
  "staff.roles":"Đổi vai trò",
  "staff.bootstrap":"Cấp quyền từ máy chủ",
  "release.create":"Tạo bản quy tắc",
  "release.check":"Chạy lại mẫu",
  "release.approve":"Duyệt",
  "release.publish":"Phát hành",
  "release.rollback":"Quay lui",
  "audit.read":"Xem nhật ký",
  "deletion.read":"Tra yêu cầu xóa",
};

const clock=new Intl.DateTimeFormat("vi-VN",{timeZone:"Asia/Ho_Chi_Minh",dateStyle:"short",timeStyle:"short"});
export const when=(value:string)=>Number.isNaN(Date.parse(value))?value:clock.format(new Date(value));
export const today=(now=new Date())=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Ho_Chi_Minh"}).format(now);
export const number=(value:number)=>value.toLocaleString("vi-VN");
