"use client";

import {useCallback,useState} from "react";
import {atWork,circleApi,contexts,inviteLink,mostSeats,noHiring,roleNames,roles,statusNames,
  type Context,type Made,type NewSeat} from "../../lib/circles";
import {day,when} from "../../lib/format";
import {AccountError,useAccountOperation} from "../account-access";
import {AccountPanel} from "../account-panel";
import {profileText,SeatScope,useProfiles} from "../circle-parts";
import {LoadState,Notice,onReturn,useLoaded} from "../loaded";
import {CircleView} from "./circle-view";
import "./compare.css";

type SessionLost=()=>void;
export function ComparePage() {
  return <AccountPanel>{sessionLost=><Circles sessionLost={sessionLost}/>}</AccountPanel>;
}

function Circles({sessionLost}:{sessionLost:SessionLost}) {
  const {data:items,error,reload,refresh}=useLoaded(circleApi.list,sessionLost,onReturn);
  const [open,setOpen]=useState("");
  const [made,setMade]=useState<Made|null>(null);

  return <div className="compare">
    <section className="account-card" aria-label="Vòng của bạn">
      <h2>Vòng của bạn</h2>
      <p>Một vòng có 2 đến 5 người. Chỉ khi mọi người đã đồng ý thì mới xem được phần đối chiếu.</p>
      <LoadState ready={items!==null} error={error} reload={reload}/>
      {items && (items.length===0?<p>Bạn chưa có vòng nào.</p>:
        <ul className="compare-list">{items.map(item=><li key={item.id}>
          <div><strong>{contexts[item.context]}</strong>, {item.size} người, {item.mine?"bạn tạo":"bạn được mời"} ngày {day(item.created_at)}
            <p>{statusNames[item.status]}</p></div>
          <button type="button" className="plain" aria-expanded={open===item.id}
            aria-label={`${open===item.id?"Đóng":"Xem"} vòng ${contexts[item.context]} tạo lúc ${when(item.created_at)}`}
            onClick={()=>setOpen(open===item.id?"":item.id)}>{open===item.id?"Đóng":"Xem"}</button>
        </li>)}</ul>)}
    </section>
    {made && made.invitations.length>0 && <Invitations made={made}/>}
    {open && <CircleView key={open} id={open} sessionLost={sessionLost} changed={refresh}
      removed={()=>{setOpen("");setMade(null);refresh();}}/>}
    <CreateCircle sessionLost={sessionLost} created={value=>{setMade(value);setOpen(value.id);refresh();}}/>
  </div>;
}

/** The links are shown once. The server keeps only a mark of each. */
function Invitations({made}:{made:Made}) {
  const [notice,setNotice]=useState("");
  return <section className="account-card" aria-label="Liên kết mời">
    <h2>Liên kết mời</h2>
    <p>Gửi mỗi liên kết cho đúng một người. Liên kết chỉ hiện lần này, dùng được một lần, trong 7 ngày.</p>
    {made.invitations.map(one=>{
      const link=inviteLink(location.origin,one.token);
      return <div key={one.token}>
        <label>Liên kết cho chỗ {one.seat}<input readOnly value={link} onFocus={event=>event.currentTarget.select()}/></label>
        <button type="button" className="plain" onClick={()=>{
          navigator.clipboard.writeText(link).then(()=>setNotice(`Đã chép liên kết cho chỗ ${one.seat}.`),
            ()=>setNotice("Bạn hãy chọn và chép liên kết ở ô trên."));
        }}>Chép liên kết chỗ {one.seat}</button>
      </div>;
    })}
    <Notice text={notice}/>
  </section>;
}

type Draft={key:number;invite:boolean;role:string;profile:string;label:string};
const draft=(key:number,context:Context,invite:boolean):Draft=>
  ({key,invite,role:roles[context][key===1 && context==="quan_ly"?1:0]!,profile:"",label:""});
const start=(context:Context)=>[draft(0,context,false),draft(1,context,true)];

