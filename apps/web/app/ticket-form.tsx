"use client";

import {useEffect,useId,useRef,useState} from "react";
import {when} from "../lib/format";
import {askKey} from "../lib/readings";
import {answerText,kindNames,longest,stateNames,ticketApi,tidy,type About,type Filed,type Kind,
  type TicketStatus} from "../lib/tickets";
import {AccountError,useAccountOperation} from "./account-access";
import {Notice,useMounted} from "./loaded";
import "./ticket.css";
import "./chat.css";

const readingKinds=["useful","wrong_fact","unclear","worrying"] as const;
const generalKinds=["site","privacy","other"] as const;
type Heading="h3"|"h5";

/** Under an article or an answer that is finished. */
export function ReadingFeedback({reading,name="Bài này"}:{reading:string;name?:string}) {
  const title=useId();
  const [kind,setKind]=useState<Kind|null>(null);
  const [filed,setFiled]=useState<Filed|null>(null);
  const [thanked,setThanked]=useState(false);
  const [keys]=useState(()=>askKey());
  const operation=useAccountOperation();
  const about={reading};

  function press(next:Kind) {
    if (next!=="useful") setKind(kind===next?null:next);
    else if (!thanked) {
      // The key stays, so a second press after a lost answer is still the same ticket.
      void operation.run(signal=>ticketApi.send({kind:next,message:"",about,share:false},keys.of(next),signal),
        ()=>setThanked(true));
    }
  }

  return <section className="ticket" aria-labelledby={title} data-ticket="reading">
    <h4 id={title}>{name} thế nào?</h4>
    {filed?<Sent as="h5" filed={filed} again={()=>setFiled(null)}/>:<>
      <div className="modes" role="group" aria-labelledby={title}>
        {readingKinds.map(item=><button key={item} type="button" data-ticket-kind={item}
          aria-pressed={item==="useful"?thanked:kind===item} disabled={operation.busy}
          onClick={()=>press(item)}>{kindNames[item]}</button>)}
      </div>
      <Notice text={thanked?"Đã ghi nhận là hữu ích. Cảm ơn bạn.":""}/>
      <AccountError message={operation.error}/>
      {kind && <TicketForm as="h5" kind={kind} about={about} onSent={setFiled} close={()=>setKind(null)}/>}
    </>}
  </section>;
}

/** Under a chart. */
export function ChartReport({chart}:{chart:string}) {
  const title=useId();
  const [open,setOpen]=useState(false);
  const [filed,setFiled]=useState<Filed|null>(null);
  return <section className="ticket" aria-labelledby={title} data-ticket="chart">
    <h2 id={title}>Lá số có chỗ sai?</h2>
    {filed?<Sent as="h3" filed={filed} again={()=>setFiled(null)}/>:<>
      <p>Nếu một sao hay một cung khác với lá số bạn tin là đúng, hãy báo để chúng tôi xem lại quy tắc.</p>
      <div className="modes">
        <button type="button" data-ticket-kind="chart_wrong" aria-pressed={open}
          onClick={()=>setOpen(!open)}>Báo lá số sai</button>
      </div>
      {open && <TicketForm as="h3" kind="chart_wrong" about={{chart}} onSent={setFiled} close={()=>setOpen(false)}/>}
    </>}
  </section>;
}

/** On the support page, about nothing in particular. */
export function GeneralTicket() {
  const [filed,setFiled]=useState<Filed|null>(null);
  const title=useRef<HTMLHeadingElement>(null);
  return <section className="ticket" aria-labelledby="general-title" data-ticket="general">
    <h2 id="general-title" tabIndex={-1} ref={title}>Gửi phản ánh</h2>
    {filed?<Sent as="h3" filed={filed} again={()=>{
      setFiled(null);
      title.current?.focus();
    }}/>:<>
      <p>Muốn báo một lá số hay một bài luận, hãy dùng nút ngay dưới lá số hoặc bài đó. Khi ấy phiếu tự ghi đúng phiên
        bản đã tạo ra nó.</p>
      <TicketForm as="h3" about={null} onSent={setFiled}/>
    </>}
  </section>;
}

