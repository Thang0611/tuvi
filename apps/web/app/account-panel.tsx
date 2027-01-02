"use client";

import {Icon} from "./symbols";
import {birthForm} from "../lib/places";
import {useCallback,useEffect,useLayoutEffect,useRef,useState} from "react";
import {accountApi,AccountRequestError,accountsEnabled,type Account} from "../lib/accounts";
import type {SubjectId} from "../lib/readings";
import {AccountAccess,AccountError} from "./account-access";
import {AccountConsents,AccountLibrary,DraftClaim} from "./account-profiles";
import "./account.css";

type Session="checking"|"signed-in"|"signed-out"|"unavailable"|"signing-out"|"sign-out-failed"|"insecure";
/** about: the palace somebody was reading. */
type Draft={previewId:string;suggestedName:string;about?:SubjectId|null};

export function AccountPanel({draft,children}:{draft?:Draft;children?:(sessionLost:()=>void)=>React.ReactNode}) {
  const [session,setSession]=useState<Session>("checking");
  // The private area of this account stays while the session is checked, out of sight. Coming back from another tab
  // closes nothing that was open and loses nothing that was typed.
  const [account,setAccount]=useState<Account|null>(null);
  /** Somebody was signed in here and has not signed out here. Without an account, the session ended by itself or elsewhere. */
  const [entered,setEntered]=useState(false);
  const check=useRef<AbortController|null>(null);
  const signingOut=useRef<AbortController|null>(null);
  const signOutRequired=useRef(false);
  const channel=useRef<BroadcastChannel|null>(null);
  const privateArea=useRef<HTMLDivElement>(null);
  const left=useRef<{focus:Element|null;top:number}|null>(null);

  const hidePrivate=useCallback(()=>{
    const area=privateArea.current;
    if (!area || area.hidden) return;
    const focus=document.activeElement;
    left.current={focus:area.contains(focus)?focus:null,top:window.scrollY};
    area.hidden=true;
  },[]);

  const settle=useCallback((user:Account|null)=>{
    setAccount(user);
    if (user) setEntered(true);
    setSession(user?"signed-in":"signed-out");
  },[]);

  const refresh=useCallback(async()=>{
    if (signOutRequired.current) return;
    check.current?.abort();
    if (location.protocol!=="https:") {
      setSession("insecure");
      return;
    }
    const controller=new AbortController();
    check.current=controller;
    hidePrivate();
    setSession("checking");
    try {
      const user=await accountApi.me(controller.signal);
      if (!controller.signal.aborted) settle(user);
    } catch {
      if (!controller.signal.aborted) setSession("unavailable");
    }
  },[hidePrivate,settle]);

  useEffect(()=>{
    if (typeof BroadcastChannel!=="undefined") {
      channel.current=new BroadcastChannel("tuvi-account-session");
      channel.current.onmessage=()=>void refresh();
    }
    void refresh();
    const show=()=>void refresh();
    function visibility() {
      if (document.hidden) {
        hidePrivate();
        check.current?.abort();
      } else show();
    }
    window.addEventListener("pageshow",show);
    window.addEventListener("pagehide",hidePrivate);
    document.addEventListener("visibilitychange",visibility);
    return ()=>{
      check.current?.abort();
      signingOut.current?.abort();
      channel.current?.close();
      window.removeEventListener("pageshow",show);
      window.removeEventListener("pagehide",hidePrivate);
      document.removeEventListener("visibilitychange",visibility);
    };
  },[refresh,hidePrivate]);

  useLayoutEffect(()=>{
    const area=privateArea.current;
    if (session!=="signed-in" || !area) return;
    area.hidden=false;
    const {focus,top}=left.current??{};
    left.current=null;
    if (top!==undefined) window.scrollTo({top,behavior:"instant"});
    // Out of sight nothing keeps the focus.
    if (document.activeElement===document.body && focus instanceof HTMLElement) focus.focus({preventScroll:true});
  },[session,account]);

  const sessionLost=useCallback(()=>{
    check.current?.abort();
    settle(null);
  },[settle]);

  function signedIn(user:Account) {
    check.current?.abort();
    settle(user);
    channel.current?.postMessage("changed");
  }

  async function logout() {
    if (signingOut.current) return;
    const controller=new AbortController();
    signingOut.current=controller;
    signOutRequired.current=true;
    // The next person at this telephone starts at their own list.
    if (!children && !draft && location.search) history.replaceState(null,"",location.pathname);
    check.current?.abort();
    setAccount(null);
    setEntered(false);
    setSession("signing-out");
    try {
      await accountApi.logout(controller.signal);
      if (!controller.signal.aborted) {
        signOutRequired.current=false;
        settle(null);
        channel.current?.postMessage("changed");
      }
    } catch (failure) {
      if (!controller.signal.aborted) {
        if (failure instanceof AccountRequestError && failure.status===401) {
          signOutRequired.current=false;
          settle(null);
          channel.current?.postMessage("changed");
        } else setSession("sign-out-failed");
      }
    } finally {
      signingOut.current=null;
    }
  }

  return <div className="account-panel" data-account-panel="">
    {session==="checking" && <p role="status">Đang kiểm tra phiên đăng nhập…</p>}
    {session==="signing-out" && <p role="status">Đang thu hồi phiên đăng nhập…</p>}
    {session==="sign-out-failed" && <>
      <AccountError message="Chưa xác nhận được việc thu hồi phiên. Hãy thử đăng xuất lại."/>
      <button type="button" className="plain" onClick={()=>void logout()}>Thử đăng xuất lại</button>
    </>}
    {session==="insecure" && <p>Mở trang qua HTTPS để sử dụng tài khoản thử.</p>}
    {session==="unavailable" && <>
      <AccountError message="Chưa kiểm tra được phiên. Hãy thử lại."/>
      <button className="plain" type="button" onClick={()=>void refresh()}>Kiểm tra lại phiên</button>
    </>}
    {session==="signed-out" && <div className="account-door">
      <AccountAccess ended={entered} onLogin={signedIn} onReset={()=>channel.current?.postMessage("changed")}/>
      <Kept/>
    </div>}
    {account && <div key={account.id} ref={privateArea} data-account-private="">
      <div className="account-actions account-session">
        <p><span className="wide-only">Đang đăng nhập với </span>{account.email}</p>
        <button className="plain" type="button" onClick={()=>void logout()}>Đăng xuất</button>
      </div>
      {children?children(sessionLost):<AccountConsents sessionLost={sessionLost} quiet={draft!==undefined}>{agreement=>draft?
        agreement.consents && <DraftClaim {...draft} canSave={agreement.consents.choices.profile_storage}
          agreed={agreement.refresh} sessionLost={sessionLost}/>:
        <AccountLibrary sessionLost={sessionLost} agreement={agreement}/>}</AccountConsents>}
    </div>}
  </div>;
}

