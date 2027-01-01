"use client";

import {useCallback,useState} from "react";
import {day,when} from "../lib/format";
import {shareApi,shareDays,shareLink,type Shared} from "../lib/shares";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,Notice,useLoaded} from "./loaded";
import {ShareView} from "./share-view";
import "./share.css";

type SessionLost=()=>void;
/** First a look at exactly what others will see, then the link. Changing a choice asks for a new look. */
export function SharePanel({profile,sessionLost}:{profile:string;sessionLost:SessionLost}) {
  const [name,setName]=useState(false);
  const [birth,setBirth]=useState(false);
  const [days,setDays]=useState<number>(7);
  const [seen,setSeen]=useState<Shared|null>(null);
  const [link,setLink]=useState("");
  const [notice,setNotice]=useState("");
  const operation=useAccountOperation(sessionLost);
  const load=useCallback(async(signal:AbortSignal)=>
    (await shareApi.list(signal)).filter(one=>one.profile_id===profile),[profile]);
  const {data:links,error,reload,refresh}=useLoaded(load,sessionLost);
  const choice={profile_id:profile,name,birth};
  const change=(apply:()=>void)=>{apply();setSeen(null);setLink("");setNotice("");};

  return <div className="share-panel" data-share-panel="">
    <h3>Chia sẻ bằng liên kết</h3>
    <p>Người có liên kết chỉ thấy 12 cung và chính tinh. Bài luận, câu hỏi và tệp PDF không bao giờ hiện ra. Từ vị trí sao,
      người rành Tử Vi vẫn có thể đoán gần đúng ngày giờ sinh.</p>
    <fieldset disabled={operation.busy}>
      <legend>Cho xem thêm</legend>
      <label><input type="checkbox" checked={name} onChange={event=>{const on=event.currentTarget.checked;change(()=>setName(on));}}/>Tên hồ sơ</label>
      <label><input type="checkbox" checked={birth} onChange={event=>{const on=event.currentTarget.checked;change(()=>setBirth(on));}}/>Ngày sinh</label>
    </fieldset>
    <label>Liên kết dùng được trong
      <select value={days} disabled={operation.busy} onChange={event=>{const next=Number(event.currentTarget.value);change(()=>setDays(next));}}>
        {shareDays.map(one=><option key={one} value={one}>{one} ngày</option>)}
      </select>
    </label>
    {!seen && <button type="button" className="plain" disabled={operation.busy}
      onClick={()=>void operation.run(signal=>shareApi.preview(choice,signal),setSeen)}>Xem trước</button>}
    {seen && <section aria-label="Bản xem trước" className="share-preview">
      <ShareView shared={seen}/>
      {!link && <button type="button" className="primary" disabled={operation.busy}
        onClick={()=>void operation.run(signal=>shareApi.create(choice,days,signal),made=>{
          setLink(shareLink(location.origin,made.token));
          setNotice(`Đã tạo liên kết, dùng được đến ${when(made.expires_at)}.`);
          refresh();
        })}>Tạo liên kết</button>}
    </section>}
    {link && <div>
      <label>Liên kết, chỉ hiện một lần<input readOnly value={link} onFocus={event=>event.currentTarget.select()}/></label>
      <button type="button" className="plain" onClick={()=>{
        navigator.clipboard.writeText(link).then(()=>setNotice("Đã chép liên kết."),()=>setNotice("Bạn hãy chọn và chép liên kết ở ô trên."));
      }}>Chép liên kết</button>
    </div>}
    <Notice text={notice}/>
    <AccountError message={operation.error}/>
    <LoadState ready={links!==null} error={error} reload={reload}/>
    {links && links.length>0 && <>
      <h4>Liên kết còn hạn</h4>
      <ul className="share-links">{links.map(one=><li key={one.id}>
        <span>Tạo {day(one.created_at)}, hết hạn {when(one.expires_at)}</span>
        <button type="button" className="plain account-danger" disabled={operation.busy}
          aria-label={`Thu hồi liên kết tạo ${when(one.created_at)}`}
          onClick={()=>void operation.run(signal=>shareApi.revoke(one.id,signal),()=>{
            setLink("");setNotice("Đã thu hồi. Liên kết không mở được nữa.");refresh();
          })}>Thu hồi</button>
      </li>)}</ul>
    </>}
  </div>;
}
