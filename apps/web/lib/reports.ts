/** The PDF report that comes along with a whole chart, however it was bought: what would be in it, how far it is and where to get it. */
import {accountRequests,AccountRequestError} from "./accounts.ts";
import {number,when} from "./format.ts";
import {count,flag,id,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {some,words} from "./overview.ts";
import {isGate,isSubject,path,refusing,subjectText,type Gate,type SubjectId} from "./readings.ts";

/** article: there is or will be one. thin: the books say too little. silent: this site never reads it. closed: not bought. */
const kinds=["article","thin","silent","closed"] as const;
type Kind=typeof kinds[number];
type Contents={id:SubjectId;name:string;kind:Kind};
export type PlannedSection=Contents & {written:boolean};
export type ReportSection=Contents & {
  /** Null where there is no article. failed: the last try came to nothing. */
  state:"waiting"|"writing"|"done"|"failed"|null};
export const stateNames={
  waiting:"Đang chờ tới lượt",
  writing:"Đang viết",
  checking:"Đang dựng và kiểm tra tệp",
  ready:"Sẵn sàng để tải",
  expired:"Tệp không còn, dựng lại được",
  needs_action:"Cần bạn bấm làm tiếp",
  stopped:"Đã dừng",
} as const;
export type ReportState=keyof typeof stateNames;
/** Why a report waits for somebody, has no file any more or stopped. Each belongs to one state. */
const reasons={
  section:"needs_action",build:"needs_action",damaged:"needs_action",
  source_revoked:"expired",
  consent:"stopped",returned:"stopped",replaced:"stopped",
} as const satisfies Record<string,ReportState>;
type Reason=keyof typeof reasons;
/** The templates this site knows how to name. The API says what each of them holds. */
export const templateNames={"bao-cao-2":"Trọn lá số","song-he-2":"Tử Vi và Bát Tự","bao-cao-1":"Trọn lá số, bản trước",
  "song-he-1":"Tử Vi và Bát Tự, bản trước"} as const;
export type TemplateId=keyof typeof templateNames;
export const firstTemplate:TemplateId="bao-cao-2";
export const systemNames={tu_vi:"Tử Vi",bat_tu:"Bát Tự"} as const;
export type ReportTemplate={id:TemplateId;version:number;name:string;summary:string;contents:string[];charts:number;
  systems:(keyof typeof systemNames)[];conditions:string};
/** done and total count articles. late: half an hour went by and it is not there yet. */
export type ReportSummary={id:string;code:string;year:number;template:TemplateId;state:ReportState;reason:Reason|null;late:boolean;done:number;
  total:number;created_at:string;finished_at:string|null};
export type ReportFile={bytes:number;pages:number;built_at:string;expires_at:string};
export type ReportMail={state:"none"|"held"|"sending"|"sent"|"failed";at:string|null;resends_left:number};
export type Report=ReportSummary & {profile:{id:string;name:string};sections:ReportSection[];seconds_left:number|null;
  file:ReportFile|null;
  /** Null where no mail is sent at all. */
  mail:ReportMail|null;
  versions:{template:string;rules:string;knowledge:string|null}};
/** available: the chart was bought whole, or every section of it was bought one by one. */
export type ReportBoard={available:boolean;consent:boolean;state:Gate;years:{first:number;last:number;default:number};
  sections:PlannedSection[];items:ReportSummary[]};

const some1:Guard<number>=(value):value is number=>count(value) && value>0;
const moment:Guard<string>=(value):value is string=>text(value) && !Number.isNaN(Date.parse(value));
const isYear:Guard<number>=(value):value is number=>count(value) && value>=1900 && value<=2100;
const isCode:Guard<string>=(value):value is string=>text(value) && /^TVP[2-9A-HJ-NP-Z]{8}$/.test(value);
const contents={id:isSubject,name:words,kind:one(...kinds)};
const isTemplateId=one(...names(templateNames));
const summary={id,code:isCode,year:isYear,template:isTemplateId,state:one(...names(stateNames)),reason:maybe(one(...names(reasons))),late:flag,done:count,
  total:some1,created_at:moment,finished_at:maybe(moment)};

export const isOngoing=({state}:Pick<ReportSummary,"state">)=>state==="waiting" || state==="writing" || state==="checking";
/** Only a file that went away by itself needs no reason. */
const fits=({state,reason,done,total,finished_at}:ReportSummary)=>done<=total &&
  (reason===null?state!=="needs_action" && state!=="stopped":reasons[reason]===state) &&
  (finished_at===null)===isOngoing({state});
const isSummaryShape=shape<ReportSummary>(summary);
const isSummary=(value:unknown):value is ReportSummary=>isSummaryShape(value) && fits(value);
const isBoardShape=shape<ReportBoard>({available:flag,consent:flag,state:isGate,
  years:shape<ReportBoard["years"]>({first:isYear,last:isYear,default:isYear}),
  sections:some(shape<PlannedSection>({...contents,written:flag})),items:list(isSummary)});
const isBoard=(value:unknown):value is ReportBoard=>isBoardShape(value) &&
  value.years.first<=value.years.default && value.years.default<=value.years.last;
const isSectionShape=shape<ReportSection>({...contents,state:maybe(one("waiting","writing","done","failed"))});
const isSection=(value:unknown):value is ReportSection=>isSectionShape(value) && (value.state!==null)===(value.kind==="article");
const isReportShape=shape<Report>({...summary,
  profile:shape<Report["profile"]>({id,name:words}),sections:some(isSection),seconds_left:maybe(some1),
  file:maybe(shape<ReportFile>({bytes:some1,pages:some1,built_at:moment,expires_at:moment})),
  mail:maybe(shape<ReportMail>({state:one("none","held","sending","sent","failed"),at:maybe(moment),resends_left:count})),
  versions:shape<Report["versions"]>({template:words,rules:words,knowledge:maybe(words)})});
/** A button to a file that is not there is worse than no page. */
const isReport=(value:unknown):value is Report=>isReportShape(value) && fits(value) && (value.file!==null)===(value.state==="ready");

const isTemplates=shape<{templates:ReportTemplate[]}>({templates:some(shape<ReportTemplate>({id:isTemplateId,version:some1,
  name:words,summary:words,contents:some(words),charts:some1,systems:some(one(...names(systemNames))),conditions:words}))});

const refusals:Record<string,string>={
  PAYMENT_REQUIRED:"Báo cáo PDF đi kèm khi mua trọn lá số hoặc mua lẻ đủ mọi phần. Lá số này còn phần chưa mở.",
  CONSENT_REQUIRED:"Báo cáo có bài do AI viết, nên bạn cần đồng ý cho xử lý dữ liệu bằng AI trước. Hãy mở lá số và chọn ở phần "+
    "Bài luận.",
  YEAR_OUT_OF_RANGE:"Không làm được báo cáo cho năm này. Hãy chọn năm khác.",
  AI_OFF:"Còn phần chưa có bài mà phần viết bài đang tạm tắt, nên lúc này chưa làm được báo cáo.",
  AI_BUDGET_REACHED:"Còn phần chưa có bài mà đã chạm mức chi cho AI của tháng này, nên lúc này chưa làm được báo cáo.",
  NO_TURNS_LEFT:"Bạn đã xin nhiều bài trong 24 giờ qua nên trang tạm chưa nhận thêm. Hãy thử lại sau.",
  NOT_ENOUGH_EVIDENCE:"Chưa đủ căn cứ về lá số này để viết phần còn thiếu, nên chưa làm được báo cáo.",
  TOO_MANY_REPORTS:"Bạn đã làm nhiều báo cáo trong 24 giờ qua. Hãy thử lại sau. Báo cáo đã làm vẫn tải được.",
  REPORT_GONE:"Báo cáo này không làm tiếp được nữa. Hãy mở lá số và làm báo cáo mới, không tính thêm tiền.",
  REPORT_NOT_READY:"Tệp này lúc này chưa tải được. Hãy xem trạng thái mới nhất trên trang này.",
  TOO_MANY_MAILS:"Bạn đã bấm gửi lại thư nhiều lần trong 24 giờ qua. Hãy thử lại sau. Tệp vẫn tải được ở đây.",
  TERM_BOUNDARY:"Giờ sinh rơi sát lúc đổi tiết khí nên chưa biết chắc trụ Bát Tự. Mẫu Trọn lá số vẫn làm được. Muốn có mẫu "+
    "Tử Vi và Bát Tự, cần giờ phút sinh chính xác.",
  BAT_TU_UNSUPPORTED:"Bát Tự chỉ tính cho ngày sinh từ 02/1900. Hãy chọn mẫu Trọn lá số.",
  NOT_FOUND:"Không tìm thấy báo cáo này trong tài khoản của bạn.",
};
const ofCharts={...refusals,NOT_FOUND:"Không còn thấy lá số này trong tài khoản của bạn."};

export function reportClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refusing(refusals));
  const asking=accountRequests(send,refusing(ofCharts));
  const change=(report:string,what:string,signal?:AbortSignal)=>
    json(path(report,"/v1/reports/",what),{method:"POST",body:{},signal},isReport);
  return {
    /** Null where no reports are made: the route does not exist then. */
    board:async(profile:string,signal?:AbortSignal)=>asking.json(path(profile,"/v1/profiles/","/reports"),{signal},isBoard)
      .catch((failure:unknown)=>{
        if (failure instanceof AccountRequestError && failure.status===404) return null;
        throw failure;
      }),
    /** Null where no reports are made. Needs no account. */
    templates:async(signal?:AbortSignal)=>json("/v1/report-templates",{signal},isTemplates).then(found=>found.templates)
      .catch((failure:unknown)=>{
        if (failure instanceof AccountRequestError && failure.status===404) return null;
        throw failure;
      }),
    /** Asked for twice, the same contents are the same report. The answer may be one that is there already. */
    async create(profile_id:string,year:number,signal?:AbortSignal,template:TemplateId=firstTemplate) {
      if (!id(profile_id)) throw new AccountRequestError(422);
      const body={profile_id,year,...(template===firstTemplate?{}:{template})};
      return asking.json("/v1/reports",{method:"POST",body,signal},isReport);
    },
    read:async(report:string,signal?:AbortSignal)=>json(path(report,"/v1/reports/"),{signal},isReport),
    resume:async(report:string,signal?:AbortSignal)=>change(report,"/resume",signal),
    mail:async(report:string,signal?:AbortSignal)=>change(report,"/mail",signal),
  };
}
export const reportApi=reportClient();

