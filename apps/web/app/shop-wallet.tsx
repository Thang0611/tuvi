"use client";

import {when} from "../lib/format";
import {buyPath,entryNames,entryText,orderPath,shopApi,xuText} from "../lib/shop";
import {AccountPanel} from "./account-panel";
import {LoadState,onReturn,useLoaded} from "./loaded";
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
  const {mode,balance,questions_left,entries}=wallet;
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
      <p>Câu hỏi kèm theo từng lá số không tính ở đây, số đó hiện trong phần Hỏi về lá số.</p>
      {mode==="open" && <div className="shop-actions">
        <PublicLink className="primary" href={buyPath({product:"nap_nho"})}>Nạp xu</PublicLink>
        <PublicLink href={buyPath({product:"cau_hoi"})}>Mua thêm câu hỏi</PublicLink>
      </div>}
      <p className="shop-small">Xu chỉ dùng để mua trên trang này, không rút ra, không chuyển cho người khác và không đổi lại thành tiền.</p>
    </section>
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
