import {errorCode,errorTag,hoaTypes,type Chart,type Landing} from "./chart.ts";
import {isYearReading,type YearReading} from "./year.ts";

export type TransitStar={palace_id:string;name:string;kind:"transit";brightness:string|null};
export type Period={
  chart_version_id:string;year:number;age:number;period_id:string;
  version:string;is_example:boolean;can_chi:string;direction:"forward"|"reverse";
  major:{palace_id:string;start_age:number;end_age:number};
  minor:{palace_id:string};
  stars:TransitStar[];hoa:Landing[];reading:YearReading;
};
export type Layers={major:boolean;minor:boolean;transit:boolean};

// The API serves every year of the chart's life: the lunar birth year and the 119 after it,
// inside the calendar range. This is the range of the year control, not a calculation.
export function periodRange(chart:Chart) {
  const min=chart.basis.lunar_year;
  return {min,max:Math.min(min+119,2100)};
}

function fields(value:unknown,keys:string[]) {
  return value!==null && typeof value==="object" && Object.keys(value).length===keys.length &&
    keys.every(key=>Object.hasOwn(value,key));
}

function nonempty(value:unknown) {
  return typeof value==="string" && !!value.trim();
}

function age(value:unknown):value is number {
  return Number.isInteger(value) && (value as number)>=1 && (value as number)<=120;
}

export function readPeriod(value:unknown,chart:Chart,year:number):Period|null {
  const data=value as Period;
  const palaceIds=new Set(chart.palaces.map(p=>p.id));
  const range=periodRange(chart);
  if (!fields(data,["chart_version_id","year","age","period_id","version","is_example","can_chi","direction",
        "major","minor","stars","hoa","reading"]) ||
      data.chart_version_id!==chart.chart_version_id || data.year!==year ||
      !Number.isInteger(year) || year<range.min || year>range.max ||
      data.version!==chart.rules_version || data.period_id!==`${data.version}-${year}` ||
      typeof data.is_example!=="boolean" || !nonempty(data.can_chi) ||
      !["forward","reverse"].includes(data.direction) || !age(data.age) ||
      !fields(data.major,["palace_id","start_age","end_age"]) || !palaceIds.has(data.major.palace_id) ||
      // The last ten-year period of a chart can run past 120, the oldest age shown.
      !age(data.major.start_age) || !Number.isInteger(data.major.end_age) ||
      data.age<data.major.start_age || data.age>data.major.end_age ||
      !fields(data.minor,["palace_id"]) || !palaceIds.has(data.minor.palace_id) ||
      !Array.isArray(data.stars) || !data.stars.every(star=>
        fields(star,["palace_id","name","kind","brightness"]) && palaceIds.has(star.palace_id) &&
        star.kind==="transit" && nonempty(star.name) &&
        (star.brightness===null || nonempty(star.brightness))) ||
      !Array.isArray(data.hoa) || data.hoa.length!==4 || !data.hoa.every(hoa=>
        fields(hoa,["type","star","palace_id"]) && hoaTypes.includes(hoa.type) &&
        nonempty(hoa.star) && palaceIds.has(hoa.palace_id)) ||
      !isYearReading(data.reading) || data.reading.year!==year || data.reading.palaces.length!==12 ||
      !data.reading.palaces.every(palace=>palaceIds.has(palace.id))) return null;
  return data;
}

/** What the reader shows for one viewing year. The natal chart is never changed:
 *  the layers sit beside it, keyed by palace. */
export function presentPeriod(base:Chart,period:Period|null,layers:Layers) {
  const annotations:Record<string,string[]>={};
  const transit:Record<string,TransitStar[]>={};
  const hoa:Record<string,Landing[]>={};
  if (period && layers.major) {
    const {palace_id,start_age,end_age}=period.major;
    const direction=period.direction==="forward"?"thuận":"nghịch";
    annotations[palace_id]=[`Đại vận ${start_age}–${end_age} tuổi · Chiều ${direction}`];
  }
  if (period && layers.minor) {
    const {palace_id}=period.minor;
    (annotations[palace_id]??=[]).push("Tiểu hạn");
  }
  if (period && layers.transit) {
    for (const star of period.stars) (transit[star.palace_id]??=[]).push(star);
    for (const item of period.hoa) (hoa[item.palace_id]??=[]).push(item);
  }
  const chart:Chart={...base,target_year:period?.year??base.target_year,
    heaven:{...base.heaven,age:period?.age??base.heaven.age}};
  return {chart,annotations,transit,hoa,
    year:period?{can_chi:period.can_chi,hoa:layers.transit?period.hoa:[]}:null};
}
export type PeriodView=ReturnType<typeof presentPeriod>;

export type PeriodResult={status:"ready";period:Period}|{status:"review"|"retry";message:string};
const unreachable="Chưa tải được lớp vận. Hãy kiểm tra kết nối rồi thử lại.";
const retry:PeriodResult={status:"retry",message:unreachable};
const review:Record<number,string>={
  403:"Lớp vận hiện không khả dụng cho phiên này.",
  404:"Lá số không còn trong phiên này. Hãy đối chiếu lại.",
  410:"Bản nháp đã hết hạn. Hãy đối chiếu lại.",
  422:"Yêu cầu lớp vận không hợp lệ. Hãy chọn năm khác.",
};
const outside="Năm xem nằm ngoài phạm vi của lá số này. Hãy chọn năm khác.";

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
          const code=await errorCode(response);
          if (controller.signal.aborted) return null;
          const message=code==="YEAR_OUT_OF_RANGE"?outside:review[response.status];
          const tag=errorTag(response.status,code);
          return message?{status:"review",message:message+tag}:{status:"retry",message:unreachable+tag};
        }
        const period=readPeriod(await response.json(),chart,year);
        if (controller.signal.aborted) return null;
        return period?{status:"ready",period}:
          {status:"retry",message:"Lớp vận trả về không khớp hợp đồng. Hãy tải lại hoặc báo lỗi."};
      } catch {
        return controller.signal.aborted?null:retry;
      }
    },
  };
}
