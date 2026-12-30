export const initialDraft = {
  calendar:"solar", day:"", month:"", year:"", leap:false, kind:"exact", local:"", branch:"",
  sex:"", target_year:"", nickname:"", work:"", relationship:""
};
export type Draft = typeof initialDraft;
const example={...initialDraft,day:"22",month:"01",year:"2023",sex:"female",local:"01:00",target_year:"2027"};
export function exampleDraft(draft:Draft):Draft|null {
  return Object.entries(initialDraft).every(([k,v])=>draft[k as keyof Draft]===v) ? {...example} : null;
}
export type Issue = {field:keyof Draft | "body"; message:string};
type Result<K extends string,T> = (Record<K,T> & {issue?:never}) | (Partial<Record<K,never>> & {issue:Issue});
export const branches = {
  ty_early:"Tý sớm (00:00–00:59)", suu:"Sửu (01:00–02:59)", dan:"Dần (03:00–04:59)",
  mao:"Mão (05:00–06:59)", thin:"Thìn (07:00–08:59)", ti:"Tỵ (09:00–10:59)",
  ngo:"Ngọ (11:00–12:59)", mui:"Mùi (13:00–14:59)", than:"Thân (15:00–16:59)",
  dau:"Dậu (17:00–18:59)", tuat:"Tuất (19:00–20:59)", hoi:"Hợi (21:00–22:59)",
  ty_late:"Tý muộn (23:00–23:59)"
};
export const kinds = {exact:"Chính xác",estimated:"Ước lượng",branch:"Khung giờ",unknown:"Chưa biết"};
export type Lunar = {year:number; month:number; day:number; is_leap_month:boolean};
type PreviewBase = {
  preview_id:string; solar:string; lunar:Lunar; time_precision:keyof typeof kinds;
  calendar_version:string; rules_version:string; warnings:string[]; expires_at:string;
};
// The server decides whether a chart can be created. Only a known birth hour allows it.
export type Preview = PreviewBase & (
  {can_create:false; hour_branch:keyof typeof branches|null} |
  {can_create:true; hour_branch:keyof typeof branches});

// The form only catches format errors. The server owns the calendar: month lengths,
// leap months and the supported range come back as a 422 with a field and a message.
export const leapAllowed = (d:Draft) => d.calendar==="lunar";
export const pad = (number:number) => String(number).padStart(2,"0");
const inRange = (year:unknown) => Number.isInteger(year) && (year as number)>=1900 && (year as number)<=2100;
function validLunar(lunar:Lunar) {
  if (!lunar || typeof lunar!=="object") return false;
  const {year,month,day,is_leap_month:leap}=lunar;
  return inRange(year) && Number.isInteger(month) && month>=1 && month<=12 &&
    Number.isInteger(day) && day>=1 && day<=30 && typeof leap==="boolean";
}
function realDay(date:string) {
  const instant = Date.parse(date);
  return /^\d{4}-\d{2}-\d{2}$/.test(date) && Number.isFinite(instant) &&
    new Date(instant).toISOString().slice(0,10)===date;
}
const validBranch = (branch:unknown) => typeof branch==="string" && Object.hasOwn(branches,branch);
const error = (field:Issue["field"],message:string) => ({issue:{field,message}});

export function prepare(d:Draft):Result<"payload",Record<string,unknown>> {
  const month=Number(d.month), day=Number(d.day), year=Number(d.year);
  if (d.calendar!=="solar" && d.calendar!=="lunar") return error("calendar","Chọn loại lịch.");
  const moon=d.calendar==="lunar";
  if (!/^\d{1,2}$/.test(d.day) || day<1 || day>(moon?30:31))
    return error("day",moon?"Nhập ngày âm lịch từ 1 đến 30.":"Nhập ngày từ 1 đến 31.");
  if (!/^\d{1,2}$/.test(d.month) || month<1 || month>12) return error("month","Nhập tháng từ 1 đến 12.");
  if (!/^\d{4}$/.test(d.year)) return error("year","Nhập đủ bốn chữ số của năm sinh.");
  if (!inRange(year)) return error("year","Nhập năm sinh từ 1900 đến 2100.");
  const date = d.year+"-"+pad(month)+"-"+pad(day);
  if (!moon && !realDay(date)) return error("day","Ngày không tồn tại trong tháng này. Hãy kiểm tra lại.");
  const {kind,local,branch} = d;
  if (kind==="branch") {
    if (!validBranch(branch)) return error("branch","Chọn khung giờ sinh.");
  } else if (kind==="exact" || kind==="estimated") {
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(local)) return error("local","Nhập giờ theo dạng HH:mm hoặc chọn “Chưa biết”.");
  } else if (kind!=="unknown") return error("kind","Chọn cách nhập giờ.");
  if (!["female","male"].includes(d.sex)) return error("sex","Chọn giới tính theo quy tắc.");
  if (!/^\d{4}$/.test(d.target_year) || !inRange(+d.target_year))
    return error("target_year","Nhập năm xem từ 1900 đến 2100.");
  // A solar birth before Tết belongs to the previous lunar year, so allow one year of slack.
  if (+d.target_year < year-(moon?0:1)) return error("target_year","Năm xem không được trước năm sinh.");
  const nickname = d.nickname.trim();
  if ([...nickname].length>60) return error("nickname","Biệt danh dài tối đa 60 ký tự.");
  const context = {...(d.work && {work:d.work}),...(d.relationship && {relationship:d.relationship})};
  return {payload:{
    calendar:d.calendar,...(moon ? {lunar:{year,month,day,is_leap_month:d.leap}} : {date,is_leap_month:false}),
    time:kind==="branch" ? {kind,branch} : kind==="unknown" ? {kind} : {kind,local},
    zone:"Asia/Ho_Chi_Minh",system:"tuvi",sex:d.sex,target_year:Number(d.target_year),
    ...(nickname && {nickname}),...(Object.keys(context).length && {context})
  }};
}

