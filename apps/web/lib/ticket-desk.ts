/** Tickets from the side of staff. Nothing here names the sender. */
import {accountRequests,AccountRequestError,hasId,object} from "./accounts.ts";
import {refuse} from "./admin.ts";
import {count,id,list,maybe,one,record,shape,text} from "./guards.ts";
import {places} from "./knowledge.ts";
import {branches,kinds as precision} from "./preview.ts";
import {topicNames} from "./readings.ts";
import {isKind,isState,type Kind,type TicketState} from "./tickets.ts";

export type TicketLine={id:string;code_start:string;kind:Kind;state:TicketState;created_at:string;updated_at:string};
export type TicketList={items:TicketLine[];total:number};
export type MadeWith=Record<"rules_version"|"palace"|"knowledge_version"|"prompt"|"model"|"reader",string|null>;
export type Ticket=TicketLine & {
  revision:number;made_with:MadeWith;message:string|null;answer:string|null;
  shared:"excerpt"|"birth"|null;excerpt:string|null;birth:Record<string,unknown>|null;
};
export type TicketChange={state:TicketState;answer:string|null;revision:number};

const line={id,code_start:text,kind:isKind,state:isState,created_at:text,updated_at:text};
const isList=shape<TicketList>({items:list(shape<TicketLine>(line)),total:count});
const word=maybe(text);
const isTicket=shape<Ticket>({
  ...line,revision:count,message:word,answer:word,shared:maybe(one("excerpt","birth")),excerpt:word,
  made_with:shape<MadeWith>({rules_version:word,palace:word,knowledge_version:word,prompt:word,model:word,reader:word}),
  birth:maybe(record((value):value is unknown=>value!==undefined)),
});

export function deskClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  const path=(ident:string)=>{
    if (!hasId(ident)) throw new AccountRequestError(422);
    return `/v1/admin/tickets/${ident}`;
  };
  return {
    /** Of a code only the start is used, even when somebody pastes the whole of it. */
    async list(state:TicketState|"",code:string,signal?:AbortSignal) {
      const start=code.trim().toUpperCase().slice(0,4);
      if (start && !/^[2-9A-HJ-NP-Z]{4}$/.test(start)) throw new CodeError();
      const query=new URLSearchParams({...(state && {state}),...(start && {code:start})}).toString();
      return json("/v1/admin/tickets"+(query && `?${query}`),{signal},isList);
    },
    async read(ident:string,signal?:AbortSignal) {
      return json(path(ident),{signal},isTicket);
    },
    async change(ident:string,body:TicketChange,signal?:AbortSignal) {
      return json(path(ident),{method:"PUT",body,signal},isTicket);
    },
  };
}
class CodeError extends AccountRequestError {
  constructor() {
    super(422);
    this.message="Hãy nhập bốn ký tự đầu của mã. Mã không có số 0, số 1, chữ I và chữ O.";
  }
}
export const deskApi=deskClient();

const labels:[keyof MadeWith,string][]=[
  ["rules_version","Quy tắc"],["palace","Cung hoặc chuyên đề"],["knowledge_version","Bản tri thức"],["prompt","Lời nhắc"],
  ["model","Mô hình viết"],["reader","Mô hình đọc lại"],
];
export const madeWith=(made:MadeWith):[string,string][]=>labels.flatMap(([key,label])=>{
  const value=made[key];
  if (value===null) return [];
  return [[label,key==="palace"?named({...places,...topicNames},value):value]];
});

const sexes={male:"Nam",female:"Nữ"};
const named=(labels:Record<string,string>,value:string)=>labels[value]??value;
/** The birth somebody sent along, in the words of the form it was typed into. */
export function birthLines(birth:Record<string,unknown>):[string,string][] {
  const {calendar,date,lunar,is_leap_month,time,sex}=birth;
  const lines:[string,string][]=[["Lịch",calendar==="lunar"?"Âm":"Dương"]];
  if (text(date)) lines.push(["Ngày",date]);
  if (object(lunar)) lines.push(["Ngày âm",`${String(lunar.day)}/${String(lunar.month)}/${String(lunar.year)}`+
    (lunar.is_leap_month===true || is_leap_month===true?", tháng nhuận":"")]);
  if (object(time)) {
    const [kind,branch]=[String(time.kind),String(time.branch)];
    lines.push(["Giờ",`${text(time.local)?time.local:named(branches,branch)}, ${named(precision,kind).toLowerCase()}`]);
  }
  if (text(sex)) lines.push(["Giới tính",named(sexes,sex)]);
  return lines;
}
