"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {when} from "../lib/format";
import {allStatements,askKey,isLate,isPending,kept as still,readingApi,readText,RefusedError,reworded,stopText,
  type SubjectId} from "../lib/readings";
import {buyPath,cardLeft} from "../lib/shop";
import {aboutText,boughtText,closedText,emptied,hasOwnWords,isUsedUp,isWaiting,longest,questionTurns,shortest,soldRefusals,suggestions,
  threadApi,unheard,waitingText,withQuestion,type Question,type ThreadBoard} from "../lib/threads";
import {tidy} from "../lib/tickets";
import {AccountError,useAccountOperation} from "./account-access";
import type {Agreement} from "./account-profiles";
import {Books,CutNote,goTo,Quotations} from "./chart-overview";
import {Help,Listeners} from "./help";
import {LoadState,Notice,useLoaded} from "./loaded";
import {ClaimText,WrittenWith} from "./profile-reading";
import {PublicLink} from "./public-shell";
import {ReadingFeedback} from "./ticket-form";
import "./chat.css";

export type Draft={text:string;about:SubjectId|null};
const empty:Draft={text:"",about:null};
const follow=(board:ThreadBoard)=>isWaiting(board)?2000:0;
/** How many questions show at first. The rest is one key away. */
const recent=3;
/** The question whose sending ended the session. It waits in memory alone, never in storage. Nobody but the owner of
 *  this profile can open it again, and the next conversation on the page empties this, whoever it belongs to. */
let kept:{profile:string;draft:Draft}|null=null;