/** What goes along with the message, said before it is sent. */
const sentText=(about:About)=>about===null
  ?"Phiếu chỉ gồm việc bạn chọn và lời nhắn."
  :"reading" in about
    ?"Phiếu gồm lời nhắn, tên cung hoặc chuyên đề và các phiên bản đã dùng để viết. Người đọc phiếu không thấy tên, email, "+
      "ngày sinh hay câu bạn hỏi, và chỉ thấy chữ AI đã viết khi bạn đánh dấu ô trên."
    :"Phiếu gồm lời nhắn và phiên bản quy tắc của lá số. Người đọc phiếu không thấy tên hay email của bạn, và chỉ thấy ngày "+
      "giờ sinh khi bạn đánh dấu ô trên.";

/** Without a kind the sender chooses one. close is there where the form was opened with a button. */
function TicketForm({as:Title,kind,about,onSent,close}:{
  as:Heading;kind?:Kind;about:About;onSent:(filed:Filed)=>void;close?:()=>void;
}) {
  const hint=useId();
  const [keys]=useState(()=>askKey());
  const operation=useAccountOperation();
  const mounted=useMounted();
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if (kind) title.current?.focus();
  },[kind]);

  function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields=new FormData(event.currentTarget);
    const report={
      kind:kind??String(fields.get("kind")) as Kind,message:tidy(String(fields.get("message"))),about,
      share:fields.has("share"),
    };
    // Unchanged words keep their key, so sending again after a lost answer makes no second ticket.
    const words=JSON.stringify(report);
    void operation.run(signal=>ticketApi.send(report,keys.of(words),signal),filed=>{
      keys.done(words);
      onSent(filed);
    });
  }

  return <form method="post" className="ticket-form" data-ticket-form={kind??"general"} onSubmit={submit}>
    {kind && <Title tabIndex={-1} ref={title}>{kindNames[kind]}</Title>}
    {!kind && <label>Việc cần báo
      <select name="kind">{generalKinds.map(item=><option key={item} value={item}>{kindNames[item]}</option>)}</select>
    </label>}
    <label>Lời nhắn
      <textarea name="message" rows={6} maxLength={longest} required aria-describedby={hint}/>
    </label>
    <p id={hint} className="ticket-small">Tối đa 1.000 ký tự. Đừng viết tên, số điện thoại hay số thẻ của bạn hoặc của người
      khác.</p>
    {about && <label className="ticket-share"><input type="checkbox" name="share"/>
      <span>{"reading" in about?"Gửi kèm phần chữ AI viết ở trên":"Gửi kèm ngày giờ sinh và giới tính đã nhập cho lá số này"}</span>
    </label>}
    <p className="ticket-small">{sentText(about)} Lời nhắn{about && " và phần gửi kèm"} được mã hóa, và bị xóa sau 90 ngày kể
      từ lần cập nhật cuối của phiếu.</p>
    <AccountError message={operation.error}/>
    <div className="ticket-actions">
      <button type="submit" className="primary" disabled={!mounted || operation.busy}>Gửi phản ánh</button>
      {close && <button type="button" className="plain" disabled={operation.busy} onClick={event=>{
        // This button goes away. The one that opened the form is still there.
        event.currentTarget.closest("section")?.querySelector<HTMLElement>(`[data-ticket-kind=${kind}]`)?.focus();
        close();
      }}>Đóng</button>}
    </div>
    {operation.busy && <p role="status">Đang gửi phản ánh…</p>}
  </form>;
}

