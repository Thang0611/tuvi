/** Questions about one chart and their answers. A question is a reading: the same states, stops and second reader. */
import {accountRequests,AccountRequestError} from "./accounts.ts";
import {when} from "./format.ts";
import {count,flag,id,list,maybe,shape,text} from "./guards.ts";
import {some,words} from "./overview.ts";
import {isGate,isPending,isSubject,isTopic,isTrade,isTurns,isWriting,path,refusing,written,type Article,type BoardShop,
  type Essay,type Gate,  type PalaceId,type Reading,type SubjectId,type Turns} from "./readings.ts";
import {isCard,type Card} from "./shop.ts";

/** The subject is unknown until the machine has read the question, and stays so when the question stops before that. */
export type Question=Omit<Reading,"sources"|"evidence"|"question"|"palace"|"palace_name"|"article"> & {
  question:string;palace:SubjectId|null;palace_name:string|null;article:Article|Essay|null;
};
/** Something there are enough statements about, with questions people may start from. */
export type Subject={id:SubjectId;name:string;questions:string[]};
export type Thread={id:string;created_at:string};
/** Null where nothing is sold. questions_left: those of this chart, today's of its card and those for any chart together. */
export type ThreadShop=Pick<BoardShop,"mode"> & {questions_left:number;card:Card|null};
export type ThreadBoard={state:Gate;simulated:boolean;consent:boolean;turns:Turns;shop:ThreadShop|null;
  subjects:Subject[];thread:Thread|null;
  /** messages holds the last fifty of them only, and none at all without the consent. */
  total:number;messages:Question[]};
/** Characters of a question, as on the server. */
export const shortest=3;
export const longest=500;

const isShape=shape<Question>({...written,article:maybe(isWriting),palace:maybe(isSubject),palace_name:maybe(words),question:words});
/** An answer names what it is about. A finished question has one, and no other. */
const isQuestion=(value:unknown):value is Question=>isShape(value) && (value.article!==null)===(value.state==="ready") &&
  (value.palace!==null)===(value.palace_name!==null) && (value.article===null || value.palace!==null);
const isThread=shape<Thread>({id,created_at:text});
const isBoard=shape<ThreadBoard>({state:isGate,simulated:flag,consent:flag,turns:isTurns,
  shop:maybe(shape<ThreadShop>({mode:isTrade,questions_left:count,card:maybe(isCard)})),
  subjects:list(shape<Subject>({id:isSubject,name:words,questions:some(words)})),
  thread:maybe(isThread),total:count,messages:list(isQuestion)});
const isGone=shape<{id:string}>({id});

const refusals:Record<string,string>={
  AI_OFF:"Phần hỏi đáp đang tạm tắt nên chưa nhận câu này. Bạn không mất lượt.",
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này nên chưa nhận câu này. Bạn không mất lượt.",
  NO_TURNS_LEFT:"Trang tạm ngừng nhận câu hỏi của bạn, vì bạn đã hết lượt của 24 giờ hoặc đã gửi rất nhiều lần. "+
    "Các câu đã hỏi vẫn đọc được.",
  CONSENT_REQUIRED:"Cần bạn đồng ý cho xử lý dữ liệu bằng AI trước.",
  NOT_ENOUGH_EVIDENCE:"Chưa đủ căn cứ về chuyện này ở lá số của bạn nên máy không trả lời. Hãy chọn chuyện khác.",
  QUESTION_RUNNING:"Câu trước còn đang được trả lời. Hãy chờ xong rồi gửi câu này.",
  NOT_TOLD:"Chúng tôi không luận về bệnh tật, thai nghén, sống chết hay kiện tụng. Nếu bạn lo về sức khỏe, hãy hỏi bác sĩ. "+
    "Câu này không được lưu lại và bạn không mất lượt.",
  INVALID_QUESTION:"Câu hỏi cần có từ 3 đến 500 ký tự.",
  QUESTIONS_USED_UP:"Lá số này đã hết câu hỏi, nên câu vừa viết chưa được gửi.",
};
/** The same where questions are bought: there are no free turns to speak of. */
export const soldRefusals:Record<string,string>={
  AI_OFF:"Phần hỏi đáp đang tạm tắt nên chưa nhận câu này. Câu hỏi không bị trừ.",
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này nên chưa nhận câu này. Câu hỏi không bị trừ.",
  NO_TURNS_LEFT:"Bạn đã gửi nhiều câu trong 24 giờ qua nên trang tạm chưa nhận thêm. Câu hỏi đã mua vẫn giữ nguyên.",
  NOT_TOLD:"Chúng tôi không luận về bệnh tật, thai nghén, sống chết hay kiện tụng. Nếu bạn lo về sức khỏe, hãy hỏi bác sĩ. "+
    "Câu này không được lưu lại và không bị trừ.",
};
/** Only a question can be sent again to open a new conversation. Anywhere else the profile itself is gone. */
const lost={...refusals,NOT_FOUND:"Cuộc hỏi đáp này vừa bị xóa ở nơi khác. Hãy gửi lại để mở cuộc mới."};