/** Questions about the chart of a saved profile, under its articles. What is typed lives in this component, and in kept. */
export function ProfileChat({profile,agreement,sessionLost,offer=null}:{
  profile:string;agreement:Agreement;sessionLost:()=>void;
  /** A question another part of the page suggests. Each new one replaces what is in the box. */ offer?:Draft|null;
}) {
  const {refresh:askConsents}=agreement;
  const agreed=agreement.consents?.choices.ai_processing;
  // agreed is here because a changed consent changes what the board may show.
  const load=useCallback((signal:AbortSignal)=>threadApi.board(profile,signal),[profile,agreed]);
  const {data:board,setData,error,reload,refresh}=useLoaded(load,sessionLost,follow);
  const [draft,setDraft]=useState(()=>kept?.profile===profile?kept.draft:empty);
  const [offered,setOffered]=useState(offer);
  if (offer!==offered) {
    setOffered(offer);
    if (offer) setDraft(offer);
  }
  useEffect(()=>{
    kept=null;
  },[]);
  /** Whether the words that were sent last came back with the numbers of people who listen. */
  const [help,setHelp]=useState(false);
  /** Whether the box takes the keyboard when it returns. */
  const back=useRef(false);
  const [asked,setAsked]=useState("");
  const [removing,setRemoving]=useState(false);
  const [notice,setNotice]=useState("");
  const [keys]=useState(()=>askKey());
  const operation=useAccountOperation(()=>{
    kept={profile,draft};
    sessionLost();
  });
  const heading=<h2 id="chat-title" tabIndex={-1}>Hỏi về lá số</h2>;

  if (!board) return <section className="overview chat" aria-labelledby="chat-title" data-chat="loading">
    {heading}
    <LoadState ready={false} error={error} reload={reload}/>
    {error && <Listeners className="overview-small"/>}
  </section>;
  const {state,thread,total,messages,turns,shop}=board;
  const usedUp=isUsedUp(board);
  const closed=closedText(board);
  // Nobody has asked anything here and nobody can. That is all there is to say.
  if (state!=="on" && !total) return <section className="overview chat" aria-labelledby="chat-title" data-chat={state}>
    {heading}
    <p data-chat-closed="">{closed}</p>
    <Listeners className="overview-small"/>
  </section>;

  const allowed=board.consent && agreed!==false;
  // Withdrawing the consent closes all of this. Agreeing again must not bring back something that takes the focus.
  if (!allowed && (asked || help || operation.error)) {
    setAsked("");
    setHelp(false);
    operation.clearError();
  }
  const send=(typed:string,about:SubjectId|null)=>{
    const text=tidy(typed);
    // Unchanged words keep their key, so sending again after a lost answer is still one question.
    const words=JSON.stringify([text,about]);
    setNotice("");
    void operation.run(async signal=>{
      try {
        const place=thread??await threadApi.open(profile,signal);
        return {place,question:await threadApi.ask(place.id,text,about,keys.of(words),signal)};
      } catch (failure) {
        if (!(failure instanceof RefusedError)) throw failure;
        if (failure.code==="NEED_HELP") return "help";
        if (failure.code==="CONSENT_REQUIRED") askConsents();
        if (failure.code==="NOT_FOUND") setData(emptied(board));
        // Whatever refused it may have changed the turns, the switch, the conversation or what is left of what was bought.
        refresh();
        throw shop?reworded(failure,soldRefusals):failure;
      }
    },reply=>{
      if (reply==="help") return setHelp(true);
      keys.done(words);
      setDraft(empty);
      setAsked(reply.question.id);
      setData(withQuestion(board,reply.place,reply.question));
      // For the turns that are left.
      refresh();
    });
  };

  return <section className="overview chat" aria-labelledby="chat-title" data-chat={state}>
    {heading}
    <Notice text={notice}/>
    <p>Bạn hỏi một câu, AI trả lời dựa vào những câu sách khớp với lá số của bạn. Lời đáp được kiểm như bài luận ở trên, và
      vẫn có thể sót.</p>
    <LoadState ready error={error} reload={reload}/>
    {!allowed && <div data-chat-consent="">
      <p>Phần này cần quyền xử lý dữ liệu bằng AI.{total>0 && ` ${total} câu bạn đã hỏi đang được ẩn đi.`}</p>
      <button type="button" className="plain" onClick={()=>goTo("reading-title")}>Xem và chọn ở phần Bài luận</button>
    </div>}
    {allowed && thread && messages.length>0 && <Conversation key={thread.id} board={board} asked={asked} sessionLost={sessionLost}
      remove={()=>setRemoving(true)}/>}
    {allowed && closed && <p data-chat-closed="">{closed}</p>}
    {allowed && !closed && (help?<Help focus lead={unanswered}>
      <p>Câu vừa rồi không được lưu lại và không gửi cho AI.</p>
      <button type="button" className="plain" onClick={()=>{
        back.current=true;
        setHelp(false);
      }}>Quay lại ô câu hỏi</button>
      {otherwise}
    </Help>:<>
      {/* Words that were typed stay in sight, also when there is no question left to send them with. */}
      {(!usedUp || draft.text.trim()) && <Ask board={board} draft={draft} busy={operation.busy} error={operation.error} back={back}
        change={setDraft} send={send}/>}
      {shop?<Bought shop={shop} turns={turns} typed={draft.text.trim()!==""}/>:
        <p data-chat-turns={turns.left}>{questionTurns(turns)}</p>}
      {!usedUp && !hasOwnWords(board,draft.text) && <Suggested board={board} about={draft.about} busy={operation.busy} pick={next=>{
        setDraft(next);
        document.getElementById("chat-question")?.focus();
      }}/>}
    </>)}
    {(!help || closed) && unheard(board,allowed,operation.error!=="") && <Listeners className="overview-small"/>}
    {thread && total>0 && <Remove thread={thread.id} sold={shop!==null} open={removing} setOpen={setRemoving} sessionLost={sessionLost}
      onDone={()=>{
        setAsked("");
        setNotice("Đã xóa cuộc hỏi đáp.");
        setData(emptied(board));
        refresh();
      }}/>}
  </section>;
}

/** What is left of the questions that were bought, and the way to more. */
function Bought({shop,turns,typed}:{shop:NonNullable<ThreadBoard["shop"]>;turns:ThreadBoard["turns"];typed:boolean}) {
  const {questions_left,card,mode}=shop;
  return <div data-chat-questions={questions_left}>
    <p role="status">{boughtText(questions_left,turns)}</p>
    {card && <p data-chat-card={card.left_today}>Thẻ 30 ngày: {cardLeft(card)}</p>}
    {!questions_left && (mode==="open"?<PublicLink href={buyPath({product:"cau_hoi"})} target={typed?"_blank":undefined}>
      Mua thêm câu hỏi{typed && " (mở trang mới, câu đang viết vẫn còn ở đây)"}</PublicLink>:
      <p>Trang đang tạm dừng nhận đơn mới nên chưa mua thêm được.</p>)}
  </div>;
}

