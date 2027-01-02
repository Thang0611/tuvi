"use client";

import {accountsEnabled} from "../lib/accounts";
import {topicNames} from "../lib/readings";
import {buyPath,cardText,dongText,example,isTrading,productOf,type ProductId,type ProductList} from "../lib/shop";
import {useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {loadShop,TestNote} from "./shop-parts";

const nobody=()=>{};
const offers:{id:ProductId;name:string;about:string}[]=[
  {id:"tron_la_so",name:"Trọn lá số",about:"Mở mọi phần của một lá số cùng lúc, rẻ hơn mở lẻ. Kèm câu hỏi và báo cáo PDF để tải về."},
  {id:"mot_phan",name:"Mở từng phần",about:`Chọn một cung, hoặc một chuyên đề: ${Object.values(topicNames).join(", ")}.`},
  {id:"cau_hoi",name:"Gói câu hỏi",about:"Hỏi tiếp về điều bạn đang phân vân. Câu trả lời dựa trên chính lá số của bạn."},
  {id:"the_30_ngay",name:"Thẻ 30 ngày",about:"Mỗi ngày hỏi vài câu về một lá số, trong 30 ngày."},
];

function Price({shop,id}:{shop:ProductList;id:ProductId}) {
  const item=productOf(shop,id);
  const middle=example(shop);
  return <>
    <strong>{dongText(item.xu*shop.xu_vnd)}</strong>
    <span>{id==="tron_la_so"?`mỗi phần, khoảng ${dongText(middle.xu*shop.xu_vnd)} cho lá số ${middle.sections} phần`:
      id==="mot_phan"?"mỗi phần":id==="cau_hoi"?`${item.questions} câu`:item.card_days?cardText(item.questions,item.card_days):""}</span>
  </>;
}

/** What there is to have here and what it costs. A price comes from the shop or it is not shown. */
export function Offers() {
  return accountsEnabled?<LiveOffers/>:<OfferList shop={null} known/>;
}
function LiveOffers() {
  const {data,error}=useLoaded(loadShop,nobody);
  return <OfferList shop={data && isTrading(data.shop)?data.shop:null} known={data!==null} failed={error!==""}/>;
}

function OfferList({shop,known,failed=false}:{shop:ProductList|null;known:boolean;failed?:boolean}) {
  const selling=shop?.mode==="open";
  return <section className="home-part" aria-labelledby="offers-title" data-home-offers={shop?shop.mode:known?"off":"loading"}>
    <h2 id="offers-title">Bạn có thể xem gì</h2>
    {shop && <TestNote/>}
    <ul className="home-offers">
      <li data-offer="mien_phi">
        <div><h3>Lá số và bản đồ 12 cung</h3><p>Lá số đầy đủ, đại vận, tiểu hạn, và lời đọc cho từng cung bằng tiếng Việt thường ngày.</p></div>
        <p className="home-price"><strong>Miễn phí</strong><span>không cần tài khoản</span></p>
        <a href="#calendar">Lập lá số</a>
      </li>
      {offers.map(({id,name,about})=><li key={id} data-offer={id}>
        <div><h3>{name}</h3><p>{about}</p></div>
        <p className="home-price">{shop?<Price shop={shop} id={id}/>:known?<strong>Sắp mở bán</strong>:
          failed?<span>Chưa tải được giá</span>:<span>Đang xem giá…</span>}</p>
        {selling && <PublicLink href={buyPath({product:id})} aria-label={`Chọn ${name}`}>Chọn</PublicLink>}
      </li>)}
    </ul>
    {shop && <p><PublicLink href="/bang-gia">Xem bảng giá đầy đủ</PublicLink></p>}
  </section>;
}