function CreateCircle({sessionLost,created}:{sessionLost:SessionLost;created:(made:Made)=>void}) {
  const {data:profiles,error,reload}=useProfiles(sessionLost);
  const [context,setContext]=useState<Context>("tinh_yeu");
  const [seats,setSeats]=useState<Draft[]>(()=>start("tinh_yeu"));
  const [permitted,setPermitted]=useState(false);
  const operation=useAccountOperation(sessionLost);
  const change=useCallback((key:number,next:Partial<Draft>)=>
    setSeats(all=>all.map(one=>one.key===key?{...one,...next}:one)),[]);

  function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const asked:NewSeat[]=seats.map(one=>one.invite?{role:one.role,label:one.label.trim()}:
      {role:one.role,profile_id:one.profile});
    void operation.run(signal=>circleApi.create(context,asked,permitted,signal),made=>{
      setSeats(start(context));
      setPermitted(false);
      created(made);
    });
  }

  return <section className="account-card" aria-label="Tạo vòng mới">
    <h2>Tạo vòng mới</h2>
    <LoadState ready={profiles!==null} error={error} reload={reload}/>
    {profiles && <form method="post" className="compare-form" onSubmit={submit}>
      <label>Bối cảnh
        <select value={context} disabled={operation.busy} onChange={event=>{
          const next=event.currentTarget.value as Context;
          setContext(next);
          setSeats(all=>all.slice(0,mostSeats(next)).map(one=>({...one,role:draft(one.key===1?1:0,next,false).role})));
        }}>
          {Object.entries(contexts).map(([code,name])=><option key={code} value={code}>{name}</option>)}
        </select>
      </label>
      {atWork(context) && <p className="compare-note">{noHiring}</p>}
      {seats.map((one,index)=><fieldset key={one.key} disabled={operation.busy}>
        <legend>Chỗ {index+1}</legend>
        <label>Ai ngồi chỗ này
          <select value={one.invite?"invite":"own"} onChange={event=>change(one.key,{invite:event.currentTarget.value==="invite"})}>
            <option value="own">Một hồ sơ trong thư viện của tôi</option>
            <option value="invite">Mời người khác qua liên kết</option>
          </select>
        </label>
        {one.invite?<label>Ghi chú để bạn nhận ra chỗ này
          <input required maxLength={30} value={one.label} onChange={event=>change(one.key,{label:event.currentTarget.value})}/>
        </label>:<label>Hồ sơ
          <select required value={one.profile} onChange={event=>change(one.key,{profile:event.currentTarget.value})}>
            <option value="">Chọn hồ sơ</option>
            {profiles.map(profile=><option key={profile.id} value={profile.id}>{profileText(profile)}</option>)}
          </select>
        </label>}
        {roles[context].length>1 && <label>Vai
          <select value={one.role} onChange={event=>change(one.key,{role:event.currentTarget.value})}>
            {roles[context].map(role=><option key={role} value={role}>{roleNames[role]}</option>)}
          </select>
        </label>}
        {seats.length>2 && <button type="button" className="plain"
          onClick={()=>setSeats(all=>all.filter(other=>other.key!==one.key))}>Bỏ chỗ {index+1}</button>}
      </fieldset>)}
      {seats.length<mostSeats(context) && <button type="button" className="plain" disabled={operation.busy}
        onClick={()=>setSeats(all=>[...all,draft(Math.max(...all.map(one=>one.key))+1,context,true)])}>Thêm một chỗ</button>}
      <details>
        <summary>Những gì người khác trong vòng sẽ thấy</summary>
        <SeatScope/>
      </details>
      <label className="compare-check"><input type="checkbox" required checked={permitted}
        onChange={event=>setPermitted(event.currentTarget.checked)}/>
        Tôi được từng người có hồ sơ tôi chọn cho phép dùng lá số của họ.</label>
      <button type="submit" className="primary" disabled={operation.busy}>Tạo vòng</button>
      {operation.busy && <p role="status">Đang tạo vòng…</p>}
      <AccountError message={operation.error}/>
    </form>}
  </section>;
}
