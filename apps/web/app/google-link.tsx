"use client";

import {useCallback,useEffect,useState} from "react";
import {accountApi} from "../lib/accounts";
import {AccountError,useAccountOperation} from "./account-access";
import {onReturn,useLoaded} from "./loaded";

const page="/dang-nhap/google";

/** A way in for who is not signed in. Nothing shows where there is no Google. */
export function GoogleDoor() {
  const [ready,setReady]=useState(false);
  useEffect(()=>{
    const away=new AbortController();
    void accountApi.googleReady(away.signal).then(found=>{
      if (!away.signal.aborted) setReady(found);
    });
    return ()=>away.abort();
  },[]);
  return ready && <p><a href={page} target="_blank" data-google-door="">Đăng nhập bằng Google (mở trang mới)</a></p>;
}

/** Whether Google opens this account, and the way to change it. */
export function GoogleLink({sessionLost}:{sessionLost:()=>void}) {
  const load=useCallback(async(signal:AbortSignal)=>
    await accountApi.googleReady(signal)?accountApi.googleLinked(signal):{linked:null},[]);
  const {data,setData}=useLoaded<{linked:boolean|null}>(load,sessionLost,onReturn);
  const [asking,setAsking]=useState(false);
  const operation=useAccountOperation(sessionLost);
  if (!data || data.linked===null) return null;
  return <section className="account-card" aria-label="Đăng nhập bằng Google" data-google-linked={data.linked}>
    <h2>Đăng nhập bằng Google</h2>
    {data.linked?<>
      <p>Đã liên kết. Bạn vào được bằng Google hoặc bằng mật khẩu.</p>
      {!asking?<div className="account-actions"><button type="button" className="plain account-danger" onClick={()=>setAsking(true)}>Bỏ liên kết</button></div>:
        <form method="post" onSubmit={event=>{
          event.preventDefault();
          const password=String(new FormData(event.currentTarget).get("password")??"");
          event.currentTarget.reset();
          void operation.run(signal=>accountApi.googleUnlink(password,signal),next=>{setData(next);setAsking(false);});
        }}>
          <p>Sau đó bạn chỉ vào được bằng mật khẩu. Nếu chưa có mật khẩu, hãy đăng xuất rồi chọn “Quên mật khẩu” để đặt trước.</p>
          <label>Nhập lại mật khẩu<input type="password" name="password" autoComplete="current-password" required minLength={12} maxLength={128}/></label>
          <div className="account-actions"><button className="primary" type="submit" disabled={operation.busy}>Bỏ liên kết</button>
            <button type="button" className="plain" disabled={operation.busy} onClick={()=>{setAsking(false);operation.clearError();}}>Thôi</button></div>
          <AccountError message={operation.error}/>
        </form>}
    </>:<p>Chưa liên kết. <a href={page} target="_blank">Liên kết với tài khoản Google (mở trang mới)</a></p>}
  </section>;
}
