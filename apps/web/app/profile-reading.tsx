"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {aiNotice} from "../lib/accounts";
import {when} from "../lib/format";
import {allStatements,amountText,askKey,basisText,checkedText,claimQuotes,isLate,isPending,isTopic,kept,keptText,limitText,ownText,
  palaceText,progressText,readText,readingApi,reworded,soldRefusals,stateNames,stopText,subjectText,topicNames,turnsText,unavailableText,
  type Claim,type Reading,type ReadingBoard,type Related,type SubjectId} from "../lib/readings";
import {pageText} from "../lib/sources";
import {isFinal,retryText} from "../lib/waiting";
import {AccountError,useAccountOperation} from "./account-access";
import type {Agreement} from "./account-profiles";
import {Books,CutNote,goTo,Lines,Quotations,Quote} from "./chart-overview";
import {LoadState,useLoaded} from "./loaded";
import {Shelf} from "./shop-shelf";
import {ReadingFeedback} from "./ticket-form";

const followBoard=(board:ReadingBoard)=>board.items.some(item=>isPending(item.state))?3000:0;
const followReading=(reading:Reading)=>isPending(reading.state)?1500:0;

/** Articles written by a model, about one topic or one palace at a time. The chart and the overview do without them. */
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

  const nameOf=(id:SubjectId)=>subjectText(id,isTopic(id)?topicNames[id]:board?.palaces.find(item=>item.id===id)?.name??"");

  return <section className="overview" aria-labelledby="reading-title" data-readings={board?.state??"loading"}>
    <h2 id="reading-title" tabIndex={-1}>Bài luận</h2>
    <p>Bạn chọn một chuyên đề hoặc một cung. AI đọc các câu sách khớp với lá số của bạn ở đó rồi viết thành bài cho riêng
      bạn, mỗi ý kèm câu sách. Bài có thể sót.</p>
    <details><summary>Bài được kiểm thế nào</summary><p>{checkedText}</p></details>
    <LoadState ready={board!==null} error={error} reload={reload}/>
    {board && allowed===false && <div data-reading-consent="">
      <p>{aiNotice}</p>
      <button type="button" className="primary" disabled={agreement.busy} onClick={agreement.agree}>
        Đồng ý cho xử lý bằng AI</button>
    </div>}
    {board && allowed && <Ask board={board} busy={operation.busy} refused={operation.error!==""} ask={what=>void operation.run(signal=>
      readingApi.ask(profile,what,keys.of(what),signal).catch(failure=>{
        // Whatever refused it may have changed the turns, the switch or what is open.
        refresh();
        throw board.shop?reworded(failure,soldRefusals):failure;
      }),reading=>{
        keys.done(what);
        show(reading);
        refresh();
      })}/>}
    {(operation.busy || agreement.busy) && <p role="status">Đang gửi yêu cầu…</p>}
    <AccountError message={operation.error || agreement.error}/>
    {allowed && open && <ReadingView key={open.turn} initial={open.reading} sold={board?.shop!=null} settled={refresh}
      sessionLost={sessionLost}/>}
    {board && allowed && board.items.length>0 && <div>
      <h3>Bài của hồ sơ này</h3>
      <ul className="reading-list" data-reading-list="">{board.items.map(item=><li key={item.id}>
        <button type="button" className="plain" disabled={operation.busy} data-reading-open={item.id}
          onClick={()=>void operation.run(signal=>readingApi.read(item.id,signal),show)}>
          {nameOf(item.palace)}, {when(item.created_at)}</button>
        <span>{stateNames[item.state]}</span>
      </li>)}</ul>
    </div>}
    {board?.shop && allowed && <Shelf board={board} profile={profile}/>}
  </section>;
}

