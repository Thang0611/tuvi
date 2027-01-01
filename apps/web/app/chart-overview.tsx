"use client";

import {Fragment,useEffect,useState} from "react";
import type {Chart} from "../lib/chart";
import {coverageText,cut,emptyText,exceptCut,gapText,groupStatements,isCut,loadOverview,oppositeText,reasonText,sections,
  shownIn,type Book,type Line,type Overview,type OverviewResult,type Section,type Statement} from "../lib/overview";
import {authorships,editions,pageText,verdicts} from "../lib/sources";
import "./chart-overview.css";

export type Titles=Map<string,string>;

/** The reader keeps their place: the title takes the focus and the page moves to it. A title in a part that is out of sight
 *  brings that part up first. */
export function goTo(id:string) {
  const title=document.getElementById(id);
  const pane=title?.closest<HTMLElement>("[data-pane][hidden]");
  const arrive=()=>{
    title?.focus({preventScroll:true});
    title?.scrollIntoView();
  };
  if (!pane) return arrive();
  document.querySelector<HTMLElement>(`[data-tab="${pane.dataset.pane}"]`)?.click();
  // The part is there once the page has been drawn again.
  requestAnimationFrame(arrive);
}

/** The free reading beside the chart. It loads by itself, so a failure here never touches the chart. */
export function ChartOverview({chart,profile}:{chart:Chart;profile:string|null}) {
  const [result,setResult]=useState<OverviewResult|null>(null);
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    void loadOverview(chart,profile,controller.signal).then(value=>{
      if (value) setResult(value);
    });
    return ()=>controller.abort();
  },[chart,profile,attempt]);

  return <section className="overview" aria-labelledby="overview-title" data-overview={result?.status??"loading"}>
    <h2 id="overview-title" tabIndex={-1}>Đọc tổng quan</h2>
    <p role="status" className={result?"sr":undefined}>{result?result.status==="ready"?"Đã ghép xong phần đọc tổng quan.":"":
      "Đang ghép câu sách với lá số…"}</p>
    {result && result.status!=="ready" && <div>
      <p role="alert">{result.message}</p>
      {result.status==="retry" && <button type="button" className="plain" data-overview-retry="" onClick={()=>{
        // The button goes away, so the keyboard keeps its place on the heading.
        document.getElementById("overview-title")?.focus();
        setResult(null);
        setAttempt(attempt+1);
      }}>Thử lại phần tổng quan</button>}
    </div>}
    {result?.status==="ready" && <Reading overview={result.overview}/>}
  </section>;
}

function Reading({overview}:{overview:Overview}) {
  const gap=gapText(overview);
  const titles:Titles=new Map(overview.sources.map(book=>[book.id,book.title]));
  const everywhere=shownIn(overview);
  const quoted=overview.sections.flatMap(({statements,open})=>[...statements,...open]);
  const verified=overview.sections.flatMap(section=>section.statements)
    .filter(item=>item.expert?.verdict==="verified").length;
  return <>
    {gap?<p data-overview-gap="">{gap}</p>:<>
      <p>Máy ghép phần này từ lá số và câu trích trong sách, không dùng AI. Bấm vào dòng “Căn cứ” để xem vì sao một câu
        khớp với lá số.</p>
      <p className="overview-status" data-overview-verified={verified}>
        Câu trích giữ nguyên lời sách{exceptCut(quoted)}. {verified?
          `${verified} câu đã được người có chuyên môn xác minh.`:"Chưa có câu nào được người có chuyên môn xác minh."}</p>
      <CutNote items={quoted}/>
    </>}
    {overview.sections.map(section=>
      <SectionView key={section.id} section={section} titles={titles} everywhere={everywhere}/>)}
    <Books items={overview.sources}/>
    {overview.knowledge_version && <p className="overview-small">Bản tri thức {overview.knowledge_version}</p>}
  </>;
}

/** Once for all the quotations of a list, above them: the mark is met before the end of the page. */
export function CutNote({items}:{items:{quote:string}[]}) {
  return isCut(items) && <p className="overview-small" data-cut-note="">Dấu {cut} là chỗ trang không in: lời sách quá nặng, hoặc lời chỉ dành cho giới tính kia.</p>;
}

/** The words of a book. Read aloud, the mark would be silence, so there it has a name. */
export function Quote({text}:{text:string}) {
  return <blockquote>{text.split(cut).map((part,index)=><Fragment key={index}>
    {index>0 && <span role="img" aria-label="chỗ này trang không in">{cut}</span>}{part}
  </Fragment>)}</blockquote>;
}

export function Books({items}:{items:Book[]}) {
  return items.map(book=><p key={book.id} className="overview-small" data-overview-book={book.id}>
    Sách: {book.title}, {book.author} ({authorships[book.authorship]}). {editions[book.edition]}, {book.school}. Số trang
    theo bản đã nhập, có thể lệch với bản in.</p>);
}

