"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {day,when} from "../lib/format";
import {isSubject,RefusedError} from "../lib/readings";
import {contentGroups,downloadPath,followReport,isOngoing,leftText,mailText,needsText,reportApi,sectionName,sizeText,stateText,
  templateNames,type Report,
  type ReportFile,type ReportMail,type ReportSection} from "../lib/reports";
import {chartPath} from "../lib/shop";
import {isFinal,retryText} from "../lib/waiting";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {ContentGroups} from "./report-parts";
import "./shop.css";

type SessionLost=()=>void;
type Change={report:Report;setReport:(report:Report)=>void;refresh:()=>void;sessionLost:SessionLost};

/** Signing in happens on this page, so whoever came from the mail stays where the mail led. */
export function ReportPanel({id}:{id:string}) {
  return <AccountPanel>{sessionLost=><OneReport id={id} sessionLost={sessionLost}/>}</AccountPanel>;
}

function OneReport({id,sessionLost}:{id:string;sessionLost:SessionLost}) {
  const load=useCallback((signal:AbortSignal)=>reportApi.read(id,signal),[id]);
  const {data:report,setData,failure,error,reload,refresh}=useLoaded(load,sessionLost,followReport);
  const title=useRef<HTMLHeadingElement>(null);
  const state=report?.state;
  // What the keyboard was on may have gone with the last state. Whoever is elsewhere on the page stays there.
  const shown=useRef(state);
  useEffect(()=>{
    if (shown.current && shown.current!==state && document.activeElement===document.body) title.current?.focus();
    shown.current=state;
  },[state]);

  // A report that is gone meanwhile leaves nothing behind to press.
  if (!report || (failure && isFinal(failure.status))) return <>
    <LoadState ready={false} error={error} reload={reload}/>
    {failure?.status===404 && <PublicLink href="/ho-so">Mở hồ sơ của bạn</PublicLink>}
  </>;
  const ongoing=isOngoing(report),first=readable(report);
  const change={report,setReport:setData,refresh,sessionLost};
  return <article className="report" data-report={report.state}>
    <h2 tabIndex={-1} ref={title}>{report.profile.name}, năm {report.year}</h2>
    {/* Always here, and its words change only with the state and the number of articles. So it is not read out every few
        seconds. */}
    <p role="status" className="shop-badge report-badge" data-state={report.state}>{stateText(report)}</p>
    {error && (ongoing?<p role="status" className="error">{retryText(failure!.status)}</p>:
      <LoadState ready error={error} reload={reload}/>)}
    {ongoing && <Progress report={report}/>}
    {ongoing && first && <PublicLink className="shop-outlined" data-report-web="" href={chartPath(report.profile.id,first)}>Đọc trên web bài đã xong</PublicLink>}
    {report.file && <Ready {...change} file={report.file}/>}
    {(report.state==="needs_action" || report.state==="expired") && <Again {...change}/>}
    {report.state==="stopped" && <div className="report-box">
      <p>{needsText(report)}</p>
      <PublicLink className="primary" href={chartPath(report.profile.id)}>Mở lá số này</PublicLink>
    </div>}
    <Code code={report.code}/>
    <Sections report={report}/>
    <p className="shop-small">Bấm làm lúc {when(report.created_at)}. Mẫu {templateNames[report.template]} ({report.versions.template}), quy tắc {report.versions.rules}
      {report.versions.knowledge && `, bản tri thức ${report.versions.knowledge}`}.</p>
    {report.state!=="stopped" && <PublicLink href={chartPath(report.profile.id)}>Mở lá số này</PublicLink>}
  </article>;
}

/** The first article of the report that is there to read. */
const readable=({sections}:Report)=>sections.map(item=>item.state==="done"?item.id:null).find(isSubject);

function Progress({report}:{report:Report}) {
  const {state,done,total,seconds_left,late,mail,code}=report;
  const left=leftText(seconds_left);
  return <div className="report-box">
    <progress max={total} value={done} aria-label="Số bài đã xong">{done} trong {total}</progress>
    {state==="checking" && <p>Các bài đã đủ. Máy đang ghép thành tệp PDF rồi kiểm tra tệp.</p>}
    {left?<p data-report-left={seconds_left}>Ước chừng còn <strong>{left}</strong>, tính theo thời gian viết của các bài gần đây.</p>:
      state!=="checking" && <p>Chưa có gì để ước lượng còn bao lâu.</p>}
    <p>Bạn có thể đóng trang này. Máy vẫn làm tiếp, mở lại lúc nào cũng thấy đúng tiến độ.
      {mail?.state==="held" && ` ${mailText(mail)}`}</p>
    {late && <p className="shop-paused" data-report-late="">Báo cáo này lâu hơn thường lệ, đã quá 30 phút. Yêu cầu của bạn
      vẫn được giữ, không cần bấm lại. Nếu cần hỏi, hãy gửi mã {code} ở trang <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>.</p>}
  </div>;
}

/** The link works by itself: in a new tab, with the right mouse button, without this script. A plain press first asks for
 *  the report, because what the browser makes of a refused download is either an unexplained failure or a page of JSON.
 *  If the file went away meanwhile, this page shows that and what to do. Afterwards it asks once more, because only
 *  the download itself can find a damaged file. */
