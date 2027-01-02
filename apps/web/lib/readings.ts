/** Articles about one palace or one topic: asking for one, waiting for it and reading it with its evidence. A question
 *  about the chart is a reading too. */
import {accountRequests,AccountRequestError,hasId,object} from "./accounts.ts";
import {when} from "./format.ts";
import {count,flag,id,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {coverageNames} from "./chart-map.ts";
import {isBooks,isFacts,isLines,isStatements,some,words,type Book,type Fact,type Line,type Statement} from "./overview.ts";

export const palaces=["menh","phu_mau","phuc_duc","dien_trach","quan_loc","no_boc","thien_di","tat_ach","tai_bach",
  "tu_tuc","phu_the","huynh_de"] as const;
export type PalaceId=typeof palaces[number];
export const topicNames={cong_viec:"Công việc",quan_he:"Quan hệ",quan_ly_tien:"Quản lý tiền"} as const;
export type TopicId=keyof typeof topicNames;
export type SubjectId=PalaceId|TopicId;
export const isTopic=(id:string):id is TopicId=>id in topicNames;
/** What a reading is about, as a heading says it. */
export const subjectText=(id:string,name:string)=>`${isTopic(id)?"Chuyên đề":"Cung"} ${name}`;
const states=["queued","running","ready","needs_review","canceled"] as const;
export type ReadingState=typeof states[number];
const stops={
  failed_check:"Viết hai lần vẫn không qua được bước kiểm nên máy không hiện.",
  refused:"Mô hình từ chối viết về điều này.",
  cut:"Lời viết dài quá mức cho phép nên bị cắt giữa chừng, máy không hiện phần dở.",
  unavailable:"Gọi mô hình ba lần đều không được.",
  budget:"Đã chạm mức chi cho AI của tháng này trước khi viết.",
  off:"Phần này bị tắt trong lúc đang chờ.",
  overdue:"Chờ quá nửa giờ mà chưa tới lượt nên máy dừng lại.",
  consent:"Quyền xử lý bằng AI bị tắt trong lúc đang chờ.",
  source_revoked:"Một phần căn cứ bị thu hồi trong lúc đang chờ.",
  // The rest belong to questions only.
  not_in_books:"Trang chưa có đủ căn cứ về điều này ở lá số của bạn, nên máy không đoán thêm.",
  not_told:"Câu này chạm tới điều chúng tôi không luận, như bệnh tật, thai nghén, sống chết, kiện tụng, đầu tư, vay mượn hay cờ bạc.",
  not_about_chart:"Câu này không hỏi về lá số của bạn. Trang không luận cho người khác, và không chọn giúp màu sắc, con số hay ngày giờ.",
  need_help:"Có người sẵn sàng nghe bạn.",
} as const;
export type StopReason=keyof typeof stops;

/** What the sources say, what the writer concludes from it and what to do. The last two are empty in the oldest articles. */
export type Claim={title:string;interpretation:string;insight:string;advice:string;facts:Fact[];statements:string[]};
export type Summary={text:string;facts:Fact[];statements:string[]};
/** An answer, or an article from before there were essays. */
export type Article={version:1;claims:Claim[];summary:Summary|null;limitations:string[];next_question:string;withdrawn:number};
/** One part of an essay. why and facts are what it rests on, for those who ask. */
export type EssaySection={title:string;paragraphs:string[];why:{title:string;text:string}[];facts:Fact[]};
export type Coverage="ready"|"partial";
/** An article written as one piece of prose from the points that fit the chart. */
export type Essay={version:2;summary:string;sections:EssaySection[];follow_ups:string[];coverage:Coverage;limits:string|null;
  points_version:string;withdrawn:number};
/** A palace the book itself says to read along, with the words and the page where it says so. */
export type Related={palace:{id:string;name:string};basis:{source:string;page:number;quote:string};statements:Statement[]};
export type Evidence={facts:Line[];links:Line[];statements:Statement[];hidden:number;related:Related[]};
export type ReadingSummary={id:string;palace:SubjectId;state:ReadingState;reason:StopReason|null;created_at:string;
  finished_at:string|null};
export type Reading=ReadingSummary & {profile_id:string;palace_name:string;simulated:boolean;model:string;
  reader:string|null;prompt:string;
  knowledge_version:string;rules_version:string;chart_version_id:string;sources:Book[];evidence:Evidence;
  article:Article|Essay|null;
  /** What was asked, or null for an article. */
  question:string|null};
export type Turns={per_day:number;left:number;next_at:string|null};
type Choice<Id>={id:Id;name:string;statements:number;own:number;enough:boolean};
/** coverage: how far an essay about this is founded, or null where the way before is still in use. */
export type PalaceChoice=Choice<PalaceId> & {coverage:Coverage|null};
export type TopicChoice=Choice<TopicId> & {about:string;coverage:Coverage|null};
/** Whether anything is taken in right now. The switch is only one reason for it. */
export type Gate="on"|"off"|"budget";
/** Null where nothing is sold. Otherwise a section has to be open before an article can be asked for. */
export type BoardShop={mode:"open"|"paused";open:SubjectId[];balance:number};
export type ReadingBoard={state:Gate;simulated:boolean;consent:boolean;turns:Turns;shop:BoardShop|null;
  palaces:PalaceChoice[];topics:TopicChoice[];items:ReadingSummary[]};

export const isSubject=one<SubjectId>(...palaces,...names(topicNames));
export const isGate=one<Gate>("on","off","budget");
export const isTurns=shape<Turns>({per_day:count,left:count,next_at:maybe(text)});
export const summary={id,palace:isSubject,state:one(...states),reason:maybe(one(...names(stops))),created_at:text,
  finished_at:maybe(text)};
export const isEvidence=shape<Evidence>({facts:isLines,links:isLines,statements:isStatements,hidden:count,
  related:list(shape<Related>({
    palace:shape<Related["palace"]>({id:text,name:words}),
    basis:shape<Related["basis"]>({source:text,page:count,quote:words}),
    statements:isStatements,
  }))});
const grounds={facts:isFacts,statements:some(words)};
const version=<N extends number>(wanted:N):Guard<N>=>(value):value is N=>value===wanted;
const isCoverage=one<Coverage>("ready","partial");
export const isArticle=shape<Article>({version:version(1),
  claims:list(shape<Claim>({title:text,interpretation:words,insight:text,advice:text,...grounds})),
  summary:maybe(shape<Summary>({text:words,...grounds})),
  limitations:list(text),next_question:text,withdrawn:count,
});
const isEssay=shape<Essay>({version:version(2),summary:words,
  sections:list(shape<EssaySection>({title:words,paragraphs:some(words),
    why:list(shape<EssaySection["why"][number]>({title:words,text:words})),facts:isFacts})),
  follow_ups:list(words),coverage:isCoverage,limits:maybe(words),points_version:text,withdrawn:count});
export const isWriting:Guard<Article|Essay>=(value):value is Article|Essay=>isArticle(value) || isEssay(value);
/** What an article and an answer have in common. */
export const written={...summary,profile_id:id,palace_name:words,simulated:flag,model:text,reader:maybe(text),
  prompt:text,knowledge_version:text,rules_version:text,chart_version_id:text};
const isShape=shape<Reading>({...written,article:maybe(isWriting),sources:isBooks,evidence:isEvidence,question:maybe(words)});
const choice={name:words,statements:count,own:count,enough:flag};
export const isTrade=one<BoardShop["mode"]>("open","paused");
const isBoard=shape<ReadingBoard>({state:isGate,simulated:flag,consent:flag,turns:isTurns,
  shop:maybe(shape<BoardShop>({mode:isTrade,open:list(isSubject),balance:count})),
  palaces:list(shape<PalaceChoice>({...choice,id:one(...palaces),coverage:maybe(isCoverage)})),
  topics:list(shape<TopicChoice>({...choice,id:one(...names(topicNames)),about:words,coverage:maybe(isCoverage)})),
  items:list(shape<ReadingSummary>(summary))});

/** Every statement an article may rest on: about the palace itself, then about those read along. */
export const allStatements=({statements,related}:Evidence)=>[...statements,...related.flatMap(item=>item.statements)];
/** An article is shown with its ground or not at all. Each part of an essay brings its own. */
export function hasGround({state,evidence,article}:{state:ReadingState;evidence:Evidence;article:Article|Essay|null}) {
  if ((article!==null)!==(state==="ready")) return false;
  const shown=new Set(allStatements(evidence).map(item=>item.id));
  return !article || article.version===2 || [...article.claims,...article.summary?[article.summary]:[]]
    .every(part=>part.statements.every(item=>shown.has(item)));
}
const isReading:Guard<Reading>=(value):value is Reading=>{
  if (!isShape(value) || !hasGround(value)) return false;
  const books=new Set(value.sources.map(book=>book.id));
  return allStatements(value.evidence).every(item=>books.has(item.source));
};

const refusals:Record<string,string>={
  AI_OFF:"Phần viết bài đang tạm tắt. Bài đã viết vẫn đọc được.",
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này nên chưa nhận bài mới. Bạn không mất lượt.",
  NO_TURNS_LEFT:"Trang tạm ngừng nhận bài mới của bạn, vì bạn đã hết lượt của 24 giờ hoặc đã xin rất nhiều lần. "+
    "Bài đã viết vẫn đọc được.",
  CONSENT_REQUIRED:"Cần bạn đồng ý cho xử lý dữ liệu bằng AI trước.",
  NOT_ENOUGH_EVIDENCE:"Chưa đủ căn cứ về phần này nên máy không viết bài. Cung nào cũng đọc được ở mục Bản đồ.",
  PAYMENT_REQUIRED:"Phần này chưa mở cho lá số này nên chưa đọc hay xin bài được.",
};
/** The same where sections are bought: there are no free turns to speak of. */
export const soldRefusals:Record<string,string>={
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này nên chưa nhận bài mới. Phần đã mở vẫn giữ nguyên.",
  NO_TURNS_LEFT:"Bạn đã xin nhiều bài trong 24 giờ qua nên trang tạm chưa nhận thêm. Phần đã mở vẫn giữ nguyên.",
};
/** Names the refusal, so a page can do more than show its words. An unknown code falls back on the status. */
export class RefusedError extends AccountRequestError {
  constructor(status:number,readonly code:string,words:Record<string,string>) {
    super(status);
    this.message=words[code]??this.message;
  }
}
export const reworded=(failure:unknown,words:Record<string,string>)=>
  failure instanceof RefusedError && words[failure.code]?new RefusedError(failure.status,failure.code,words):failure;
export const refusing=(words:Record<string,string>)=>async(response:Response)=>{
  const data:unknown=await response.json().catch(()=>null);
  return new RefusedError(response.status,object(data) && text(data.code)?data.code:"",words);
};

export function path(ident:string,before:string,after="") {
  if (!hasId(ident)) throw new AccountRequestError(422);
  return before+ident+after;
}
export function readingClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refusing(refusals));
  return {
    async board(profile:string,signal?:AbortSignal) {
      return json(path(profile,"/v1/profiles/","/readings"),{signal},isBoard);
    },
    async read(ident:string,signal?:AbortSignal) {
      return json(path(ident,"/v1/readings/"),{signal},isReading);
    },
    ask:(profile_id:string,palace:SubjectId,key:string,signal?:AbortSignal)=>
      json("/v1/readings",{method:"POST",body:{profile_id,palace},key,signal},isReading),
  };
}
export const readingApi=readingClient();

