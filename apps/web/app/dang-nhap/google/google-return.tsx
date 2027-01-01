"use client";

import {useEffect,useRef,useState} from "react";
import {accountApi,AccountRequestError,type Account} from "../../../lib/accounts";
import {AccountError,useAccountOperation} from "../../account-access";
import {PublicLink} from "../../public-shell";
import "../../account.css";

type Back={code:string;state:string};
type Step={at:"going"}|{at:"working"}|{at:"cancelled"}|{at:"failed";message:string}|{at:"link";back:Back;account:Account}|
  {at:"done";account:Account;linked:boolean};

/** The page that leads to Google and the page Google leads back to. It stands in a tab of its own, so whatever was typed
 *  before is still there, whether the visitor signs in or turns back. */
export function GoogleReturn() {
  const [step,setStep]=useState<Step>({at:"working"});
  const began=useRef(false);
  const title=useRef<HTMLHeadingElement>(null);
  const operation=useAccountOperation(()=>setStep({at:"failed",message:"Phiên đăng nhập đã hết hạn. Bạn hãy đăng nhập lại rồi liên kết."}));

  function tell() {
    if (typeof BroadcastChannel==="undefined") return;
    const channel=new BroadcastChannel("tuvi-account-session");
    channel.postMessage("changed");
    channel.close();
  }
  const fail=(failure:unknown)=>setStep({at:"failed",message:failure instanceof AccountRequestError?failure.message:
    "Máy chủ chưa trả lời được. Hãy thử lại sau ít phút."});

  async function go() {
    setStep({at:"going"});
    try {
      location.assign((await accountApi.google()).url);
    } catch (failure) {
      fail(failure);
    }
  }

  useEffect(()=>{
    // A code is good for one try, and React may run this twice.
    if (began.current) return;
    began.current=true;
    const asked=new URLSearchParams(location.search);
    const code=asked.get("code"), state=asked.get("state"), refused=asked.has("error");
    if (location.search) history.replaceState(null,"",location.pathname);
    void (async()=>{
      if (refused) return setStep({at:"cancelled"});
      if (!code || !state) return go();
      try {
        const account=await accountApi.me();
        if (account) return setStep({at:"link",back:{code,state},account});
        setStep({at:"done",account:await accountApi.googleFinish(code,state,null),linked:false});
        tell();
      } catch (failure) {
        fail(failure);
      }
    })();
  },[]);
  useEffect(()=>{
    // The back button may bring this page from memory, still saying that it is on its way.
    const back=(event:PageTransitionEvent)=>{if (event.persisted) setStep(now=>now.at==="going"?{at:"cancelled"}:now);};
    addEventListener("pageshow",back);
    return ()=>removeEventListener("pageshow",back);
  },[]);
  useEffect(()=>{
    if (step.at!=="going" && step.at!=="working") title.current?.focus();
  },[step]);

  if (step.at==="going" || step.at==="working") return <p role="status">{step.at==="going"?"Đang mở trang của Google…":"Đang kiểm tra với Google…"}</p>;
  return <section className="account-card" aria-labelledby="google-title" data-google={step.at}>
    {step.at==="cancelled" && <>
      <h2 id="google-title" tabIndex={-1} ref={title}>Bạn đã dừng lại ở Google</h2>
      <p>Chưa có gì thay đổi. Những gì bạn đang làm vẫn còn nguyên ở trang trước, hãy đóng trang này để quay về.</p>
    </>}
    {step.at==="failed" && <>
      <h2 id="google-title" tabIndex={-1} ref={title}>Chưa đăng nhập được</h2>
      <p role="alert" className="error">{step.message}</p>
    </>}
    {step.at==="done" && <>
      <h2 id="google-title" tabIndex={-1} ref={title}>{step.linked?"Đã liên kết Google":"Đã đăng nhập"}</h2>
      <p>{step.linked?"Từ nay bạn vào tài khoản":"Bạn đang dùng tài khoản"} {step.account.email}{step.linked && " được bằng Google hoặc bằng mật khẩu"}.
        Hãy đóng trang này để về trang trước, hoặc <a href="/ho-so">mở Hồ sơ</a>.</p>
      {!step.linked && <p className="account-small">Xuất hoặc xóa hồ sơ cần mật khẩu. Nếu chưa có, bạn đăng xuất rồi chọn “Quên mật khẩu” để đặt, sau đó liên kết lại Google trong Hồ sơ.</p>}
    </>}
    {step.at==="link" && <>
      <h2 id="google-title" tabIndex={-1} ref={title}>Liên kết Google với {step.account.email}</h2>
      <p>Sau khi liên kết, ai vào được tài khoản Google vừa chọn cũng vào được tài khoản này.</p>
      <form method="post" data-google-link="" onSubmit={event=>{
        event.preventDefault();
        const {code,state}=step.back;
        const password=String(new FormData(event.currentTarget).get("password")??"");
        event.currentTarget.reset();
        void operation.run(signal=>accountApi.googleFinish(code,state,password,signal),account=>setStep({at:"done",account,linked:true}));
      }}>
        <label>Nhập lại mật khẩu để đồng ý<input type="password" name="password" autoComplete="current-password" required minLength={12} maxLength={128}/></label>
        <button className="primary" type="submit" disabled={operation.busy}>Liên kết</button>
        {operation.busy && <p role="status">Đang liên kết…</p>}
        <AccountError message={operation.error}/>
      </form>
      <h3>Hoặc vào bằng chính tài khoản Google đó</h3>
      <p>Trình duyệt này đang mở sẵn tài khoản {step.account.email}. Bạn đăng xuất khỏi tài khoản đó, rồi chọn lại tài khoản Google.</p>
      <div className="account-actions"><button type="button" className="plain" data-google-switch="" disabled={operation.busy} onClick={()=>
        void operation.run(signal=>accountApi.logout(signal),()=>{
          tell();
          void go();
        })}>Đăng xuất và vào bằng Google</button></div>
    </>}
    {(step.at==="cancelled" || step.at==="failed") && <div className="account-actions">
      <button type="button" className="primary" onClick={()=>void go()}>Thử lại với Google</button>
      <PublicLink href="/ho-so">Đăng nhập bằng mật khẩu</PublicLink>
    </div>}
  </section>;
}