function Ask({board,draft,busy,error,back,change,send}:{
  board:ThreadBoard;draft:Draft;busy:boolean;error:string;back:{current:boolean};change:(draft:Draft)=>void;
  send:(text:string,about:SubjectId|null)=>void;
}) {
  const {text,about}=draft;
  const waiting=isWaiting(board);
  const usedUp=isUsedUp(board);
  const box=useRef<HTMLTextAreaElement>(null);
  useEffect(()=>{
    if (back.current) box.current?.focus();
    back.current=false;
  },[back]);
  return <form method="post" className="chat-ask" data-chat-ask="" onSubmit={event=>{
    event.preventDefault();
    send(text,about);
  }}>
    <label htmlFor="chat-question">Câu hỏi của bạn</label>
    <p id="chat-hint" className="overview-small">Đừng viết tên, số điện thoại hay địa chỉ của bạn hoặc của người khác. Máy
      không nhận ra tên người. Trước khi lưu, máy che phần lớn ngày tháng, số dài, địa chỉ thư và đường dẫn, nhưng có thể
      sót. Tối đa {longest} ký tự.</p>
    <textarea id="chat-question" name="question" rows={3} required minLength={shortest} maxLength={longest} ref={box}
      aria-describedby="chat-hint" readOnly={busy} value={text} onChange={event=>change({text:event.currentTarget.value,about})}/>
    {/* For the eye alone. Read out on every key it would drown what is typed. */}
    <p className="chat-count" aria-hidden="true">{text.length}/{longest}</p>
    <label>Hỏi về chuyện gì (không bắt buộc)
      <select name="about" value={about??""} onChange={event=>
        change({text,about:(event.currentTarget.value||null) as SubjectId|null})}>
        <option value="">Để máy tự chọn</option>
        {board.subjects.map(({id,name})=><option key={id} value={id}>{aboutText(id,name)}</option>)}
      </select>
    </label>
    <AccountError message={error}/>
    <button type="submit" className="primary" disabled={busy || waiting || usedUp}>Gửi câu hỏi</button>
    {busy && <p role="status">Đang gửi câu hỏi…</p>}
    {waiting && !busy && <p>Câu trước có lời đáp rồi thì bạn gửi được câu tiếp theo.</p>}
  </form>;
}

function Suggested({board,about,busy,pick}:{
  board:ThreadBoard;about:SubjectId|null;busy:boolean;pick:(draft:Draft)=>void;
}) {
  const items=suggestions(board,about);
  if (!items.length) return null;
  return <div role="group" aria-labelledby="chat-suggested" className="chat-suggested" data-chat-suggested="">
    <h3 id="chat-suggested">Chưa biết hỏi gì?</h3>
    <p>Bấm một câu để điền vào ô. Câu chỉ được gửi khi bạn bấm Gửi câu hỏi.</p>
    <ul>{items.map(item=><li key={item.text}>
      <button type="button" className="plain" disabled={busy} onClick={()=>pick(item)}>{item.text}</button></li>)}</ul>
  </div>;
}

/** Oldest first. asked is the question that was sent from this page a moment ago. */
function Conversation({board,asked,sessionLost,remove}:{
  board:ThreadBoard;asked:string;sessionLost:()=>void;remove:()=>void;
}) {
  const {messages,total}=board;
  const [start,setStart]=useState(Math.max(0,messages.length-recent));
  const [revealed,setRevealed]=useState("");
  return <>
    {total>messages.length && <p className="overview-small" data-chat-more={total}>Trang giữ {messages.length} câu gần nhất
      trong {total} câu bạn đã hỏi. Bản xuất dữ liệu của hồ sơ có đủ cả.</p>}
    {start>0 && <button type="button" className="plain" onClick={()=>{
      setRevealed(messages[0]!.id);
      setStart(0);
    }}>Xem {start} câu cũ hơn</button>}
    <ol className="chat-turns">{messages.slice(start).map(turn=><Turn key={turn.id} turn={turn} sold={board.shop!==null}
      focus={turn.id===asked || turn.id===revealed} sessionLost={sessionLost} remove={remove}/>)}</ol>
  </>;
}

