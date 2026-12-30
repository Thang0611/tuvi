import type {Chart,Palace} from "./chart.ts";

export const periodYears=[2026,2027,2028] as const;
type TransitStar={palace_id:string;name:string;kind:"transit";brightness:string};
export type Period={
  chart_version_id:string;year:number;age:number;period_id:string;
  version:"fixture-s04-v1";is_example:true;direction:"forward"|"reverse";
  major:{palace_id:string;start_age:number;end_age:number};
  minor:{palace_id:string};
  stars:TransitStar[];
};
type Layers={major:boolean;minor:boolean;transit:boolean};

function fields(value:unknown,keys:string[]) {
  return value!==null && typeof value==="object" && Object.keys(value).length===keys.length &&
    keys.every(key=>Object.hasOwn(value,key));
}

function nonempty(value:unknown) {
  return typeof value==="string" && !!value.trim();
}

export function readPeriod(value:unknown,chart:Chart,year:number):Period|null {
  const data=value as Period;
  const palaceIds=new Set(chart.palaces.map(p=>p.id));
  if (!fields(data,["chart_version_id","year","age","period_id","version","is_example","direction","major","minor","stars"]) ||
      data.chart_version_id!==chart.chart_version_id || data.year!==year ||
      !periodYears.some(supported=>supported===year) ||
      data.version!=="fixture-s04-v1" || data.period_id!==`${data.version}-${year}` ||
      data.is_example!==true || !["forward","reverse"].includes(data.direction) ||
      !Number.isInteger(data.age) || data.age<1 ||
      !fields(data.major,["palace_id","start_age","end_age"]) || !palaceIds.has(data.major.palace_id) ||
      !Number.isInteger(data.major.start_age) || !Number.isInteger(data.major.end_age) ||
      data.major.start_age<1 || data.age<data.major.start_age || data.age>data.major.end_age ||
      !fields(data.minor,["palace_id"]) || !palaceIds.has(data.minor.palace_id) ||
      !Array.isArray(data.stars) || !data.stars.every(star=>
        fields(star,["palace_id","name","kind","brightness"]) && palaceIds.has(star.palace_id) &&
        star.kind==="transit" && nonempty(star.name) && nonempty(star.brightness))) return null;
  return data;
}

export function presentPeriod(base:Chart,period:Period|null,layers:Layers) {
  const annotations:Record<string,string[]>={};
  if (period && layers.major) {
    const {palace_id,start_age,end_age}=period.major;
    const direction=period.direction==="forward"?"thuận":"nghịch";
    annotations[palace_id]=[`Đại vận ${start_age}–${end_age} tuổi · Chiều ${direction}`];
  }
  if (period && layers.minor) {
    const {palace_id}=period.minor;
    (annotations[palace_id]??=[]).push("Tiểu hạn");
  }
  const palaces=base.palaces.map(palace=>{
    if (!period && layers.transit) return palace;
    const stars:Palace["stars"]=palace.stars.filter(star=>star.kind!=="transit");
    if (period && layers.transit) {
      for (const star of period.stars) {
        if (star.palace_id===palace.id) {
          stars.push({name:star.name,kind:star.kind,brightness:star.brightness});
        }
      }
    }
    return {...palace,stars};
  });
  const chart={...base,palaces,target_year:period?.year??base.target_year,
    heaven:{...base.heaven,age:period?.age??base.heaven.age}};
  return {chart,annotations};
}

export type PeriodResult={status:"ready";period:Period}|{status:"review"|"retry";message:string};
const retry:PeriodResult={status:"retry",message:"Chưa tải được lớp vận. Hãy kiểm tra kết nối rồi thử lại."};
const review:Record<number,string>={
  403:"Lớp vận hiện không khả dụng cho phiên này.",
  404:"Mẫu không còn trong phiên này. Hãy đối chiếu lại.",
  410:"Bản nháp đã hết hạn. Hãy đối chiếu lại.",
  422:"Năm xem không khả dụng cho mẫu này.",
};

export function periodRequest(chart:Chart,send=fetch) {
  let active:AbortController|undefined;
  return {
    cancel:()=>active?.abort(),
    async load(year:number):Promise<PeriodResult|null> {
      active?.abort();
      const controller=new AbortController();
      active=controller;
      try {
        const response=await send(`/v1/charts/${chart.chart_version_id}/periods?year=${year}`,{
          method:"GET",credentials:"same-origin",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer",
          signal:AbortSignal.any([controller.signal,AbortSignal.timeout(10000)]),
        });
        if (controller.signal.aborted) return null;
        if (response.status!==200) {
          const message=review[response.status];
          return message?{status:"review",message}:retry;
        }
        const period=readPeriod(await response.json(),chart,year);
        if (controller.signal.aborted) return null;
        return period?{status:"ready",period}:retry;
      } catch {
        return controller.signal.aborted?null:retry;
      }
    },
  };
}