export const reportPath=(report:string):`/bao-cao/${string}`=>`/bao-cao/${report}`;
export const downloadPath=(report:string)=>path(report,"/v1/reports/","/download");

/** Sections that would have to be written first. */
export const toWrite=({sections}:Pick<ReportBoard,"sections">)=>
  sections.filter(item=>item.kind==="article" && !item.written);
/** What the button would do now. off and budget: something is missing and nobody can write it. */
export function outlookOf(board:Pick<ReportBoard,"sections"|"state">):"ready"|"writes"|"off"|"budget"|"nothing" {
  if (!board.sections.some(item=>item.kind==="article")) return "nothing";
  if (!toWrite(board).length) return "ready";
  return board.state==="on"?"writes":board.state;
}

type Listed=Contents & {written?:boolean};
export const sectionName=({id,name}:Pick<Contents,"id"|"name">)=>subjectText(id,name);
/** The sections by what each of them will be. Groups with nothing in them are left out. */
export function contentGroups(sections:Listed[]) {
  const group=(key:string,label:string,wanted:(item:Listed)=>boolean)=>({key,label,items:sections.filter(wanted)});
  return [
    group("written","Đã có bài",item=>item.kind==="article" && item.written!==false),
    group("unwritten","Chưa viết, sẽ được viết khi làm báo cáo",item=>item.kind==="article" && item.written===false),
    group("thin","Sách chưa nói đủ nên không luận",item=>item.kind==="thin"),
    group("silent","Trang không luận vì nói về bệnh",item=>item.kind==="silent"),
    group("closed","Chưa mở",item=>item.kind==="closed"),
  ].filter(({items})=>items.length>0);
}

