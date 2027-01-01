"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {number,when,type Staff} from "../lib/admin";
import {bankState,codeHint,dong,modes,modeTexts,orderStates,pricePreview,priceText,products,reasonNames,refundable,salesApi,
  settleCode,settledText,startsAt,tidyCode,transferStates,wrongCode,xuText,type Mode,type Product,type Refund,
  type SalesBoard,type SalesOrder,type Transfer,type TransferState} from "../lib/sales";
import {AccountError,useAccountOperation} from "./account-access";
import {Vouchers} from "./admin-vouchers";
import {LoadState,Notice,onReturn,Refresh,refreshing,useLoaded,type Guarded} from "./loaded";

type Shared={sessionLost:()=>void;guarded:Guarded};
type List="transfers"|"orders";
type Show=(transfer:Transfer,from:List)=>void;
type Fact=[string,string];
const word=(form:HTMLFormElement,name:string)=>String(new FormData(form).get(name)??"").trim();
const goTo=(list:List)=>{
  const title=document.getElementById(`sales-${list}`);
  title?.focus({preventScroll:true});
  title?.scrollIntoView();
};
const way=({direction}:Transfer)=>direction==="in"?"tiền vào":"tiền ra";

export function SalesArea({staff,sessionLost,guarded}:Shared & {staff:Staff}) {
  const loadBoard=useCallback(async(signal:AbortSignal)=>
    ({board:await guarded(salesApi.board(signal)),read:Date.now()}),[guarded]);
  const sales=useLoaded(loadBoard,sessionLost,onReturn);
  const [state,setState]=useState<TransferState|"">("unknown");
  const loadTransfers=useCallback((signal:AbortSignal)=>guarded(salesApi.transfers(state,signal)),[guarded,state]);
  const transfers=useLoaded(loadTransfers,sessionLost);
  const [code,setCode]=useState("");
  const loadOrders=useCallback((signal:AbortSignal)=>guarded(salesApi.orders(code,signal)),[guarded,code]);
  const orders=useLoaded(loadOrders,sessionLost);
  const [open,setOpen]=useState<{transfer:Transfer;from:List;turn:number}|null>(null);
  const [saved,setSaved]=useState("");
  const again=useAccountOperation(sessionLost);
  const can=(permission:string)=>staff.permissions.includes(permission);

  const show:Show=(transfer,from)=>setOpen(last=>({transfer,from,turn:(last?.turn??0)+1}));
  const refresh=()=>{
    sales.refresh();
    transfers.refresh();
    orders.refresh();
  };
  /** Somebody else was first. What is half written stays while the newer state is shown around it. */
  const reread=(ident:string)=>{
    refresh();
    void again.run(signal=>guarded(salesApi.transfer(ident,signal)),transfer=>
      transfer && setOpen(last=>last && {...last,transfer}));
  };
  const opens:Show=(transfer,from)=>{
    setSaved("");
    show(transfer,from);
  };

  // Without SHOP_ENABLED none of the addresses is there.
  if ([sales,transfers,orders].some(({failure})=>failure?.status===404))
    return <section className="account-card" aria-label="Bán hàng" data-sales="off">
      <h2>Bán hàng</h2>
      <p role="status">Cửa hàng chưa được bật trên máy chủ này.</p>
      <div className="account-actions"><Refresh loading={sales.loading} reload={()=>{
        sales.reload();
        transfers.reload();
        orders.reload();
      }}/></div>
    </section>;
  const view=open && <>
    <Notice text={saved}/>
    <TransferView key={open.turn} transfer={open.transfer} refunds={can("orders:refund")} sessionLost={sessionLost}
      guarded={refreshing(guarded,()=>reread(open.transfer.id))} onDone={(transfer,text)=>{
        show(transfer,open.from);
        setSaved(text);
        refresh();
      }} onClose={()=>{
        // The card goes away. The button that opened it may still be there.
        const opener=document.querySelector<HTMLElement>(`[data-transfer-open="${open.transfer.id}"]`);
        if (opener) opener.focus();
        else goTo(open.from);
        setOpen(null);
      }}/>
  </>;
  return <div className="sales-area" data-sales="on">
    <p className="sales-test" data-sales-test="">Chế độ thử, không phải tiền thật</p>
    <Shop sales={sales} manages={can("sales:manage")} sessionLost={sessionLost} guarded={guarded} look={(list,wanted)=>{
      if (list==="transfers") setState(wanted);
      else setCode("");
      goTo(list);
    }}/>
    <section className="account-card" aria-labelledby="sales-transfers" data-sales-transfers={state || "all"}>
      <h2 id="sales-transfers" tabIndex={-1}>Khoản tiền</h2>
      <p>{can("orders:refund")?"Nội dung chuyển khoản có thể có tên người, nên mỗi lần xem khoản chưa rõ đều vào nhật ký.":
        "Nội dung chuyển khoản có thể có tên người, nên chỉ hiện với người có quyền hoàn tiền."}</p>
      <form className="account-filters" onSubmit={event=>event.preventDefault()}>
        <label>Trạng thái khoản tiền<select value={state} onChange={event=>
          setState(event.currentTarget.value as TransferState|"")}>
          {Object.entries(transferStates).map(([value,name])=><option key={value} value={value}>{name}</option>)}
          <option value="">Mọi trạng thái</option>
        </select></label>
        <Refresh loading={transfers.loading} reload={transfers.reload}/>
      </form>
      <LoadState ready={transfers.data!==null && transfers.current} error={transfers.error}
        loading={transfers.loading && !transfers.current} reload={transfers.reload}/>
      {transfers.data && transfers.current && <>
        <p role="status" data-sales-total={transfers.data.total}>{transfers.data.total===0?"Không có khoản nào.":
          transfers.data.total>transfers.data.items.length?
            `${number(transfers.data.items.length)} khoản gần nhất trong ${number(transfers.data.total)} khoản.`:
            `${number(transfers.data.total)} khoản.`}</p>
        <TransferLines items={transfers.data.items} from="transfers" opens={opens}/>
      </>}
    </section>
    {open?.from==="transfers" && view}
    <section className="account-card" aria-labelledby="sales-orders" data-sales-orders={code || "last"}>
      <h2 id="sales-orders" tabIndex={-1}>Đơn hàng</h2>
      <p>Trang này không hiện người mua, hồ sơ hay địa chỉ thư.</p>
      <form method="post" data-sales-search="" onSubmit={event=>{
        event.preventDefault();
        const wanted=tidyCode(word(event.currentTarget,"code"))??"";
        if (wanted===code) orders.reload();
        else setCode(wanted);
      }}>
        <label>Mã đơn hoặc mã hoàn<input name="code" maxLength={40} autoComplete="off" spellCheck={false}
          aria-describedby="sales-code-hint" onChange={event=>{
            const field=event.currentTarget;
            field.setCustomValidity(field.value.trim() && !tidyCode(field.value)?codeHint:"");
          }}/></label>
        <p id="sales-code-hint">Chữ thường hay có khoảng trắng đều được. Để trống thì hiện 50 đơn gần nhất.</p>
        <button className="primary" type="submit">Tìm đơn</button>
      </form>
      <LoadState ready={orders.data!==null && orders.current} error={orders.error}
        loading={orders.loading && !orders.current} reload={orders.reload}/>
      {orders.data && orders.current && <>
        <p role="status" data-sales-found={orders.data.items.length}>{code?orders.data.items.length?`Đơn của mã ${code}.`:
          `Không có đơn nào của mã ${code}.${code.startsWith("TVR")?
            " Khoản tiền chưa gắn với đơn thì tìm ở phần Khoản tiền, trạng thái Đang hoàn.":""}`:
          orders.data.items.length?`${number(orders.data.items.length)} đơn gần nhất, mới trước.`:"Chưa có đơn nào."}</p>
        <ul className="admin-list sales-orders">{orders.data.items.map(order=>
          <OrderLine key={order.id} order={order} found={code!==""} opens={opens}/>)}</ul>
        <div className="account-actions"><Refresh loading={orders.loading} reload={orders.reload}/></div>
      </>}
    </section>
    {open?.from==="orders" && view}
    {sales.data && <Month month={sales.data.board.month}/>}
    {sales.data && <Prices board={sales.data.board} manages={can("sales:manage")} sessionLost={sessionLost}
      guarded={refreshing(guarded,sales.refresh)} onDone={board=>sales.setData({board,read:Date.now()})}/>}
    <Vouchers manages={can("sales:manage")} sessionLost={sessionLost} guarded={guarded}/>
  </div>;
}

