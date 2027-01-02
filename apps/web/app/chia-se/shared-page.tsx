"use client";

import {useEffect,useState} from "react";
import {AccountRequestError} from "../../lib/accounts";
import {when} from "../../lib/format";
import {readToken,shareApi,type OpenShare} from "../../lib/shares";
import {PageHead} from "../page-head";
import {PublicLink} from "../public-shell";
import {ShareView} from "../share-view";
import "../share.css";
import "../tools.css";

type State={kind:"loading"|"closed"|"lost"}|{kind:"open";shared:OpenShare};
export function SharedPage() {
  const [state,setState]=useState<State>({kind:"loading"});
  const [turn,setTurn]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    const read=()=>{
      const token=readToken(location.hash);
      if (!token) return setState({kind:"closed"});
      shareApi.open(token,controller.signal).then(shared=>setState({kind:"open",shared}),error=>{
        if (controller.signal.aborted) return;
        setState({kind:error instanceof AccountRequestError && error.status===404?"closed":"lost"});
      });
    };
    read();
    // The owner may take the link back while it is being read, so coming back to the page asks again.
    const back=()=>{if (document.visibilityState==="visible") read();};
    document.addEventListener("visibilitychange",back);
    window.addEventListener("hashchange",read);
    return ()=>{
      controller.abort();
      document.removeEventListener("visibilitychange",back);
      window.removeEventListener("hashchange",read);
    };
  },[turn]);

  return <section className="tool">
    <PageHead icon="board" title="Lá số được chia sẻ">Một người đã chọn vài phần trong lá số của họ để bạn xem.</PageHead>
    {state.kind==="loading" && <p role="status">Đang mở…</p>}
    {state.kind==="closed" && <p role="status" data-share-closed="">Liên kết này không còn dùng được. Bạn hãy hỏi người đã gửi để lấy liên kết mới.</p>}
    {state.kind==="lost" && <><p role="alert">Chưa kết nối được máy chủ.</p>
      <button type="button" className="plain" onClick={()=>{setState({kind:"loading"});setTurn(turn+1);}}>Thử lại</button></>}
    {state.kind==="open" && <>
      <ShareView shared={state.shared}/>
      <p className="tool-note">Bản rút gọn do chủ lá số chọn chia sẻ, mở được đến {when(state.shared.expires_at)}. Lá số chưa được đối chứng.</p>
    </>}
    <p><PublicLink href="/#birth" className="primary">Lập lá số của bạn</PublicLink></p>
  </section>;
}
