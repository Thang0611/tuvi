"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {when} from "../lib/format";
import {RefusedError,subjectText} from "../lib/readings";
import {alongside,buyPath,chartPath,readSection,sectionName,dongText,grantText,needsChart,orderPath,cardText,readWish,receiptText,shopApi,stateText,sumText,wishOf,xuText,
  type Grant,type Order,type OrderSummary} from "../lib/shop";
import {retryText} from "../lib/waiting";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {ReportHint} from "./report-parts";
import {NothingForSale,PayCode,PayFields,SaveCode} from "./shop-parts";

type SessionLost=()=>void;

export function OrdersPanel() {
  return <AccountPanel>{sessionLost=><Orders sessionLost={sessionLost}/>}</AccountPanel>;
}
export function OrderPanel({id}:{id:string}) {
  return <AccountPanel>{sessionLost=><OneOrder id={id} sessionLost={sessionLost}/>}</AccountPanel>;
}

/** What the order is for, on one line. */
const aimText=({profile,product}:Pick<OrderSummary,"profile"|"product">)=>
  profile?`Lá số ${profile.name}`:needsChart(product)?"Lá số đã bị xóa":"";

const loadOrders=async(signal:AbortSignal)=>({orders:await shopApi.orders(signal)});
function Orders({sessionLost}:{sessionLost:SessionLost}) {
  const {data,error,reload}=useLoaded(loadOrders,sessionLost,onReturn);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {orders}=data;
  if (!orders) return <NothingForSale/>;
  return <section aria-labelledby="orders-title" data-orders={orders.length}>
    <h2 id="orders-title">Các đơn của bạn</h2>
    <LoadState ready error={error} reload={reload}/>
    {!orders.length?<div className="shop-state">
      <p>Bạn chưa có đơn nào.</p>
      <PublicLink href="/bang-gia">Xem bảng giá</PublicLink>
    </div>:<ul className="shop-orders">{orders.map(order=><li key={order.id} data-order={order.state}>
      <div>
        <h3><PublicLink href={orderPath(order.id)}>{order.product_name}</PublicLink></h3>
        <p>{[aimText(order),order.product==="tron_la_so"?`${order.sections.length} phần`:
          order.product==="mot_phan"?subjectText(order.sections[0]!.id,order.sections[0]!.name):""].filter(Boolean).join(", ")}</p>
        <p className="shop-small">Đặt lúc {when(order.created_at)}</p>
        {order.state==="waiting" && <PublicLink href={orderPath(order.id)} data-order-open=""
          aria-label={`Mở lại đơn ${order.product_name} để chuyển khoản`}>Mở lại đơn để chuyển khoản</PublicLink>}
      </div>
      <p className="shop-price"><strong>{sumText(order)}</strong></p>
      <p className="shop-badge" data-state={order.state}>{stateText(order)}</p>
    </li>)}</ul>}
    {orders.length>=50 && <p className="shop-small">Trang giữ 50 đơn gần nhất.</p>}
  </section>;
}

/** Only the order itself says whether money came. Coming back from a bank says nothing. */
const follow=(order:Order)=>order.state==="waiting"?3000:0;

