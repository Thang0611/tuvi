import type {Lunar,Preview} from "./preview.ts";

export type Confirmation = Extract<Preview,{can_create:true}>;
export const hoaTypes=["Lộc","Quyền","Khoa","Kỵ"] as const;
export type Hoa = typeof hoaTypes[number];
export type Star = {
  name:string;kind:"major"|"minor";brightness:string|null;nature:"good"|"bad";
  ring:"thai_tue"|"bac_si"|null;hoa:Hoa|null;
};
export type Flight = {type:Hoa;star:string;to:string};
export type Landing = {type:Hoa;star:string;palace_id:string};
export type Palace = {
  id:string;name:string;branch:string;stem:string;body:boolean;stars:Star[];
  markers:string[];trine:[string,string];opposite:string;life_stage:string;
  major_period:{start_age:number;end_age:number};flights:Flight[];
};
export const heavenLabels = {
  can_chi:"Can Chi",polarity:"Âm dương",nap_am:"Nạp âm",cuc:"Cục",
  menh_lord:"Chủ Mệnh",than_lord:"Chủ Thân",menh_cuc:"Mệnh và Cục"
};
export type Chart = {
  chart_version_id:string;is_example:boolean;status:"unverified"|"verified";
  rules_version:string;calendar_version:string;target_year:number;
  options:{tu_hoa:string;hoa_linh:string};
  basis:{lunar_year:number;month:number;day:number;hour:number;sex:"male"|"female"};
  birth:{
    input:Record<string,unknown>;solar:string;lunar:Lunar;hour_branch:string;
    time_precision:"exact"|"estimated"|"branch";
    pillars:{year:string;month:string;day:string;hour:string};
    conventions:{zone:string;late_ty:string;leap_month:string};notes:string[];
  };
  heaven:Record<keyof typeof heavenLabels,string> & {direction:"forward"|"reverse";age:number};
  tu_hoa:{table:string;natal:Landing[];origin:string};
  palaces:Palace[];
};

export const branchNames=["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"];
const stems=["Giáp","Ất","Bính","Đinh","Mậu","Kỷ","Canh","Tân","Nhâm","Quý"];
const markers=["Tuần","Triệt","Vô chính diệu"];
const uuid=/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;

