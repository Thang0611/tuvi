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
type Lunar = {year:number; month:number; day:number; is_leap_month:boolean};
export type Preview = {
  preview_id:string; solar:string; lunar:Lunar; hour_branch:keyof typeof branches|null;
  time_precision:keyof typeof kinds; calendar_version:string;
  warnings:string[]; expires_at:string;
} & ({can_create:false; rules_version:"pending-d03"} | {can_create:true; rules_version:"fixture-s03-v1"});

// S02 test calendar only. Month lengths include the extra month immediately after month 2 in 2023.
const monthLengths = new Map([
  [2000,[30,30,29,29,30,29,29,30,29,30,30,29]],
  [2023,[29,30,29,29,30,30,29,30,30,29,30,29,30]]
]);
export const leapAllowed = (d:Draft) => d.calendar==="lunar" && d.year==="2023" && /^0?2$/.test(d.month);
export const pad = (number:number) => String(number).padStart(2,"0");
function validLunar({year,month,day,is_leap_month:leap}:Lunar) {
  if (![year,month,day].every(Number.isInteger) || typeof leap !== "boolean" ||
    month<1 || month>12 || (leap && (year!==2023 || month!==2))) return false;
  const index = month-1 + Number(year===2023 && (month>2 || leap));
  return day>=1 && day <= (monthLengths.get(year)?.[index] ?? 0);
}
function realDay(date:string) {
  const instant = Date.parse(date);
  return /^\d{4}-\d{2}-\d{2}$/.test(date) && Number.isFinite(instant) &&
    new Date(instant).toISOString().slice(0,10)===date;
}
const supported = (date:string) => (date>="2000-02-05" && date<="2001-01-23") ||
  (date>="2023-01-22" && date<="2024-02-09");
const validBranch = (branch:unknown) => typeof branch==="string" && Object.hasOwn(branches,branch) && !branch.startsWith("ty_");
const error = (field:Issue["field"],message:string) => ({issue:{field,message}});

export function prepare(d:Draft):Result<"payload",Record<string,unknown>> {
  const month=Number(d.month), day=Number(d.day), year=Number(d.year);
  if (!/^\d{1,2}$/.test(d.day) || day<1 || day>31) return error("day","Nhập ngày từ 1 đến 31.");
  if (!/^\d{1,2}$/.test(d.month) || month<1 || month>12) return error("month","Nhập tháng từ 1 đến 12.");
  if (!/^\d{4}$/.test(d.year)) return error("year","Nhập đủ bốn chữ số của năm sinh.");
  const date = d.year+"-"+pad(month)+"-"+pad(day);
  const lunar = {year,month,day,is_leap_month:d.leap};
  if (d.calendar==="solar") {
    if (!realDay(date)) return error("day","Ngày không tồn tại trong tháng này. Hãy kiểm tra lại.");
    if (!supported(date)) return error("year","Ngày sinh nằm ngoài hai khoảng dương lịch được thử nghiệm.");
  } else if (d.calendar==="lunar") {
    if (!monthLengths.has(year)) return error("year","Chỉ thử nghiệm hai năm âm lịch 2000 và 2023.");
    if (d.leap && !leapAllowed(d)) return error("month","Tháng này không có tháng nhuận.");
    if (!validLunar(lunar)) return error("day","Ngày không tồn tại trong tháng âm lịch này.");
  } else return error("calendar","Chọn loại lịch.");
  const {kind,local,branch} = d;
  const ty = "Giờ Tý đang chờ duyệt quy ước nên chưa thể đối chiếu.";
  if (kind==="branch") {
    if (branch.startsWith("ty_")) return error("branch",ty);
    if (!validBranch(branch)) return error("branch","Chọn khung giờ sinh.");
  } else if (kind==="exact" || kind==="estimated") {
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(local)) return error("local","Nhập giờ theo dạng HH:mm hoặc chọn “Chưa biết”.");
    if (/^(00|23):/.test(local)) return error("local",ty);
  } else if (kind!=="unknown") return error("kind","Chọn cách nhập giờ.");
  if (!["female","male"].includes(d.sex)) return error("sex","Chọn giới tính theo quy tắc.");
  if (!/^\d{4}$/.test(d.target_year) || +d.target_year<1900 || +d.target_year>2100)
    return error("target_year","Nhập năm xem từ 1900 đến 2100.");
  const nickname = d.nickname.trim();
  if ([...nickname].length>60) return error("nickname","Biệt danh dài tối đa 60 ký tự.");
  const context = {...(d.work && {work:d.work}),...(d.relationship && {relationship:d.relationship})};
  return {payload:{
    calendar:d.calendar,...(d.calendar==="solar" ? {date,is_leap_month:false} : {lunar}),
    time:kind==="branch" ? {kind,branch} : kind==="unknown" ? {kind} : {kind,local},
    zone:"Asia/Ho_Chi_Minh",system:"tuvi",sex:d.sex,target_year:Number(d.target_year),
    ...(nickname && {nickname}),...(Object.keys(context).length && {context})
  }};
}

