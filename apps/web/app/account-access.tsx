"use client";

import {useEffect,useRef,useState} from "react";
import {accountApi,AccountRequestError,type Account} from "../lib/accounts";
import {GoogleDoor} from "./google-link";

type Mode="login"|"register"|"verify"|"recovery"|"reset";
const labels:Record<Mode,string>={
  login:"Đăng nhập",
  register:"Đăng ký",
  verify:"Xác minh email",
  recovery:"Gửi mã khôi phục",
  reset:"Đặt mật khẩu mới",
};

const letter="Có thể mất một phút. Nếu không thấy, hãy xem mục thư rác. Mã dùng được trong 15 phút.";

/** Disabling or removing the control in use drops the focus, and a keyboard reader would start again at the top of the
 *  page. Call this before the change, and what it returns once the page has settled. */
export function keepPlace() {
  const control=document.activeElement;
  const section=control?.closest("section");
  const dropped=()=>document.activeElement===document.body;
  return ()=>{
    if (dropped() && control instanceof HTMLElement && control.isConnected) control.focus({preventScroll:true});
    const title=section?.querySelector<HTMLElement>("h2,h3");
    if (!dropped() || !title) return;
    title.tabIndex=-1;
    title.focus({preventScroll:true});
  };
}

export function useAccountOperation(sessionLost?:()=>void) {
  const active=useRef<AbortController|null>(null);
  const place=useRef<(()=>void)|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>()=>{
    active.current?.abort();
    // The answer may have replaced the whole form.
    place.current?.();
  },[]);
  useEffect(()=>{
    if (busy) return;
    place.current?.();
    place.current=null;
  },[busy]);

  async function run<T>(request:(signal:AbortSignal)=>Promise<T>,done:(value:T)=>void) {
    if (active.current) return;
    const controller=new AbortController();
    active.current=controller;
    place.current=keepPlace();
    setError("");
    setBusy(true);
    try {
      const result=await request(controller.signal);
      if (!controller.signal.aborted) done(result);
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (failure instanceof AccountRequestError) {
        if (failure.status===401 && sessionLost) sessionLost();
        else setError(failure.message);
      } else setError("Chưa thực hiện được yêu cầu. Hãy thử lại.");
    } finally {
      active.current=null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return {busy,error,run,clearError:()=>setError("")};
}

export function AccountError({message}:{message:string}) {
  const element=useRef<HTMLParagraphElement>(null);
  useEffect(()=>{
    if (message) element.current?.focus();
  },[message]);
  return message?<p role="alert" className="error" tabIndex={-1} ref={element}>{message}</p>:null;
}

/** ended: somebody was signed in on this page and did not sign out here. */
export function AccountAccess({ended,onLogin,onReset}:{
  ended:boolean;onLogin:(account:Account)=>void;onReset:()=>void;
}) {
  const [mode,setMode]=useState<Mode>("login");
  const [email,setEmail]=useState("");
  const [notice,setNotice]=useState(ended?
    "Phiên đăng nhập đã hết hạn hoặc đã được đóng ở nơi khác. Bạn hãy đăng nhập lại để tiếp tục.":"");
  const told=useRef<HTMLParagraphElement>(null);
  // Whatever held the keyboard went away with the session.
  useEffect(()=>{
    if (ended) told.current?.focus();
  },[ended]);
  const operation=useAccountOperation();
  const hasCode=mode==="verify" || mode==="reset";
  const newPassword=mode==="register" || mode==="reset";
  const hasPassword=mode!=="recovery";
  // From signing up to the code that follows, so that nobody types it twice.
  const chosen=useRef("");

  function switchMode(next:Mode,message="") {
    operation.clearError();
    setNotice(message);
    if (next!=="verify") chosen.current="";
    setMode(next);
  }

  function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=event.currentTarget;
    const fields=new FormData(form);
    const password=String(fields.get("password")??"");
    const code=String(fields.get("code")??"").trim();
    const address=email.trim();
    form.reset();
    if (mode==="login") {
      void operation.run(signal=>accountApi.login(address,password,signal),onLogin);
    } else if (mode==="register") {
      void operation.run(signal=>accountApi.register(address,password,signal),()=>{
        chosen.current=password;
        switchMode("verify",`Nếu địa chỉ này dùng được, thư có mã xác minh đang tới. ${letter}`);
      });
    } else if (mode==="verify") {
      void operation.run(signal=>accountApi.verify(address,code,password,signal),()=>
        switchMode("login","Đã xác minh email. Bạn có thể đăng nhập."));
    } else if (mode==="recovery") {
      void operation.run(signal=>accountApi.recover(address,signal),()=>
        switchMode("reset",`Nếu địa chỉ này có tài khoản, thư có mã khôi phục đang tới. ${letter}`));
    } else {
      void operation.run(signal=>accountApi.reset(address,code,password,signal),()=>{
        onReset();
        switchMode("login","Đã đổi mật khẩu và thu hồi các phiên cũ.");
      });
    }
  }

  return <section className="account-card" aria-label={labels[mode]}>
    <h2>{labels[mode]}</h2>
    <p>Trang đang chạy thử. Chỉ địa chỉ thư đã được mời mới dùng được.</p>
    {notice && <p role="status" tabIndex={-1} ref={told}>{notice}</p>}
    <form method="post" data-account-form={mode} onSubmit={submit}>
      <label>Email
        <input type="email" name="email" autoComplete="username" required maxLength={254}
          value={email} onChange={event=>setEmail(event.currentTarget.value)}/>
      </label>
      {hasCode && <label>{mode==="verify"?"Mã xác minh":"Mã khôi phục"}
        <input key={mode} name="code" autoComplete="one-time-code" spellCheck={false}
          pattern="[0-9a-f]{32}" minLength={32} maxLength={32} required/>
      </label>}
      {hasPassword && <label>{newPassword?"Mật khẩu mới":mode==="verify"?"Mật khẩu bạn đã chọn khi đăng ký":"Mật khẩu"}
        <input key={mode} name="password" type="password" defaultValue={chosen.current} required minLength={12} maxLength={128}
          autoComplete={newPassword?"new-password":"current-password"}/>
      </label>}
      {newPassword && <p>Dùng mật khẩu từ 12 đến 128 ký tự.</p>}
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>{labels[mode]}</button>
      {operation.busy && <p role="status">Đang gửi yêu cầu…</p>}
    </form>
    {mode==="login" && <GoogleDoor/>}
    <div className="account-actions" aria-label="Thao tác tài khoản" role="group">
      {mode!=="login" && <button type="button" className="plain" disabled={operation.busy}
        onClick={()=>switchMode("login")}>Về đăng nhập</button>}
      {mode==="login" && <>
        <button type="button" className="plain" disabled={operation.busy}
          onClick={()=>switchMode("register")}>Tạo tài khoản</button>
        <button type="button" className="plain" disabled={operation.busy}
          onClick={()=>switchMode("verify")}>Đã có mã xác minh</button>
        <button type="button" className="plain" disabled={operation.busy}
          onClick={()=>switchMode("recovery")}>Quên mật khẩu</button>
      </>}
      {mode==="recovery" && <button type="button" className="plain" disabled={operation.busy}
        onClick={()=>switchMode("reset")}>Đã có mã khôi phục</button>}
    </div>
  </section>;
}
