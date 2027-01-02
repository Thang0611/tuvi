"use client";

import {useState} from "react";
import {day} from "../lib/format";
import {palaces} from "../lib/readings";
import {buyPath,dongText,example,isTrading,packText,price,productOf,topUps,xuText,type ProductList} from "../lib/shop";
import {LoadState,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {loadShop,NothingForSale,Paused,ShopLinks,TestNote} from "./shop-parts";

const nobody=()=>{};

/** For everybody, signed in or not. */
export function Prices() {
  const {data,error,reload}=useLoaded(loadShop,nobody,onReturn);
  return <>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && (isTrading(data.shop)?<PriceList shop={data.shop}/>:<NothingForSale/>)}
  </>;
}

function PriceList({shop}:{shop:ProductList}) {
  const whole=productOf(shop,"tron_la_so");
  const part=productOf(shop,"mot_phan");
  const questions=productOf(shop,"cau_hoi");
  const card=productOf(shop,"the_30_ngay");
  const middle=example(shop);
  const open=shop.mode==="open";
  // On a telephone the worked example waits behind its title, so every price is a short way down.
  const [roomy]=useState(()=>window.matchMedia("(min-width: 48rem)").matches);
  return <div data-shop={shop.mode} className="shop-prices">
    <ShopLinks here="/bang-gia"/>
    <TestNote/>
    {!open && <Paused/>}
    <nav className="shop-jump" aria-label="Nhóm giá"><a href="#mo-bai">Mở bài</a><a href="#tron-la-so">Trọn lá số</a><a href="#nap-xu">Nạp xu</a></nav>
    <p className="shop-lead">Một xu là {dongText(shop.xu_vnd)}. Lập lá số và đọc Bản đồ mười hai cung là miễn phí. Bạn chỉ trả tiền cho
      bài luận và câu hỏi.</p>

    <section className="shop-whole" id="tron-la-so" aria-labelledby="whole-title">
      <div>
        <h2 id="whole-title">{whole.name}</h2>
        <p className="shop-price"><strong>{dongText(whole.xu*shop.xu_vnd)}</strong> mỗi phần, tức {xuText(whole.xu)}</p>
        {open && <PublicLink className="primary" href={buyPath({product:"tron_la_so"})}>Chọn lá số để mở</PublicLink>}
        <p>{whole.summary}</p>
        {shop.gifts.length>0 && <p data-gifts="">Tặng kèm phần {shop.gifts.map(item=>item.name).join(", ")}, không tính tiền.</p>}
        <p>Trước khi trả, bạn thấy đúng danh sách các phần sẽ mở. Phần đã mở thì mở mãi cho lá số đó, và bài được viết khi bạn
          bấm xin. Trả bằng chuyển khoản hoặc bằng xu.</p>
      </div>
      <details className="shop-example" open={roomy}>
        <summary>Ví dụ: một lá số mở được {middle.sections} phần</summary>
        <dl>
          <div><dt>{middle.sections} phần × {dongText(whole.xu*shop.xu_vnd)}</dt><dd>{dongText(middle.xu*shop.xu_vnd)}</dd></div>
          {middle.questions>0 && <div><dt>Câu hỏi kèm theo</dt><dd>{middle.questions} câu</dd></div>}
          <div className="shop-sum"><dt>Tổng khi chuyển khoản</dt><dd>{dongText(middle.xu*shop.xu_vnd)}</dd></div>
        </dl>
        <p>{middle.sections} là số phần của lá số ở mức giữa trong 120 lá số mẫu. Lá số của bạn có thể ít hoặc nhiều hơn.</p>
      </details>
    </section>

    <div className="shop-pair">
      <section id="mo-bai" aria-labelledby="single-title">
        <h2 id="single-title">Mở từng bài, hỏi thêm</h2>
        <ul className="shop-rows">{[part,questions,card].map(item=><li key={item.id}>
          <div><h3>{item.name}</h3><p>{item.summary}</p></div>
          <p className="shop-price"><strong>{dongText(item.xu*shop.xu_vnd)}</strong> {xuText(item.xu)}</p>
          {open && <PublicLink href={buyPath({product:item.id})} aria-label={`Mua ${item.name}, ${dongText(item.xu*shop.xu_vnd)}`}>Mua</PublicLink>}
        </li>)}</ul>
      </section>

      <section id="nap-xu" aria-labelledby="top-title">
        <h2 id="top-title">Nạp xu bằng chuyển khoản</h2>
        <ul className="shop-rows">{topUps.map(id=>productOf(shop,id)).map(item=><li key={item.id}>
          <div><h3>{dongText(item.xu*shop.xu_vnd)}</h3></div>
          <p className="shop-price">{packText(item)}</p>
          {open && <PublicLink href={buyPath({product:item.id})} aria-label={`Nạp ${dongText(item.xu*shop.xu_vnd)}`}>Nạp</PublicLink>}
        </li>)}</ul>
      </section>
    </div>

    <Contents shop={shop}/>

    <section aria-labelledby="before-title">
      <h2 id="before-title">Xem trước khi mua</h2>
      <p>Trang <PublicLink href="/mau">Lá số minh họa</PublicLink> cho thấy một lá số trông ra sao. Trang chủ có <PublicLink href="/#bai-mau">một đoạn bài luận mẫu</PublicLink>. Với ngày sinh bạn nhập, Bản đồ đọc đủ mười hai cung kèm lý do, không mất xu.</p>
    </section>

    <section aria-labelledby="rules-title" className="shop-rules">
      <h2 id="rules-title">Tiền và xu</h2>
      <h3>Chuyển sai số tiền hoặc chuyển muộn</h3>
      <p>Chuyển thiếu, chuyển thừa, chuyển hai lần, hoặc nội dung đã mở từ trước: máy tự đổi cả khoản tiền thành xu trong ví của
        bạn, phần lẻ dưới {dongText(shop.xu_vnd)} thì bỏ. Chuyển đúng số tiền nhưng muộn thì vẫn mua được. Khoản chuyển không ghi
        đúng nội dung thì phải chờ nhân viên xem.</p>
      <h3>Trả lại phần chưa dùng</h3>
      <p>Phần nào chưa có bài, hoặc gói câu hỏi hay thẻ chưa dùng câu nào, thì bạn tự trả lại được ở trang Đơn hàng vào bất cứ lúc nào và
        nhận lại xu ngay, không cần ai duyệt. Thẻ đã hết hạn thì không trả lại được. Mỗi phần mua trong gói {whole.name} trả lại được {price(whole.xu)}
        {whole.questions>0 && `, và ${whole.questions} câu hỏi kèm theo phần đó đóng lại cùng`}. Phần đã có bài hoặc đã dùng câu hỏi kèm
        theo thì không trả lại được.</p>
      <h3>Xu dùng vào việc gì</h3>
      <p>Xu chỉ dùng để mua trên trang này. Xu không rút ra được, không chuyển cho người khác được và không đổi lại thành tiền.</p>
      <p>Cần giúp về một khoản tiền? Hãy viết ở trang <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>.</p>
      <p className="shop-small">Giá {whole.name} áp dụng từ {day(whole.since)}.</p>
    </section>
  </div>;
}