type Sales={board:SalesBoard;read:number};
type Loaded=ReturnType<typeof useLoaded<Sales>>;

function Shop({sales,manages,sessionLost,guarded,look}:Shared & {
  sales:Loaded;manages:boolean;look:(list:List,state:TransferState|"")=>void;
}) {
  const {data,setData,error,loading,reload,refresh}=sales;
  const [changed,setChanged]=useState({times:0,text:""});
  const mode=data?.board.settings.mode;
  return <section className="account-card" aria-label="Cửa hàng" data-sales-mode={mode}>
    <h2>Cửa hàng</h2>
    <Notice text={changed.text}/>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && mode && <>
      <p role="status"><strong>{modes[mode]}, từ {when(data.board.settings.changed_at)}.</strong> {modeTexts[mode]}</p>
      <BankWarning {...data}/>
      <Pending pending={data.board.pending} look={look}/>
      <Facts lines={bankFacts(data.board.bank)}/>
      <div className="account-actions"><Refresh loading={loading} reload={reload}/>
        <p>Số liệu lúc {when(new Date(data.read).toISOString())}</p></div>
      <ModeSwitch key={changed.times} settings={data.board.settings} manages={manages} sessionLost={sessionLost}
        guarded={refreshing(guarded,refresh)} onSend={()=>setChanged({...changed,text:""})} onDone={board=>{
          setData({board,read:Date.now()});
          setChanged({times:changed.times+1,text:`Đã chuyển sang chế độ ${modes[board.settings.mode]}.`});
        }}/>
    </>}
  </section>;
}

