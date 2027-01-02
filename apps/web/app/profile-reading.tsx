"use client";

import {Icon} from "./symbols";
import {useCallback,useEffect,useRef,useState} from "react";
import {aiNotice} from "../lib/accounts";
import {when} from "../lib/format";
import {amountText,askKey,besides,checkedText,isLate,isPending,isTopic,kept,limitText,ownText,palaceText,progressText,readText,readingApi,
  reworded,silent,soldRefusals,stateNames,stepFor,stopText,subjectText,topicNames,turnsText,unavailableText,type Article,type Claim,type Essay,
  type Reading,type ReadingBoard,type SubjectId} from "../lib/readings";
import type {Fact} from "../lib/overview";
import {buyPath,chartPath,dongText,openPath,price,productOf} from "../lib/shop";
import {isFinal,retryText} from "../lib/waiting";
import {AccountError,useAccountOperation} from "./account-access";
import type {Agreement} from "./account-profiles";
import {isWide} from "./chart-map";
import {goTo,goToPalace,Lines} from "./chart-overview";
import {LoadState,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {loadShop,Paused} from "./shop-parts";
import {Shelf} from "./shop-shelf";
import {ReadingFeedback} from "./ticket-form";

const followBoard=(board:ReadingBoard)=>board.items.some(item=>isPending(item.state))?3000:0;
const followReading=(reading:Reading)=>isPending(reading.state)?1500:0;

type ToChat=(question:{text:string;about:SubjectId|null})=>void;
/** What somebody came to read. turn grows with each request, also for the same subject. */
export type Wanted={about:SubjectId;turn:number};
/** reading is null while only the subject is known: then the page shows what comes next for it. */
type Open={about:SubjectId;reading:Reading|null;turn:number};
const nobody=()=>{};
/** How many articles a telephone lists at first. */
const few=4;

/** Articles written by a model, about one topic or one palace at a time. The chart and the overview do without them. */
export function ProfileReading({profile,agreement,sessionLost,toChat,wanted=null,onBoard}:{
  profile:string;agreement:Agreement;sessionLost:()=>void;
  /** Takes a question from the end of an article to the box where questions are asked. */ toChat?:ToChat;
  wanted?:Wanted|null;
  /** Hears what there is and what is open, or null while nothing may be shown. */ onBoard?:(board:ReadingBoard|null)=>void;
}) {
  const {refresh:askConsents}=agreement;
  const agreed=agreement.consents?.choices.ai_processing;
  // agreed is here because a changed consent changes what the board may show.
  const load=useCallback((signal:AbortSignal)=>readingApi.board(profile,signal),[profile,agreed]);
  const {data:board,current,error,reload,refresh}=useLoaded(load,sessionLost,followBoard);
  const [open,setOpen]=useState<Open|null>(null);
  const [heard,setHeard]=useState(0);
  const [all,setAll]=useState(false);
  const [keys]=useState(()=>askKey());
  const operation=useAccountOperation(sessionLost);
  const look=useCallback((about:SubjectId,reading:Reading|null=null)=>setOpen(last=>({about,reading,turn:(last?.turn??0)+1})),[]);
  const show=useCallback((reading:Reading)=>look(reading.palace,reading),[look]);
  if (wanted && wanted.turn!==heard) {
    setHeard(wanted.turn);
    look(wanted.about);
  }
  const allowed=agreed??board?.consent;
  // Withdrawing the consent closes the article. Agreeing again must not bring back an old copy that takes the focus.
  // What somebody came for, and has not seen yet, waits for the answer.
  if (open?.reading && allowed===false) setOpen(null);
  // The answer can change in another tab, and then the board knows first.
  useEffect(()=>{
    if (board && current && agreed!==undefined && board.consent!==agreed) askConsents();
  },[board,current,agreed,askConsents]);
  const shown=allowed?board:null;
  useEffect(()=>onBoard?.(shown),[shown,onBoard]);
  // Loading the page again, signing in again and the way back from the shop all lead to the same part. IDs only.
  const about=open?.about;
  useEffect(()=>{
    if (about) history.replaceState(null,"",chartPath(profile,about));
  },[profile,about]);

  const nameOf=(id:SubjectId)=>subjectText(id,isTopic(id)?topicNames[id]:board?.palaces.find(item=>item.id===id)?.name??"");

  const write=(what:SubjectId)=>void operation.run(signal=>
    readingApi.ask(profile,what,keys.of(what),signal).catch(failure=>{
      // Whatever refused it may have changed the turns, the switch or what is open.
      refresh();
      throw board?.shop?reworded(failure,soldRefusals):failure;
    }),reading=>{
      keys.done(what);
      show(reading);
      refresh();
    });
  const items=board && allowed?board.items:[];
  const latest=items.find(item=>item.state==="ready");

  return <section className="overview" aria-labelledby="reading-title" data-readings={board?.state??"loading"}>
    <h2 id="reading-title" tabIndex={-1}>Bài luận</h2>
    {/* Who has an article knows what one is. */}
    {!items.length && !open && <p>Bạn chọn một chuyên đề hoặc một cung. AI đọc các sao và dữ kiện trên lá số của bạn ở đó rồi viết
      thành một bài cho riêng bạn. Bài có thể sót.</p>}
    <LoadState ready={board!==null} error={error} reload={reload}/>
    {board && allowed===false && <div data-reading-consent="">
      {open && <p><strong>{nameOf(open.about)}</strong> đang chờ câu trả lời này của bạn.</p>}
      <p>{aiNotice}</p>
      <button type="button" className="primary" disabled={agreement.busy} onClick={agreement.agree}>
        Đồng ý cho xử lý bằng AI</button>
    </div>}
    {(operation.busy || agreement.busy) && <p role="status">Đang gửi yêu cầu…</p>}
    <AccountError message={operation.error || agreement.error}/>
    {allowed && board && open && (open.reading?
      <ReadingView key={open.turn} initial={open.reading} sold={board.shop!==null} settled={refresh} sessionLost={sessionLost} toChat={toChat}
        near={<Near about={open.about} nameOf={nameOf} look={look} toChat={toChat}/>}/>:
      <NextStep key={open.turn} board={board} profile={profile} about={open.about} name={nameOf(open.about)} busy={operation.busy}
        write={()=>write(open.about)} show={show} sessionLost={sessionLost}
        near={<Near about={open.about} nameOf={nameOf} look={look}/>}/>)}
    {items.length>0 && <div>
      <h3>Bài của lá số này</h3>
      <ul className="reading-list" data-reading-list="" data-all={all?"":undefined}>{items.map(item=><li key={item.id}>
        <button type="button" className={item===latest && !open?"primary":"plain"} disabled={operation.busy} data-reading-open={item.id}
          onClick={()=>void operation.run(signal=>readingApi.read(item.id,signal),show)}>
          {item===latest && !open && "Đọc bài: "}{nameOf(item.palace)}, {when(item.created_at)}</button>
        <span>{stateNames[item.state]}</span>
      </li>)}</ul>
      {items.length>few && !all && <button type="button" className="plain small-only" data-reading-all="" onClick={()=>{
        setAll(true);
        // The button goes away, so the keyboard goes to the first line that was out of sight.
        requestAnimationFrame(()=>document.querySelector<HTMLElement>(`.reading-list > :nth-child(${few+1}) button`)?.focus());
      }}>Xem đủ {items.length} bài</button>}
    </div>}
    {board && allowed && <Ask key={`ask-${open?.turn}`} first={open?.about} board={board} busy={operation.busy} refused={operation.error!==""} ask={write}/>}
    <details><summary>Bài được kiểm thế nào</summary><p>{checkedText}</p></details>
    {board?.shop && allowed && <Shelf board={board} profile={profile}/>}
  </section>;
}

/** The palaces beside this one, and the way to a question about it. */
function Near({about,nameOf,look,toChat}:{about:SubjectId;nameOf:(id:SubjectId)=>string;look:(about:SubjectId)=>void;toChat?:ToChat}) {
  const beside=besides(about);
  // Nobody is told about illness, so nobody is invited to ask.
  const asks=toChat && about!==silent;
  if (!beside && !asks) return null;
  return <nav className="reading-near" aria-label="Đọc tiếp">
    {beside && <>
      <button type="button" className="plain" data-reading-before={beside.before} onClick={()=>look(beside.before)}>
        <span><span aria-hidden="true">‹ </span>Cung trước</span><b>{nameOf(beside.before)}</b></button>
      <button type="button" className="plain" data-reading-after={beside.after} onClick={()=>look(beside.after)}>
        <span>Cung sau<span aria-hidden="true"> ›</span></span><b>{nameOf(beside.after)}</b></button>
    </>}
    {asks && <button type="button" className="plain shop-outlined" data-reading-chat="" onClick={()=>toChat({text:"",about})}>
      Hỏi tiếp về {nameOf(about)}</button>}
  </nav>;
}

/** Somebody came to read about one subject. If the article is there it opens. Otherwise this says what is in the way, and the
 *  one thing to do about it. */
function NextStep({board,profile,about,name,busy,write,show,sessionLost,near}:{
  board:ReadingBoard;profile:string;about:SubjectId;name:string;busy:boolean;write:()=>void;show:(reading:Reading)=>void;
  sessionLost:()=>void;near:React.ReactNode;
}) {
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>arrive(title.current),[]);
  const {kind,item}=stepFor(board,about);
  const closed=unavailableText(board);
  return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading-step={kind}>
    <h3 id="reading-heading" tabIndex={-1} ref={title}>{name}</h3>
    <div className="reading-state">
      {(kind==="read" || kind==="wait")?<Fetch id={item!.id} show={show} sessionLost={sessionLost}/>:
        kind==="locked"?<Locked board={board} profile={profile} about={about} name={name}/>:
        kind==="missing"?<p>Chưa có đủ căn cứ để viết bài luận về {name}, nên trang không bán và không viết phần này.</p>:<>
          <p>{kind==="failed"?stopText(item!.reason??"failed_check",board.shop?kept.section:kept.turn):
            `Chưa có bài về ${name}. AI viết từ dữ kiện trên lá số của bạn khi bạn bấm nút, và bạn rời trang được trong lúc chờ.`}</p>
          {closed?<p>{closed}</p>:
            <button type="button" className="primary" data-reading-write={about} disabled={busy} onClick={write}>
              {kind==="failed"?"Viết lại bài này":`Viết bài ${name}`}</button>}
        </>}
      {!isTopic(about) && kind!=="read" && <p><button type="button" className="plain" data-reading-short="" onClick={()=>goToPalace(about)}>
        Đọc ý ngắn về {name} ở Bản đồ</button></p>}
    </div>
    {near}
  </section>;
}