/** The only time the code is on the page. It stays until the sender says so. */
function Sent({as:Title,filed:{code,help},again}:{as:Heading;filed:Filed;again:()=>void}) {
  const title=useRef<HTMLHeadingElement>(null);
  const [copied,setCopied]=useState("");
  useEffect(()=>title.current?.focus(),[]);
  return <div className="ticket-sent" data-ticket-sent="">
    <Title tabIndex={-1} ref={title}>Đã nhận phản ánh. Đây là mã phiếu của bạn</Title>
    <p><code data-ticket-code="">{code}</code></p>
    {help && <Help as={Title}/>}
    <p>Hãy lưu mã này lại ngay, vì trang không hiện lại được. Mã là cách duy nhất để xem trạng thái và câu trả lời, ở phần
      Theo dõi phiếu của trang Hỗ trợ. Ai có mã đều xem được, nên đừng đưa cho người khác.</p>
    <div className="ticket-actions">
      <button type="button" className="primary" onClick={()=>{
        // The clipboard is missing where the page is not served over https.
        void Promise.resolve().then(()=>navigator.clipboard.writeText(code)).then(()=>setCopied("Đã chép mã."),
          ()=>setCopied("Trình duyệt không cho chép. Hãy ghi lại mã bằng tay."));
      }}>Chép mã</button>
      <button type="button" className="plain" onClick={again}>Tôi đã lưu mã, gửi phản ánh khác</button>
    </div>
    <Notice text={copied}/>
  </div>;
}

/** The people and the numbers of Help in profile-chat.tsx: a change there belongs here too. Not a list, because
 *  style.css lays out every li as a row of columns, which would tear these sentences apart. */
function Help({as:Title}:{as:Heading}) {
  return <div className="chat-help" data-chat-help="">
    <Title>Có người sẵn sàng nghe bạn</Title>
    <p>Phiếu không có người đọc ngay. Nếu bạn đang thấy quá sức hay có ý nghĩ làm đau mình, xin đừng ở một mình với nó.</p>
    <p>Nếu đang có nguy hiểm, hãy gọi ngay <a href="tel:115">115</a>.</p>
    <p>Đường dây nóng Ngày Mai <a href="tel:0963061414">096 306 1414</a> nghe máy từ 13:00 đến 20:30, thứ Tư đến Chủ nhật.</p>
    <p>Nói với một người bạn tin cậy cũng giúp được nhiều. Bạn có thể nhờ họ ở cạnh lúc này.</p>
  </div>;
}

export function TicketLookup() {
  const [status,setStatus]=useState<TicketStatus|null>(null);
  const operation=useAccountOperation();
  const mounted=useMounted();
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if (status) title.current?.focus();
  },[status]);
  return <section className="ticket" aria-labelledby="lookup-title" data-ticket="lookup">
    <h2 id="lookup-title">Theo dõi phiếu</h2>
    <form method="post" className="ticket-form" data-ticket-lookup="" onSubmit={event=>{
      event.preventDefault();
      const code=String(new FormData(event.currentTarget).get("code")).trim();
      setStatus(null);
      void operation.run(signal=>ticketApi.look(code,signal),setStatus);
    }}>
      <label>Mã phiếu
        <input name="code" required maxLength={40} autoComplete="off" autoCapitalize="characters" spellCheck={false}
          aria-describedby="lookup-hint"/>
      </label>
      <p id="lookup-hint" className="ticket-small">Mã gồm 16 chữ và số, chia bốn nhóm. Mã không có số 0, số 1, chữ I và chữ O.</p>
      <AccountError message={operation.error}/>
      <div className="ticket-actions">
        <button type="submit" className="primary" disabled={!mounted || operation.busy}>Xem phiếu</button>
      </div>
      {operation.busy && <p role="status">Đang tra mã…</p>}
    </form>
    {status && <div data-ticket-status={status.state}>
      <h3 tabIndex={-1} ref={title}>{stateNames[status.state]}</h3>
      <dl>
        <dt>Loại</dt><dd>{kindNames[status.kind]}</dd>
        <dt>Gửi lúc</dt><dd>{when(status.created_at)}</dd>
        <dt>Cập nhật lúc</dt><dd>{when(status.updated_at)}</dd>
        <dt>Trả lời</dt><dd className="ticket-answer" data-ticket-answer="">{status.answer??answerText(status)}</dd>
      </dl>
    </div>}
  </section>;
}
