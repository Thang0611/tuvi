"use client";

import {useState} from "react";
import {codePixels,isTrading,payFields,qrPath,quiet,shopApi,type Payment} from "../lib/shop";
import {Notice,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import "./shop.css";

/** On every page with a price, an order or a wallet, for as long as no money is real. */
export function TestNote() {
  return <p className="shop-test" data-shop-test="">Chế độ thử, không phải tiền thật. Đừng chuyển khoản tiền thật.</p>;
}

const places={"/bang-gia":"Bảng giá","/mua":"Đặt mua","/gio":"Mua nhiều phần","/don-hang":"Đơn hàng","/vi-xu":"Ví xu"} as const;
export type ShopPlace=keyof typeof places;
export function ShopLinks({here,only}:{here?:ShopPlace;only?:ShopPlace[]}) {
  return <nav className="shop-links" aria-label="Mua hàng">{(only??Object.keys(places) as ShopPlace[]).map(place=>
    <PublicLink key={place} href={place} aria-current={place===here?"page":undefined}
      data-minor={place!==here && (place==="/mua" || place==="/gio")?"":undefined}>{places[place]}</PublicLink>)}</nav>;
}

const nobody=()=>{};
/** data is null until an answer came, and shop is null where nothing was ever set up for sale. */
export const loadShop=async(signal:AbortSignal)=>({shop:await shopApi.products(signal)});
/** The way to the shop from a page that does without it. Says nothing until the shop has answered. */
export function ShopDoor() {
  const {data}=useLoaded(loadShop,nobody);
  if (!data?.shop) return null;
  return <ShopLinks only={isTrading(data.shop)?undefined:["/don-hang","/vi-xu"]}/>;
}

/** The same words on every page of the shop when there is nothing to buy. */
export function NothingForSale() {
  return <div className="shop-state" data-shop="off">
    <h2>Trang chưa bán gì</h2>
    <p>Hiện chưa có sản phẩm nào để mua và bạn không cần trả tiền cho phần nào trên trang này.</p>
    <PublicLink href="/">Lập lá số miễn phí</PublicLink>
  </div>;
}
export function Paused() {
  return <p className="shop-paused" data-shop="paused">Trang đang tạm dừng nhận đơn mới. Đơn cũ và những phần đã mở vẫn
    dùng được, tiền chuyển cho đơn cũ vẫn được ghi nhận.</p>;
}

/** Black on white whatever the page looks like, or a phone cannot read it. */
export function PayCode({payment}:{payment:Payment}) {
  const size=payment.qr.length+2*quiet;
  return <svg className="shop-qr" viewBox={`0 0 ${size} ${size}`} role="img" shapeRendering="crispEdges" data-pay-code=""
    aria-label={`Mã QR để chuyển khoản. Mã chứa đúng những gì ghi trong danh sách thông tin chuyển khoản: ${
      payFields(payment).map(({label,shown})=>`${label} ${shown}`).join(", ")}.`}>
    <rect width={size} height={size} fill="#fff"/>
    <path d={qrPath(payment.qr)} fill="#000"/>
  </svg>;
}

const toPick="Trong ứng dụng ngân hàng, chọn quét mã từ ảnh.";
/** A download on an iPhone goes to Files, and banking apps look in Photos. Its share sheet can put a picture there. */
const sharesPictures=(files:File[])=>/iPhone|iPad|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints>1 &&
  !!navigator.canShare?.({files});

/** The code as a picture on this telephone, for a banking app on the same one. Nothing is asked of a server. */
export function SaveCode({payment}:{payment:Payment}) {
  const [told,setTold]=useState("");
  async function save() {
    const {size,dark}=codePixels(payment.qr);
    const canvas=document.createElement("canvas");
    canvas.width=canvas.height=size;
    const pen=canvas.getContext("2d")!;
    pen.fillStyle="#fff";
    pen.fillRect(0,0,size,size);
    pen.fillStyle="#000";
    for (const box of dark) pen.fillRect(...box);
    const picture=await new Promise<Blob|null>(done=>canvas.toBlob(done,"image/png"));
    if (!picture) throw new Error("no picture");
    const name=`ma-qr-${payment.content}.png`, files=[new File([picture],name,{type:"image/png"})];
    if (sharesPictures(files)) try {
      await navigator.share({files});
      return `Nếu bạn đã chọn lưu hình ảnh thì ảnh nằm trong mục Ảnh. ${toPick}`;
    } catch (failure) {
      // Closing the sheet is an answer too. Anything else leaves the ordinary download.
      if (failure instanceof DOMException && failure.name==="AbortError") return "Chưa lưu ảnh. Bấm lại nếu bạn cần.";
    }
    const link=document.createElement("a");
    link.href=URL.createObjectURL(picture);
    link.download=name;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),60_000);
    return `Trình duyệt đang lưu ảnh mã QR. ${toPick}`;
  }
  return <>
    <button type="button" className="plain shop-outlined" data-save-code="" onClick={()=>void save().then(
      setTold,()=>setTold("Trình duyệt không lưu được ảnh. Hãy chụp màn hình mã QR, hoặc chép từng dòng dưới đây."))}>Lưu ảnh QR</button>
    <Notice text={told}/>
  </>;
}

/** Every field of the instruction with a button that copies it the way a banking app takes it. */
export function PayFields({payment}:{payment:Payment}) {
  const [told,setTold]=useState("");
  return <>
    <dl className="shop-pay-fields">{payFields(payment).map(({label,shown,copy})=><div key={label}>
      <dt>{label}</dt>
      <dd data-pay-field={copy}>{shown}</dd>
      <dd><button type="button" className="plain" aria-label={`Chép ${label.toLowerCase()}`} onClick={event=>{
        const field=event.currentTarget.closest("div")!.querySelector("[data-pay-field]")!;
        // The clipboard is missing where the page is not served over https.
        void Promise.resolve().then(()=>navigator.clipboard.writeText(copy)).then(()=>setTold(`Đã chép ${label.toLowerCase()}: ${copy}`),
          ()=>{
            getSelection()?.selectAllChildren(field);
            setTold(`Trình duyệt không cho chép. Chữ đã được bôi đen, hãy giữ vào đó để chép ${label.toLowerCase()}.`);
          });
      }}>Chép</button></dd>
    </div>)}</dl>
    <Notice text={told}/>
  </>;
}
