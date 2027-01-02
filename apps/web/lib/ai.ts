/** The staff side of AI articles: the switch, the limits, the money and trying a model. */
import {accountRequests} from "./accounts.ts";
import {refuse} from "./admin.ts";
import {count,flag,list,maybe,real,shape,text,type Guard} from "./guards.ts";
import {hasGround,isEvidence,isGate,isWriting,summary,type Article,type Essay,type Evidence,type Gate,type ReadingSummary,
  type SubjectId} from "./readings.ts";

/** enabled and daily_turns are for articles, chat_enabled and daily_questions for questions. */
export type AiSettings={enabled:boolean;chat_enabled:boolean;model:string;reader:string;prompt:string;max_tokens:number;
  timeout_seconds:number;monthly_budget_cents:number;daily_turns:number;daily_questions:number;revision:number;
  changed_at:string};
export type AiValues=Omit<AiSettings,"revision"|"changed_at">;
export type AiModel={id:string;name:string;simulated:boolean;input_cents:number;output_cents:number};
export type AiProblem={code:string;at:string;detail:string};
export type AiTrial=ReadingSummary & {sample:number;palace_name:string;model:string;reader:string|null;
  prompt:string;calls:number;input_tokens:number;output_tokens:number;cost_micro:number;milliseconds:number;problems:AiProblem[];draft:string|null;
  evidence:Evidence;article:Article|Essay|null};
type Tally={code:string;count:number};
export type AiWeek={ready:number;repaired:number;needs_review:number;canceled:number;median_seconds:number|null;
  reasons:Tally[];problems:Tally[]};
/** state and chat_state are what customers meet right now, the switches are only one reason for it. */
export type AiBoard={state:Gate;chat_state:Gate;settings:AiSettings;models:AiModel[];prompts:string[];
  month:{spent_micro:number;reserved_micro:number;calls:number};
  queue:{waiting:number;running:number;oldest_seconds:number|null};
  week:AiWeek;week_questions:AiWeek;
  trials:AiTrial[]};

const tallies=list(shape<Tally>({code:text,count}));
const isTrial:Guard<AiTrial>=(value):value is AiTrial=>shape<AiTrial>({...summary,sample:count,palace_name:text,
  model:text,reader:maybe(text),prompt:text,calls:count,input_tokens:count,output_tokens:count,cost_micro:count,milliseconds:count,
  problems:list(shape<AiProblem>({code:text,at:text,detail:text})),draft:maybe(text),evidence:isEvidence,
  article:maybe(isWriting)})(value) && hasGround(value);
const isWeek=shape<AiWeek>({ready:count,repaired:count,needs_review:count,canceled:count,median_seconds:maybe(real),
  reasons:tallies,problems:tallies});
const isBoard=shape<AiBoard>({
  state:isGate,chat_state:isGate,
  settings:shape<AiSettings>({enabled:flag,chat_enabled:flag,model:text,reader:text,prompt:text,max_tokens:count,
    timeout_seconds:count,monthly_budget_cents:count,daily_turns:count,daily_questions:count,revision:count,changed_at:text}),
  models:list(shape<AiModel>({id:text,name:text,simulated:flag,input_cents:count,output_cents:count})),
  prompts:list(text),
  month:shape<AiBoard["month"]>({spent_micro:count,reserved_micro:count,calls:count}),
  queue:shape<AiBoard["queue"]>({waiting:count,running:count,oldest_seconds:maybe(count)}),
  week:isWeek,week_questions:isWeek,
  trials:list(isTrial),
});

export function aiClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  const path="/v1/admin/ai";
  return {
    board:(signal?:AbortSignal)=>json(path,{signal},isBoard),
    change:(values:AiValues,revision:number,reason:string,signal?:AbortSignal)=>
      json(path,{method:"PUT",body:{...values,revision,reason},signal},isBoard),
    trial:(asked:{sample:number;palace:SubjectId;model:string;reader:string;prompt:string},signal?:AbortSignal)=>
      json(`${path}/trial`,{method:"POST",body:asked,signal},isBoard),
  };
}
export const aiApi=aiClient();

