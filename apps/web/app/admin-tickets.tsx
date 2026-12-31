"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {when,type Staff} from "../lib/admin";
import {birthLines,deskApi,madeWith,type Ticket} from "../lib/ticket-desk";
import {kindNames,longest,stateNames,tidy,type TicketState} from "../lib/tickets";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,Notice,Refresh,refreshing,useLoaded,type Guarded} from "./loaded";
import "./ticket.css";

type Shared={sessionLost:()=>void;guarded:Guarded};
const states=Object.entries(stateNames) as [TicketState,string][];

export function TicketDesk({staff,sessionLost,guarded}:Shared & {staff:Staff}) {
  const [filter,setFilter]=useState<{state:TicketState|"";code:string}>({state:"open",code:""});
  const load=useCallback((signal:AbortSignal)=>guarded(deskApi.list(filter.state,filter.code,signal)),[guarded,filter]);
  const {data,current,failure,error,loading,reload,refresh}=useLoaded(load,sessionLost);
  const [open,setOpen]=useState<{ticket:Ticket;turn:number}|null>(null);
  const [saved,setSaved]=useState("");
  const operation=useAccountOperation(sessionLost);
  const show=(ticket:Ticket)=>setOpen(last=>({ticket,turn:(last?.turn??0)+1}));
  const read=(id:string,done:(ticket:Ticket)=>void)=>
    void operation.run(signal=>guarded(deskApi.read(id,signal)),done);

  if (failure?.status===404) return <section className="account-card" aria-label="Phiếu phản ánh" data-ticket-desk="off">
    <h2>Phiếu phản ánh</h2>
    <p>Kênh phản ánh đang tắt trên máy chủ này.</p>
    <div className="account-actions"><Refresh loading={loading} reload={reload}/></div>
  </section>;
  return <>
    <section className="account-card" aria-label="Phiếu phản ánh" data-ticket-desk="on">
      <h2>Phiếu phản ánh</h2>
      <p>Phiếu không ghi ai gửi. Mỗi lần mở một phiếu đều vào nhật ký.</p>
      <form method="post" data-ticket-filter="" onSubmit={event=>{
        event.preventDefault();
        const fields=new FormData(event.currentTarget);
        const code=String(fields.get("code")).trim();
        // Somebody with a code looks for one ticket, whatever has become of it.
        setFilter({state:code?"":String(fields.get("state")) as TicketState|"",code});
      }}>
        <label>Trạng thái<select name="state" defaultValue="open">
          <option value="">Mọi trạng thái</option>
          {states.map(([state,name])=><option key={state} value={state}>{name}</option>)}
        </select></label>
        <label>Bốn ký tự đầu của mã<input name="code" maxLength={40} autoComplete="off" spellCheck={false}
          aria-describedby="ticket-filter-hint"/></label>
        <p id="ticket-filter-hint">Khi có mã, danh sách bỏ qua ô trạng thái.</p>
        <button className="primary" type="submit">Lọc</button>
      </form>
      <LoadState ready={data!==null} error={error} loading={loading && !current} reload={reload}/>
      {data && current && <>
        <p role="status" data-ticket-total={data.total}>{data.total===0?"Không có phiếu nào.":data.total>data.items.length?
          `${data.items.length} phiếu mới nhất trong ${data.total} phiếu.`:`${data.total} phiếu.`}</p>
        <ul className="admin-list" data-ticket-list="">{data.items.map(item=><li key={item.id}>
          <div>
            <strong>{item.code_start} · {kindNames[item.kind]}</strong>
            <p>{stateNames[item.state]}. Gửi lúc {when(item.created_at)}</p>
          </div>
          <button type="button" className="plain" disabled={operation.busy} data-ticket-open={item.code_start}
            aria-label={`Mở phiếu ${item.code_start}, ${kindNames[item.kind]}`}
            onClick={()=>{setSaved("");read(item.id,show);}}>Mở phiếu</button>
        </li>)}</ul>
        <div className="account-actions"><Refresh loading={loading} reload={reload}/></div>
      </>}
      <AccountError message={operation.error}/>
    </section>
    {open && <Notice text={saved}/>}
    {open && <TicketView key={open.turn} ticket={open.ticket}
      manages={staff.permissions.includes("tickets:manage")} sessionLost={sessionLost}
      // The same turn: what is half written stays while the newer ticket is shown around it.
      guarded={refreshing(guarded,()=>read(open.ticket.id,ticket=>setOpen({...open,ticket})))} onDone={ticket=>{
        show(ticket);
        setSaved(`Đã lưu lúc ${when(ticket.updated_at)}.`);
        refresh();
      }}/>}
  </>;
}