export function threadClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refusing(refusals));
  const asking=accountRequests(send,refusing(lost));
  return {
    async board(profile:string,signal?:AbortSignal) {
      return json(path(profile,"/v1/profiles/","/thread"),{signal},isBoard);
    },
    /** Opened twice, it is still the one conversation of this profile. */
    open:(profile_id:string,signal?:AbortSignal)=>
      json("/v1/threads",{method:"POST",body:{profile_id},signal},isThread),
    /** Without a subject the machine finds out by itself what the question is about. The reply holds the quotations too,
     *  but the page asks for them when somebody opens them. */
    async ask(thread:string,question:string,about:SubjectId|null,key:string,signal?:AbortSignal) {
      return asking.json(path(thread,"/v1/threads/","/messages"),{method:"POST",body:{text:question,about},key,signal},isQuestion);
    },
    /** Gone already, in another tab, is gone as well. */
    async delete(thread:string,signal?:AbortSignal) {
      await json(path(thread,"/v1/threads/"),{method:"DELETE",body:{},signal},isGone).catch(failure=>{
        if (!(failure instanceof AccountRequestError && failure.status===404)) throw failure;
      });
    },
  };
}
export const threadApi=threadClient();

/** The palaces in everyday words, as the suggested questions have them. Not everybody knows the names. */
const plain:Record<PalaceId,string>={
  menh:"Con người tôi",phu_mau:"Cha mẹ",phuc_duc:"Gia đình, dòng họ",dien_trach:"Nhà cửa",quan_loc:"Cách làm việc",
  no_boc:"Bạn bè, người làm cùng",thien_di:"Đi xa, ra ngoài",tat_ach:"Sức khỏe",tai_bach:"Kiếm tiền, giữ tiền",
  tu_tuc:"Con cái",phu_the:"Vợ chồng",huynh_de:"Anh chị em",
};
export const aboutText=(id:SubjectId,name:string)=>isTopic(id)?name:`${plain[id]} (cung ${name})`;

const last=<T>(items:readonly T[])=>items[items.length-1];
export const isWaiting=({messages}:ThreadBoard)=>messages.some(item=>isPending(item.state));
/** The board with a question that has just been asked, until the server says it all again. */
export function withQuestion(board:ThreadBoard,thread:Thread,asked:Question):ThreadBoard {
  const known=board.messages.some(item=>item.id===asked.id);
  return {...board,thread,total:board.total+(known?0:1),
    messages:known?board.messages.map(item=>item.id===asked.id?asked:item):[...board.messages,asked]};
}
/** The board without its conversation, so the next question opens one. */
export const emptied=(board:ThreadBoard):ThreadBoard=>({...board,thread:null,total:0,messages:[]});

/** What an answer itself proposes to ask next. */
const following=(article:Article|Essay)=>article.version===2?article.follow_ups:article.next_question?[article.next_question]:[];

export type Suggestion={text:string;about:SubjectId|null};
/** Stops that say something about the question itself. Asked again, it would end the same way. */
const answered=["not_in_books","not_told","not_about_chart","need_help"];
/** What the box may be filled with: a question the machine could not finish, what follows from the last answer, then
 *  questions of the chosen subject, or one of each when none is chosen. */
