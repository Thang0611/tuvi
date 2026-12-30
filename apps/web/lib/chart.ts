import example from "../../../contracts/examples/chart.json" with {type:"json"};
import type {Preview} from "./preview.ts";

type Confirmation = Extract<Preview,{can_create:true}>;
type Star = {name:string;kind:"major"|"minor"|"transit";brightness:string};
export type Palace = {
  id:string;name:string;branch:string;body:boolean;stars:Star[];
  markers:string[];trine:[string,string];opposite:string;
};
export const heavenLabels = {
  can_chi:"Can Chi",polarity:"Âm dương",nap_am:"Nạp âm",cuc:"Cục",
  menh_lord:"Chủ Mệnh",than_lord:"Chủ Thân",menh_cuc:"Mệnh và Cục"
};
export type Chart = {
  chart_version_id:string;is_example:true;rules_version:string;calendar_version:string;target_year:number;
  heaven:Record<keyof typeof heavenLabels,string> & {age:number};palaces:Palace[];
};

function text(value:unknown) {
  return typeof value==="string" && !!value.trim();
}

function fields(value:unknown,keys:string[]) {
  return value!==null && typeof value==="object" && Object.keys(value).length===keys.length &&
    keys.every(k=>Object.hasOwn(value,k));
}

const branches=["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"];
function validPalaces(palaces:Palace[]) {
  const byId=new Map<string,Palace>();
  const names=new Set<string>();
  const major=new Set<string>();
  let count=0;
  for (const [i,p] of palaces.entries()) {
    if (!fields(p,["id","name","branch","body","markers","stars","trine","opposite"]) ||
        typeof p.id!=="string" || !/^[a-z][a-z0-9_]*$/.test(p.id) || !text(p.name) ||
        p.branch!==branches[i] || typeof p.body!=="boolean" ||
        !Array.isArray(p.markers) || !p.markers.every(text) || !Array.isArray(p.stars) ||
        !Array.isArray(p.trine) || p.trine.length!==2 ||
        new Set([p.id,...p.trine,p.opposite]).size!==4) return false;
    byId.set(p.id,p);
    names.add(p.name.normalize().replace(/[\s\u0085]+/gu," ").trim());
    for (const star of p.stars) {
      if (!fields(star,["name","kind","brightness"]) || !text(star.name) || !text(star.brightness) ||
          !["major","minor","transit"].includes(star.kind)) return false;
      if (star.kind==="major") {
        count++;
        major.add(star.name.normalize().trim());
      }
    }
  }
  // Check references in both directions. Positions and relationships come from the API.
  return byId.size===12 && byId.has("menh") && names.size===12 && count===14 && major.size===14 &&
    palaces.filter(p=>p.body).length===1 && palaces.every(p=>
      byId.get(p.opposite)?.opposite===p.id && p.trine.every(id=>byId.get(id)?.trine.includes(p.id)));
}

// This version has exactly one public synthetic example. Check the server data
// without assigning or correcting any of its values. JSON object order can differ.
function sameExample(value:unknown,expected:unknown):boolean {
  if (value===expected) return true;
  if (Array.isArray(expected))
    return Array.isArray(value) && value.length===expected.length &&
      expected.every((entry,i)=>sameExample(value[i],entry));
  if (!expected || typeof expected!=="object" || !fields(value,Object.keys(expected))) return false;
  return Object.entries(expected).every(([key,v])=>sameExample((value as Record<string,unknown>)[key],v));
}

export function readChart(data:unknown,version:string,preview:Confirmation,year:number):Chart|null {
  const chart=data as Chart;
  if (!fields(chart,["chart_version_id","is_example","calendar_version","rules_version","target_year","heaven","palaces"]) ||
      chart.chart_version_id!==version || chart.is_example!==true ||
      chart.rules_version!==preview.rules_version || chart.calendar_version!==preview.calendar_version ||
      chart.target_year!==year || !fields(chart.heaven,[...Object.keys(heavenLabels),"age"]) ||
      !Number.isInteger(chart.heaven.age) || chart.heaven.age<1 ||
      !Object.keys(heavenLabels).every(k=>text(chart.heaven[k as keyof typeof heavenLabels])) ||
      !Array.isArray(chart.palaces) || chart.palaces.length!==12 || !validPalaces(chart.palaces) ||
      !sameExample(chart,{...example,chart_version_id:version})) return null;
  return chart;
}

export function readSavedChart(data:unknown):Chart|null {
  if (!data || typeof data!=="object" || !("chart_version_id" in data)) return null;
  const id=data.chart_version_id;
  if (typeof id!=="string" || !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id)) return null;
  return sameExample(data,{...example,chart_version_id:id})?data as Chart:null;
}

export type ChartResult = {status:"ready";chart:Chart} | {status:"review"|"retry";message:string};
const retry:ChartResult={status:"retry",message:"Chưa tải được lá số mẫu. Hãy kiểm tra kết nối rồi thử lại."};

function failure(response:Response):ChartResult {
  const messages:Record<number,string>={
    403:"Không xác nhận được phiên. Hãy kiểm tra cookie và đối chiếu lại.",
    404:"Mẫu không còn trong phiên này. Hãy đối chiếu lại.",
    409:"Phiên bản hoặc yêu cầu đã thay đổi. Hãy đối chiếu lại thông tin.",
    410:"Bản nháp đã hết hạn. Hãy đối chiếu lại.",
    422:"Bản nháp này chưa thể mở mẫu. Hãy kiểm tra lại thông tin."
  };
  const message=messages[response.status];
  return message ? {status:"review",message} : retry;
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
    const chart=readChart(await response.json(),version,preview,year);
    return chart ? {status:"ready",chart} : {status:"retry",message:"Dữ kiện của mẫu chưa đầy đủ hoặc không khớp. Hãy tải lại."};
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