function Fetch({id,show,sessionLost}:{id:string;show:(reading:Reading)=>void;sessionLost:()=>void}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.read(id,signal),[id]);
  const {data,error,reload}=useLoaded(load,sessionLost);
  useEffect(()=>{
    if (data) show(data);
  },[data,show]);
  return <LoadState ready={false} error={error} reload={reload}/>;
}

/** The price is a hint, as on the shelf: the offer is what counts. */
function Locked({board,profile,about,name}:{board:ReadingBoard;profile:string;about:SubjectId;name:string}) {
  const {data}=useLoaded(loadShop,nobody);
  const shop=data?.shop;
  const part=shop && productOf(shop,"mot_phan"), whole=shop && productOf(shop,"tron_la_so");
  const along=about===silent;
  const buying=board.shop?.mode==="open" && board.state==="on";
  return <>
    <p>Bài luận về {name} chưa mở cho lá số này.{along && ` ${name} không bán riêng, mở theo Trọn lá số${
      whole?`, ${dongText(whole.xu*1000)} mỗi phần`:""}.`}</p>
    {board.shop?.mode==="paused"?<Paused/>:!buying?<p className="shop-paused">Phần viết bài đang tạm ngừng nên trang chưa bán thêm.</p>:
      <div className="shop-actions">
        <PublicLink className="primary" data-reading-buy={about} href={openPath(profile,about)}>
          {along?"Mở Trọn lá số":`Mở ${name}${part?`, ${price(part.xu)}`:""}`}</PublicLink>
        {!along && <PublicLink href={buyPath({product:"tron_la_so",profile,section:about})}>Xem Trọn lá số</PublicLink>}
      </div>}
  </>;
}