/** Topics come first: work, love and money are what people ask about. A palace is for those who know the chart. */
function Ask({board,busy,refused,ask}:{board:ReadingBoard;busy:boolean;refused:boolean;ask:(what:SubjectId)=>void}) {
  const {topics,palaces,shop}=board;
  const [chosen,setChosen]=useState("");
  const [last,setLast]=useState("");
  // Where sections are sold, only those that were opened can be written.
  const locked=(item:{id:SubjectId;enough:boolean})=>item.enough && shop!==null && !shop.open.includes(item.id);
  const free=(item:{id:SubjectId;enough:boolean})=>item.enough && !locked(item);
  const topic=topics.filter(free);
  const open=palaces.filter(free);
  const palace=open.find(item=>item.id===last) ?? open[0];
  // Until somebody chooses, and when the choice has closed meanwhile, the first that is open.
  const picked=topic.find(item=>item.id===chosen) ?? (chosen==="palace"?palace:undefined) ?? topic[0] ?? palace;
  const closed=unavailableText(board);
  // Somebody who has just been refused reads the reason in the alert. Once is enough.
  if (closed) return refused?null:<p data-reading-closed="">{closed}</p>;
  if (shop && !picked) return <p data-reading-locked="">Bạn chưa mở phần nào của lá số này.</p>;
  const limit=shop && limitText(board.turns);
  const choose=(event:React.ChangeEvent<HTMLInputElement>)=>setChosen(event.currentTarget.value);
  return <form method="post" data-reading-ask="" onSubmit={event=>{
    event.preventDefault();
    if (picked) ask(picked.id);
  }}>
    {topics.length>0 && <fieldset className="reading-choices">
      <legend>Bạn muốn đọc về điều gì?</legend>
      {topics.map(item=><label key={item.id}>
        <input type="radio" name="about" value={item.id} checked={picked===item} disabled={!free(item)} onChange={choose}/>
        <span><strong>{item.name}</strong> ({locked(item)?"chưa mở":amountText(item)})<span>{item.about}</span></span>
      </label>)}
      <label>
        <input type="radio" name="about" value="palace" checked={picked===palace} disabled={!palace} onChange={choose}/>
        <span><strong>Một cung trong lá số</strong><span>Chọn cung ở ô ngay dưới.</span></span>
      </label>
    </fieldset>}
    <label>Cung muốn đọc
      <select name="palace" value={palace?.id} disabled={!palace} aria-describedby="reading-own" onChange={event=>{
        setLast(event.currentTarget.value);
        setChosen("palace");
      }}>
        {palaces.map(item=><option key={item.id} value={item.id} disabled={!free(item)}>{locked(item)?`${item.name} (chưa mở)`:palaceText(item)}</option>)}
      </select>
    </label>
    <p id="reading-own" role="status" className="overview-small">{picked && ownText(picked)}</p>
    {shop?limit && <p data-reading-limit="">{limit}</p>:<p data-reading-turns={board.turns.left}>{turnsText(board.turns)}</p>}
    {[...topics,...palaces].some(locked) && <p><button type="button" className="plain" onClick={()=>goTo("shelf-title")}>
      Xem các phần chưa mở</button></p>}
    <button type="submit" className="primary" disabled={busy}>Viết bài{picked && `: ${subjectText(picked.id,picked.name)}`}</button>
  </form>;
}