export function readPreview(data:unknown):Preview|null {
  if (!data || typeof data!=="object") return null;
  const p=data as Preview;
  if (typeof p.preview_id!=="string" || !/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(p.preview_id) ||
    typeof p.solar!=="string" || !realDay(p.solar) || !supported(p.solar) || !p.lunar || !validLunar(p.lunar) ||
    typeof p.time_precision!=="string" || !Object.hasOwn(kinds,p.time_precision) ||
    (p.time_precision==="unknown" ? p.hour_branch!==null : !validBranch(p.hour_branch)) ||
    typeof p.calendar_version!=="string" || !p.calendar_version.trim() ||
    !Array.isArray(p.warnings) || !p.warnings.every(w=>typeof w==="string" && w.trim()) ||
    typeof p.expires_at!=="string" || !p.expires_at.endsWith("Z") || !Number.isFinite(Date.parse(p.expires_at))) return null;
  if (p.can_create===false && p.rules_version==="pending-d03") return p;
  // Only the S03 test fixture can unlock the reader.
  return p.can_create===true && p.rules_version==="fixture-s03-v1" && p.warnings.length &&
    p.calendar_version==="vn-fixture-2000-2023-v1" && p.solar==="2023-01-22" &&
    p.lunar.year===2023 && p.lunar.month===1 && p.lunar.day===1 &&
    !p.lunar.is_leap_month && p.time_precision==="exact" && p.hour_branch==="suu" ? p : null;
}

function matchesInput(p:Preview,payload:Record<string,unknown>) {
  const time=payload.time as {kind:string;branch?:string;local?:string};
  if (p.can_create && (payload.calendar!=="solar" || payload.is_leap_month!==false || time.local!==example.local ||
      payload.sex!==example.sex || payload.target_year!==Number(example.target_year) || payload.zone!=="Asia/Ho_Chi_Minh" ||
      payload.system!=="tuvi")) return false;
  if (time.kind!==p.time_precision || (time.kind==="branch" && time.branch!==p.hour_branch)) return false;
  if (payload.calendar==="solar") return payload.date===p.solar;
  const original=payload.lunar as Lunar;
  return payload.calendar==="lunar" && original.year===p.lunar.year && original.month===p.lunar.month &&
    original.day===p.lunar.day && original.is_leap_month===p.lunar.is_leap_month;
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
      return preview && matchesInput(preview,payload) ? {preview} : unavailable();
    }
    if (res.status===422) {
      const {field,message}=await res.json();
      const kind=(payload.time as {kind:string}).kind;
      const fields:Record<string,Issue["field"]>={date:"day",lunar:"day",zone:"kind",sex:"sex",target_year:"target_year",
        nickname:"nickname",context:"work",time:kind==="branch"?"branch":kind==="unknown"?"kind":"local",body:"body"};
      if (Object.hasOwn(fields,field) && typeof message==="string" && message.trim()) return error(fields[field]!,message);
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