/** The title takes the keyboard and stands at the top of what is to be read. */
function arrive(title:HTMLElement|null) {
  title?.focus({preventScroll:true});
  title?.scrollIntoView({block:"start"});
}

/** Topics come first: work, love and money are what people ask about. A palace is for those who know the chart. */
function Ask({board,first,busy,refused,ask}:{
  board:ReadingBoard;/** What is being read, to begin with. */ first?:SubjectId;busy:boolean;refused:boolean;ask:(what:SubjectId)=>void;
}) {
  const {topics,palaces,shop}=board;
  const [chosen,setChosen]=useState<string>(first?isTopic(first)?first:"palace":"");
  const [last,setLast]=useState<string>(first && !isTopic(first)?first:"");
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
    {palaces.some(item=>!item.enough) && <p className="overview-small">Cung chưa đủ căn cứ để viết bài vẫn có lời giải nghĩa.{" "}
      <button type="button" className="plain" data-to-map="" onClick={()=>goTo("map-title")}>Mở Bản đồ</button></p>}
    {shop?limit && <p data-reading-limit="">{limit}</p>:<p data-reading-turns={board.turns.left}>{turnsText(board.turns)}</p>}
    {[...topics,...palaces].some(locked) && <p><button type="button" className="plain" onClick={()=>goTo("shelf-title")}>
      Xem các phần chưa mở</button></p>}
    <button type="submit" className="primary" disabled={busy}>Viết bài{picked && `: ${subjectText(picked.id,picked.name)}`}</button>
  </form>;
}

