"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {aiNotice} from "../lib/accounts";
import {when} from "../lib/format";
import {askKey,basisText,checkedText,claimQuotes,isLate,isPending,keptText,ownText,palaceText,progressText,readText,
  readingApi,stateNames,stopText,turnsText,unavailableText,type Claim,type PalaceId,type Reading,type ReadingBoard,type Related} from "../lib/readings";
import {pageText} from "../lib/sources";
import {isFinal,retryText} from "../lib/waiting";
import {AccountError,useAccountOperation} from "./account-access";
import type {Agreement} from "./account-profiles";
import {Books,Lines,Quotations} from "./chart-overview";
import {LoadState,useLoaded} from "./loaded";
import {ReadingFeedback} from "./ticket-form";

const followBoard=(board:ReadingBoard)=>board.items.some(item=>isPending(item.state))?3000:0;
const followReading=(reading:Reading)=>isPending(reading.state)?1500:0;

/** Articles written by a model, one palace at a time. The chart and the overview do without them. */
export function ProfileReading({profile,agreement,sessionLost}:{
  profile:string;agreement:Agreement;sessionLost:()=>void;
}) {
  const {refresh:askConsents}=agreement;
  const agreed=agreement.consents?.choices.ai_processing;
  // agreed is here because a changed consent changes what the board may show.
  const load=useCallback((signal:AbortSignal)=>readingApi.board(profile,signal),[profile,agreed]);
  const {data:board,current,error,reload,refresh}=useLoaded(load,sessionLost,followBoard);
  const [open,setOpen]=useState<{reading:Reading;turn:number}|null>(null);
  const [keys]=useState(()=>askKey());
  const operation=useAccountOperation(sessionLost);
  const show=(reading:Reading)=>setOpen(last=>({reading,turn:(last?.turn??0)+1}));
  const allowed=agreed??board?.consent;
  // Withdrawing the consent closes the article. Agreeing again must not bring back an old copy that takes the focus.
  if (open && allowed===false) setOpen(null);
  // The answer can change in another tab, and then the board knows first.
  useEffect(()=>{
    if (board && current && agreed!==undefined && board.consent!==agreed) askConsents();
  },[board,current,agreed,askConsents]);

  return <section className="overview" aria-labelledby="reading-title" data-readings={board?.state??"loading"}>
    <h2 id="reading-title" tabIndex={-1}>Bài luận từng cung</h2>
    <p>AI đọc các câu sách khớp với một cung, đặt chúng cạnh nhau rồi viết thành bài cho riêng bạn. {checkedText}</p>
    <LoadState ready={board!==null} error={error} reload={reload}/>
    {board && allowed===false && <div data-reading-consent="">
      <p>{aiNotice}</p>
      <button type="button" className="primary" disabled={agreement.busy} onClick={agreement.agree}>
        Đồng ý cho xử lý bằng AI</button>
    </div>}
    {board && allowed && <Ask board={board} busy={operation.busy} refused={operation.error!==""} ask={palace=>void operation.run(signal=>
      readingApi.ask(profile,palace,keys.of(palace),signal).catch(failure=>{
        // Whatever refused it may have changed the turns or the switch.
        refresh();
        throw failure;
      }),reading=>{
        keys.done(palace);
        show(reading);
        refresh();
      })}/>}
    {(operation.busy || agreement.busy) && <p role="status">Đang gửi yêu cầu…</p>}
    <AccountError message={operation.error || agreement.error}/>
    {allowed && open && <ReadingView key={open.turn} initial={open.reading} settled={refresh} sessionLost={sessionLost}/>}
    {board && allowed && board.items.length>0 && <div>
      <h3>Bài của hồ sơ này</h3>
      <ul className="reading-list" data-reading-list="">{board.items.map(item=><li key={item.id}>
        <button type="button" className="plain" disabled={operation.busy} data-reading-open={item.id}
          onClick={()=>void operation.run(signal=>readingApi.read(item.id,signal),show)}>
          Cung {board.palaces.find(palace=>palace.id===item.palace)?.name}, {when(item.created_at)}</button>
        <span>{stateNames[item.state]}</span>
      </li>)}</ul>
    </div>}
  </section>;
}

function Ask({board,busy,refused,ask}:{board:ReadingBoard;busy:boolean;refused:boolean;ask:(palace:PalaceId)=>void}) {
  const [chosen,setChosen]=useState("");
  const open=board.palaces.filter(item=>item.enough);
  const palace=open.find(item=>item.id===chosen) ?? open[0];
  const closed=unavailableText(board);
  // Somebody who has just been refused reads the reason in the alert. Once is enough.
  if (closed) return refused?null:<p data-reading-closed="">{closed}</p>;
  return <form method="post" data-reading-ask="" onSubmit={event=>{
    event.preventDefault();
    ask(String(new FormData(event.currentTarget).get("palace")) as PalaceId);
  }}>
    <label>Cung muốn đọc
      <select name="palace" value={palace?.id} onChange={event=>setChosen(event.currentTarget.value)}
        aria-describedby="reading-own">
        {board.palaces.map(item=><option key={item.id} value={item.id} disabled={!item.enough}>{palaceText(item)}</option>)}
      </select>
    </label>
    <p id="reading-own" role="status" className="overview-small">{palace && ownText(palace)}</p>
    <p data-reading-turns={board.turns.left}>{turnsText(board.turns)}</p>
    <button type="submit" className="primary" disabled={busy}>Viết bài cho cung này</button>
  </form>;
}