/** initial is not asked for again while nothing is pending. */
function ReadingView({initial,sold,settled,sessionLost}:{initial:Reading;sold:boolean;settled:()=>void;sessionLost:()=>void}) {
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

  const heading=<h3 id="reading-heading" tabIndex={-1} ref={title}>{subjectText(reading.palace,reading.palace_name)}</h3>;
  if (failure && isFinal(failure.status)) {
    return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading="gone">
      {heading}
      <p role="alert">{failure.message}</p>
    </section>;
  }
  const titles=new Map(sources.map(book=>[book.id,book.title]));
  const here=isTopic(reading.palace)?"chuyên đề này":"cung này";
  const cutNote=<CutNote items={[...allStatements(evidence),...evidence.related.map(item=>item.basis)]}/>;
  return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading={state}>
    {heading}
    <div className="reading-state">
      <p role="status">{waiting?progressText(state):reason?stopText(reason,sold?kept.section:kept.turn):"Bài đã xong."}
        {waiting && failure && ` ${retryText(failure.status)}`}</p>
      {waiting && <p>Bạn có thể rời trang. Bài xong sẽ nằm trong danh sách của hồ sơ này.
        {isLate(reading.created_at) && ` Bài đang chờ lâu hơn thường lệ. Quá nửa giờ mà chưa tới lượt thì máy dừng lại và ${
          sold?"phần này vẫn mở":"bạn không mất lượt"}.`}</p>}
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
        {cutNote}
        <ol className="reading-claims">{article.claims.map((claim,index)=>
          <ClaimView key={index} reading={reading} claim={claim}/>)}</ol>
        {article.limitations.length>0 && <>
          <h4>Giới hạn của bài</h4>
          <ul>{article.limitations.map(line=><li key={line}><p>{line}</p></li>)}</ul>
        </>}
        <p className="reading-question">{article.next_question}</p>
      </>}
      {article?<details>
        <summary>Mọi câu sách khớp với {here}: {evidence.statements.length}</summary>
        <p className="overview-small">{keptText}</p>
        <Quotations statements={evidence.statements} titles={titles}/>
        <Along items={evidence.related} titles={titles}/>
      </details>:<>
        <h4>Sách nói gì</h4>
        <p>Các câu sách khớp với {here}, do máy ghép, không dùng AI. {keptText}</p>
        {cutNote}
        <Quotations statements={evidence.statements} titles={titles}/>
        <Along items={evidence.related} titles={titles}/>
      </>}
      {evidence.hidden>0 && <p className="overview-small">Còn {evidence.hidden} câu khớp với lá số nhưng không hiện và không
        đưa cho AI, vì lời nặng nề.</p>}
      <Books items={sources}/>
      <WrittenWith reading={reading}/>
    </div>
    {article && <ReadingFeedback reading={reading.id}/>}
  </section>;
}

export function WrittenWith({reading}:{
  reading:Pick<Reading,"knowledge_version"|"model"|"reader"|"prompt"|"finished_at">;
}) {
  return <p className="overview-small">Bản tri thức {reading.knowledge_version}. Mô hình viết {reading.model},
    {reading.reader && ` mô hình đọc lại ${reading.reader},`} lời nhắc {reading.prompt}
    {reading.finished_at && `, xong lúc ${when(reading.finished_at)}`}.</p>;
}

/** Palaces the book says to read along, each with the page that says so. */
function Along({items,titles}:{items:Related[];titles:Map<string,string>}) {
  return items.map(({palace,basis,statements})=><div key={palace.id} data-reading-related={palace.id}>
    <h5>Sách dặn xem cùng cung {palace.name}</h5>
    <Quote text={basis.quote}/>
    <p className="overview-small">{titles.get(basis.source)}, {pageText([basis.page,basis.page])}</p>
    <Quotations statements={statements} titles={titles}/>
  </div>);
}

/** The words of one point, in an article and in an answer. What the book says and what the writer adds stand apart. */
export function ClaimText({claim}:{claim:Claim}) {
  return <>
    {claim.title && <h5>{claim.title}</h5>}
    <p>{claim.insight && <strong>Sách nói: </strong>}{claim.interpretation}</p>
    {claim.insight && <p data-insight=""><strong>AI suy ra: </strong>{claim.insight}</p>}
    {claim.advice && <p><strong>Bạn có thể thử: </strong>{claim.advice}</p>}
    <p className="overview-small">{basisText(claim.facts)}</p>
  </>;
}

function ClaimView({reading,claim}:{reading:Reading;claim:Claim}) {
  const quotes=claimQuotes(reading,claim);
  return <li data-claim="">
    <ClaimText claim={claim}/>
    <details>
      <summary>Căn cứ: {claim.facts.length} dữ kiện, {quotes.length} câu sách</summary>
      <dl>
        <dt>Lá số có</dt>
        <dd><ul>{claim.facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul></dd>
        <dt>Sách viết</dt>
        {quotes.map(quote=><dd key={quote.id} data-quote={quote.id}>
          <Quote text={quote.quote}/>
          <p className="overview-small">{quote.title}, {pageText(quote.pages)}</p>
        </dd>)}
      </dl>
    </details>
  </li>;
}
