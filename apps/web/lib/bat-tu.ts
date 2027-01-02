/** Data of the `bat-tu` tool. The birth input is checked like the one of a Tử Vi profile. */
import {count,flag,list,maybe,one,shape,text,type Guard} from "./guards.ts";
import {initialDraft,prepare,type Draft,type Issue} from "./preview.ts";

export type BatTuDraft=Pick<Draft,"calendar"|"day"|"month"|"year"|"leap"|"kind"|"local"|"branch"|"sex"|"target_year">;
export const emptyDraft:BatTuDraft={calendar:"solar",day:"",month:"",year:"",leap:false,kind:"exact",local:"",
  branch:"",sex:"",target_year:""};

export function batTuRequest(draft:BatTuDraft):{body:Record<string,unknown>;issue?:never}|{issue:Issue;body?:never} {
  // The profile check wants a viewed year. Here it is optional, so stand in and take it out again.
  const checked=prepare({...initialDraft,...draft,target_year:draft.target_year||draft.year});
  if (checked.issue) {
    const {issue}=checked;
    // Without a viewed year, a complaint about it is really about the birth year.
    return {issue:issue.field==="target_year" && !draft.target_year ? {...issue,field:"year"} : issue};
  }
  const body:Record<string,unknown>={...checked.payload,system:"bat_tu"};
  if (!draft.target_year) delete body.target_year;
  return {body};
}

/** The field of the form that a 422 of the server is about. */
export function formField(field:string,draft:BatTuDraft):Issue["field"] {
  if (field==="date") return "day";
  if (field==="lunar") return draft.leap?"leap":"day";
  if (field==="time") return draft.kind==="branch"?"branch":draft.kind==="unknown"?"kind":"local";
  if (field==="zone") return "kind";
  return field==="sex" || field==="target_year" ? field : "body";
}

export const elementNames=["Kim","Mộc","Thủy","Hỏa","Thổ"] as const;
export type Element=typeof elementNames[number];
const element=one<Element>(...elementNames);
export type PillarKey="year"|"month"|"day"|"hour";
const pillarKey=one<PillarKey>("year","month","day","hour");
const source=one("can","chi","tang_can");

export type Hidden={stem:string;element:Element;ten_god:string};
export type Parts={stem:string;branch:string;stem_element:Element;branch_element:Element;polarity:string;
  nap_am:string;nap_am_element:Element;ten_god:string;hidden:Hidden[]};
export type Pillar=Parts&{key:PillarKey;label:string};
export type Relation={kind:string;pillars:string[];names:string[]};
export type Count={element:Element;visible:number;hidden:number;
  sources:{pillar:PillarKey;source:"can"|"chi"|"tang_can";name:string}[]};
export type LuckPillar=Parts&{from_year:number;to_year:number;from_age:number;current:boolean};
export type Term={name:string;at:string};
export type BatTu={
  system:"bat_tu";version:string;status:"unverified";
  birth:{solar:string;lunar:{year:number;month:number;day:number;is_leap_month:boolean};time_precision:string};
  terms:{previous:Term;next:Term};
  day_master:{stem:string;element:Element;polarity:string};
  pillars:Pillar[];elements:Count[];relations:Relation[];
  luck:{reason:string;years:number;months:number;days:number;start_date:string;term:Term;approximate:boolean;
    pillars:LuckPillar[]};
  annual:(Parts&{year:number;starts:string;ends:string;relations:Relation[]})|null;
  strength:string;warnings:string[];reading:PillarsReading;
};
export type PillarPart={id:string;title:string;text:string;example:string|null;tip:string;watch:string|null;why:string};
type Tie={mark:string;text:string};
/** What the pillars say in everyday words. decade and year are there when a year was asked for and a period covers it. */
export type PillarsReading={version:string;parts:PillarPart[];ties:Tie[];
  decade:(PillarPart&{from_year:number;to_year:number})|null;year:(PillarPart&{year:number;ties:Tie[]})|null};

const parts={stem:text,branch:text,stem_element:element,branch_element:element,polarity:text,nap_am:text,
  nap_am_element:element,ten_god:text,hidden:list(shape<Hidden>({stem:text,element,ten_god:text}))};
const relation=shape<Relation>({kind:text,pillars:list(text),names:list(text)});
const term=shape<Term>({name:text,at:text});

const told={id:text,title:text,text,example:maybe(text),tip:text,watch:maybe(text),why:text};
const ties=list(shape<Tie>({mark:text,text}));
const isPillarsReading=shape<PillarsReading>({version:text,parts:list(shape<PillarPart>(told)),ties,
  decade:maybe(shape<NonNullable<PillarsReading["decade"]>>({...told,from_year:count,to_year:count})),
  year:maybe(shape<NonNullable<PillarsReading["year"]>>({...told,year:count,ties}))});

export const isBatTu:Guard<BatTu>=shape<BatTu>({
  system:one("bat_tu"),version:text,status:one("unverified"),
  birth:shape<BatTu["birth"]>({solar:text,time_precision:text,
    lunar:shape<BatTu["birth"]["lunar"]>({year:count,month:count,day:count,is_leap_month:flag})}),
  terms:shape<BatTu["terms"]>({previous:term,next:term}),
  day_master:shape<BatTu["day_master"]>({stem:text,element,polarity:text}),
  pillars:list(shape<Pillar>({...parts,key:pillarKey,label:text})),
  elements:list(shape<Count>({element,visible:count,hidden:count,
    sources:list(shape<Count["sources"][number]>({pillar:pillarKey,source,name:text}))})),
  relations:list(relation),
  luck:shape<BatTu["luck"]>({reason:text,years:count,months:count,days:count,start_date:text,term,approximate:flag,
    pillars:list(shape<LuckPillar>({...parts,from_year:count,to_year:count,from_age:count,current:flag}))}),
  annual:maybe(shape<NonNullable<BatTu["annual"]>>({...parts,year:count,starts:text,ends:text,relations:list(relation)})),
  strength:text,warnings:list(text),reading:isPillarsReading,
});

/** "2024-02-04 15:27" or "2024-02-04" as read in Vietnam. */
export function readDate(value:string) {
  const [day="",clock]=value.split(" ");
  const shown=day.split("-").reverse().join("/");
  return clock ? `${clock} ngày ${shown}` : shown;
}