/** initial is not asked for again while nothing is pending. */
function ReadingView({initial,sold,settled,sessionLost,toChat,near}:{
  initial:Reading;sold:boolean;settled:()=>void;sessionLost:()=>void;toChat?:ToChat;near?:React.ReactNode;
}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.read(initial.id,signal),[initial.id]);
  const {data,failure}=useLoaded(load,sessionLost,followReading,initial);
  const reading=data??initial;
  const {state,reason,evidence,article}=reading;
  const waiting=isPending(state);
  const waited=isPending(initial.state) && !waiting;
  const title=useRef<HTMLHeadingElement>(null);

  // Beside a wide column there is room for the facts. On a telephone the article comes first and they wait behind a line.
  const [roomy]=useState(isWide);

  useEffect(()=>arrive(title.current),[]);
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
  return <section className="overview-section reading-view" aria-labelledby="reading-heading" data-reading={state}>
    {heading}
    <div className="reading-state">
      <p role="status" className={article?"sr":undefined}>{waiting?progressText(state):
        reason?stopText(reason,sold?kept.section:kept.turn):"Bài đã xong."}
        {waiting && failure && ` ${retryText(failure.status)}`}</p>
      {waiting && <p>Bạn có thể rời trang. Bài xong sẽ nằm trong danh sách của hồ sơ này.
        {!isTopic(reading.palace) && <> Trong lúc chờ, bạn <button type="button" className="plain" onClick={()=>goToPalace(reading.palace)}>đọc ý ngắn
          về cung này</button>.</>}
        {isLate(reading.created_at) && ` Bài đang chờ lâu hơn thường lệ. Quá nửa giờ mà chưa tới lượt thì máy dừng lại và ${
          sold?"phần này vẫn mở":"bạn không mất lượt"}.`}</p>}
      {article?.summary && <p className="reading-summary" data-reading-summary="">
        {article.version===2?article.summary:article.summary.text}</p>}
      {article && <p className="overview-status">{readText(reading)}</p>}
    </div>
    <div className="reading-body">
      {article?<>
        {article.withdrawn>0 && <p className="overview-note" data-reading-withdrawn={article.withdrawn}>
          {article.withdrawn} phần đã được gỡ vì căn cứ của nó không còn được dùng.</p>}
        {article.version===2?<EssayText essay={article}
          ask={toChat && (text=>toChat({text,about:reading.palace}))}/>:<ArticleText article={article}/>}
      </>:!waiting && <p>{isTopic(reading.palace)?"Các cung liên quan vẫn":"Cung này vẫn"} có lời giải nghĩa ở Bản đồ.{" "}
        <button type="button" className="plain" onClick={()=>isTopic(reading.palace)?goTo("map-title"):goToPalace(reading.palace)}>Mở Bản đồ</button></p>}
      {near}
      <WrittenWith reading={reading}/>
    </div>
    <details className="overview-facts" open={roomy}>
      <summary>Lá số có gì</summary>
      <Lines items={evidence.facts}/>
      {evidence.links.length>0 && <Lines items={evidence.links}/>}
    </details>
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

