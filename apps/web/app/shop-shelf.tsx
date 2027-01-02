"use client";

import {amountText,subjectText,type ReadingBoard} from "../lib/readings";
import {buyPath,dongText,price,productOf,shelf} from "../lib/shop";
import {useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {loadShop,Paused,TestNote} from "./shop-parts";
import {Icon} from "./symbols";

const nobody=()=>{};

/** The parts of a chart that are not open yet. The prices are a hint: the quote is what counts, and without them the way to
 *  it is still here. */
export function Shelf({board,profile}:{board:ReadingBoard;profile:string}) {
  const view=shelf(board);
  const {data}=useLoaded(loadShop,nobody);
  if (!view) return null;
  const {open,locked,missing,gift}=view;
  const shop=data?.shop;
  const whole=shop && productOf(shop,"tron_la_so");
  const part=shop && productOf(shop,"mot_phan");
  const count=locked.length;
  // Nothing bought now could be read now, so the server would refuse it.
  const buying=board.shop?.mode==="open" && board.state==="on";
  return <section className="shop-shelf" aria-labelledby="shelf-title" data-shelf={count}>
    <h3 id="shelf-title" tabIndex={-1}>{count?"Phần chưa mở":"Mọi phần đã mở"}</h3>
    {!count && <p>{open.length?"Bạn đã mở mọi phần đọc được của lá số này.":"Chưa phần nào của lá số này có đủ căn cứ để mở."}</p>}
    {count>0 && <>
      <TestNote/>
      {board.shop?.mode==="paused"?<Paused/>:!buying && <p className="shop-paused">Phần viết bài đang tạm ngừng nên trang chưa
        bán thêm. Phần đã mở vẫn giữ nguyên.</p>}
      {buying && <div className="shop-offer" data-shelf-whole="">
        <div>
          <h4>Mở cả {count} phần{open.length>0 && " còn lại"}</h4>
          {whole && <p><strong>{price(count*whole.xu)}</strong>, tính {dongText(whole.xu*1000)} mỗi phần
            {whole.questions>0 && `, kèm ${count*whole.questions} câu hỏi cho lá số này`}.</p>}
        </div>
        <PublicLink className="primary" href={buyPath({product:"tron_la_so",profile})}>Mở trọn lá số</PublicLink>
      </div>}
      <ul className="shop-locked">{locked.map(item=><li key={item.id} data-locked={item.id}>
        <Icon name="lock"/>
        <div><strong>{subjectText(item.id,item.name)}</strong> <span>{amountText(item)}{buying && part && `, mở lẻ ${dongText(part.xu*1000)}`}</span></div>
        {buying && <PublicLink href={buyPath({product:"mot_phan",profile,section:item.id})}
          aria-label={`Mở lẻ ${subjectText(item.id,item.name)}${part?`, ${dongText(part.xu*1000)}`:""}`}>Mở lẻ</PublicLink>}
      </li>)}</ul>
    </>}
    {gift && <p className="overview-small" data-shelf-gift="">Cung {gift.name} không bán riêng, mở theo Trọn lá số.</p>}
    {missing.length>0 && <p className="overview-small">Không bán vì chưa đủ căn cứ: {missing.map(item=>item.name).join(", ")}.
      Các cung này vẫn có lời giải nghĩa ở Bản đồ.</p>}
  </section>;
}
