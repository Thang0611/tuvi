"use client";

import {useCallback,useEffect,useState} from "react";
import {when} from "../lib/format";
import {contentGroups,firstTemplate,followBoard,outlookOf,reportApi,reportPath,stateText,templateNames,toWrite,type ReportBoard,
  type TemplateId} from "../lib/reports";
import {RefusedError} from "../lib/readings";
import {buyPath} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import type {Agreement} from "./account-profiles";
import {goTo} from "./chart-overview";
import {LoadState,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {ContentGroups,loadReports} from "./report-parts";
import {loadShop} from "./shop-parts";

const nobody=()=>{};
const loadTemplates=async(signal:AbortSignal)=>({list:await reportApi.templates(signal)});
const follow=({board}:{board:ReportBoard|null})=>followBoard(board);

/** The PDF of a saved chart, under its articles. Says nothing where no reports are made. found tells the page above that
 *  there is something to go to. */
export function ProfileReports({profile,agreement,sessionLost,found}:{
  profile:string;agreement:Agreement;sessionLost:()=>void;found:(there:boolean)=>void;
}) {
  const agreed=agreement.consents?.choices.ai_processing;
  // agreed is here because a changed consent changes what the board may show.
  const load=useCallback((signal:AbortSignal)=>loadReports(profile,signal),[profile,agreed]);
  const {data,error,reload,refresh}=useLoaded(load,sessionLost,follow);
  const operation=useAccountOperation(sessionLost);
  const board=data?.board;
  const there=board!=null;
  useEffect(()=>found(there),[there,found]);

  if (!board && (data || !error)) return null;
  const allowed=agreed??board?.consent;
  return <section className="overview report-block" aria-labelledby="report-title" data-reports={board?board.available?"open":"locked":"loading"}>
    <h2 id="report-title" tabIndex={-1}>Báo cáo PDF</h2>
    <LoadState ready={there} error={error} reload={reload}/>
    {board && (!board.available?<Offer board={board} profile={profile}/>:!allowed?<div data-report-consent="">
      <p>Báo cáo có bài luận do AI viết, nên bạn cần đồng ý cho xử lý dữ liệu bằng AI trước khi làm.</p>
      <button type="button" className="plain" onClick={()=>goTo("reading-title")}>Đọc và đồng ý ở phần Bài luận</button>
    </div>:<Make board={board} busy={operation.busy} error={operation.error} make={(year,template)=>void operation.run(signal=>
      reportApi.create(profile,year,signal,template).catch(failure=>{
        // Whatever refused it may have changed what the button would do.
        if (failure instanceof RefusedError) refresh();
        throw failure;
      }),made=>location.assign(reportPath(made.id)))}/>)}
    {board && allowed && board.items.length>0 && <div className="report-list">
      <h3>Báo cáo đã làm</h3>
      <ul className="report-rows">{board.items.map(item=><li key={item.id} data-report-item={item.state}>
        <div>
          <PublicLink href={reportPath(item.id)} aria-label={`Mở báo cáo năm ${item.year}, mẫu ${templateNames[item.template]}, làm lúc ${when(item.created_at)}`}>
            Năm {item.year}</PublicLink>
          <p>Mẫu {templateNames[item.template]}</p>
          <p>Làm lúc {when(item.created_at)}, mã {item.code}</p>
        </div>
        <span>{stateText(item)}</span>
      </li>)}</ul>
    </div>}
  </section>;
}

/** One line for whoever still lacks a part of the chart. Without a closed section there is nothing left to buy. */
function Offer({board:{sections,state},profile}:{board:ReportBoard;profile:string}) {
  const {data}=useLoaded(loadShop,nobody);
  const buying=data?.shop?.mode==="open" && state==="on" && sections.some(item=>item.kind==="closed");
  return <p>Mua trọn lá số, hoặc mua lẻ cho đến khi đủ mọi phần, thì có kèm báo cáo PDF để tải về, không tính thêm tiền.
    {buying && <> <PublicLink href={buyPath({product:"tron_la_so",profile})}>Xem báo giá trọn lá số</PublicLink></>}</p>;
}

function Make({board,busy,error,make}:{board:ReportBoard;busy:boolean;error:string;make:(year:number,template:TemplateId)=>void}) {
  const {years,sections}=board;
  // Without the list the first template is still there to be asked for.
  const {data:templates}=useLoaded(loadTemplates,nobody);
  const [template,setTemplate]=useState<TemplateId>(firstTemplate);
  const chosen=templates?.list?.find(item=>item.id===template);
  const outlook=outlookOf(board);
  const missing=toWrite(board).length;
  return <>
    <p>Một tệp để lưu lại hoặc in ra, gồm lá số, phần đọc tổng quan, các bài luận của bạn và câu sách kèm số trang. Báo cáo
      đi kèm những gì bạn đã mua, không tốn thêm tiền.</p>
    <ContentGroups groups={contentGroups(sections)}/>
    {outlook==="nothing" && <p data-report-closed="nothing">Chưa phần nào đang mở có đủ câu sách để viết bài, nên chưa làm được báo cáo.</p>}
    {(outlook==="off" || outlook==="budget") && <p className="overview-note" data-report-closed={outlook}>Lúc này chưa làm được báo
      cáo: còn {missing} phần chưa có bài, mà {outlook==="off"?"phần viết bài đang tạm tắt":"trang đã chạm mức chi cho AI của tháng này"}.
      Phần đã mở vẫn giữ nguyên.</p>}
    {(outlook==="ready" || outlook==="writes") && <form method="post" data-report-ask="" onSubmit={event=>{
      event.preventDefault();
      make(Number(new FormData(event.currentTarget).get("year")),template);
    }}>
      {templates?.list && <>
        <label>Mẫu báo cáo
          <select name="template" value={template} aria-describedby="report-template"
            onChange={event=>setTemplate(event.currentTarget.value as TemplateId)}>
            {templates.list.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        <p id="report-template" className="overview-small">{chosen?.summary} <a href="/mau-bao-cao">So các mẫu</a></p>
      </>}
      <label>Năm muốn xem
        <select name="year" defaultValue={years.default} aria-describedby="report-year">
          {Array.from({length:years.last-years.first+1},(_,at)=>years.first+at).map(year=><option key={year}>{year}</option>)}
        </select>
      </label>
      <p id="report-year" className="overview-small">Tệp in các sao và vận của năm này theo lá số, không có lời luận riêng cho năm.</p>
      <div id="report-before">{outlook==="writes"?<p className="overview-note">Còn {missing} phần chưa có bài. Bấm nút này thì máy viết
        các bài đó ngay. Phần đã có bài thì không trả lại để lấy xu được nữa. Muốn trả lại phần nào, hãy làm trước ở
        trang <PublicLink href="/don-hang">Đơn hàng</PublicLink>.</p>:
        <p>Mọi bài đã có sẵn, máy chỉ cần dựng tệp.</p>}</div>
      <button type="submit" className="primary" disabled={busy} aria-describedby="report-before">
        {outlook==="writes"?`Viết ${missing} bài và làm báo cáo`:"Làm báo cáo"}</button>
    </form>}
    {busy && <p role="status">Đang gửi yêu cầu…</p>}
    <AccountError message={error}/>
  </>;
}
