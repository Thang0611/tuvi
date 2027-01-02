"use client";

import {useState} from "react";
import {when} from "../lib/format";
import {buyPath,cardLeft,chartPath,entryNames,entryText,isTrading,orderPath,productOf,shopApi,sumText,topUps,xuText,type Entry,type ProductList} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {Pack} from "./shop-buy";
import {NothingForSale,Paused} from "./shop-parts";

const load=async(signal:AbortSignal)=>{
  const [wallet,shop,orders]=await Promise.all([shopApi.wallet(signal),shopApi.products(signal),shopApi.orders(signal)]);
  return {wallet,shop,waiting:(orders??[]).filter(({state})=>state==="waiting")};
};
/** As many as somebody looks for after paying. The rest is one tap away. */
const recent=5;

export function WalletPanel() {
  return <AccountPanel>{sessionLost=><Purse sessionLost={sessionLost}/>}</AccountPanel>;
}

function Purse({sessionLost}:{sessionLost:()=>void}) {
  const {data,error,reload}=useLoaded(load,sessionLost,onReturn);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {wallet,shop,waiting}=data;
  if (!wallet) return <NothingForSale/>;
  const {mode,balance,questions_left,cards,entries}=wallet;
  return <div data-wallet={mode}>
    <LoadState ready error={error} reload={reload}/>
    {mode==="paused" && <Paused/>}
    {mode==="off" && <p className="shop-paused">Trang đang không bán gì. Xu và câu hỏi vẫn nằm trong ví của bạn.</p>}
    <section aria-labelledby="purse-title" className="shop-purse">
      <h2 id="purse-title" className="sr">Ví đang có</h2>
      <dl>
        <div><dt>Xu trong ví</dt><dd data-balance={balance}>{xuText(balance)}</dd></div>
        <div><dt>Câu hỏi đã mua</dt><dd data-questions={questions_left}>{questions_left} câu</dd></div>
      </dl>
      {mode==="open" && isTrading(shop) && <a className="primary" href="#goi-nap">Nạp xu</a>}
    </section>
    {waiting.length>0 && <section className="shop-waiting" aria-labelledby="waiting-title" data-waiting={waiting.length}>
      <h2 id="waiting-title">Đơn chờ chuyển khoản</h2>
      <ul className="shop-lines">{waiting.slice(0,3).map(order=><li key={order.id}>
        <div><strong>{order.product_name}</strong><p>{sumText(order)}, đặt lúc {when(order.created_at)}</p></div>
        <PublicLink className="shop-outlined" href={orderPath(order.id)} aria-label={`Mở lại đơn ${order.product_name} lúc ${when(order.created_at)}`}>Mở lại đơn</PublicLink>
      </li>)}</ul>
      {waiting.length>3 && <p><PublicLink href="/don-hang">Xem cả {waiting.length} đơn đang chờ</PublicLink></p>}
    </section>}
    {mode==="open" && isTrading(shop) && <Packs shop={shop}/>}
    {cards.length>0 && <section aria-labelledby="cards-title"><h2 id="cards-title">Thẻ 30 ngày</h2>
      <ul className="shop-lines" data-cards={cards.length}>{cards.map(card=><li key={card.profile.id}>
        <div><strong>Thẻ 30 ngày của <PublicLink href={chartPath(card.profile.id)}>{card.profile.name}</PublicLink></strong>
          <p>{cardLeft(card)}</p></div></li>)}</ul></section>}
    <section aria-labelledby="entries-title">
      <h2 id="entries-title">Lần thay đổi gần đây</h2>
      {!entries.length?<p>Chưa có lần nào.</p>:<Entries entries={entries.slice(0,recent)}/>}
      {entries.length>recent && <details className="shop-more"><summary>Xem {entries.length-recent} lần trước đó</summary>
        <Entries entries={entries.slice(recent)}/>
        {entries.length>=50 && <p className="shop-small">Trang giữ 50 lần gần nhất.</p>}</details>}
    </section>
    {mode==="open" && <>
      <details className="shop-more" data-gift-box=""><summary>Có mã tặng xu? Nhập mã</summary><Gift sessionLost={sessionLost} got={reload}/></details>
      <div className="shop-actions">
        <PublicLink href={buyPath({product:"cau_hoi"})}>Mua thêm câu hỏi</PublicLink>
        <PublicLink href="/gio">Mua nhiều phần một lúc</PublicLink>
      </div>
    </>}
    <section aria-labelledby="about-title">
      <h2 id="about-title">Xu và câu hỏi dùng thế nào</h2>
      <p>Xu chỉ dùng để mua trên trang này, không rút ra, không chuyển cho người khác và không đổi lại thành tiền.</p>
      <p>Câu hỏi đã mua dùng cho lá số nào cũng được. Câu hỏi kèm theo từng lá số không tính ở đây, số đó hiện trong phần Hỏi về lá số.</p>
    </section>
  </div>;
}

function Packs({shop}:{shop:ProductList}) {
  return <section id="goi-nap" tabIndex={-1} aria-labelledby="packs-title">
    <h2 id="packs-title">Chọn gói nạp</h2>
    <ul className="shop-packs" data-packs="">{topUps.map(id=>productOf(shop,id)).map(item=><li key={item.id}>
      <PublicLink href={buyPath({product:item.id})} data-pack={item.id}><Pack item={item}/></PublicLink></li>)}</ul>
  </section>;
}

function Entries({entries}:{entries:Entry[]}) {
  return <ul className="shop-lines shop-entries">{entries.map(entry=><li key={entry.id} data-entry={entry.kind}>
    <div><strong>{entryNames[entry.kind]}</strong>
      <p>{when(entry.at)}{entry.order_id && <>. <PublicLink href={orderPath(entry.order_id)}
        aria-label={`Xem đơn của lần ${when(entry.at)}`}>Xem đơn</PublicLink></>}</p></div>
    <p className="shop-price"><strong>{entryText(entry.amount)}</strong></p>
  </li>)}</ul>;
}

function Gift({sessionLost,got}:{sessionLost:()=>void;got:()=>void}) {
  const [told,setTold]=useState({times:0,text:""});
  const operation=useAccountOperation(sessionLost);
  return <section aria-label="Mã tặng xu">
    <form method="post" key={told.times} className="shop-gift" data-gift="" onSubmit={event=>{
      event.preventDefault();
      const code=String(new FormData(event.currentTarget).get("code")??"").trim();
      setTold({...told,text:""});
      void operation.run(signal=>shopApi.redeem(code,signal),({xu,balance})=>{
        setTold({times:told.times+1,text:`Đã nhận ${xuText(xu)}. Ví hiện có ${xuText(balance)}.`});
        got();
      });
    }}>
      <label>Nhập mã<input name="code" required minLength={6} maxLength={40} autoComplete="off" spellCheck={false}/></label>
      <button type="submit" className="primary" disabled={operation.busy}>Nhận xu</button>
    </form>
    <AccountError message={operation.error}/>
    <Notice text={told.text}/>
  </section>;
}
