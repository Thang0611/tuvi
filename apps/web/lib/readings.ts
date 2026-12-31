/** Articles about one palace: asking for one, waiting for it and reading it with its evidence. */
import {accountRequests,AccountRequestError,hasId,object} from "./accounts.ts";
import {when} from "./format.ts";
import {count,flag,id,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {isBooks,isFacts,isLines,isStatements,some,words,type Book,type Fact,type Line,type Statement} from "./overview.ts";

export const palaces=["menh","phu_mau","phuc_duc","dien_trach","quan_loc","no_boc","thien_di","tat_ach","tai_bach",
  "tu_tuc","phu_the","huynh_de"] as const;
export type PalaceId=typeof palaces[number];
const states=["queued","running","ready","needs_review","canceled"] as const;
export type ReadingState=typeof states[number];
const stops={
  failed_check:"Viết hai lần vẫn không qua được bước kiểm nên máy không hiện bài.",
  refused:"Mô hình từ chối viết về cung này.",
  cut:"Bài viết dài quá mức cho phép nên bị cắt giữa chừng, máy không hiện bài dở.",
  unavailable:"Gọi mô hình ba lần đều không được.",
  budget:"Đã chạm mức chi cho AI của tháng này trước khi bài được viết.",
  off:"Phần viết bài bị tắt trong lúc bài đang chờ.",
  overdue:"Bài chờ quá nửa giờ mà chưa tới lượt nên máy dừng lại.",
  consent:"Quyền xử lý bằng AI bị tắt trong lúc bài đang chờ.",
  source_revoked:"Sách làm căn cứ bị thu hồi trong lúc bài đang chờ.",
} as const;
export type StopReason=keyof typeof stops;

export type Claim={interpretation:string;facts:Fact[];statements:string[]};
export type Article={claims:Claim[];limitations:string[];next_question:string;withdrawn:number};
export type Evidence={facts:Line[];links:Line[];statements:Statement[];hidden:number};
export type ReadingSummary={id:string;palace:PalaceId;state:ReadingState;reason:StopReason|null;created_at:string;
  finished_at:string|null};
export type Reading=ReadingSummary & {profile_id:string;palace_name:string;simulated:boolean;model:string;prompt:string;
  knowledge_version:string;rules_version:string;chart_version_id:string;sources:Book[];evidence:Evidence;
  article:Article|null};
export type Turns={per_day:number;left:number;next_at:string|null};
export type PalaceChoice={id:PalaceId;name:string;statements:number;own:number;enough:boolean};
export type ReadingBoard={state:"on"|"off"|"budget";simulated:boolean;consent:boolean;turns:Turns;palaces:PalaceChoice[];
  items:ReadingSummary[]};

export const summary={id,palace:one(...palaces),state:one(...states),reason:maybe(one(...names(stops))),created_at:text,
  finished_at:maybe(text)};
export const isEvidence=shape<Evidence>({facts:isLines,links:isLines,statements:isStatements,hidden:count});
export const isArticle=shape<Article>({
  claims:list(shape<Claim>({interpretation:words,facts:isFacts,statements:some(words)})),
  limitations:list(text),next_question:text,withdrawn:count,
});
const isShape=shape<Reading>({...summary,profile_id:id,palace_name:words,simulated:flag,model:text,prompt:text,
  knowledge_version:text,rules_version:text,chart_version_id:text,sources:isBooks,evidence:isEvidence,
  article:maybe(isArticle)});
const isBoard=shape<ReadingBoard>({state:one("on","off","budget"),simulated:flag,consent:flag,
  turns:shape<Turns>({per_day:count,left:count,next_at:maybe(text)}),
  palaces:list(shape<PalaceChoice>({id:one(...palaces),name:words,statements:count,own:count,enough:flag})),
  items:list(shape<ReadingSummary>(summary))});

/** An article is shown with its ground or not at all. */
export function hasGround({state,evidence,article}:{state:ReadingState;evidence:Evidence;article:Article|null}) {
  if ((article!==null)!==(state==="ready")) return false;
  const shown=new Set(evidence.statements.map(item=>item.id));
  return !article || article.claims.every(claim=>claim.statements.every(item=>shown.has(item)));
}
const isReading:Guard<Reading>=(value):value is Reading=>{
  if (!isShape(value) || !hasGround(value)) return false;
  const books=new Set(value.sources.map(book=>book.id));
  return value.evidence.statements.every(item=>books.has(item.source));
};

const refusals:Record<string,string>={
  AI_OFF:"Phần viết bài đang tạm tắt. Bài đã viết vẫn đọc được.",
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này nên chưa nhận bài mới. Bạn không mất lượt.",
  NO_TURNS_LEFT:"Bạn đã dùng hết lượt của 24 giờ. Bài đã viết vẫn đọc được.",
  CONSENT_REQUIRED:"Cần bạn đồng ý cho xử lý dữ liệu bằng AI trước.",
  NOT_ENOUGH_EVIDENCE:"Chưa đủ câu sách về cung này nên máy không viết bài. Hãy chọn cung khác.",
};
class ReadingError extends AccountRequestError {
  constructor(status:number,code:string) {
    super(status);
    this.message=refusals[code]??this.message;
  }
}
async function refuse(response:Response) {
  const data:unknown=await response.json().catch(()=>null);
  return new ReadingError(response.status,object(data) && text(data.code)?data.code:"");
}

export function readingClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  function path(ident:string,before:string,after="") {
    if (!hasId(ident)) throw new AccountRequestError(422);
    return before+ident+after;
  }
  return {
    async board(profile:string,signal?:AbortSignal) {
      return json(path(profile,"/v1/profiles/","/readings"),{signal},isBoard);
    },
    async read(ident:string,signal?:AbortSignal) {
      return json(path(ident,"/v1/readings/"),{signal},isReading);
    },
    ask:(profile_id:string,palace:PalaceId,key:string,signal?:AbortSignal)=>
      json("/v1/readings",{method:"POST",body:{profile_id,palace},key,signal},isReading),
  };
}
export const readingApi=readingClient();