function OneOrder({id,sessionLost}:{id:string;sessionLost:SessionLost}) {
  const load=useCallback((signal:AbortSignal)=>shopApi.order(id,signal),[id]);
  const {data:order,setData,failure,error,loading,reload,refresh}=useLoaded(load,sessionLost,follow);
  const title=useRef<HTMLHeadingElement>(null);
  // A top-up in the middle of buying says in its address what it was for. Only a place inside the shop is taken from there.
  const [wish]=useState(()=>readWish(location.search));
  const state=order?.state;
  // What the keyboard was on may have gone with the last state. Whoever is elsewhere on the page stays there.
  const shown=useRef(state);
  useEffect(()=>{
    if (shown.current && shown.current!==state && document.activeElement===document.body) title.current?.focus();
    shown.current=state;
  },[state]);

  if (!order) return <>
    <LoadState ready={false} error={error} reload={reload}/>
    {failure?.status===404 && <PublicLink href="/don-hang">Xem các đơn của bạn</PublicLink>}
  </>;
  const waits=order.state==="waiting";
  const {code,payment,received}=order;
  return <article className="shop-order" data-order={order.state}>
    <div className="shop-order-head">
      <h2 tabIndex={-1} ref={title}>{order.product_name}</h2>
      <p role="status" className="shop-badge" data-state={order.state}>{stateText(order)}</p>
    </div>
    {(aimText(order) || order.product==="mot_phan") && <p>{[order.product==="mot_phan"?subjectText(order.sections[0]!.id,order.sections[0]!.name):"",
      aimText(order)].filter(Boolean).join(", ")}</p>}
    <dl className="shop-order-facts">
      <div><dt>Số tiền</dt><dd>{sumText(order)}</dd></div>
      <div><dt>Mã đơn</dt><dd><code data-order-code="">{code??order.id}</code></dd></div>
    </dl>
    {error && (waits?<p role="status" className="error">{retryText(failure!.status)}</p>:<LoadState ready error={error} reload={reload}/>)}
    {waits && received.length>0 && <Came order={order}/>}
    {waits && payment && !payment.pretend && <Waiting order={order}/>}
    {payment?.pretend && <PretendPay order={order} setOrder={setData} refresh={refresh} sessionLost={sessionLost}/>}
    {waits && wish && <p data-order-wish="">Tiền về rồi, trang này có nút để bạn {wish.text}.</p>}
    {order.state==="expired" && <p>Đơn này quá hạn chuyển khoản lúc {when(order.expires_at)}. Nếu bạn đã chuyển đúng số tiền và
      đúng nội dung, tiền về muộn vẫn mua được, bạn không cần đặt lại. Nếu chưa chuyển, hãy đặt đơn mới.</p>}
    {order.state==="canceled" && <p>Bạn đã hủy đơn này. Nếu tiền đúng số vẫn về sau đó thì nội dung đã đặt vẫn được mở.</p>}
    {order.state==="quoted" && <p>Đây mới là báo giá, chưa phải đơn hàng. Hãy chọn và xem báo giá lại để đặt mua.</p>}
    {order.state==="paid" && <Done order={order} wish={wish}/>}
    {(waits && !payment?.pretend || order.state==="expired") && <CheckAgain order={order} loading={loading} error={error} reload={reload}/>}
    {["expired","canceled","quoted"].includes(order.state) && <PublicLink className="shop-outlined" href={buyPath(order.tops_up?
      {...wishOf(location.search),product:order.product}:
      {product:order.product,profile:order.profile?.id,section:order.product==="mot_phan"?order.sections[0]?.id:undefined})}>Đặt đơn mới</PublicLink>}
    {!waits && received.length>0 && <Came order={order}/>}
    {order.grants.length>0 && <Grants order={order} setOrder={setData} refresh={refresh} sessionLost={sessionLost}/>}
    <Bill order={order}/>
    <p>Có gì không đúng với đơn này? Hãy viết ở trang <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>, kèm mã đơn <strong>{code??order.id}</strong>.
      Đừng gửi số thẻ hay mật khẩu.</p>
    {waits && <Cancel order={order} setOrder={setData} refresh={refresh} sessionLost={sessionLost}/>}
  </article>;
}

/** What came so far, and what became of it. */
function Came({order}:{order:Order}) {
  return <section aria-labelledby="received-title">
    <h3 id="received-title">Tiền đã nhận</h3>
    <ul className="shop-lines">{order.received.map((item,at)=><li key={at} data-received={item.outcome} data-why={item.why??undefined}>
      <p><strong>{dongText(item.amount_vnd)}</strong>, {when(item.booked_at)}</p>
      <p>{receiptText(item)}</p>
    </li>)}</ul>
    {!["paid","canceled"].includes(order.state) && <p>Đơn này vẫn chờ một khoản đúng {dongText(order.total_vnd)}.</p>}
    {order.received.some(item=>item.outcome==="converted") && <PublicLink href="/vi-xu">Xem ví xu</PublicLink>}
  </section>;
}