function text(value:unknown):value is string {
  return typeof value==="string" && !!value.trim();
}
function whole(value:unknown,min:number,max=Number.MAX_SAFE_INTEGER):value is number {
  return Number.isInteger(value) && (value as number)>=min && (value as number)<=max;
}
function among(value:unknown,options:readonly unknown[]) {
  return options.includes(value);
}
// Names the first key that is missing or not in the contract, or returns null.
function keyProblem(value:unknown,keys:readonly string[]):string|null {
  if (value===null || typeof value!=="object" || Array.isArray(value)) return "không phải đối tượng";
  const missing=keys.find(k=>!Object.hasOwn(value,k));
  if (missing) return `thiếu trường ${missing}`;
  const extra=Object.keys(value).find(k=>!keys.includes(k));
  return extra ? `thừa trường ${extra.slice(0,40)}` : null;
}
function landingProblem(value:unknown,target:"to"|"palace_id",ids:Set<string>):string|null {
  if (!Array.isArray(value) || value.length!==4) return " cần đúng bốn hóa";
  for (const [i,item] of value.entries()) {
    const keys=keyProblem(item,["type","star",target]);
    if (keys) return `[${i}] ${keys}`;
    if (!among(item.type,hoaTypes)) return `[${i}].type`;
    if (!text(item.star)) return `[${i}].star`;
    if (!ids.has(item[target])) return `[${i}].${target}`;
  }
  return null;
}
export function validLunar(value:unknown) {
  if (keyProblem(value,["year","month","day","is_leap_month"])) return false;
  const {year,month,day,is_leap_month:leap}=value as Lunar;
  return whole(year,1900,2100) && whole(month,1,12) && whole(day,1,30) && typeof leap==="boolean";
}
function realDay(date:unknown) {
  if (typeof date!=="string" || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
  const instant=Date.parse(date);
  return Number.isFinite(instant) && new Date(instant).toISOString().slice(0,10)===date;
}

function palaceProblem(palaces:unknown):string|null {
  if (!Array.isArray(palaces) || palaces.length!==12) return "cần đúng 12 cung";
  const byId=new Map<string,Palace>();
  const names=new Set<string>();
  const major=new Set<string>();
  let count=0;
  for (const [i,p] of (palaces as Palace[]).entries()) {
    const at=`[${i}]`;
    const keys=keyProblem(p,["id","name","branch","stem","body","stars","markers","trine","opposite",
      "life_stage","major_period","flights"]);
    if (keys) return `${at} ${keys}`;
    if (typeof p.id!=="string" || !/^[a-z][a-z0-9_]*$/.test(p.id) || byId.has(p.id)) return `${at}.id`;
    if (!text(p.name)) return `${at}.name`;
    // Palaces arrive in branch order from Tý. The board places them by index.
    if (p.branch!==branchNames[i]) return `${at}.branch`;
    if (!among(p.stem,stems)) return `${at}.stem`;
    if (typeof p.body!=="boolean") return `${at}.body`;
    if (!Array.isArray(p.markers) || !p.markers.every(m=>among(m,markers))) return `${at}.markers`;
    if (!text(p.life_stage)) return `${at}.life_stage`;
    if (keyProblem(p.major_period,["start_age","end_age"]) || !whole(p.major_period.start_age,2) ||
        !whole(p.major_period.end_age,Math.max(11,p.major_period.start_age))) return `${at}.major_period`;
    if (!Array.isArray(p.trine) || p.trine.length!==2 || typeof p.opposite!=="string" ||
        new Set([p.id,...p.trine,p.opposite]).size!==4) return `${at}.trine/opposite`;
    if (!Array.isArray(p.stars)) return `${at}.stars`;
    for (const [j,star] of p.stars.entries()) {
      const where=`${at}.stars[${j}]`;
      const starKeys=keyProblem(star,["name","kind","brightness","nature","ring","hoa"]);
      if (starKeys) return `${where} ${starKeys}`;
      if (!text(star.name)) return `${where}.name`;
      if (!among(star.kind,["major","minor"])) return `${where}.kind`;
      if (star.brightness!==null && !text(star.brightness)) return `${where}.brightness`;
      if (!among(star.nature,["good","bad"])) return `${where}.nature`;
      if (!among(star.ring,["thai_tue","bac_si",null])) return `${where}.ring`;
      if (!among(star.hoa,[...hoaTypes,null])) return `${where}.hoa`;
      if (star.kind==="major") {
        count++;
        major.add(star.name.normalize().trim());
      }
    }
    byId.set(p.id,p);
    names.add(p.name.normalize().replace(/[\s\u0085]+/gu," ").trim());
  }
  if (!byId.has("menh")) return "thiếu cung menh";
  if (names.size!==12) return "tên cung bị trùng";
  if (palaces.filter(p=>p.body).length!==1) return "cần đúng một cung Thân";
  if (count!==14 || major.size!==14) return `cần 14 chính tinh khác nhau, đang có ${count}`;
  // Check references in both directions. Positions and relationships come from the API.
  const ids=new Set(byId.keys());
  for (const [i,p] of (palaces as Palace[]).entries()) {
    if (byId.get(p.opposite)?.opposite!==p.id) return `[${i}].opposite`;
    if (!p.trine.every(id=>byId.get(id)?.trine.includes(p.id))) return `[${i}].trine`;
    const flights=landingProblem(p.flights,"to",ids);
    if (flights) return `[${i}].flights${flights}`;
  }
  return null;
}

const chartKeys=["chart_version_id","is_example","status","rules_version","calendar_version","target_year",
  "options","basis","birth","heaven","palaces","tu_hoa"];

/** Checks a chart against the contract without assigning or correcting any value.
 *  Returns the first place that does not fit, or null. */
export function chartProblem(data:unknown):string|null {
  const top=keyProblem(data,chartKeys);
  if (top) return top;
  const c=data as Chart;
  if (typeof c.chart_version_id!=="string" || !uuid.test(c.chart_version_id)) return "chart_version_id";
  if (typeof c.is_example!=="boolean") return "is_example";
  if (!among(c.status,["unverified","verified"])) return "status";
  if (typeof c.rules_version!=="string" || !/^[A-Za-z0-9._-]{1,100}$/.test(c.rules_version)) return "rules_version";
  if (!text(c.calendar_version)) return "calendar_version";
  if (!whole(c.target_year,1900,2100)) return "target_year";
  if (keyProblem(c.options,["tu_hoa","hoa_linh"]) || !text(c.options.tu_hoa) || !text(c.options.hoa_linh))
    return "options";
  if (keyProblem(c.basis,["lunar_year","month","day","hour","sex"]) || !whole(c.basis.lunar_year,1900,2100) ||
      !whole(c.basis.month,1,12) || !whole(c.basis.day,1,30) || !whole(c.basis.hour,0,11) ||
      !among(c.basis.sex,["male","female"])) return "basis";
  const birth=keyProblem(c.birth,["input","solar","lunar","hour_branch","time_precision","pillars","conventions","notes"]);
  if (birth) return `birth ${birth}`;
  const b=c.birth;
  if (b.input===null || typeof b.input!=="object" || Array.isArray(b.input)) return "birth.input";
  if (!realDay(b.solar)) return "birth.solar";
  if (!validLunar(b.lunar)) return "birth.lunar";
  if (!among(b.hour_branch,branchNames)) return "birth.hour_branch";
  if (!among(b.time_precision,["exact","estimated","branch"])) return "birth.time_precision";
  if (keyProblem(b.pillars,["year","month","day","hour"]) || !Object.values(b.pillars).every(text)) return "birth.pillars";
  if (keyProblem(b.conventions,["zone","late_ty","leap_month"]) || !Object.values(b.conventions).every(text))
    return "birth.conventions";
  if (!Array.isArray(b.notes) || !b.notes.every(text)) return "birth.notes";
  const heaven=keyProblem(c.heaven,[...Object.keys(heavenLabels),"direction","age"]);
  if (heaven) return `heaven ${heaven}`;
  const blank=Object.keys(heavenLabels).find(k=>!text(c.heaven[k as keyof typeof heavenLabels]));
  if (blank) return `heaven.${blank}`;
  if (!among(c.heaven.direction,["forward","reverse"])) return "heaven.direction";
  if (!whole(c.heaven.age,1,120)) return "heaven.age";
  const palaces=palaceProblem(c.palaces);
  if (palaces) return `palaces${palaces.startsWith("[")?"":" "}${palaces}`;
  const ids=new Set(c.palaces.map(p=>p.id));
  if (keyProblem(c.tu_hoa,["table","natal","origin"]) || !text(c.tu_hoa.table)) return "tu_hoa";
  if (!ids.has(c.tu_hoa.origin)) return "tu_hoa.origin";
  const natal=landingProblem(c.tu_hoa.natal,"palace_id",ids);
  return natal ? `tu_hoa.natal${natal}` : null;
}

/** The chart must also be the one that was confirmed: same version, rules, calendar, year and day. */
function confirmedProblem(chart:Chart,version:string,preview:Confirmation,year:number):string|null {
  if (chart.chart_version_id!==version) return "chart_version_id khác bản đã tạo";
  if (chart.rules_version!==preview.rules_version) return "rules_version khác bản đã đối chiếu";
  if (chart.calendar_version!==preview.calendar_version) return "calendar_version khác bản đã đối chiếu";
  if (chart.target_year!==year) return "target_year khác năm đã chọn";
  if (chart.birth.solar!==preview.solar) return "birth.solar khác ngày đã đối chiếu";
  return null;
}

export function readChart(data:unknown,version:string,preview:Confirmation,year:number):Chart|null {
  return chartProblem(data) || confirmedProblem(data as Chart,version,preview,year) ? null : data as Chart;
}

export function readSavedChart(data:unknown):Chart|null {
  return chartProblem(data) ? null : data as Chart;
}

export type ChartResult = {status:"ready";chart:Chart} | {status:"review"|"retry";message:string};
const unreachable="Chưa tải được lá số. Hãy kiểm tra kết nối rồi thử lại.";
const retry:ChartResult={status:"retry",message:unreachable};

// Error bodies carry a fixed code. Show it so a failure can be reported. Never show the message.
export async function errorCode(response:Response) {
  try {
    const {code}=await response.json();
    return typeof code==="string" && /^[A-Z][A-Z_]{2,40}$/.test(code) ? code : null;
  } catch {
    return null;
  }
}
export const errorTag=(status:number,code:string|null) => ` (mã ${status}${code?" "+code:""})`;

async function failure(response:Response):Promise<ChartResult> {
  const messages:Record<number,string>={
    403:"Không xác nhận được phiên. Hãy kiểm tra cookie và đối chiếu lại.",
    404:"Lá số không còn trong phiên này. Hãy đối chiếu lại.",
    409:"Phiên bản hoặc yêu cầu đã thay đổi. Hãy đối chiếu lại thông tin.",
    410:"Bản nháp đã hết hạn. Hãy đối chiếu lại.",
    422:"Bản nháp này chưa thể lập lá số. Hãy kiểm tra lại thông tin."
  };
  const message=messages[response.status];
  const tag=errorTag(response.status,await errorCode(response));
  return message ? {status:"review",message:message+tag} : {status:"retry",message:unreachable+tag};
}

// One instance per confirmation. A failed GET must never replay a successful POST.
export function chartRequest(preview:Confirmation,year:number,send=fetch) {
  const key=crypto.randomUUID();
  const controller=new AbortController();
  let version:string|undefined;
  let pending:Promise<ChartResult|null>|undefined;

  function options():RequestInit {
    return {credentials:"same-origin",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer",
      signal:AbortSignal.any([controller.signal,AbortSignal.timeout(10000)])};
  }
  async function load():Promise<ChartResult> {
    if (!version) {
      const response=await send("/v1/charts",{
        ...options(),method:"POST",
        headers:{"Content-Type":"application/json","X-Tuvi-Preview":"1","Idempotency-Key":key},
        body:JSON.stringify({preview_id:preview.preview_id,expected_rules_version:preview.rules_version,confirmed:true})
      });
      if (response.status!==201) return failure(response);
      const data=await response.json();
      const id=data.chart_version_id;
      if (data.status!=="ready" || typeof id!=="string" || !/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/.test(id) ||
          data.links?.self!=="/v1/charts/"+id) return retry;
      version=id;
    }
    controller.signal.throwIfAborted();
    const response=await send("/v1/charts/"+version,{...options(),method:"GET"});
    if (response.status!==200) return failure(response);
    const data:unknown=await response.json();
    // Name the first mismatch: during development this is how a contract drift gets noticed.
    const problem=chartProblem(data) ?? confirmedProblem(data as Chart,version,preview,year);
    return problem ? {status:"retry",message:`Dữ kiện lá số không khớp hợp đồng (${problem}). Hãy tải lại hoặc báo lỗi.`} :
      {status:"ready",chart:data as Chart};
  }

  return {
    cancel:()=>controller.abort(),
    open() {
      if (!pending) {
        pending=load().catch(()=>retry).then(result=>controller.signal.aborted?null:result)
          .finally(()=>{pending=undefined;});
      }
      return pending;
    }
  };
}