export function suggestions({subjects,messages}:ThreadBoard,about:SubjectId|null):Suggestion[] {
  const turn=last(messages);
  const goesOn=(text:string)=>({text,about:turn && subjects.some(item=>item.id===turn.palace)?turn.palace:null});
  const first=!turn || isPending(turn.state)?[]:
    turn.article?following(turn.article).map(goesOn):
    turn.reason && !answered.includes(turn.reason)?[goesOn(turn.question)]:[];
  const chosen=subjects.find(item=>item.id===about);
  const offered=chosen?chosen.questions.map(text=>({text,about:chosen.id})):
    subjects.slice(0,4).map(item=>({text:item.questions[0]!,about:item.id}));
  const told=messages.filter(item=>item.state==="ready").map(item=>item.question);
  return [...first,...offered.filter(item=>!told.includes(item.text) && !first.some(({text})=>text===item.text))];
}
/** Whether the box holds words of the reader's own. A suggestion would take their place, so none is offered then. */
export function hasOwnWords(board:ThreadBoard,text:string) {
  const offered=[null,...board.subjects.map(item=>item.id)].flatMap(about=>suggestions(board,about));
  return text.trim()!=="" && !offered.some(item=>item.text===text);
}

export const waitingText=({state,palace}:Pick<Question,"state"|"palace">)=>palace===null?"Đang đọc câu hỏi…":
  state==="queued"?"Câu hỏi đang chờ tới lượt…":
  "AI đang viết lời đáp. Máy kiểm căn cứ và từ ngữ, rồi một AI thứ hai đọc lại trước khi hiện…";
/** The server also limits how often somebody sends, whatever comes of it, and does not say which limit it was. */
export function questionTurns({per_day,left,next_at}:Turns) {
  if (!per_day) return "Hiện chưa mở lượt hỏi nào.";
  if (left) return `Còn ${left} trong ${per_day} lượt hỏi của 24 giờ. Câu không được trả lời thì không tính lượt.`;
  return `Trang tạm ngừng nhận câu hỏi của bạn, vì bạn đã hết ${per_day} lượt của 24 giờ hoặc đã gửi rất nhiều lần.${
    next_at?` Bạn hỏi tiếp được từ ${when(next_at)}.`:""}`;
}
/** Where questions are bought the turns only keep one person from asking without end. */
export function boughtText(questions_left:number,{left,next_at}:Turns={per_day:1,left:1,next_at:null}) {
  if (!questions_left) return "Hiện bạn không có câu hỏi nào cho lá số này.";
  if (!left) return `Bạn đã gửi nhiều câu trong 24 giờ qua nên trang tạm chưa nhận thêm. Còn ${questions_left} câu hỏi, không bị mất.${
    next_at?` Bạn hỏi tiếp được từ ${when(next_at)}.`:""}`;
  return `Còn ${questions_left} câu hỏi cho lá số này. Câu không được trả lời thì không bị trừ.`;
}
export const isUsedUp=({shop}:ThreadBoard)=>shop!==null && !shop.questions_left;
/** Why nothing can be asked now, or null when it can. */
export function closedText({state,subjects,total}:ThreadBoard) {
  const still=total?" Các câu đã hỏi vẫn đọc được.":"";
  if (state==="off") return "Phần hỏi đáp đang tạm tắt."+still;
  if (state==="budget") return "Đã chạm mức chi cho AI của tháng này nên tạm ngừng nhận câu hỏi."+still;
  return subjects.length?null:"Chưa phần nào có đủ căn cứ để trả lời câu hỏi."+still;
}
/** Whether a question was refused, cannot be sent, or ended because a machine failed. Nobody has read it then, and
 *  whoever wrote it may need people more than an answer. */
export function unheard(board:ThreadBoard,allowed:boolean,refused:boolean) {
  const reason=last(board.messages)?.reason;
  return refused || !allowed || !board.turns.left || isUsedUp(board) || closedText(board)!==null || (!!reason && !answered.includes(reason));
}