/** The code comes before the words: who pays from another device needs nothing else. */
function Waiting({order}:{order:Order}) {
  const payment=order.payment!;
  return <section className="shop-pay" aria-labelledby="pay-title">
    <h3 id="pay-title">Chuyển khoản {dongText(order.total_vnd)}</h3>
    <div className="shop-pay-scan">
      <PayCode payment={payment}/>
      <div>
        <SaveCode payment={payment}/>
        <p>Quét bằng ứng dụng ngân hàng, mã đã có sẵn số tiền và nội dung. Trả ngay trên máy này thì lưu ảnh rồi chọn quét từ ảnh.</p>
        <p>Hạn chuyển: {when(order.expires_at)}. Chuyển đúng mà muộn thì vẫn mua được.</p>
      </div>
    </div>
    <div className="shop-pay-hand">
      <h4>Nếu nhập tay, điền đúng từng dòng</h4>
      <PayFields payment={payment}/>
    </div>
  </section>;
}

/** Where no bank stands behind the shop. */
function PretendPay({order,setOrder,refresh,sessionLost}:Change) {
  const operation=useAccountOperation(sessionLost);
  return <section aria-labelledby="pretend-title" data-order-pretend="">
    <h3 id="pretend-title">Trả {dongText(order.total_vnd)}, chuyển khoản giả lập</h3>
    <p>Trang đang chạy thử và chưa thu tiền. Bạn đừng chuyển tiền cho ai. Bấm nút dưới đây thì máy tính như tiền đã về và mở
      nội dung của đơn.</p>
    <AccountError message={operation.error}/>
    <button type="button" className="primary" data-order-paid="" disabled={operation.busy} onClick={()=>
      void operation.run(signal=>shopApi.pretendPaid(order.id,signal).catch(failure=>{
        if (failure instanceof RefusedError) refresh();
        throw failure;
      }),setOrder)}>Tôi đã chuyển khoản (giả lập)</button>
    {operation.busy && <p role="status">Đang ghi nhận…</p>}
  </section>;
}

/** Only reads. Whether the money is there is for the bank and the server to say. */
function CheckAgain({order,loading,error,reload}:{order:Order;loading:boolean;error:string;reload:()=>void}) {
  const [asked,setAsked]=useState(false);
  const [told,setTold]=useState("");
  useEffect(()=>{
    if (!asked || loading) return;
    setAsked(false);
    setTold(error?"":`Đã hỏi lại lúc ${when(new Date().toISOString())}. Đơn này chưa được trả.`);
  },[asked,loading,error]);
  return <div className="shop-check">
    {order.state==="waiting" && <p>Chuyển xong, bạn quay lại trang này: trang tự hỏi máy chủ và tự đổi khi tiền về. Rời trang cũng không mất đơn.</p>}
    {/* Not disabled while it asks: a button that goes dead drops the keyboard. */}
    <button type="button" className="plain shop-outlined" data-order-check="" onClick={()=>{
      if (asked) return;
      setTold("");
      setAsked(true);
      reload();
    }}>{asked?"Đang hỏi lại…":"Kiểm tra lại"}</button>
    <Notice text={told}/>
  </div>;
}