/** A request keeps its key until it is answered. Sent twice, it is still one article and one turn. */
export function askKey(make:()=>string=()=>crypto.randomUUID()) {
  const open=new Map<string,string>();
  return {
    of(what:string) {
      const key=open.get(what)??make();
      open.set(what,key);
      return key;
    },
    done:(what:string)=>void open.delete(what),
  };
}

/** How much there is to write from. */
export const amountText=({statements,enough,coverage}:Choice<SubjectId> & {coverage?:Coverage|null})=>
  coverage?coverageNames[coverage].toLowerCase():enough?`${statements} căn cứ`:"chưa đủ căn cứ";
/** How a palace reads in the list of choices. */
export const palaceText=(item:PalaceChoice)=>`${item.name} (${amountText(item)})`;
/** Said before a turn is spent: some choices have nothing that sets this person apart. */
export const ownText=({statements,own,coverage}:Pick<PalaceChoice,"statements"|"own"> & {coverage?:Coverage|null})=>
  coverage==="ready"?"Bài dựa vào các sao, Tứ Hóa và những cung liên quan trên lá số của bạn."
  :coverage?"Dữ kiện trên lá số đã đủ. Một phần lời giải nghĩa dựa trên tính chung của sao, bài sẽ ghi rõ điều đó."
  :own?`Trong ${statements} căn cứ có ${own} điều riêng của bạn: phụ tinh, Tứ Hóa, Tuần, Triệt, tuổi hoặc giới tính.`
  :"Chưa có căn cứ nào riêng cho bạn, nên bài chỉ nói điều chung cho những người có cùng chính tinh ở cùng vị trí cung.";
