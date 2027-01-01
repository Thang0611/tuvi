"use client";

import {useState} from "react";
import {when} from "../lib/format";
import {buyPath,cardLeft,chartPath,entryNames,entryText,orderPath,shopApi,xuText} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {NothingForSale,Paused} from "./shop-parts";

const load=async(signal:AbortSignal)=>({wallet:await shopApi.wallet(signal)});

export function WalletPanel() {
  return <AccountPanel>{sessionLost=><Purse sessionLost={sessionLost}/>}</AccountPanel>;
}

function Purse({sessionLost}:{sessionLost:()=>void}) {
  const {data,error,reload}=useLoaded(load,sessionLost,onReturn);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {wallet}=data;
  if (!wallet) return <NothingForSale/>;
  const {mode,balance,questions_left,cards,entries}=wallet;
  return <div data-wallet={mode}>
    <LoadState ready error={error} reload={reload}/>
    {mode==="paused" && <Paused/>}
    {mode==="off" && <p className="shop-paused">Trang đang không bán gì. Xu và câu hỏi vẫn nằm trong ví của bạn.</p>}
    <section aria-labelledby="purse-title" className="shop-purse">
      <h2 id="purse-title">Đang có</h2>
      <dl>
        <div><dt>Xu</dt><dd data-balance={balance}>{xuText(balance)}</dd></div>
        <div><dt>Câu hỏi đã mua, dùng cho lá số nào cũng được</dt><dd data-questions={questions_left}>{questions_left} câu</dd></div>
      </dl>
      {cards.length>0 && <ul className="shop-lines" data-cards={cards.length}>{cards.map(card=><li key={card.profile.id}>
        <div><strong>Thẻ 30 ngày của <PublicLink href={chartPath(card.profile.id)}>{card.profile.name}</PublicLink></strong>
          <p>{cardLeft(card)}</p></div></li>)}</ul>}
      <p>Câu hỏi kèm theo từng lá số không tính ở đây, số đó hiện trong phần Hỏi về lá số.</p>
      {mode==="open" && <div className="shop-actions">
        <PublicLink className="primary" href={buyPath({product:"nap_nho"})}>Nạp xu</PublicLink>
        <PublicLink href={buyPath({product:"cau_hoi"})}>Mua thêm câu hỏi</PublicLink>
        <PublicLink href="/gio">Mua nhiều phần một lúc</PublicLink>
      </div>}
      <p className="shop-small">Xu chỉ dùng để mua trên trang này, không rút ra, không chuyển cho người khác và không đổi lại thành tiền.</p>
    </section>
    {mode==="open" && <Gift sessionLost={sessionLost} got={reload}/>}
    <section aria-labelledby="entries-title">
      <h2 id="entries-title">Các lần thay đổi</h2>
      {!entries.length?<p>Chưa có lần nào.</p>:<ul className="shop-lines shop-entries">{entries.map(entry=><li key={entry.id} data-entry={entry.kind}>
        <div><strong>{entryNames[entry.kind]}</strong>
          <p>{when(entry.at)}{entry.order_id && <>. <PublicLink href={orderPath(entry.order_id)}
            aria-label={`Xem đơn của lần ${when(entry.at)}`}>Xem đơn</PublicLink></>}</p></div>
        <p className="shop-price"><strong>{entryText(entry.amount)}</strong></p>
      </li>)}</ul>}
      {entries.length>=50 && <p className="shop-small">Trang giữ 50 lần gần nhất.</p>}
    </section>
  </div>;
}

function Gift({sessionLost,got}:{sessionLost:()=>void;got:()=>void}) {
  const [told,setTold]=useState({times:0,text:""});
  const operation=useAccountOperation(sessionLost);
  return <section aria-labelledby="gift-title">
    <h2 id="gift-title">Mã tặng xu</h2>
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