function Done({order,wish}:{order:Order;wish:ReturnType<typeof readWish>}) {
  const {paid_at,pay,profile,product,sections,tops_up,questions,card_days}=order;
  const open=order.grants.filter(item=>item.state==="open" && item.section).length;
  // Who came for one part reads that part, also when it was opened along with the whole chart.
  const [from]=useState(()=>readSection(location.search));
  const single=!open?undefined:product==="mot_phan"?sections[0]!.id:product==="tron_la_so"?from??undefined:undefined;
  return <div className="shop-done" data-order-done="">
    <p>Đã trả {sumText(order)}, {pay==="xu"?"bằng xu trong ví":"bằng chuyển khoản"}, lúc {when(paid_at!)}.{" "}
      {tops_up>0?`Ví đã nhận ${xuText(tops_up)}.`:
        card_days?profile?order.grants.every(item=>item.state!=="open")?"Thẻ này đã đóng.":`Bạn hỏi được ${cardText(questions,card_days)}.`:"Lá số của đơn này đã bị xóa nên thẻ cũng không còn.":
        needsChart(product)?!profile?"Lá số của đơn này đã bị xóa nên các phần đã mở cũng không còn.":open?`Đang mở ${open} phần.`:`Không còn phần nào đang mở trong ${sections.length} phần đã mua.`:
        `Bạn có thêm ${questions} câu hỏi, dùng cho lá số nào cũng được.`}</p>
    {tops_up>0?<div className="shop-actions">
      {wish && <PublicLink className="primary" data-order-next="" href={wish.path}>Tiếp tục {wish.text}</PublicLink>}
      <PublicLink className={wish?"shop-outlined":"primary"} href="/vi-xu">Xem ví xu</PublicLink></div>:
      profile && single?<div className="shop-actions">
        <PublicLink className="primary" data-order-next="" href={chartPath(profile.id,single)}>Đọc {sectionName(single)}</PublicLink>
        <PublicLink href={chartPath(profile.id)}>Mở lá số {profile.name}</PublicLink></div>:
      profile?<PublicLink className="primary" href={chartPath(profile.id)}>Mở lá số {profile.name}</PublicLink>:
      !needsChart(product) && <PublicLink className="primary" href="/ho-so">Chọn lá số để hỏi</PublicLink>}
    {needsChart(product) && open>0 && profile && <p className="shop-small">Bài được viết khi bạn bấm viết, không viết sẵn.
      {!single && " Ở phần Bài luận của lá số, bạn chọn một phần đã mở rồi bấm viết bài."}</p>}
    {product==="tron_la_so" && open>0 && profile && <ReportHint profile={profile.id}/>}
  </div>;
}

type Change={order:Order;setOrder:(order:Order)=>void;refresh:()=>void;sessionLost:SessionLost};
const nameOf=({section,questions,ends_at}:Grant)=>section?subjectText(section.id,section.name):
  ends_at?"Thẻ 30 ngày":`${questions} câu hỏi`;

/** What the order opened. What was never used goes back for its xu, and the customer alone decides that. */
function Grants({order,setOrder,refresh,sessionLost}:Change) {
  const [asking,setAsking]=useState("");
  const [notice,setNotice]=useState("");
  const title=useRef<HTMLHeadingElement>(null);
  const operation=useAccountOperation(sessionLost);
  const kept=order.grants.some(item=>item.state==="open" && !item.returnable && item.xu>0);
  return <section aria-labelledby="grants-title" data-grants="">
    <h3 id="grants-title" tabIndex={-1} ref={title}>Đơn này đã mở</h3>
    <Notice text={notice}/>
    <ul className="shop-lines shop-grants">{order.grants.map(grant=><li key={grant.id} data-grant={grant.state}>
      <div><strong>{nameOf(grant)}</strong>{grant.section===null && grant.xu===0 && " kèm theo"}
        <p>{grantText(grant)}</p></div>
      {grant.returnable && asking!==grant.id && <button type="button" className="plain shop-outlined" data-return={grant.id}
        disabled={operation.busy} aria-label={`Trả lại ${nameOf(grant)}, nhận ${xuText(grant.xu)}`} onClick={()=>{
          setNotice("");
          operation.clearError();
          setAsking(grant.id);
        }}>Trả lại, nhận {xuText(grant.xu)}</button>}
      {asking===grant.id && <GiveBack order={order} grant={grant} busy={operation.busy} error={operation.error} keep={()=>{
        operation.clearError();
        setAsking("");
      }} give={()=>void operation.run(signal=>shopApi.giveBack(grant.id,signal).catch(failure=>{
        // Whatever refused it also changed what may go back.
        if (failure instanceof RefusedError) refresh();
        throw failure;
      }),next=>{
        setAsking("");
        setOrder(next);
        setNotice(`Đã trả lại ${nameOf(grant)}. Ví có thêm ${xuText(grant.xu)}, hiện có ${xuText(next.balance)}.`);
        title.current?.focus();
      })}/>}
    </li>)}</ul>
    {kept && <p className="shop-small">Phần không có nút trả lại là phần đã có bài, đang được viết, hoặc đã dùng câu hỏi.</p>}
  </section>;
}