function Turn({turn,sold,focus,sessionLost,remove}:{
  turn:Question;sold:boolean;focus:boolean;sessionLost:()=>void;remove:()=>void;
}) {
  const lost=sold?still.question:still.turn;
  const {state,reason,article}=turn;
  const waiting=isPending(state);
  // An answer that comes while somebody waits is announced. Old ones are just there.
  const [watched]=useState(waiting);
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if (focus) title.current?.focus();
  },[focus]);
  const help=reason==="need_help";
  return <li data-question={state} data-reason={reason??undefined}>
    <h3 tabIndex={-1} ref={title}>{turn.question}</h3>
    <p className="overview-small">{when(turn.created_at)}{turn.palace && turn.palace_name &&
      `. Về ${aboutText(turn.palace,turn.palace_name)}`}</p>
    {watched && <p role="status" className={article || help?"sr":undefined}>{waiting?waitingText(turn):
      help?"Có lời nhắn cho bạn.":reason?stopText(reason,lost):"Đã có lời đáp."}</p>}
    {waiting && isLate(turn.created_at) && <p>Câu này đang chờ lâu hơn thường lệ. Quá nửa giờ mà chưa tới lượt thì máy dừng lại
      và {sold?"câu này không bị trừ":"bạn không mất lượt"}.</p>}
    {help?<Help focus={watched} lead={unanswered}>
      <p>Câu này đang nằm trong cuộc hỏi đáp. Nếu không muốn giữ, bạn có thể xóa cả cuộc hỏi đáp.</p>
      <button type="button" className="plain" onClick={remove}>Xóa cuộc hỏi đáp</button>
      {otherwise}
    </Help>:reason && !watched && <p>{stopText(reason,lost)}</p>}
    {reason==="not_told" && <Listeners className="overview-small"/>}
    {article && <div className="chat-answer">
      {article.withdrawn>0 && <p className="overview-note">{article.withdrawn} ý đã được gỡ vì câu sách làm căn cứ không còn
        được dùng.</p>}
      {article.summary && <p className="chat-summary" data-chat-summary="">{article.summary.text}</p>}
      <ol className="reading-claims">{article.claims.map((claim,index)=>
        <li key={index} data-claim=""><ClaimText claim={claim}/></li>)}</ol>
      {article.limitations.map(line=><p key={line} className="overview-small">{line}</p>)}
      <p className="overview-status">{readText(turn,"Lời đáp")}</p>
      {article.claims.length>0 && <Grounds turn={turn} sessionLost={sessionLost}/>}
      <details><summary>Góp ý về lời đáp này</summary><ReadingFeedback reading={turn.id} name="Lời đáp này"/></details>
    </div>}
  </li>;
}

/** The quotations behind an answer. Most readers never open them, so they are not asked for before somebody does. */
function Grounds({turn,sessionLost}:{turn:Question;sessionLost:()=>void}) {
  const [opened,setOpened]=useState(false);
  return <details data-chat-grounds="" onToggle={event=>event.currentTarget.open && setOpened(true)}>
    <summary>Câu sách làm căn cứ</summary>
    {opened && <Quoted turn={turn} sessionLost={sessionLost}/>}
  </details>;
}

function Quoted({turn,sessionLost}:{turn:Question;sessionLost:()=>void}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.read(turn.id,signal),[turn.id]);
  const {data,error,reload}=useLoaded(load,sessionLost);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {article,evidence,sources}=data;
  const cited=new Set([...article?.claims??[],...article?.summary?[article.summary]:[]].flatMap(part=>part.statements));
  const statements=allStatements(evidence).filter(item=>cited.has(item.id));
  return <div className="overview-quotes">
    <CutNote items={statements}/>
    <Quotations statements={statements} titles={new Map(sources.map(book=>[book.id,book.title]))}/>
    <Books items={sources}/>
    <WrittenWith reading={data}/>
  </div>;
}

const unanswered="Trang không trả lời được câu này.";
const otherwise=<p className="overview-small">Nếu bạn muốn nói ý khác, hãy hỏi lại bằng lời khác.</p>;

function Remove({thread,sold,open,setOpen,sessionLost,onDone}:{
  thread:string;sold:boolean;open:boolean;setOpen:(open:boolean)=>void;sessionLost:()=>void;onDone:()=>void;
}) {
  const operation=useAccountOperation(sessionLost);
  const button=useRef<HTMLButtonElement>(null);
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if (open) title.current?.focus();
  },[open]);
  return <div className="chat-remove">
    <button type="button" className="plain account-danger" ref={button} aria-expanded={open} onClick={()=>setOpen(!open)}>
      Xóa cuộc hỏi đáp</button>
    {open && <div className="account-impact" data-chat-remove="">
      <h3 tabIndex={-1} ref={title}>Xóa hẳn cuộc hỏi đáp này?</h3>
      <p>Mọi câu hỏi và lời đáp của hồ sơ này sẽ mất, không lấy lại được. {sold?"Câu hỏi":"Lượt"} đã dùng không được trả lại.</p>
      <AccountError message={operation.error}/>
      <div className="account-actions">
        <button type="button" className="primary" disabled={operation.busy} onClick={()=>
          void operation.run(signal=>threadApi.delete(thread,signal),()=>{
            setOpen(false);
            onDone();
          })}>Xóa hẳn</button>
        <button type="button" className="plain" disabled={operation.busy} onClick={()=>{
          button.current?.focus();
          setOpen(false);
        }}>Giữ lại</button>
      </div>
      {operation.busy && <p role="status">Đang xóa…</p>}
    </div>}
  </div>;
}