/** A request keeps its key until it is answered. Sent twice, it is still one article and one turn. */
export function askKey(make:()=>string=()=>crypto.randomUUID()) {
  const open=new Map<string,string>();
  return {
    of(palace:string) {
      const key=open.get(palace)??make();
      open.set(palace,key);
      return key;
    },
    done:(palace:string)=>void open.delete(palace),
  };
}

/** How a palace reads in the list of choices. */
export const palaceText=({name,statements,enough}:PalaceChoice)=>
  `${name} (${enough?`${statements} câu sách`:"chưa đủ câu sách"})`;
/** Said before a turn is spent: some palaces have nothing that sets this person apart. */
export const ownText=({statements,own}:PalaceChoice)=>own
  ?`Trong ${statements} câu có ${own} câu dựa vào nét riêng của bạn: phụ tinh, Tứ Hóa, Tuần, Triệt, tuổi hoặc giới tính.`
  :"Không câu nào dựa vào nét riêng của bạn, nên bài chỉ nói điều chung cho những người có cùng chính tinh ở cùng vị trí cung.";
/** Why the list of statements may be longer than what an article was written from. */
export const keptText="Câu chỉ nói về tuổi, giới tính hay Mệnh và Cục, câu chỉ xét thuận nghịch và câu về sức khỏe, tiền bạc "+
  "thì chỉ hiện ở đây cho bạn đọc, máy không gửi cho AI.";
export const isPending=(state:ReadingState)=>state==="queued" || state==="running";
export const progressText=(state:ReadingState)=>state==="queued"?"Bài đang chờ tới lượt…":
  "Mô hình đang viết. Máy sẽ kiểm câu dẫn và từ ngữ trước khi hiện…";
/** The code checks IDs, quotation marks and words. It does not understand what a sentence claims. */
export const checkedText="Máy kiểm được ý nào cũng dẫn câu sách có thật, chữ trích đúng nguyên văn và không có lời cấm. "+
  "Máy không kiểm được lời giải có sát ý câu sách hay không, nên bạn hãy đọc cả câu sách in cạnh mỗi ý.";
/** Whether an article has waited longer than usual. The server ends the wait by itself after half an hour. */
export const isLate=(created_at:string,now=Date.now())=>now-Date.parse(created_at)>5*60*1000;
export const stopText=(reason:StopReason)=>`${stops[reason]} Bạn không mất lượt.`;
export const stateNames:Record<ReadingState,string>={
  queued:"Đang chờ",running:"Đang viết",ready:"Đã xong",needs_review:"Không hiện được",canceled:"Đã dừng",
};

export function turnsText({per_day,left,next_at}:Turns) {
  if (!per_day) return "Hiện chưa mở lượt viết bài nào.";
  if (left) return `Còn ${left} trong ${per_day} lượt của 24 giờ. Bài không hoàn thành thì không tính lượt.`;
  return `Đã dùng hết ${per_day} lượt của 24 giờ.${next_at?` Có lượt mới lúc ${when(next_at)}.`:""}`;
}

/** Why nothing can be asked for now, or null when it can. */
export function unavailableText({state,palaces}:ReadingBoard) {
  if (state==="off") return refusals.AI_OFF!;
  if (state==="budget") return "Đã chạm mức chi cho AI của tháng này nên tạm ngừng nhận bài mới. Bài đã viết vẫn đọc được.";
  return palaces.some(item=>item.enough)?null:"Chưa cung nào có đủ câu sách để viết bài.";
}

/** What the chart has for a claim, on one line. The article itself never names a star. */
export function basisText(facts:Fact[]) {
  const shown=facts.slice(0,3).map(fact=>fact.text).join("; ");
  return `Lá số có: ${shown}${facts.length>3?` và ${facts.length-3} dữ kiện khác`:""}.`;
}

/** The statements a claim rests on, each with the title of its book. */
export function claimQuotes({evidence,sources}:Pick<Reading,"evidence"|"sources">,claim:Claim) {
  const titles=new Map(sources.map(book=>[book.id,book.title]));
  return evidence.statements.filter(item=>claim.statements.includes(item.id))
    .map(item=>({...item,title:titles.get(item.source)??""}));
}