const bankFacts=({bank,account_end,last_transfer_at,listed_at}:SalesBoard["bank"]):Fact[]=>[
  ["Tài khoản nhận tiền",`${bank}, bốn ký tự cuối ${account_end}`],
  ["Khoản tiền gần nhất",last_transfer_at?when(last_transfer_at):"Chưa có khoản nào"],
  ["Lần cuối đọc xong danh sách giao dịch",listed_at?when(listed_at):"Chưa lần nào"],
];

function Facts({lines}:{lines:Fact[]}) {
  return <dl className="admin-facts">{lines.map(([name,value])=>
    <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>;
}

function Pending({pending,look}:{pending:SalesBoard["pending"];look:(list:List,state:TransferState|"")=>void}) {
  const tiles=[
    ["Khoản tiền chưa rõ của ai",pending.unknown_transfers,"Xem khoản chưa rõ","transfers","unknown"],
    ["Tiền ra chưa khớp yêu cầu hoàn",pending.unknown_out,"Xem khoản tiền ra","transfers","out"],
    ["Yêu cầu hoàn chưa chuyển tiền",pending.open_refunds,"Xem khoản đang hoàn","transfers","refunding"],
    ["Đơn đang chờ khách chuyển tiền",pending.waiting_orders,"Xem đơn gần nhất","orders",""],
  ] as const;
  return <>
    <h3>Việc đang chờ</h3>
    <dl className="admin-tiles sales-pending">{tiles.map(([name,count,action,list,state])=>
      // Nobody can do anything about an order that waits for its customer.
      <div key={name} data-sales-waiting={list==="transfers" && count>0?"urgent":"calm"}>
        <dt>{name}</dt><dd>{number(count)}</dd>
        <dd className="sales-look"><button className="plain" type="button" onClick={()=>look(list,state)}>{action}</button></dd>
      </div>)}</dl>
  </>;
}

function BankWarning({board,read}:Sales) {
  const state=bankState(board,read);
  if (state==="ok") return null;
  return <div role="alert" data-sales-bank={state}><ul className="admin-alerts"><li>
    <span aria-hidden="true">!</span>
    <span><strong>Đối soát đang không chạy</strong> <small>{state==="never"?
      "Máy chưa đọc xong danh sách giao dịch của ngân hàng lần nào.":
      `Lần cuối máy đọc xong danh sách giao dịch là ${when(board.bank.listed_at!)}, đã quá 30 phút.`} Khoản nào cổng quên báo
      thì không hiện ở đây, và đơn của khách vẫn chờ tiền. Hãy kiểm tra dịch vụ đối soát trên máy chủ.</small></span>
  </li></ul></div>;
}

/** Keeps the choice only while the page shows the same revision: after somebody else's change it has to be made again. */
function ModeSwitch({settings,manages,sessionLost,guarded,onSend,onDone}:Shared & {
  settings:SalesBoard["settings"];manages:boolean;onSend:()=>void;onDone:(board:SalesBoard)=>void;
}) {
  const operation=useAccountOperation(sessionLost);
  const [chosen,setChosen]=useState<{mode:Mode;revision:number;asked:boolean}|null>(null);
  const form=useRef<HTMLFormElement>(null);
  const question=useRef<HTMLParagraphElement>(null);
  const choice=chosen?.revision===settings.revision?chosen:null;
  const asking=choice?.mode==="open" && choice.asked;
  useEffect(()=>{
    if (asking) question.current?.focus();
  },[asking]);
  const send=(mode:Mode)=>{
    if (!form.current?.reportValidity()) return;
    const reason=word(form.current,"reason");
    onSend();
    void operation.run(signal=>guarded(salesApi.setMode(mode,settings.revision,reason,signal)),onDone);
  };
  const all=Object.keys(modes) as Mode[];
  const always="Ở cả ba chế độ, tiền khách chuyển cho đơn cũ vẫn được ghi nhận.";
  if (!manages) return <details data-sales-modes="">
    <summary>Ba chế độ bán khác nhau thế nào</summary>
    <ul className="admin-lines">{all.map(mode=><li key={mode}><strong>{modes[mode]}.</strong> {modeTexts[mode]}</li>)}</ul>
    <p>{always} Vai trò của bạn không đổi được chế độ.</p>
  </details>;
  return <details data-sales-switch="">
    <summary>Đổi chế độ bán</summary>
    <form method="post" ref={form} onSubmit={event=>{
      event.preventDefault();
      if (!choice) return;
      // Enter in the reason comes here as well, so this never opens the shop. Only the button below does.
      if (choice.mode==="open") {
        setChosen({...choice,asked:true});
        question.current?.focus();
      } else send(choice.mode);
    }}>
      <fieldset className="admin-checks sales-modes">
        <legend>Chế độ mới</legend>
        {all.map(mode=><label key={mode}>
          <input type="radio" name="mode" value={mode} required checked={choice?.mode===mode}
            disabled={mode===settings.mode} onChange={()=>setChosen({mode,revision:settings.revision,asked:false})}/>
          <span><strong>{modes[mode]}{mode===settings.mode && ", đang dùng"}.</strong> {modeTexts[mode]}</span>
        </label>)}
      </fieldset>
      <p>{always}</p>
      <Reason/>
      {chosen && !choice && !operation.error && <p role="alert" className="error">Người khác vừa đổi chế độ bán. Hãy xem lại rồi
        chọn lại.</p>}
      <AccountError message={operation.error}/>
      {asking?<div className="account-impact" data-sales-confirm="">
        <p tabIndex={-1} ref={question}><strong>Mở bán ngay bây giờ?</strong> Từ lúc này khách phải trả xu hoặc chuyển khoản để
          mở phần mới. Bài miễn phí trong lượt hằng ngày dừng lại.</p>
        <div className="account-actions">
          <button className="primary" type="button" disabled={operation.busy} onClick={()=>send("open")}>Đúng, mở bán</button>
          <button className="plain" type="button" disabled={operation.busy} onClick={()=>{
            // This button goes away.
            form.current?.querySelector<HTMLElement>("input:checked")?.focus();
            setChosen({...choice,asked:false});
          }}>Chưa mở</button>
        </div>
      </div>:<button className="primary" type="submit" disabled={operation.busy}>Chuyển chế độ</button>}
    </form>
  </details>;
}

function Reason() {
  return <label>Lý do<input name="reason" required maxLength={500} pattern=".*\S.*" title="Vài chữ cho người đọc nhật ký"
    autoComplete="off"/></label>;
}

function Month({month}:{month:SalesBoard["month"]}) {
  const tiles:Fact[]=[
    ["Tiền khách đã chuyển vào",dong(month.received_vnd)],
    ["Tiền đã hoàn cho khách",dong(month.refunded_vnd)],
    ["Đơn đã trả",`${number(month.paid_orders)} đơn`],
    ["Tiền không khớp đơn, đổi thành xu",xuText(month.converted_xu)],
    ["Xu khách đã tiêu",xuText(month.spent_xu)],
    ["Xu trả lại khách cho phần chưa có bài",xuText(month.returned_xu)],
  ];
  return <section className="account-card" aria-label="Tháng này" data-sales-month="">
    <h2>Tháng này</h2>
    <p>Từ ngày 1, theo giờ Việt Nam. Một xu là 1.000đ.</p>
    <dl className="admin-tiles">{tiles.map(([name,value])=><div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
  </section>;
}

function TransferLines({items,from,opens}:{items:Transfer[];from:List;opens:Show}) {
  return <ul className="admin-list" data-sales-lines="">{items.map(transfer=>{
    const {id,amount_vnd,booked_at,state,why,order_code,content}=transfer;
    const facts=[`Lúc ${when(booked_at)}`,transferStates[state],...(why?[reasonNames[why]]:[]),
      ...(order_code?[`Đơn ${order_code}`]:[])];
    return <li key={id} data-transfer={state}>
      <div>
        <strong>{dong(amount_vnd)}, {way(transfer)}</strong>
        <p>{facts.join(". ")}.</p>
        {content!==null && <p className="sales-words" data-sales-content="">Nội dung: {content || "trống"}</p>}
      </div>
      {/* Never the content in a label: it may hold a name. */}
      <button className="plain" type="button" data-transfer-open={id}
        aria-label={`Mở khoản ${dong(amount_vnd)}, ${way(transfer)} lúc ${when(booked_at)}`}
        onClick={()=>opens(transfer,from)}>Mở</button>
    </li>;
  })}</ul>;
}

const orderNotes:Partial<Record<SalesOrder["state"],string>>={
  expired:" Tiền đúng số về muộn vẫn mua được.",
  canceled:" Tiền đúng số về sau khi hủy vẫn mua được.",
};

function OrderLine({order,found,opens}:{order:SalesOrder;found:boolean;opens:Show}) {
  const {code,state,product,pay,total_vnd,total_xu,opened,delivered,returned,paid_at,transfers}=order;
  const price=pay==="bank"?dong(total_vnd):xuText(total_xu);
  const facts:Fact[]=[
    ["Trạng thái",`${orderStates[state]}${paid_at?` lúc ${when(paid_at)}`:""}.${orderNotes[state]??""}`],
    ["Cách trả",`${price}, ${pay==="bank"?"chuyển khoản":"trừ xu trong ví"}`],
    ["Đặt lúc",when(order.created_at)],
  ];
  if (state==="waiting" || state==="expired") facts.push(["Hạn chuyển tiền",when(order.expires_at)]);
  if (product==="tron_la_so" || product==="mot_phan") facts.push(["Phần nội dung",opened===0?"Chưa mở phần nào":
    `Đã mở ${number(opened)} phần. Trong đó ${number(delivered)} phần đã có bài, ${number(returned)} phần đã trả lại hoặc bị thu`]);
  return <li data-order={code??""} data-order-state={state}>
    <details open={found}>
      <summary>{code??(pay==="xu"?"Trả bằng xu":"Chưa có mã")} · {orderStates[state]}
        <small>{order.product_name}, {price}. {when(order.created_at)}</small></summary>
      <Facts lines={facts}/>
      {pay==="bank" && <>
        <h3>Khoản tiền của đơn này</h3>
        {transfers.length===0?<p>Chưa thấy khoản nào.</p>:<TransferLines items={transfers} from="orders" opens={opens}/>}
      </>}
    </details>
  </li>;
}

/** Mounted again when a transfer is opened or changed, so the forms start from what the server holds. */
function TransferView({transfer,refunds,sessionLost,guarded,onDone,onClose}:Shared & {
  transfer:Transfer;refunds:boolean;onDone:(transfer:Transfer,text:string)=>void;onClose:()=>void;
}) {
  // One for all forms. A form may be gone when the newer state arrives, and why it was refused must not go with it.
  const operation=useAccountOperation(sessionLost);
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>title.current?.focus(),[]);
  const {id,state,why,order_code,content,webhook,listed,xu,refund}=transfer;
  const twin=why==="twin";
  const start=settleCode(transfer);
  const facts:Fact[]=[
    ["Trạng thái",`${transferStates[state]}${why?`. ${reasonNames[why]}`:""}`],
    [transfer.direction==="in"?"Về lúc":"Ra lúc",when(transfer.booked_at)],
  ];
  if (order_code) facts.push(["Đơn",order_code]);
  if (xu>0) facts.push(["Đã đổi thành",xuText(xu)]);
  facts.push(["Mã tham chiếu của ngân hàng",transfer.reference || "Không có"],
    ["Cổng cho biết",webhook && listed?"Đã báo, và có trong danh sách giao dịch":webhook?
      "Đã báo, chưa thấy trong danh sách giao dịch":"Chỉ có trong danh sách giao dịch, tin báo không tới"]);
  const send=(request:(signal:AbortSignal)=>Promise<Transfer>,told:(result:Transfer)=>string)=>
    void operation.run(signal=>guarded(request(signal)),result=>onDone(result,told(result)));
  const {busy}=operation;
  return <section className="account-card" aria-labelledby="transfer-title" data-transfer-view={state}>
    <h2 id="transfer-title" tabIndex={-1} ref={title}>Khoản {dong(transfer.amount_vnd)}, {way(transfer)}</h2>
    <Facts lines={facts}/>
    {content!==null && <>
      <h3>Nội dung chuyển khoản</h3>
      <p className="ai-draft" data-sales-content="">{content || "Trống"}</p>
    </>}
    {twin && <div className="account-impact" data-sales-twin="">
      <h3>Nhiều khả năng khoản này đã được ghi rồi</h3>
      <p>Cổng có thể đã kể một khoản tiền hai lần bằng hai cách ghi. Đừng gắn mã và đừng hoàn tiền, trừ khi sao kê ngân hàng
        cho thấy có hai khoản thật. Nếu sao kê chỉ có một, hãy bỏ qua khoản này.</p>
    </div>}
    {refund && <RefundState refund={refund} received={transfer.amount_vnd}/>}
    <AccountError message={operation.error}/>
    {!refunds && <p>Vai trò của bạn chỉ xem được khoản tiền, không gắn mã hay hoàn tiền được.</p>}
    {refunds && start && <Action name="settle" title={start==="TVA"?"Gắn với một đơn":"Gắn với một yêu cầu hoàn"}
      button="Gắn mã này" open={state==="unknown" && !twin} start={start} busy={busy}
      submit={(reason,code)=>send(signal=>salesApi.settle(transfer,code,reason,signal),settledText)}>
      <p>{start==="TVA"?"Đúng số tiền thì đơn mở ngay cho khách, kể cả đơn đã quá hạn hoặc đã hủy. Sai số, hoặc đơn đã trả rồi, "+
        "thì tiền đổi thành xu cho người đặt đơn. Gắn rồi thì không gỡ ra được.":"Chỉ dùng khi đã chuyển tiền cho khách mà yêu "+
        "cầu hoàn chưa tự đóng. Số tiền phải đúng bằng số cần hoàn."}</p>
    </Action>}
    {refunds && (state==="unknown" || state==="out") && <Action name="ignore" title="Bỏ qua khoản này" button="Bỏ qua" open={twin} busy={busy}
      submit={reason=>send(signal=>salesApi.settle(transfer,null,reason,signal),settledText)}>
      <p>{state==="unknown"?"Dùng cho tiền không phải của khách mua hàng. Không ai nhận được gì từ khoản này. Sau này vẫn gắn được "+
        "với một đơn.":"Dùng cho phí ngân hàng hoặc tiền rút ra cho việc khác. Nếu đây là tiền đã trả cho khách mà yêu cầu hoàn đã bị "+
        "bỏ, hãy mở lại yêu cầu hoàn của đơn đó rồi gắn mã mới vào đây."}</p>
    </Action>}
    {refunds && refundable(transfer) && <Action name="refund" title="Hoàn tiền thật" button="Mở yêu cầu hoàn" busy={busy}
      submit={reason=>send(signal=>salesApi.refund(id,reason,signal),()=>
        "Đã mở yêu cầu hoàn. Việc còn lại là chuyển tiền, xem phần dưới.")}>
      <p>{refundEffect(transfer)}</p>
      <p>Máy không tự chuyển tiền. Mở yêu cầu xong, bạn nhận một mã để ghi vào nội dung chuyển khoản.</p>
    </Action>}
    {refunds && refund?.state==="waiting" && <Action name="cancel" title="Bỏ yêu cầu hoàn" button="Bỏ yêu cầu này" busy={busy}
      submit={reason=>send(signal=>salesApi.cancelRefund(refund.id,reason,signal),()=>
        "Đã bỏ yêu cầu hoàn. Nội dung và xu của khách trở lại như trước.")}>
      <p>Nội dung và xu của khách trở lại như trước. Đã chuyển tiền rồi thì đừng bỏ, vì khách sẽ có cả tiền lẫn nội dung.</p>
    </Action>}
    <div className="account-actions"><button className="plain" type="button" onClick={onClose}>Đóng khoản này</button></div>
  </section>;
}

function refundEffect({state,xu}:Transfer) {
  if (state==="converted") return `Máy lấy lại ${xuText(xu)} đã đổi từ khoản này. Khách đã tiêu, không còn đủ xu, thì máy từ chối.`;
  if (state==="paid") return "Mọi phần đơn này đã mở sẽ đóng lại với khách, kể cả phần đã có bài. Xu đã nạp bằng đơn này bị lấy "+
    "lại; khách đã tiêu, không còn đủ xu, thì máy từ chối. Phần khách đã trả lại để lấy xu không được tính tiền lần nữa.";
  return "Khoản này chưa mở gì cho ai, nên khách không mất gì.";
}

function Action({name,title,button,open=false,start,busy,submit,children}:{
  name:string;title:string;button:string;open?:boolean;start?:"TVA"|"TVR";busy:boolean;
  submit:(reason:string,code:string)=>void;children:React.ReactNode;
}) {
  return <details data-sales-action={name} open={open}>
    <summary>{title}</summary>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      submit(word(event.currentTarget,"reason"),word(event.currentTarget,"code"));
    }}>
      {children}
      {start && <label>{start==="TVA"?"Mã đơn, bắt đầu bằng TVA":"Mã hoàn, bắt đầu bằng TVR"}
        <input name="code" required maxLength={40} autoComplete="off" spellCheck={false} onChange={event=>{
          const field=event.currentTarget;
          field.setCustomValidity(!field.value.trim() || tidyCode(field.value)?.startsWith(start)?"":wrongCode(start));
        }}/></label>}
      <Reason/>
      <p>Lý do vào nhật ký. Đừng ghi tên hay số tài khoản của khách.</p>
      <button className="primary" type="submit" disabled={busy}>{button}</button>
    </form>
  </details>;
}

function RefundState({refund,received}:{refund:Refund;received:number}) {
  const [copied,setCopied]=useState("");
  const {code,amount_vnd,xu,state,finished_at}=refund;
  const copy=(text:string,done:string)=>{
    // The clipboard is missing where the page is not served over https.
    void Promise.resolve().then(()=>navigator.clipboard.writeText(text)).then(()=>setCopied(done),
      ()=>setCopied("Trình duyệt không cho chép. Hãy chép bằng tay."));
  };
  if (state!=="waiting") return <p data-sales-refund={state}>{state==="done"?`Đã hoàn ${dong(amount_vnd)}, mã ${code}`:
    `Yêu cầu hoàn ${code} đã bỏ`}{finished_at && `, lúc ${when(finished_at)}`}.</p>;
  return <div className="account-impact sales-refund" data-sales-refund="waiting">
    <h3>Chờ chuyển tiền cho khách</h3>
    <p>Đang là chế độ thử, đừng chuyển tiền thật.</p>
    <dl className="admin-facts">
      <div><dt>Số tiền phải chuyển</dt><dd><strong data-sales-copy="amount">{dong(amount_vnd)}</strong>
        <button className="plain" type="button" onClick={()=>copy(String(amount_vnd),"Đã chép số tiền.")}>Chép số tiền</button></dd></div>
      <div><dt>Nội dung chuyển khoản, ghi đúng mã này</dt><dd><code data-sales-copy="code">{code}</code>
        <button className="plain" type="button" onClick={()=>copy(code,"Đã chép mã hoàn.")}>Chép mã hoàn</button></dd></div>
    </dl>
    <Notice text={copied}/>
    {amount_vnd<received && <p>Ít hơn {dong(received)} đã nhận, vì khách đã trả lại một số phần để lấy xu.</p>}
    {xu>0 && <p>Đã lấy lại {xuText(xu)} của khách.</p>}
    <p>Chuyển đúng số, đúng mã, về tài khoản đã gửi khoản này. Yêu cầu tự đóng khi máy thấy khoản tiền ra, bạn không phải bấm
      gì thêm.</p>
  </div>;
}

function Prices({board,manages,sessionLost,guarded,onDone}:Shared & {
  board:SalesBoard;manages:boolean;onDone:(board:SalesBoard)=>void;
}) {
  const [set,setSet]=useState({times:0,text:""});
  const head=["Sản phẩm","Giá đang dùng","Áp dụng từ","Giá sắp tới"];
  return <section className="account-card" aria-label="Bảng giá" data-sales-prices="">
    <h2>Bảng giá</h2>
    <Notice text={set.text}/>
    {/* On a phone every row becomes a block and every cell says what it is. A browser then forgets that this was a table. */}
    <table className="sales-prices" role="table" aria-label="Giá của từng sản phẩm">
      <thead role="rowgroup"><tr role="row">{head.map(name=><th key={name} role="columnheader" scope="col">{name}</th>)}</tr></thead>
      <tbody role="rowgroup">{board.prices.map(({product,name,xu,since,next})=><tr key={product} role="row" data-price={product}>
        <th role="rowheader" scope="row">{name}</th>
        {[priceText(product,xu),when(since),next?`${priceText(product,next.xu)}, từ ${when(next.starts_at)}`:"Chưa hẹn"].map((text,i)=>
          <td key={i} role="cell"><span>{head[i+1]} </span>{text}</td>)}
      </tr>)}</tbody>
    </table>
    {manages?<PriceForm key={set.times} board={board} sessionLost={sessionLost} guarded={guarded}
      onSend={()=>setSet({...set,text:""})} onDone={(next,text)=>{
        onDone(next);
        setSet({times:set.times+1,text});
      }}/>:<p>Vai trò của bạn không đặt được giá.</p>}
  </section>;
}

function PriceForm({board,sessionLost,guarded,onSend,onDone}:Shared & {
  board:SalesBoard;onSend:()=>void;onDone:(board:SalesBoard,text:string)=>void;
}) {
  const operation=useAccountOperation(sessionLost);
  const [asked,setAsked]=useState<{product:Product;xu:string;later:boolean;day:string}>(
    {product:products[0],xu:"",later:false,day:""});
  const price=board.prices.find(item=>item.product===asked.product);
  const start=asked.later?startsAt(asked.day):null;
  const from=start?.at??null;
  const preview=price && !start?.problem?pricePreview(price,Number(asked.xu || NaN),from):"";
  return <details data-sales-price-form="">
    <summary>Đặt giá mới</summary>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      // Without a moment the server would take it for right now.
      if (asked.later && !from) return;
      const reason=word(event.currentTarget,"reason");
      onSend();
      void operation.run(signal=>guarded(salesApi.setPrice(asked.product,Number(asked.xu),from,reason,signal)),next=>
        onDone(next,from?`Đã hẹn giá mới từ ${when(from)}. Bảng chỉ hiện giá hẹn gần nhất.`:"Đã đặt giá mới, áp dụng ngay."));
    }}>
      <label>Sản phẩm<select name="product" value={asked.product} onChange={event=>
        setAsked({...asked,product:event.currentTarget.value as Product})}>
        {board.prices.map(({product,name})=><option key={product} value={product}>{name}</option>)}
      </select></label>
      <label>Giá mới, tính bằng xu{asked.product==="tron_la_so" && " cho mỗi phần"}<input name="xu" type="number" required min={1}
        max={10000} step={1} value={asked.xu} onChange={event=>setAsked({...asked,xu:event.currentTarget.value})}/></label>
      <fieldset className="admin-checks">
        <legend>Áp dụng</legend>
        {([[false,"Ngay bây giờ"],[true,"Từ một ngày giờ khác"]] as const).map(([later,name])=><label key={name}>
          <input type="radio" name="later" checked={asked.later===later} onChange={()=>setAsked({...asked,later})}/>
          <span>{name}</span></label>)}
      </fieldset>
      {asked.later && <label>Ngày và giờ, theo giờ Việt Nam<input name="day" type="datetime-local" required value={asked.day}
        onChange={event=>{
          const field=event.currentTarget;
          field.setCustomValidity(startsAt(field.value).problem??"");
          setAsked({...asked,day:field.value});
        }}/></label>}
      <p role="status" className="account-impact" data-sales-preview="">{preview?<><strong>{preview}</strong>{" "}
        {from?`Áp dụng từ ${when(from)}.`:"Áp dụng ngay khi bạn bấm nút."}</>:
        start?.problem && asked.day?start.problem:"Nhập giá mới để xem khách sẽ trả bao nhiêu."}</p>
      <p>Đơn và báo giá đã có giữ giá cũ. Giá đã đặt không sửa và không xóa được, chỉ thay được bằng một giá khác.</p>
      <Reason/>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Đặt giá này</button>
    </form>
  </details>;
}