function Ready({report,setReport,refresh,sessionLost,file}:Change & {file:ReportFile}) {
  const operation=useAccountOperation(sessionLost);
  const [told,setTold]=useState("");
  const later=useRef(0);
  useEffect(()=>()=>clearTimeout(later.current),[]);
  const address=downloadPath(report.id);
  return <>
    <div className="report-box">
      <div className="shop-actions">
      <a className="primary" href={address} download="" data-report-download="" onClick={event=>{
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        setTold("");
        void operation.run(signal=>reportApi.read(report.id,signal),next=>{
          setReport(next);
          if (!next.file) return;
          const link=document.createElement("a");
          link.href=address;
          link.download="";
          link.click();
          setTold("Trình duyệt đang tải tệp. Nếu chưa thấy, hãy bấm lại.");
          clearTimeout(later.current);
          later.current=window.setTimeout(refresh,4000);
        });
      }}>Tải PDF</a>
      <PublicLink className="shop-outlined" data-report-web="" href={chartPath(report.profile.id,readable(report))}>Đọc trên web</PublicLink>
      </div>
      <AccountError message={operation.error}/>
      <Notice text={told}/>
      <p>{sizeText(file.bytes)}, {file.pages} trang. Trang giữ tệp tới {day(file.expires_at)}, trước đó tải bao nhiêu lần cũng được.
        Hết hạn thì bạn dựng lại được, không tính tiền.</p>
      <p>Bài luận trong tệp do AI viết, máy kiểm căn cứ và từ ngữ. Chưa có người có chuyên môn đọc lại.</p>
    </div>
    {report.mail && <Mail report={report} mail={report.mail} setReport={setReport} refresh={refresh} sessionLost={sessionLost}/>}
  </>;
}

function Mail({report,mail,setReport,refresh,sessionLost}:Change & {mail:ReportMail}) {
  const operation=useAccountOperation(sessionLost);
  const going=mail.state==="held" || mail.state==="sending";
  return <section aria-labelledby="mail-title" data-report-mail={mail.state}>
    <h3 id="mail-title">Thư báo</h3>
    <p role="status">{mailText(mail)}</p>
    <AccountError message={operation.error}/>
    {!going && (mail.resends_left>0?<div className="shop-actions">
      <button type="button" className="plain shop-outlined" disabled={operation.busy} onClick={()=>
        void operation.run(signal=>reportApi.mail(report.id,signal).catch(failure=>{
          if (failure instanceof RefusedError) refresh();
          throw failure;
        }),setReport)}>{mail.state==="none"?"Gửi thư":"Gửi lại thư"}</button>
      <p>Còn gửi được {mail.resends_left} lần trong 24 giờ.</p>
    </div>:<p>Bạn đã gửi lại đủ số lần của 24 giờ qua, hãy thử lại sau. Tệp vẫn tải được ở đây.</p>)}
  </section>;
}

/** Somebody has to press before it goes on. Nothing that is there already is written or paid for again. */
function Again({report,setReport,refresh,sessionLost}:Change) {
  const operation=useAccountOperation(sessionLost);
  const missing=report.sections.filter(item=>item.state==="failed");
  const rebuild=report.state==="expired";
  return <div className="report-box">
    <p>{needsText(report)}</p>
    {!rebuild && missing.length>0 && <p>Chưa viết được: {missing.map(sectionName).join(", ")}.</p>}
    <AccountError message={operation.error}/>
    <button type="button" className="primary" data-report-resume="" disabled={operation.busy} onClick={()=>
      void operation.run(signal=>reportApi.resume(report.id,signal).catch(failure=>{
        // Whatever refused it may have changed the report as well.
        if (failure instanceof RefusedError) refresh();
        throw failure;
      }),setReport)}>{rebuild?"Dựng lại tệp, không tính tiền":"Làm tiếp, không tính tiền"}</button>
    {operation.busy && <p role="status">Đang gửi yêu cầu…</p>}
    {!rebuild && <p>Làm tiếp rồi vẫn không được? Hãy gửi mã {report.code} ở trang <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>.</p>}
  </div>;
}

/** In the same place whatever the state is, for whoever has to name it. */
function Code({code}:{code:string}) {
  const [told,setTold]=useState("");
  return <div className="report-code">
    <p>Mã báo cáo <code data-report-code="">{code}</code></p>
    <button type="button" className="plain shop-outlined" aria-label="Chép mã báo cáo" onClick={()=>{
      // The clipboard is missing where the page is not served over https.
      void Promise.resolve().then(()=>navigator.clipboard.writeText(code)).then(()=>setTold("Đã chép mã báo cáo."),
        ()=>setTold("Trình duyệt không cho chép. Hãy chép tay mã này."));
    }}>Chép mã</button>
    <Notice text={told}/>
  </div>;
}

const sectionStates:Record<NonNullable<ReportSection["state"]>,string>={
  waiting:"Chờ tới lượt",writing:"Đang viết",done:"Đã có bài",failed:"Chưa viết được",
};
function Sections({report:{sections,year,profile}}:{report:Report}) {
  const articles=sections.filter(item=>item.state!==null);
  const complete=articles.every(item=>item.state==="done");
  return <section aria-labelledby="contents-title">
    <h3 id="contents-title">Mục lục</h3>
    {!complete && <ul className="report-rows">{articles.map(item=><li key={item.id} data-report-section={item.state}>
      <span>{item.state==="done" && isSubject(item.id)?<PublicLink href={chartPath(profile.id,item.id)}>{sectionName(item)}</PublicLink>:sectionName(item)}</span>
      <span>{sectionStates[item.state!]}</span>
    </li>)}</ul>}
    <ContentGroups groups={contentGroups(complete?sections:sections.filter(item=>item.state===null))}/>
    <p>Tệp còn có bìa, lá số, lời giải nghĩa của những cung chưa có bài, dữ kiện của năm {year} và giới hạn của báo cáo.</p>
  </section>;
}