/** One piece of prose. What each part rests on waits behind a line, so that reading is never broken off. */
export function EssayText({essay,ask}:{essay:Essay;ask?:(question:string)=>void}) {
  return <>
    {essay.sections.map((section,index)=><section key={index} className="reading-part" data-essay-part="">
      <h4>{section.title}</h4>
      {section.paragraphs.map(text=><p key={text}>{text}</p>)}
      <Why reasons={section.why} facts={section.facts}/>
    </section>)}
    {essay.limits && <p className="overview-note" data-essay-limits={essay.coverage}>{essay.limits}</p>}
    {essay.follow_ups.length>0 && <div className="reading-next">
      <h4>Câu hỏi bạn có thể nghĩ tiếp</h4>
      {ask && <p>Bấm một câu để hỏi tiếp trên chính lá số này. Câu chỉ được gửi khi bạn bấm gửi.</p>}
      <ul>{essay.follow_ups.map(text=><li key={text}>{ask?<button type="button" className="plain" data-ask-next="" onClick={()=>ask(text)}>
        {text}<Icon name="arrow"/></button>:text}</li>)}</ul>
    </div>}
  </>;
}

function ArticleText({article}:{article:Article}) {
  return <>
    {article.claims.map((claim,index)=><section key={index} className="reading-part" data-claim="">
      <ClaimText claim={claim}/></section>)}
    {article.limitations.map(line=><p key={line} className="overview-small">{line}</p>)}
    <p className="reading-question">{article.next_question}</p>
  </>;
}

/** The words of one point, in an article and in an answer. */
export function ClaimText({claim}:{claim:Claim}) {
  return <>
    {claim.title && <h4>{claim.title}</h4>}
    <p>{claim.interpretation} {claim.insight}</p>
    {claim.advice && <p>{claim.advice}</p>}
    <Why facts={claim.facts}/>
  </>;
}

/** Why a part says what it says: reasons in plain words where there are some, then what stands in the chart. */
function Why({reasons=[],facts}:{reasons?:Essay["sections"][number]["why"];facts:Fact[]}) {
  return <details data-why="">
    <summary>Vì sao luận như vậy?</summary>
    {reasons.map(({title,text})=><p key={title}><strong>{title}.</strong> {text}</p>)}
    <p className="overview-small">Dữ kiện trên lá số:</p>
    <ul className="map-facts">{facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul>
  </details>;
}
