"use client";

import {useCallback,useState} from "react";
import {number,when} from "../lib/admin";
import {salesApi,startsAt,voucherState,xuText} from "../lib/sales";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,Notice,useLoaded,type Guarded} from "./loaded";

const word=(form:HTMLFormElement,name:string)=>String(new FormData(form).get(name)??"").trim();

/** Codes that give xu. Nothing here is sold, so no money moves. */
export function Vouchers({manages,sessionLost,guarded}:{manages:boolean;sessionLost:()=>void;guarded:Guarded}) {
  const load=useCallback((signal:AbortSignal)=>guarded(salesApi.vouchers(signal)),[guarded]);
  const {data:items,setData,error,reload}=useLoaded(load,sessionLost);
  const [told,setTold]=useState({times:0,text:""});
  const [closing,setClosing]=useState("");
  const operation=useAccountOperation(sessionLost);
  const done=(next:NonNullable<typeof items>,text:string)=>{
    setData(next);
    setClosing("");
    setTold({times:told.times+1,text});
  };
  return <section className="account-card" aria-label="Mã tặng xu" data-sales-vouchers={items?.length}>
    <h2>Mã tặng xu</h2>
    <p>Khách nhập mã ở trang Ví xu để nhận xu. Mỗi tài khoản dùng một mã một lần.</p>
    <Notice text={told.text}/>
    <LoadState ready={items!==null} error={error} reload={reload}/>
    {items && !items.length && <p>Chưa có mã nào.</p>}
    <ul className="admin-list">{items?.map(item=><li key={item.id} data-voucher={item.code}>
      <div><strong>{item.code}, {xuText(item.xu)}</strong>
        <p>{item.campaign}. {voucherState(item)}. Đã dùng {number(item.used)} trong {number(item.uses)} lượt. Hạn {when(item.ends_at)}.</p>
        {closing===item.id && <form method="post" onSubmit={event=>{
          event.preventDefault();
          const reason=word(event.currentTarget,"reason");
          void operation.run(signal=>guarded(salesApi.closeVoucher(item.id,reason,signal)),next=>done(next,`Đã đóng mã ${item.code}.`));
        }}>
          <label>Lý do đóng<input name="reason" required maxLength={500} pattern=".*\S.*" autoComplete="off"/></label>
          <AccountError message={operation.error}/>
          <button className="primary" type="submit" disabled={operation.busy}>Đóng mã {item.code}</button>
        </form>}</div>
      {manages && !item.closed_at && closing!==item.id && <button className="plain" type="button" aria-label={`Đóng mã ${item.code}`}
        onClick={()=>{
          operation.clearError();
          setClosing(item.id);
        }}>Đóng mã</button>}
    </li>)}</ul>
    {manages && <details data-sales-voucher-form=""><summary>Tạo mã mới</summary>
      <form method="post" key={told.times} onSubmit={event=>{
        event.preventDefault();
        const form=event.currentTarget,end=startsAt(word(form,"day"));
        if (!end.at) return;
        const draft={code:word(form,"code"),campaign:word(form,"campaign"),xu:Number(word(form,"xu")),uses:Number(word(form,"uses")),
          ends_at:end.at};
        setClosing("");
        void operation.run(signal=>guarded(salesApi.makeVoucher(draft,word(form,"reason"),signal)),next=>
          done(next,"Đã tạo mã, dùng được ngay."));
      }}>
        <label>Mã, 6 đến 20 chữ cái không dấu và chữ số<input name="code" required pattern="[A-Za-z0-9 ]{6,20}" maxLength={20}
          autoComplete="off" spellCheck={false}/></label>
        <label>Tên đợt tặng<input name="campaign" required maxLength={60} pattern=".*\S.*" autoComplete="off"/></label>
        <label>Số xu mỗi lượt<input name="xu" type="number" required min={1} max={1000} step={1}/></label>
        <label>Số lượt<input name="uses" type="number" required min={1} max={10000} step={1}/></label>
        <label>Hết hạn lúc, theo giờ Việt Nam<input name="day" type="datetime-local" required onChange={event=>{
          const field=event.currentTarget;
          field.setCustomValidity(startsAt(field.value).problem??"");
        }}/></label>
        <label>Lý do<input name="reason" required maxLength={500} pattern=".*\S.*" autoComplete="off"/></label>
        {!closing && <AccountError message={operation.error}/>}
        <p>Mã đã tạo không sửa được, chỉ đóng được. Xu đã tặng vẫn ở trong ví khách.</p>
        <button className="primary" type="submit" disabled={operation.busy}>Tạo mã</button>
      </form>
    </details>}
  </section>;
}
