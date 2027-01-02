"use client";

import {Fragment} from "react";
import {cut,exceptCut,groupStatements,isCut,oppositeText,type Book,type Line,type Statement} from "../lib/overview";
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

export function Quotations({statements,titles}:{statements:Statement[];titles:Titles}) {
  return groupStatements(statements).map(({about,items})=><div key={about??""} data-overview-about={about??""}>
    <h5>{about??"Vị trí cung và các sao chiếu"}</h5>
    <ul>{items.map(item=><StatementView key={item.id} statement={item} titles={titles}
      opposite={oppositeText(item,statements)}/>)}</ul>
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