export function readPreview(data:unknown):Preview|null {
  if (!data || typeof data!=="object") return null;
  const p=data as Preview;
  if (typeof p.preview_id!=="string" || !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(p.preview_id) ||
    typeof p.solar!=="string" || !realDay(p.solar) || !inRange(Number(p.solar.slice(0,4))) || !validLunar(p.lunar) ||
    typeof p.time_precision!=="string" || !Object.hasOwn(kinds,p.time_precision) ||
    (p.time_precision==="unknown" ? p.hour_branch!==null : !validBranch(p.hour_branch)) ||
    typeof p.calendar_version!=="string" || !p.calendar_version.trim() ||
    typeof p.rules_version!=="string" || !/^[A-Za-z0-9._-]{1,100}$/.test(p.rules_version) ||
    !Array.isArray(p.warnings) || !p.warnings.length || !p.warnings.every(w=>typeof w==="string" && w.trim()) ||
    typeof p.expires_at!=="string" || !p.expires_at.endsWith("Z") || !Number.isFinite(Date.parse(p.expires_at)) ||
    typeof p.can_create!=="boolean" || (p.can_create && p.time_precision==="unknown")) return null;
  return p;
}

// The confirmation must describe what was sent: the same precision, branch and entered date.
function matchesInput(p:Preview,payload:Record<string,unknown>) {
  const time=payload.time as {kind:string;branch?:string;local?:string};
  if (time.kind!==p.time_precision || (time.kind==="branch" && time.branch!==p.hour_branch)) return false;
  if (payload.calendar==="solar") return payload.date===p.solar;
  const original=payload.lunar as Lunar;
  return payload.calendar==="lunar" && original.year===p.lunar.year && original.month===p.lunar.month &&
    original.day===p.lunar.day && original.is_leap_month===p.lunar.is_leap_month;
}

// The contract names one field per 422. For "lunar" it does not say which part failed,
// so a leap-month entry is reported on the leap flag and anything else on the day.
function issueField(field:unknown,code:unknown,payload:Record<string,unknown>):Issue["field"]|null {
  const kind=(payload.time as {kind:string}).kind;
  const outside=code==="UNSUPPORTED_DATE";
  const fields:Record<string,Issue["field"]>={
    date:outside?"year":"day",
    lunar:outside?"year":(payload.lunar as Lunar|undefined)?.is_leap_month?"leap":"day",
    time:kind==="branch"?"branch":kind==="unknown"?"kind":"local",
    zone:"kind",sex:"sex",target_year:"target_year",nickname:"nickname",context:"work",body:"body"};
  return typeof field==="string" && Object.hasOwn(fields,field) ? fields[field]! : null;
}

function post(path:string,body:unknown,send:typeof fetch) {
  return send("/v1/charts/preview"+path,{
    method:"POST",credentials:"same-origin",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer",
    headers:{"Content-Type":"application/json","X-Tuvi-Preview":"1"},
    signal:AbortSignal.timeout(10000),body:JSON.stringify(body)
  });
}
const unavailable = () => error("body","Chưa đối chiếu được. Hãy kiểm tra kết nối rồi gửi lại.");
export async function postPreview(payload:Record<string,unknown>,send=fetch):Promise<Result<"preview",Preview>> {
  try {
    const res = await post("",payload,send);
    if (res.status===200) {
      const preview=readPreview(await res.json());
      if (!preview) return error("body","Máy chủ trả kết quả đối chiếu không đúng cấu trúc. Hãy thử lại hoặc báo lỗi.");
      return matchesInput(preview,payload) ? {preview} :
        error("body","Kết quả đối chiếu không khớp thông tin đã gửi. Hãy đối chiếu lại.");
    }
    if (res.status===422) {
      const {code,field,message}=await res.json();
      const target=issueField(field,code,payload);
      if (target && typeof message==="string" && message.trim()) return error(target,message);
    }
    if (res.status===410) return error("body","Bản nháp đã hết hạn. Hãy đối chiếu lại.");
    if (res.status===403) return error("body","Không thể xác nhận phiên. Hãy kiểm tra kết nối HTTPS và cookie.");
  } catch {
    return unavailable();
  }
  return unavailable();
}

export async function removePreview(preview_id:string,send=fetch) {
  try {
    const response = await post("/delete",{preview_id},send);
    if (response.status===404 || response.status===410) return "gone";
    if (response.status===200 && (await response.json()).deleted===true) return "deleted";
  } catch {
    return "failed";
  }
  return "failed";
}
