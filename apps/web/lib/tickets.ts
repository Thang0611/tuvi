/** Reports and tickets from the side of the sender. Whether the channel is open is for the server to say: it answers
 *  404 when it is not. */
import {accountRequests,AccountRequestError,object} from "./accounts.ts";
import {maybe,names,one,shape,text,type Guard} from "./guards.ts";

export const kindNames={
  useful:"Hữu ích",
  wrong_fact:"Sai dữ kiện",
  unclear:"Khó hiểu",
  worrying:"Nội dung gây lo lắng",
  chart_wrong:"Lá số sai",
  site:"Trang bị lỗi hoặc khó dùng",
  privacy:"Dữ liệu riêng của tôi",
  other:"Việc khác",
} as const;
export type Kind=keyof typeof kindNames;
export const stateNames={
  open:"Mới nhận",
  in_progress:"Đang xem",
  answered:"Đã trả lời",
  closed:"Đã đóng",
} as const;
export type TicketState=keyof typeof stateNames;
export type About={chart:string}|{reading:string}|null;
/** share: the birth input goes along with a chart, the words of the article with an article. */
export type Report={kind:Kind;message:string;about:About;share:boolean};
/** help: the words may come from somebody in danger, so the page names people who listen. */
export type Filed={code:string;help:boolean};
export type TicketStatus={kind:Kind;state:TicketState;created_at:string;updated_at:string;answer:string|null};
export const longest=1000;

export const isKind=one(...names(kindNames));
export const isState=one(...names(stateNames));
const isStatus=shape<TicketStatus>({kind:isKind,state:isState,created_at:text,updated_at:text,answer:maybe(text)});
const isCode:Guard<string>=(value):value is string=>text(value) && /^[2-9A-HJ-NP-Z]{4}(-[2-9A-HJ-NP-Z]{4}){3}$/.test(value);
const isCreated=shape<{code:string}>({code:isCode});

const off="Kênh phản ánh đang tắt nên máy chủ chưa nhận gì. Bạn hãy quay lại sau.";
const messages:Record<string,string>={
  NOT_FOUND:off,
  ABOUT_NOT_FOUND:"Máy chủ không còn thấy lá số hoặc bài này trong phiên của bạn nên chưa nhận phiếu. "+
    "Bạn vẫn gửi được phản ánh chung ở trang Hỗ trợ.",
  TICKET_NOT_FOUND:"Không có phiếu nào mang mã này. Hãy xem lại từng nhóm bốn ký tự.",
  TOO_MANY_TICKETS:"Bạn đã gửi 5 phiếu trong một giờ qua. Hãy chờ rồi gửi tiếp.",
  TICKETS_FULL_TODAY:"Hôm nay trang đã nhận đủ số phiếu đọc được. Bạn hãy gửi lại vào ngày mai.",
  TOO_MANY_LOOKUPS:"Đã có quá nhiều lần tra mã. Hãy chờ 15 phút rồi thử lại.",
  VALIDATION_ERROR:"Máy chủ chưa nhận được lời nhắn này. Hãy viết tối đa 1.000 ký tự, chỉ gồm chữ, số và dấu câu.",
  FORBIDDEN:"Kết nối này chưa cho gửi phiếu. Hãy mở lại trang bằng địa chỉ bắt đầu bằng https.",
};

/** Whoever pressed one button never sent a ticket. */
const ofThanks:Record<string,string>={
  TOO_MANY_TICKETS:"Bạn đã bấm Hữu ích nhiều lần trong một giờ qua, nên lần này chưa được ghi. Hãy chờ rồi bấm lại.",
  TICKETS_FULL_TODAY:"Hôm nay trang đã ghi đủ số lần bấm Hữu ích, nên lần này chưa được ghi. Bạn hãy bấm lại vào ngày mai.",
};
const empty="Lời nhắn đang trống. Hãy viết vài chữ về việc bạn gặp rồi gửi lại.";

class TicketRequestError extends AccountRequestError {
  constructor(status:number,message?:string) {
    super(status);
    this.message=message??(status===404?off:this.message);
  }
}
const refuse=(own:Record<string,string>={})=>async(response:Response)=>{
  const data:unknown=await response.json().catch(()=>null);
  const code=object(data) && text(data.code)?data.code:"";
  return new TicketRequestError(response.status,own[code]??messages[code]);
};

/** Pasted text brings marks nobody sees, and the server takes only what can be printed. */
export const tidy=(value:string)=>value.replace(/\r\n?|[\u2028\u2029]/g,"\n").replace(/[^\S\n]/g," ")
  .replace(/[^\P{C}\n]/gu,"").trim();

export function ticketClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse(),"X-Tuvi-Preview");
  const thanks=accountRequests(send,refuse(ofThanks),"X-Tuvi-Preview");
  return {
    async send({kind,message,about,share}:Report,key:string,signal?:AbortSignal):Promise<Filed> {
      // A box full of spaces satisfies the browser.
      if (kind!=="useful" && !message.trim()) throw new TicketRequestError(422,empty);
      const reading=about!==null && "reading" in about;
      const body={
        kind,message,
        about:about===null?null:"reading" in about?{reading_id:about.reading}:{chart_version_id:about.chart},
        share_excerpt:share && reading,share_birth:share && about!==null && !reading,
      };
      // The code is there only once, so nothing odd in the offer of help may cost it.
      const reply:{code:string;need_help?:unknown}=
        await (kind==="useful"?thanks.json:json)("/v1/tickets",{method:"POST",body,key,signal},isCreated);
      return {code:reply.code,help:reply.need_help===true};
    },
    look:(code:string,signal?:AbortSignal)=>json("/v1/tickets/lookup",{method:"POST",body:{code},signal},isStatus),
  };
}
export const ticketApi=ticketClient();

/** What to say where the answer would be, or null when there is one. */
export function answerText({state,answer}:TicketStatus) {
  if (answer!==null) return null;
  if (state==="answered") return "Câu trả lời đã được xóa, vì đã hơn 90 ngày từ lần cập nhật cuối hoặc vì có yêu cầu xóa phiếu này.";
  if (state==="closed") return "Phiếu đã đóng và không có câu trả lời, hoặc câu trả lời đã được xóa.";
  return "Chưa có câu trả lời.";
}