/** Mounted again when a ticket is opened or saved, so the form starts from what the server holds. */
function TicketView({ticket,manages,sessionLost,guarded,onDone}:Shared & {
  ticket:Ticket;manages:boolean;onDone:(ticket:Ticket)=>void;
}) {
  const operation=useAccountOperation(sessionLost);
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>title.current?.focus(),[]);
  const {message,answer,shared,excerpt,birth}=ticket;
  const facts:[string,string][]=[
    ["Trạng thái",stateNames[ticket.state]],["Gửi lúc",when(ticket.created_at)],["Cập nhật lúc",when(ticket.updated_at)],
    ...madeWith(ticket.made_with),
  ];
  return <section className="account-card" aria-labelledby="ticket-title" data-ticket-view={ticket.state}>
    <h2 id="ticket-title" tabIndex={-1} ref={title}>Phiếu {ticket.code_start} · {kindNames[ticket.kind]}</h2>
    <Facts lines={facts}/>
    <h3>Lời nhắn</h3>
    {message===null?<p>Phiếu không có lời nhắn, hoặc lời nhắn đã được xóa sau 90 ngày.</p>:
      <p className="ai-draft" data-ticket-message="">{message}</p>}
    {shared==="excerpt" && <>
      <h3>Chữ của bài lúc gửi phiếu</h3>
      {excerpt!==null && <p className="ai-draft" data-ticket-excerpt="">{excerpt}</p>}
    </>}
    {shared==="birth" && <>
      <h3>Dữ liệu sinh người gửi cho xem</h3>
      {birth===null?<p>Vai trò của bạn không được xem phần này.</p>:<div data-ticket-birth="">
        <Facts lines={birthLines(birth)}/></div>}
    </>}
    <h3>Câu trả lời</h3>
    {answer===null?<p>Chưa có câu trả lời.</p>:<p className="ai-draft" data-ticket-reply="">{answer}</p>}
    {manages && <form method="post" data-ticket-answer-form="" onSubmit={event=>{
      event.preventDefault();
      const fields=new FormData(event.currentTarget);
      const state=String(fields.get("state")) as TicketState;
      const words=tidy(String(fields.get("answer")));
      void operation.run(signal=>
        guarded(deskApi.change(ticket.id,{state,answer:words || null,revision:ticket.revision},signal)),onDone);
    }}>
      <h3>Xử lý phiếu</h3>
      <label>Trạng thái mới<select name="state" defaultValue={ticket.state}>
        {states.map(([state,name])=><option key={state} value={state}>{name}</option>)}
      </select></label>
      <label>Câu trả lời mới, người có mã phiếu đọc được
        <textarea name="answer" rows={5} maxLength={longest} defaultValue={answer??""} aria-describedby="ticket-answer-hint"/></label>
      <p id="ticket-answer-hint">Tối đa 1.000 ký tự. Đừng nhắc lại dữ liệu riêng của người gửi. Để trống thì câu trả lời cũ, nếu có, được giữ
        nguyên.</p>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Lưu phiếu</button>
    </form>}
  </section>;
}

function Facts({lines}:{lines:[string,string][]}) {
  return <dl className="admin-facts">{lines.map(([name,value])=>
    <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>;
}