/** initial is not asked for again while nothing is pending. */
function ReadingView({initial,settled,sessionLost}:{initial:Reading;settled:()=>void;sessionLost:()=>void}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.read(initial.id,signal),[initial.id]);
  const {data,failure}=useLoaded(load,sessionLost,followReading,initial);
  const reading=data??initial;
  const {state,reason,evidence,article,sources}=reading;
  const waiting=isPending(state);
  const waited=isPending(initial.state) && !waiting;
  const title=useRef<HTMLHeadingElement>(null);

  useEffect(()=>title.current?.focus(),[]);
  // The list has a new state to show, and maybe a turn that came back.
  useEffect(()=>{
    if (waited) settled();
  },[waited,settled]);

  const heading=<h3 id="reading-heading" tabIndex={-1} ref={title}>Cung {reading.palace_name}</h3>;
  if (failure && isFinal(failure.status)) {
    return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading="gone">
      {heading}
      <p role="alert">{failure.message}</p>
    </section>;
  }
  const titles=new Map(sources.map(book=>[book.id,book.title]));
  return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading={state}>
    {heading}
    <div className="reading-state">
      <p role="status">{waiting?progressText(state):reason?stopText(reason):"Bài đã xong."}
        {waiting && failure && ` ${retryText(failure.status)}`}</p>
      {waiting && <p>Bạn có thể rời trang. Bài xong sẽ nằm trong danh sách của hồ sơ này.
        {isLate(reading.created_at) && ` Bài đang chờ lâu hơn thường lệ. Quá nửa giờ mà chưa tới lượt thì máy dừng lại và
          bạn không mất lượt.`}</p>}
      {article && <p className="overview-status">{readText(reading)}</p>}
      {article?.summary && <p className="reading-summary" data-reading-summary="">
        <strong>Tóm lại: </strong>{article.summary.text}</p>}
    </div>
    <div className="overview-facts">
      <h4>Lá số có gì</h4>
      <Lines items={evidence.facts}/>
      {evidence.links.length>0 && <Lines items={evidence.links}/>}
    </div>
    <div className="overview-quotes">
      {article && <>
        <h4>Có thể hiểu thế nào</h4>
        {article.withdrawn>0 && <p className="overview-note" data-reading-withdrawn={article.withdrawn}>
          {article.withdrawn} ý đã được gỡ vì câu sách làm căn cứ không còn được dùng.</p>}
        <ol className="reading-claims">{article.claims.map((claim,index)=>
          <ClaimView key={index} reading={reading} claim={claim}/>)}</ol>
        {article.limitations.length>0 && <>
          <h4>Giới hạn của bài</h4>
          <ul>{article.limitations.map(line=><li key={line}><p>{line}</p></li>)}</ul>
        </>}
        <p className="reading-question">{article.next_question}</p>
      </>}
      {article?<details>
        <summary>Mọi câu sách khớp với cung này: {evidence.statements.length}</summary>
        <p className="overview-small">{keptText}</p>
        <Quotations statements={evidence.statements} titles={titles}/>
        <Along items={evidence.related} titles={titles}/>
      </details>:<>
        <h4>Sách nói gì</h4>
        <p>Các câu sách khớp với cung này, do máy ghép, không dùng AI. {keptText}</p>
        <Quotations statements={evidence.statements} titles={titles}/>
        <Along items={evidence.related} titles={titles}/>
      </>}
      {evidence.hidden>0 && <p className="overview-small">Còn {evidence.hidden} câu khớp với lá số nhưng không hiện và không
        đưa cho AI, vì lời nặng nề.</p>}
      <Books items={sources}/>
      <p className="overview-small">Bản tri thức {reading.knowledge_version}. Mô hình viết {reading.model},
        {reading.reader && ` mô hình đọc lại ${reading.reader},`} lời nhắc {reading.prompt}
        {reading.finished_at && `, xong lúc ${when(reading.finished_at)}`}.</p>
    </div>
    {article && <ReadingFeedback reading={reading.id}/>}
  </section>;
}

/** Palaces the book says to read along, each with the page that says so. */
function Along({items,titles}:{items:Related[];titles:Map<string,string>}) {
  return items.map(({palace,basis,statements})=><div key={palace.id} data-reading-related={palace.id}>
    <h5>Sách dặn xem cùng cung {palace.name}</h5>
    <blockquote>{basis.quote}</blockquote>
    <p className="overview-small">{titles.get(basis.source)}, {pageText([basis.page,basis.page])}</p>
    <Quotations statements={statements} titles={titles}/>
  </div>);
}

function ClaimView({reading,claim}:{reading:Reading;claim:Claim}) {
  const quotes=claimQuotes(reading,claim);
  return <li data-claim="">
    {claim.title && <h5>{claim.title}</h5>}
    <p>{claim.insight && <strong>Sách nói: </strong>}{claim.interpretation}</p>
    {claim.insight && <p data-insight=""><strong>AI suy ra: </strong>{claim.insight}</p>}
    {claim.advice && <p><strong>Bạn có thể thử: </strong>{claim.advice}</p>}
    <p className="overview-small">{basisText(claim.facts)}</p>
    <details>
      <summary>Căn cứ: {claim.facts.length} dữ kiện, {quotes.length} câu sách</summary>
      <dl>
        <dt>Lá số có</dt>
        <dd><ul>{claim.facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul></dd>
        <dt>Sách viết</dt>
        {quotes.map(quote=><dd key={quote.id} data-quote={quote.id}>
          <blockquote>{quote.quote}</blockquote>
          <p className="overview-small">{quote.title}, {pageText(quote.pages)}</p>
        </dd>)}
      </dl>
    </details>
  </li>;
}