/** What an account is for, beside the way in. Reading a chart needs none. */
function Kept() {
  return <section className="account-why" aria-label="Tài khoản để làm gì">
    <h2>Có tài khoản thì được gì?</h2>
    <ul>
      <li><Icon name="board"/><span><b>Giữ lá số</b> của bạn và người thân, mở lại không phải nhập.</span></li>
      <li><Icon name="page"/><span><b>Đọc bài luận</b> cho từng cung, viết theo đúng lá số đó.</span></li>
      <li><Icon name="chat"/><span><b>Hỏi tiếp</b> về điều bạn đang phân vân.</span></li>
      <li><Icon name="shield"/><span><b>Ngày sinh được mã hóa.</b> Bạn xóa lá số lúc nào cũng được.</span></li>
    </ul>
    <p>Chỉ muốn xem thử? <a href={birthForm}>Lập lá số miễn phí</a>, không cần đăng nhập.</p>
  </section>;
}

export function ClaimAccess({previewId,suggestedName,about}:Draft) {
  const [open,setOpen]=useState(false);
  if (!accountsEnabled) return null;
  return <section className="account-inline">
    <div className="account-actions">
      <button className={open?"plain":"primary"} type="button" aria-expanded={open} id="claim-access" data-account-claim-access=""
        onClick={()=>setOpen(!open)}>{open?"Đóng phần lưu lá số":"Lưu lá số"}</button>
      {!open && <p>Lưu vào tài khoản để đọc bài luận, hỏi đáp và mở lại bất cứ lúc nào.</p>}
    </div>
    {open && <AccountPanel draft={{previewId,suggestedName,about}}/>}
  </section>;
}