function SectionView({section,titles,everywhere}:{section:Section;titles:Titles;everywhere:Map<string,string>}) {
  const {id,facts,links,statements,open,coverage}=section;
  return <section className="overview-section" aria-labelledby={`overview-${id}`} data-overview-section={id}>
    <h3 id={`overview-${id}`}>{sections[id]}</h3>
    <div className="overview-facts">
      <h4>Lá số có gì</h4>
      <Lines items={facts}/>
      {links.length>0 && <Lines items={links}/>}
      {titles.size>0 && coverage.length>0 && <p className="overview-small" data-overview-coverage="">
        Số dữ kiện đã có câu sách nói tới: {coverage.map(coverageText).join(", ")}. Đây là mức đủ tài liệu, không phải
        độ đúng.</p>}
    </div>
    {titles.size>0 && <div className="overview-quotes">
      <h4>Sách nói gì</h4>
      {statements.length===0 && <p data-overview-empty="">{emptyText(section)}</p>}
      {id==="than" && statements.length>0 && <p className="overview-small">Sách viết chung cho Mệnh và Thân. Câu có chữ
        “cung Mệnh” ở mục này là nói về cung Thân.</p>}
      <Quotations statements={statements} titles={titles} everywhere={everywhere} plain={id==="menh_cuc"}/>
      {section.hidden>0 && <p className="overview-small" data-overview-hidden={section.hidden}>
        Còn {section.hidden} câu khớp với lá số nhưng không hiện, vì lời nặng nề, như nói về cái chết,
        bệnh tật, tù tội hoặc chê bai.</p>}
      {open.length+section.open_hidden>0 && <details data-overview-open={open.length}>
        <summary>Câu sách máy chưa xét được: {open.length+section.open_hidden}</summary>
        <p>Đây không phải nhận định về lá số. Máy thiếu dữ kiện hoặc chưa hiểu hết câu, nên để riêng và ghi lý do.
          {section.open_hidden>0 && ` ${section.open_hidden} câu trong số này không hiện vì lời nặng nề.`}</p>
        <ul>{open.map(item=><li key={item.id}>
          <Quote text={item.quote}/>
          <p className="overview-small">{titles.get(item.source)}, {pageText(item.pages)}.
            {" "}{item.reasons.map(reasonText).join(". ")}.</p>
        </li>)}</ul>
      </details>}
    </div>}
  </section>;
}

/** plain leaves out what each group is about, where every statement is about the same thing. everywhere names the
 *  section of each statement on the page, where there is more than one section. */
export function Quotations({statements,titles,everywhere,plain=false}:{
  statements:Statement[];titles:Titles;everywhere?:Map<string,string>;plain?:boolean;
}) {
  return groupStatements(statements).map(({about,items})=><div key={about??""} data-overview-about={about??""}>
    {!plain && <h5>{about??"Vị trí cung và các sao chiếu"}</h5>}
    <ul>{items.map(item=><StatementView key={item.id} statement={item} titles={titles}
      opposite={oppositeText(item,statements,everywhere)}/>)}</ul>
  </div>);
}

export function Lines({items}:{items:Line[]}) {
  return <ul>{items.map(item=><li key={item.facts.join()} data-facts={item.facts.join(" ")}>{item.text}</li>)}</ul>;
}

function StatementView({statement,opposite,titles}:{statement:Statement;opposite:string|null;titles:Titles}) {
  const {expert}=statement;
  const notes=[
    statement.borrowed && "Cung không có chính tinh nên câu này xét theo sao ở cung xung chiếu.",
    statement.partial && "Câu này còn nhắc tới sao, tuổi hoặc vị trí khác mà máy chưa đối chiếu, nên có thể chỉ một phần "+
      "của câu đúng với bạn.",
    opposite,
  ].filter(Boolean);
  return <li data-statement={statement.id}>
    <Quote text={statement.quote}/>
    {notes.length>0 && <p className="overview-note">{notes.join(" ")}</p>}
    <details>
      <summary>Căn cứ: {titles.get(statement.source)}, {pageText(statement.pages)}
        {statement.general && ". Trường hợp chung"}</summary>
      <dl>
        <dt>Lá số có</dt>
        <dd><ul>{statement.facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul></dd>
        <dt>Mục trong sách</dt>
        <dd>{statement.path.join(" › ")}</dd>
        {statement.general && <>
          <dt>Mức cụ thể</dt>
          <dd>Trường hợp chung. Có câu cụ thể hơn cũng khớp với lá số này.</dd>
        </>}
        <dt>Máy đã kiểm</dt>
        <dd>Trích đúng nguyên văn{exceptCut([statement])}. Điều kiện của câu, theo cách máy đọc, khớp với các dữ kiện
          trên.</dd>
        <dt>Chuyên môn</dt>
        <dd data-expert={expert?.verdict??""}>{expert?
          `${verdicts[expert.verdict]}. ${expert.reviewer}, ${expert.reference}, ${expert.reviewed_on}`:"Chưa ai xác minh"}</dd>
      </dl>
    </details>
  </li>;
}
