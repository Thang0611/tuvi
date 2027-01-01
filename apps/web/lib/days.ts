/** Data of the month calendar and of the choice of days, and the checks on what the API sends. */
import {count,flag,list,maybe,one,real,shape,text,type Guard} from "./guards.ts";

export const works={cuoi_hoi:"Cưới hỏi",dong_tho:"Động thổ, khởi công",nhap_trach:"Nhập trạch, chuyển nhà",
  khai_truong:"Khai trương",xuat_hanh:"Xuất hành",ky_hop_dong:"Ký hợp đồng",mua_xe:"Mua xe",an_tang:"An táng"};
export type Work=keyof typeof works;

export const hours=[["ty","Tý","23:00–01:00"],["suu","Sửu","01:00–03:00"],["dan","Dần","03:00–05:00"],
  ["mao","Mão","05:00–07:00"],["thin","Thìn","07:00–09:00"],["ti","Tỵ","09:00–11:00"],["ngo","Ngọ","11:00–13:00"],
  ["mui","Mùi","13:00–15:00"],["than","Thân","15:00–17:00"],["dau","Dậu","17:00–19:00"],
  ["tuat","Tuất","19:00–21:00"],["hoi","Hợi","21:00–23:00"]] as const;

export const weekdays=["Thứ Hai","Thứ Ba","Thứ Tư","Thứ Năm","Thứ Sáu","Thứ Bảy","Chủ nhật"] as const;

export type Lunar={year:number;month:number;day:number;leap:boolean};
export type CalendarDay={date:string;thu:number;lunar:Lunar;can_chi:{ngay:string;thang:string;nam:string};
  nap_am:string;truc:string;tu:{ten:string;loai:string};ngay_dao:{ten:string;hoang_dao:boolean};
  gio_hoang_dao:{chi:string;khung:string;ten:string}[];tiet_khi:string|null;ngay_ky:string[]};
export type Month={status:"unverified";year:number;month:number;days:CalendarDay[]};

export type Factor={ten:string;diem:number};
export type Judged={date:string;thu:number;lunar:Lunar;can_chi_ngay:string;diem:number|null;
  ung_ho:Factor[];can_tro:Factor[];thieu:string[];ky:string[];
  tuoi:{nam_sinh:string;quan_he:string;tuoi_am:number|null}|null;gio:{chi:string;hoang_dao:boolean}|null};
export type Dropped={date:string;lunar:Lunar;ly_do:string[]};
export type Found={status:"unverified";ten_viec:string;ghi_chu:string;
  results:Judged[];chua_du:Judged[];loai:Dropped[];duoi_nguong:number};
export type Compared={status:"unverified";ten_viec:string;ghi_chu:string;days:Judged[]};

const whole:Guard<number>=(value):value is number=>Number.isSafeInteger(value);
const lunar=shape<Lunar>({year:count,month:count,day:count,leap:flag});
const day=shape<CalendarDay>({date:text,thu:count,lunar,
  can_chi:shape<CalendarDay["can_chi"]>({ngay:text,thang:text,nam:text}),nap_am:text,truc:text,
  tu:shape<CalendarDay["tu"]>({ten:text,loai:text}),
  ngay_dao:shape<CalendarDay["ngay_dao"]>({ten:text,hoang_dao:flag}),
  gio_hoang_dao:list(shape<CalendarDay["gio_hoang_dao"][number]>({chi:text,khung:text,ten:text})),
  tiet_khi:maybe(text),ngay_ky:list(text)});
export const isMonth=shape<Month>({status:one("unverified"),year:count,month:count,days:list(day)});

const factor=shape<Factor>({ten:text,diem:whole});
const judged=shape<Judged>({date:text,thu:count,lunar,can_chi_ngay:text,diem:maybe(real),
  ung_ho:list(factor),can_tro:list(factor),thieu:list(text),ky:list(text),
  tuoi:maybe(shape<NonNullable<Judged["tuoi"]>>({nam_sinh:text,quan_he:text,tuoi_am:maybe(count)})),
  gio:maybe(shape<NonNullable<Judged["gio"]>>({chi:text,hoang_dao:flag}))});
export const isFound=shape<Found>({status:one("unverified"),ten_viec:text,ghi_chu:text,results:list(judged),
  chua_du:list(judged),loai:list(shape<Dropped>({date:text,lunar,ly_do:list(text)})),duoi_nguong:count});
export const isCompared=shape<Compared>({status:one("unverified"),ten_viec:text,ghi_chu:text,days:list(judged)});

/** Today in Vietnam, whatever the clock of the reader is set to. */
export const vietnamToday=(now=new Date())=>
  new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Ho_Chi_Minh",year:"numeric",month:"2-digit",day:"2-digit"}).format(now);

export function addDays(date:string,step:number):string {
  const [year=0,month=1,dayOfMonth=1]=date.split("-").map(Number);
  return new Date(Date.UTC(year,month-1,dayOfMonth+step)).toISOString().slice(0,10);
}

export const firstMonth="1900-02", lastMonth="2100-12";
/** A month is written YYYY-MM. The result stays inside the years the calendar covers. */
export function shiftMonth(month:string,step:number):string {
  const next=addDays(month+"-15",step*30).slice(0,7);
  return next<firstMonth?firstMonth:next>lastMonth?lastMonth:next;
}

export const solarText=(date:string)=>date.split("-").reverse().join("/");
export const lunarText=(value:Lunar)=>`${value.day}/${value.month}${value.leap?" nhuận":""}/${value.year}`;
/** The short lunar date in a calendar cell: the month is written on its first day. */
export const cellLunar=(value:Lunar)=>value.day===1?`1/${value.month}${value.leap?"n":""}`:String(value.day);
export const scoreText=(score:number|null)=>score===null?"Chưa đủ căn cứ":`${score>0?"+":""}${score} điểm`;
export const signed=(points:number)=>points>0?`+${points}`:String(points);

/** Which day of the month an arrow key leads to, or null when the key does not move. */
export function keyStep(key:string,index:number,length:number):number|null {
  const step={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7,Home:-index,End:length-1-index}[key];
  if (step===undefined) return null;
  const next=index+step;
  return next>=0 && next<length?next:index;
}

/** Up to three days can be set side by side; choosing a chosen day takes it out. */
export function choose(chosen:string[],date:string):string[] {
  if (chosen.includes(date)) return chosen.filter(item=>item!==date);
  return chosen.length<3?[...chosen,date]:chosen;
}

export type Criteria={viec:Work;from:string;to:string;year:string;hour:string;floor:string};
const whoAsks=(form:Criteria)=>({
  ...(form.year.trim()?{nam_sinh_am:Number(form.year)}:{}),
  ...(form.hour?{gio:form.hour}:{}),
});
export const searchBody=(form:Criteria)=>({viec:form.viec,from:form.from,to:form.to,...whoAsks(form),
  ...(form.floor.trim()?{diem_toi_thieu:Number(form.floor)}:{})});
export const compareBody=(form:Criteria,days:string[])=>({viec:form.viec,days,...whoAsks(form)});