/** The palaces stand where a chart has them, so a reader of charts finds them, and the topics under them. */
function Contents({shop}:{shop:ProductList}) {
  const names=new Map(shop.sections.map(({id,name})=>[id,name]));
  const gift=shop.gifts.some(({id})=>id==="tat_ach");
  const sold=palaces.filter(id=>names.has(id));
  const topics=shop.sections.filter(({id})=>!sold.some(palace=>palace===id));
  return <section aria-labelledby="contents-title">
    <h2 id="contents-title">Mục lục: {shop.sections.length} phần có thể mở</h2>
    <div className="shop-contents">
      <ul className="shop-board" aria-label={`${sold.length} cung`}>
        {palaces.map((id,at)=>(names.has(id) || id==="tat_ach") && <li key={id} data-section={id}
          data-never={names.has(id)?undefined:""} style={{gridArea:`p${at}`}}>
          {names.get(id)??<>Tật Ách <span>{gift?"tặng kèm":"không bán"}</span></>}</li>)}
        <li className="shop-board-middle" aria-hidden="true">{sold.length} cung</li>
      </ul>
      <div>
        {topics.length>0 && <>
          <h3>{topics.length} chuyên đề</h3>
          <ul className="shop-topics">{topics.map(({id,name})=><li key={id} data-section={id}>{name}</li>)}</ul>
          <p>Một chuyên đề đọc nhiều cung cùng lúc để trả lời một câu hỏi.</p>
        </>}
        <h3>Vì sao lá số của tôi thiếu vài phần?</h3>
        <p>Mỗi bài phải có đủ căn cứ trên lá số của bạn. Phần nào chưa đủ thì trang không bán và không tính tiền phần đó. Cung
          nào cũng có lời giải nghĩa miễn phí ở Bản đồ.</p>
        {!names.has("tat_ach") && <p>Cung Tật Ách không bán riêng. {gift && "Bài luận cung này mở theo Trọn lá số. "}Bài nói về sức
          chịu đựng và nếp sống, không nói về bệnh.</p>}
      </div>
    </div>
  </section>;
}