export const isPending=(state:ReadingState)=>state==="queued" || state==="running";
/** What somebody can do next who wants to read about one subject. An article that is there comes first, also while another
 *  one is on its way. failed carries the last try. */
export type Step={kind:"read"|"wait"|"write"|"failed"|"locked"|"missing";item:ReadingSummary|null};
export function stepFor({items,shop,palaces,topics}:Pick<ReadingBoard,"items"|"shop"|"palaces"|"topics">,about:SubjectId):Step {
  const enough=[...palaces,...topics].some(item=>item.id===about && item.enough);
  if (shop && !shop.open.includes(about)) return {kind:enough?"locked":"missing",item:null};
  const mine=items.filter(item=>item.palace===about);
  const ready=mine.find(item=>item.state==="ready"),going=mine.find(item=>isPending(item.state));
  if (ready) return {kind:"read",item:ready};
  if (going) return {kind:"wait",item:going};
  if (!enough) return {kind:"missing",item:null};
  return mine[0]?{kind:"failed",item:mine[0]}:{kind:"write",item:null};
}
/** The palaces beside one in the ring of twelve. A topic has none. */
export function besides(about:SubjectId):{before:PalaceId;after:PalaceId}|null {
  const at=palaces.findIndex(item=>item===about);
  return at<0?null:{before:palaces[(at+11)%12]!,after:palaces[(at+1)%12]!};
}
/** Tật Ách is never sold by itself and never asked about: it comes along with the whole chart. */
export const silent:SubjectId="tat_ach";
export const progressText=(state:ReadingState)=>state==="queued"?"Bài đang chờ tới lượt…":
  "Mô hình đang viết. Máy kiểm căn cứ và từ ngữ, rồi một AI thứ hai đọc lại trước khi hiện…";
