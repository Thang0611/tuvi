import {isCalendarDay,type CalendarDay} from "./days.ts";
import {count,flag,list,shape,text,type Guard} from "./guards.ts";
import {isYearReading,type YearReading} from "./year.ts";

export type Seat={id:string;name:string;branch:string;stars:string[]};
const seat:Guard<Seat>=shape<Seat>({id:text,name:text,branch:text,stars:list(text)});
export type Decade={start_age:number;end_age:number;start_year:number;end_year:number;now:boolean;palace:Seat};
export type Month={month:number;leap:boolean;can_chi:string;from:string;to:string;palace:Seat};
export type Luck={version:string;year:number;age:number;can_chi:string;warnings:string[];
  birth:{solar:string;polarity:string;cuc:string};major:{start_age:number;end_age:number;palace:Seat};minor:Seat;
  decades:Decade[];years:{year:number;age:number;can_chi:string;palace:Seat}[];months:Month[];
  days:{day:number;date:string;can_chi:string;palace:Seat}[];reading:YearReading};
export const isLuck:Guard<Luck>=shape<Luck>({
  version:text,year:count,age:count,can_chi:text,warnings:list(text),
  birth:shape({solar:text,polarity:text,cuc:text}),major:shape({start_age:count,end_age:count,palace:seat}),minor:seat,
  decades:list(shape({start_age:count,end_age:count,start_year:count,end_year:count,now:flag,palace:seat})),
  years:list(shape({year:count,age:count,can_chi:text,palace:seat})),
  months:list(shape({month:count,leap:flag,can_chi:text,from:text,to:text,palace:seat})),
  days:list(shape({day:count,date:text,can_chi:text,palace:seat})),reading:isYearReading,
});
export const monthName=({month,leap}:{month:number;leap:boolean})=>`Tháng ${month}${leap?" nhuận":""}`;
export const seatText=({name,branch,stars}:Seat)=>`${name} (${branch})${stars.length?": "+stars.join(", "):": không có chính tinh"}`;

/** One day for one chart. relation is what the branch of the day is to the branch of the birth year. */
export type PersonalDay={version:string;on:string;info:CalendarDay;age:number;born:string;relation:string;day:Seat;month:Seat;year:Seat;
  major:{start_age:number;end_age:number;palace:Seat};warnings:string[]};
export const isPersonalDay:Guard<PersonalDay>=shape<PersonalDay>({version:text,on:text,info:isCalendarDay,age:count,born:text,relation:text,
  day:seat,month:seat,year:seat,major:shape({start_age:count,end_age:count,palace:seat}),warnings:list(text)});
/** The question a day leads to. It names the palace and no date, because dates are covered before a question is kept. */
export const dayQuestion=({day}:PersonalDay)=>`Ngày tôi đang xem rơi vào cung ${day.name}. Tôi nên lưu ý điều gì về cung này?`;
