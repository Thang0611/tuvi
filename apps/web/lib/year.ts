/** What a viewing year says, as the server puts it together from the chart. No AI writes it and no year gets a score. */
import {palaceSlots} from "./chart-layout.ts";
import {count,flag,list,maybe,one,shape,text,type Guard} from "./guards.ts";

export const tones={sang:"Mở",toi:"Cần canh",hai_mat:"Vừa mở vừa vướng",yen:"Yên"} as const;
export type Tone=keyof typeof tones;
export type YearLine={mark:string;tone:"sang"|"toi"|"yen";text:string};
export type YearPalace={id:string;name:string;branch:string;tone:Tone;about:string;natal:{title:string;text:string};lines:YearLine[]};
export type YearPoint={id:string;title:string;tone:"sang"|"toi";text:string;tip:string|null;why:string};
export type YearMonth={month:number;leap:boolean;from:string;to:string;palace:string;name:string;tone:Tone;text:string};
export type YearReading={version:string;year:number;headline:{title:string;text:string};
  decade:{palace:string;name:string;start_age:number;end_age:number;title:string;text:string;stars:string[];tip:string;watch:string};
  main:{palace:string;name:string;title:string;text:string;example:string;tip:string;watch:string};
  points:YearPoint[];palaces:YearPalace[];months:YearMonth[];limits:string|null};

const note=shape<YearPalace["natal"]>({title:text,text});
const tone=one<Tone>("sang","toi","hai_mat","yen");
export const isYearReading:Guard<YearReading>=shape<YearReading>({
  version:text,year:count,headline:note,
  decade:shape({palace:text,name:text,start_age:count,end_age:count,title:text,text,stars:list(text),tip:text,watch:text}),
  main:shape({palace:text,name:text,title:text,text,example:text,tip:text,watch:text}),
  points:list(shape<YearPoint>({id:text,title:text,tone:one("sang","toi"),text,tip:maybe(text),why:text})),
  palaces:list(shape<YearPalace>({id:text,name:text,branch:text,tone,about:text,natal:note,
    lines:list(shape<YearLine>({mark:text,tone:one("sang","toi","yen"),text}))})),
  months:list(shape<YearMonth>({month:count,leap:flag,from:text,to:text,palace:text,name:text,tone,text})),
  limits:maybe(text),
});

const order=["Tý","Sửu","Dần","Mão","Thìn","Tỵ","Ngọ","Mùi","Thân","Dậu","Tuất","Hợi"];
/** Where the palace of a branch stands in the square of a chart, as a column and a row from 1 to 4. */
export const placeOf=(branch:string)=>palaceSlots[order.indexOf(branch)]??null;

/** The month a day falls in, or null when the day is outside the year that is read. */
export const monthOn=(months:YearMonth[],day:string)=>months.find(month=>month.from<=day && day<=month.to)??null;
/** 2027-02-06 as 6/2. The year is at the top of the page. */
export const shortDate=(iso:string)=>iso.split("-").slice(1).reverse().map(Number).join("/");
/** The marks a palace carries this year, short enough for a cell: Lộc, Kỵ, Mã. */
export const shortMark=(mark:string)=>mark.replace(/^Hóa (\S+) \(.*\)$/,"$1").replace(/^Lưu (?:Thiên )?/,"");