/** Milliseconds until the next question, or 0 when nothing changes by itself any more. */
export const followReport=(report:Report)=>isOngoing(report)?3000:
  report.state==="ready" && (report.mail?.state==="held" || report.mail?.state==="sending")?4000:0;
export const followBoard=(board:ReportBoard|null)=>board?.items.some(isOngoing)?5000:0;

export const stateText=({state,done,total}:Pick<ReportSummary,"state"|"done"|"total">)=>
  state==="waiting" || state==="writing"?`${stateNames[state]}, đã xong ${done}/${total} bài`:stateNames[state];
/** An estimate is rounded up: later than said is worse than earlier. */
export function leftText(seconds:number|null) {
  if (seconds===null) return null;
  if (seconds<60) return "chưa tới 1 phút";
  const minutes=Math.ceil(seconds/60);
  if (minutes<60) return `khoảng ${minutes} phút`;
  const tens=Math.ceil(minutes/10);
  const rest=tens%6*10;
  return `khoảng ${Math.floor(tens/6)} giờ${rest?` ${rest} phút`:""}`;
}

const needs:Record<Reason,string>={
  section:"Có phần viết chưa đạt nên báo cáo chưa xong. Bài đã có vẫn giữ nguyên. Bấm nút dưới đây thì máy "+
    "chỉ viết phần còn thiếu. Mỗi phần được viết thử hai lần trong 24 giờ, nên nếu vừa hỏng thì hãy quay lại vào ngày mai. Bạn cũng "+
    "có thể trả phần đó lấy lại xu ở trang Đơn hàng, rồi làm báo cáo mới từ các phần còn lại.",
  build:"Các bài đã đủ nhưng máy chưa dựng được tệp. Bấm nút dưới đây để dựng lại, không phải viết lại bài nào.",
  damaged:"Tệp đã làm bị hỏng nên trang không cho tải. Bấm nút dưới đây để dựng lại từ đúng nội dung cũ.",
  source_revoked:"Một phần căn cứ của tệp không còn được dùng nữa nên trang đã gỡ tệp. Bạn dựng lại được.",
  consent:"Quyền xử lý dữ liệu bằng AI đã bị tắt nên báo cáo này dừng lại. Muốn có báo cáo, hãy mở lá số, bật lại quyền đó rồi "+
    "làm báo cáo mới.",
  returned:"Có phần trong báo cáo này đã được trả lại nên trang không giao báo cáo nữa. Nếu lá số vẫn đủ điều kiện, bạn "+
    "làm được báo cáo mới.",
  replaced:"Bạn đã làm một báo cáo mới hơn cho năm này. Hãy mở lá số để xem báo cáo đó.",
};
/** What happened to a report that is neither on its way nor there. */
export const needsText=({state,reason}:Pick<ReportSummary,"state"|"reason">)=>reason?needs[reason]:
  state==="expired"?"Tệp đã hết hạn giữ nên trang đã xóa tệp. Nội dung vẫn còn nguyên và dựng lại được.":null;

export function sizeText(bytes:number) {
  const size=Math.ceil(bytes/1024);
  return size<1024?`${number(size)} KB`:`${number(Math.round(size/102.4)/10)} MB`;
}
/** sent means that a mail server took it. Nobody knows whether it was read. */
export function mailText({state,at}:ReportMail) {
  if (state==="none") return "Chưa có thư báo nào được gửi.";
  if (state==="held") return "Khi tệp xong, trang gửi một thư báo tới email của tài khoản.";
  if (state==="sending") return "Đang gửi thư báo tới email của tài khoản.";
  if (state==="failed") return "Chưa gửi được thư báo. Tệp không bị ảnh hưởng, bạn vẫn tải được ở đây.";
  return `Đã gửi thư báo tới email của tài khoản${at?` lúc ${when(at)}`:""}. Nếu không thấy, hãy xem cả mục thư rác.`;
}
