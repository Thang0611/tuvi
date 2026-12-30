"use client";

import {useCallback,useEffect,useLayoutEffect,useRef,useState} from "react";
import {accountApi,AccountRequestError,accountsEnabled,type Account} from "../lib/accounts";
import {AccountAccess,AccountError} from "./account-access";
import {AccountConsents,AccountLibrary,DraftClaim} from "./account-profiles";
import "./account.css";

type Session=Account|null|"checking"|"unavailable"|"signing-out"|"sign-out-failed"|"insecure";
type Draft={previewId:string;suggestedName:string};

export function AccountPanel({draft,children}:{draft?:Draft;children?:(sessionLost:()=>void)=>React.ReactNode}) {
  const keepsWork=children!==undefined;
  const [session,setSession]=useState<Session>("checking");
  const check=useRef<AbortController|null>(null);
  const signingOut=useRef<AbortController|null>(null);
  const signOutRequired=useRef(false);
  const channel=useRef<BroadcastChannel|null>(null);
  const privateArea=useRef<HTMLDivElement>(null);

  const hidePrivate=useCallback(()=>{
    if (privateArea.current) privateArea.current.hidden=true;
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
    if (privateArea.current) {
      hidePrivate();
      // The staff area keeps its unsaved draft while the session is checked out of sight.
      if (!keepsWork) setSession("checking");
    }
    try {
      const user=await accountApi.me(controller.signal);
      if (!controller.signal.aborted) setSession(user);
    } catch {
      if (!controller.signal.aborted) setSession("unavailable");
    }
  },[hidePrivate,keepsWork]);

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
    if (privateArea.current && session && typeof session==="object") privateArea.current.hidden=false;
  },[session]);

  const sessionLost=useCallback(()=>{
    check.current?.abort();
    hidePrivate();
    setSession(null);
  },[hidePrivate]);

  function signedIn(user:Account) {
    check.current?.abort();
    setSession(user);
    channel.current?.postMessage("changed");
  }

  async function logout() {
    if (signingOut.current) return;
    const controller=new AbortController();
    signingOut.current=controller;
    signOutRequired.current=true;
    check.current?.abort();
    hidePrivate();
    setSession("signing-out");
    try {
      await accountApi.logout(controller.signal);
      if (!controller.signal.aborted) {
        signOutRequired.current=false;
        setSession(null);
        channel.current?.postMessage("changed");
      }
    } catch (failure) {
      if (!controller.signal.aborted) {
        if (failure instanceof AccountRequestError && failure.status===401) {
          signOutRequired.current=false;
          setSession(null);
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
    {session===null && <AccountAccess onLogin={signedIn}
      onReset={()=>channel.current?.postMessage("changed")}/>}
    {session && typeof session==="object" && <div key={session.id} ref={privateArea}
      data-account-private="">
      <div className="account-actions account-session">
        <p>Đang đăng nhập với {session.email}</p>
        <button className="plain" type="button" onClick={()=>void logout()}>Đăng xuất</button>
      </div>
      {children?children(sessionLost):<>
        <AccountConsents sessionLost={sessionLost}>{draft && (consents=>
          <DraftClaim {...draft} canSave={consents.choices.profile_storage} sessionLost={sessionLost}/>)}</AccountConsents>
        {!draft && <AccountLibrary sessionLost={sessionLost}/>}
      </>}
    </div>}
  </div>;
}

export function ClaimAccess({previewId,suggestedName}:Draft) {
  const [open,setOpen]=useState(false);
  if (!accountsEnabled) return null;
  return <section className="account-inline">
    <button className="plain" type="button" aria-expanded={open} data-account-claim-access=""
      onClick={()=>setOpen(!open)}>{open?"Đóng phần lưu hồ sơ":"Lưu hồ sơ này"}</button>
    {open && <AccountPanel draft={{previewId,suggestedName}}/>}
  </section>;
}
