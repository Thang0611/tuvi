"use client";

import {useCallback,useState} from "react";
import {atWork,circleApi,contexts,noHiring,readInvite,roleNames} from "../../lib/circles";
import {when} from "../../lib/format";
import {AccountError,useAccountOperation} from "../account-access";
import {AccountPanel} from "../account-panel";
import {profileText,SeatScope,useProfiles} from "../circle-parts";
import {LoadState,useLoaded,useMounted} from "../loaded";
import {PublicLink} from "../public-shell";
import "../so-sanh/compare.css";

type SessionLost=()=>void;
export function InvitePage() {
  // The part after # is known to the browser alone.
  return useMounted()?<Invited/>:<p role="status">Đang mở…</p>;
}

function Invited() {
  const [token]=useState(()=>readInvite(location.hash));
  if (!token) return <p role="status">Liên kết mời không đầy đủ. Bạn hãy hỏi người đã gửi để lấy liên kết mới.</p>;
  return <>
    <p>Đăng nhập để xem lời mời. Bạn chưa đồng ý gì cho đến khi bấm nút nhận.</p>
    <AccountPanel>{sessionLost=><Answer token={token} sessionLost={sessionLost}/>}</AccountPanel>
  </>;
}

function Answer({token,sessionLost}:{token:string;sessionLost:SessionLost}) {
  const load=useCallback((signal:AbortSignal)=>circleApi.look(token,signal),[token]);
  const {data:invitation,error,reload}=useLoaded(load,sessionLost);
  const {data:profiles,error:missing,reload:again}=useProfiles(sessionLost);
  const [profile,setProfile]=useState("");
  const [agreed,setAgreed]=useState(false);
  const [answer,setAnswer]=useState<"accepted"|"declined"|null>(null);
  const operation=useAccountOperation(sessionLost);

  if (answer) return <section className="account-card" aria-label="Đã trả lời">
    <p role="status">{answer==="accepted"?"Bạn đã nhận lời mời.":"Bạn đã từ chối. Không ai được xem lá số của bạn."}</p>
    {answer==="accepted" && <p><a href="/so-sanh">Xem các vòng của bạn</a></p>}
  </section>;

  return <section className="account-card compare" aria-label="Lời mời">
    <h2>Lời mời</h2>
    <LoadState ready={invitation!==null} error={error} reload={reload}/>
    {invitation && !error && <>
      <p>Bối cảnh: <strong>{contexts[invitation.context]}</strong>. Vai của bạn: <strong>{roleNames[invitation.role]}</strong>.</p>
      {invitation.label && <p>Người mời ghi cho chỗ này: {invitation.label}</p>}
      <p>Hạn trả lời: {when(invitation.expires_at)}.</p>
      {atWork(invitation.context) && <p className="compare-note">{noHiring}</p>}
      <h3>Nếu bạn nhận</h3>
      <SeatScope/>
      <LoadState ready={profiles!==null} error={missing} reload={again}/>
      {profiles && (profiles.length===0?
        <p>Bạn chưa lưu lá số nào. Hãy <PublicLink href="/">lập lá số</PublicLink> và lưu lại, rồi mở lại liên kết mời.</p>:
        <form method="post" className="compare-form" onSubmit={event=>{
          event.preventDefault();
          void operation.run(signal=>circleApi.accept(token,profile,invitation.notice_version,signal),
            ()=>setAnswer("accepted"));
        }}>
          <label>Lá số của chính bạn
            <select required value={profile} onChange={event=>setProfile(event.currentTarget.value)}>
              <option value="">Chọn hồ sơ</option>
              {profiles.map(one=><option key={one.id} value={one.id}>{profileText(one)}</option>)}
            </select>
          </label>
          <label className="compare-check"><input type="checkbox" required checked={agreed}
            onChange={event=>setAgreed(event.currentTarget.checked)}/>
            Đây là lá số của tôi, hoặc tôi được phép dùng nó, và tôi đồng ý cho vòng này xem như trên.</label>
          <button type="submit" className="primary" disabled={operation.busy}>Nhận lời mời</button>
        </form>)}
      <button type="button" className="plain account-danger" disabled={operation.busy}
        onClick={()=>void operation.run(signal=>circleApi.decline(token,signal),()=>setAnswer("declined"))}>Từ chối</button>
      <AccountError message={operation.error}/>
    </>}
  </section>;
}