function GiveBack({order,grant,busy,error,keep,give}:{
  order:Order;grant:Grant;busy:boolean;error:string;keep:()=>void;give:()=>void;
}) {
  const box=useRef<HTMLDivElement>(null);
  const title=useRef<HTMLHeadingElement>(null);
  const along=alongside(order,grant);
  useEffect(()=>title.current?.focus(),[]);
  return <div className="shop-give" data-return-confirm="" ref={box}>
    <h4 tabIndex={-1} ref={title}>Trả lại {nameOf(grant)}?</h4>
    <p>Bạn nhận {xuText(grant.xu)} vào ví ngay, không nhận tiền mặt. {grant.section?"Phần này đóng lại":grant.ends_at?"Thẻ này đóng lại":"Gói câu hỏi này đóng lại"}
      {along>0 && ` cùng ${along} câu hỏi kèm theo nó`}. Muốn dùng nữa thì phải mua lại theo giá lúc đó.</p>
    <AccountError message={error}/>
    <div className="shop-actions">
      <button type="button" className="primary" disabled={busy} onClick={give}>Trả lại, nhận {xuText(grant.xu)}</button>
      <button type="button" className="plain" disabled={busy} onClick={()=>{
        const row=box.current?.closest("li");
        keep();
        // The button that opened this comes back in its place.
        requestAnimationFrame(()=>row?.querySelector<HTMLElement>("[data-return]")?.focus());
      }}>Giữ lại</button>
    </div>
    {busy && <p role="status">Đang trả lại…</p>}
  </div>;
}

/** What was ordered, at the price of that moment. */
function Bill({order}:{order:Order}) {
  const {sections,questions,tops_up,unit_xu,pay,created_at,grants}=order;
  return <section aria-labelledby="bill-title">
    <h3 id="bill-title">Nội dung đơn</h3>
    <dl className="shop-bill">
      {/* Once they are open the list above names them. */}
      {sections.length>0 && grants.length>0 && <div><dt>Số phần</dt><dd>{sections.length}</dd></div>}
      {sections.length>0 && !grants.length && <div className="shop-bill-list"><dt>{sections.length} phần</dt>
        <dd><ul>{sections.map(item=><li key={item.id}>{subjectText(item.id,item.name)}</li>)}</ul></dd></div>}
      {sections.length>1 && <div><dt>Giá mỗi phần</dt><dd>{xuText(unit_xu)}</dd></div>}
      {questions>0 && <div><dt>{sections.length?"Câu hỏi kèm theo":"Câu hỏi"}</dt><dd>{questions} câu</dd></div>}
      {tops_up>0 && <div><dt>Ví nhận</dt><dd>{xuText(tops_up)}</dd></div>}
      <div><dt>Cách trả</dt><dd>{pay==="xu"?"Xu trong ví":"Chuyển khoản"}</dd></div>
      <div className="shop-sum"><dt>Tổng</dt><dd>{sumText(order)}</dd></div>
      <div><dt>Đặt lúc</dt><dd>{when(created_at)}</dd></div>
    </dl>
  </section>;
}

function Cancel({order,setOrder,refresh,sessionLost}:Change) {
  const operation=useAccountOperation(sessionLost);
  return <div className="shop-cancel">
    <p>Không mua nữa? Hủy đơn không mất gì. Nếu bạn đã chuyển tiền rồi thì không cần hủy.</p>
    <AccountError message={operation.error}/>
    <button type="button" className="plain account-danger" data-order-cancel="" disabled={operation.busy} onClick={()=>
      void operation.run(signal=>shopApi.cancel(order.id,signal).catch(failure=>{
        if (failure instanceof RefusedError) refresh();
        throw failure;
      }),setOrder)}>Hủy đơn này</button>
    {operation.busy && <p role="status">Đang hủy đơn…</p>}
  </div>;
}
