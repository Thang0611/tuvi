import {count,flag,list,shape,text,type Guard} from "./guards.ts";

export type Seat={id:string;name:string;branch:string;stars:string[]};
const seat:Guard<Seat>=shape<Seat>({id:text,name:text,branch:text,stars:list(text)});
export type Decade={start_age:number;end_age:number;start_year:number;end_year:number;now:boolean;palace:Seat};
export type Month={month:number;leap:boolean;can_chi:string;from:string;to:string;palace:Seat};
export type Luck={version:string;year:number;age:number;can_chi:string;warnings:string[];
  birth:{solar:string;polarity:string;cuc:string};major:{start_age:number;end_age:number;palace:Seat};minor:Seat;
  decades:Decade[];years:{year:number;age:number;can_chi:string;palace:Seat}[];months:Month[];
  days:{day:number;date:string;can_chi:string;palace:Seat}[]};
export const isLuck:Guard<Luck>=shape<Luck>({
  version:text,year:count,age:count,can_chi:text,warnings:list(text),
  birth:shape({solar:text,polarity:text,cuc:text}),major:shape({start_age:count,end_age:count,palace:seat}),minor:seat,
  decades:list(shape({start_age:count,end_age:count,start_year:count,end_year:count,now:flag,palace:seat})),
  years:list(shape({year:count,age:count,can_chi:text,palace:seat})),
  months:list(shape({month:count,leap:flag,can_chi:text,from:text,to:text,palace:seat})),
  days:list(shape({day:count,date:text,can_chi:text,palace:seat})),
});
export const monthName=({month,leap}:{month:number;leap:boolean})=>`Tháng ${month}${leap?" nhuận":""}`;
export const seatText=({name,branch,stars}:Seat)=>`${name} (${branch})${stars.length?": "+stars.join(", "):": không có chính tinh"}`;