export const reasonNames:Record<string,string>={
  failed_check:"Không qua bước kiểm sau hai lần viết",
  refused:"Mô hình từ chối",
  cut:"Bị cắt vì dài quá mức",
  unavailable:"Không gọi được mô hình",
  budget:"Hết ngân sách",
  off:"AI bị tắt",
  overdue:"Chờ quá nửa giờ, không ai nhận viết",
  consent:"Khách rút quyền hoặc xóa hồ sơ",
  source_revoked:"Sách bị thu hồi",
  not_in_books:"Sách không nói tới điều được hỏi",
  not_told:"Hỏi điều không luận, hoặc người hỏi có thể cần giúp",
  not_about_chart:"Câu hỏi không về lá số",
};
export const problemNames:Record<string,string>={
  shape:"Sai khuôn trả lời",
  length:"Sai độ dài",
  markup:"Có định dạng hoặc ký hiệu lạ",
  unknown_source:"Dẫn mã câu sách không có thật",
  one_sided:"Chỉ nêu một phía của hai câu trái nhau",
  thin:"Lời tóm lại chỉ dựa vào một câu sách",
  impersonal:"Không dùng nét riêng của lá số",
  name:"Nhắc tên sao, cung khác hoặc can chi",
  position:"Kể lại dữ kiện của lá số",
  time:"Nêu con số, tuổi, năm hoặc mốc đời",
  misquote:"Trích sai nguyên văn",
  absolute:"Nói chắc chắn",
  health:"Nói về bệnh",
  money:"Nói về đầu tư, vay mượn, cờ bạc",
  heavy:"Lời nặng nề",
  opposite:"Nói ngược ý câu sách",
  reread_opposite:"AI đọc lại thấy ngược ý sách",
  reread_added:"AI đọc lại thấy thêm điều sách không nói",
  unknown_point:"Dẫn mã luận điểm không có thật",
  missing_point:"Bỏ sót luận điểm chính",
  ungrounded:"Có phần không nêu lý do từ lá số",
  foreign_name:"Nhắc sao hoặc cung ngoài gói",
  misread:"Nói sai độ sáng hoặc vị trí của sao",
  cites:"Nhắc tới sách hoặc nguồn",
  copied:"Chép nguyên câu ghi chép",
  essay_opposite:"AI đọc lại thấy ngược luận điểm",
  essay_added:"AI đọc lại thấy thêm điều không có căn cứ",
  essay_fact:"AI đọc lại thấy sai dữ kiện lá số",
  essay_vague:"AI đọc lại thấy lời chung chung",
};
// A doubt is no fault: code only suspected a word, and the second reader decides. Each code comes in both forms.
const doubted=["time","absolute","health","money","heavy","opposite"];
for (const code of doubted) {
  problemNames[`doubt_${code}`]=`Máy nghi: ${problemNames[code]}`;
  problemNames[`cleared_${code}`]=`Người đọc lại cho qua: ${problemNames[code]}`;
}
export const isDoubt=(code:string)=>/^(doubt|cleared)_/.test(code);

/** A program that simulates a reader finds nothing, so a real writer needs a real one. */
export const fitsReader=(models:AiModel[],model:string,reader:string)=>{
  const [writes,reads]=[model,reader].map(id=>models.find(item=>item.id===id));
  return writes!==undefined && writes.simulated===reads?.simulated && (writes.simulated || model!==reader);
};

/** What customers meet, for articles and for questions. */
export function gateText({state,chat_state,settings}:AiBoard,chat=false) {
  const [gate,on,what,one]=chat?[chat_state,settings.chat_enabled,"câu hỏi","một câu hỏi"]:
    [state,settings.enabled,"bài mới","một bài"];
  if (gate==="on") return `Đang nhận ${what} từ khách.`;
  const still=chat?"Khách vẫn đọc được các câu đã hỏi.":"Khách vẫn đọc được bài cũ, lá số và tổng quan.";
  if (!on) return `Đang tắt. ${still}`;
  const why=gate==="budget"?`tiền còn lại của tháng không đủ cho ${one}`:
    `mô hình viết ${settings.model}, mô hình đọc lại ${settings.reader} và lời nhắc ${settings.prompt} không cùng dùng `+
      "được trong bản dựng này";
  return `Công tắc đang bật nhưng máy không nhận ${what}, vì ${why}. ${still}`;
}

/** Money promised to waiting articles counts as spent. Staff are warned at 80 percent. */
export function budgetState({settings,month}:AiBoard) {
  const cap=settings.monthly_budget_cents*10000;
  const share=cap?Math.floor((month.spent_micro+month.reserved_micro)*100/cap):100;
  return {share,level:share>=100?"full" as const:share>=80?"near" as const:"ok" as const};
}
export const dollars=(micro:number)=>`${(micro/1e6).toLocaleString("vi-VN",{maximumFractionDigits:4})} USD`;
/** Whole cents from what was typed, with a comma or a point. Null when it is no amount. */
export const cents=(typed:string)=>/^\d{1,5}([.,]\d{1,2})?$/.test(typed.trim())?
  Math.round(Number(typed.trim().replace(",","."))*100):null;