/** Code checks IDs, names and words. A second model reads for sense, and it is no expert. */
export const checkedText="Máy kiểm phần nào của bài cũng dựa vào dữ kiện có thật trên lá số và không có lời cấm. "+
  "Một AI thứ hai đọc lại từng phần và bỏ chỗ nó thấy trái căn cứ. Cả hai đều có thể sót và không thay được "+
  "người có chuyên môn. Mục “Vì sao luận như vậy?” cho bạn xem lý do và dữ kiện của từng phần.";
/** Who has been over a finished article or answer. */
export const readText=({simulated,reader}:Pick<Reading,"simulated"|"reader">,what="Bài")=>simulated?
  `${what} do mô hình giả lập viết để thử. Nội dung không có giá trị luận giải.`:
  reader?`${what} do AI viết từ dữ kiện lá số của bạn, máy kiểm căn cứ và từ ngữ, một AI khác đọc lại. Chưa có người có `+
    "chuyên môn đọc lại.":
  `${what} do AI viết. Máy chỉ kiểm được căn cứ và từ ngữ, không kiểm được lời giải có đúng ý. Chưa có người có `+
    "chuyên môn đọc lại.";
/** Whether an article has waited longer than usual. The server ends the wait by itself after half an hour. */
export const isLate=(created_at:string,now=Date.now())=>now-Date.parse(created_at)>5*60*1000;
/** What somebody still has when nothing was delivered: a turn of the day, a section that was opened, a question. */
export const kept={
  turn:"Bạn không mất lượt.",
  section:"Phần này vẫn mở, bạn xin bài lại được.",
  question:"Câu hỏi này không bị trừ.",
} as const;
export const stopText=(reason:StopReason,still:string=kept.turn)=>`${stops[reason]} ${still}`;
export const stateNames:Record<ReadingState,string>={
  queued:"Đang chờ",running:"Đang viết",ready:"Đã xong",needs_review:"Không hiện được",canceled:"Đã dừng",
};

/** The server also limits how often somebody asks, whatever comes of it, and does not say which limit it was. */
export function turnsText({per_day,left,next_at}:Turns) {
  if (!per_day) return "Hiện chưa mở lượt viết bài nào.";
  if (left) return `Còn ${left} trong ${per_day} lượt của 24 giờ. Bài không hoàn thành thì không tính lượt.`;
  return `Trang tạm ngừng nhận bài mới của bạn, vì bạn đã hết ${per_day} lượt của 24 giờ hoặc đã xin rất nhiều lần.${
    next_at?` Bạn xin tiếp được từ ${when(next_at)}.`:""}`;
}

/** Where sections are bought the turns only keep one person from asking without end. Null while there are some. */
export const limitText=({left,next_at}:Turns)=>left?null:
  `Bạn đã xin nhiều bài trong 24 giờ qua nên trang tạm chưa nhận thêm. Phần đã mở vẫn giữ nguyên.${
    next_at?` Bạn xin tiếp được từ ${when(next_at)}.`:""}`;

/** Why nothing can be asked for now, or null when it can. */
export function unavailableText({state,palaces,topics}:ReadingBoard) {
  if (state==="off") return refusals.AI_OFF!;
  if (state==="budget") return "Đã chạm mức chi cho AI của tháng này nên tạm ngừng nhận bài mới. Bài đã viết vẫn đọc được.";
  return [...topics,...palaces].some(item=>item.enough)?null:"Chưa phần nào có đủ căn cứ để viết bài. Cung nào cũng đọc được ở mục Bản đồ.";
}
