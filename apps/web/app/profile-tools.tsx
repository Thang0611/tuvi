"use client";

import {useEffect,useRef,useState} from "react";
import {addDays,lunarText,solarText,vietnamToday,weekdays} from "../lib/days";
import {dayQuestion,isPersonalDay,seatText,type PersonalDay} from "../lib/luck";
import type {SubjectId} from "../lib/readings";
import {callSavedTool} from "../lib/tools";
import type {Draft} from "./profile-chat";
import "./tools.css";

/** Any day on this chart. The server reads the birth, so nothing is typed twice (FR-38, FR-49). The year and Bát Tự have parts of their own. */
export function ProfileTools({profile,sessionLost,ask}:{profile:string;sessionLost:()=>void;ask:(draft:Draft)=>void}) {
  const [found,setFound]=useState<PersonalDay|null>(null);
  const [issue,setIssue]=useState<{message:string;field:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const [on,setOn]=useState(()=>vietnamToday());
  const turn=useRef<AbortController|null>(null);
  const title=useRef<HTMLHeadingElement>(null), alert=useRef<HTMLParagraphElement>(null);
  useEffect(()=>()=>turn.current?.abort(),[]);

  // Only the newest question may answer, so a quick change never shows the day before.
  async function look(date:string,focus=true) {
    setOn(date);
    turn.current?.abort();
    const mine=turn.current=new AbortController();
    setBusy(true); setIssue(null);
    const reply=await callSavedTool(profile,"ngay-ca-nhan",{on:date},isPersonalDay,mine.signal);
    if (mine.signal.aborted) return;
    setBusy(false);
    if (reply.ok) {
      setFound(reply.data);
      if (focus) requestAnimationFrame(()=>title.current?.focus());
    } else if (reply.ended) sessionLost();
    else {
      setFound(null); setIssue(reply);
      requestAnimationFrame(()=>alert.current?.focus());
    }
  }

  return <section className="tool profile-tools" aria-labelledby="tools-title" data-profile-tools="">
    <h2 id="tools-title" tabIndex={-1}>Một ngày của bạn</h2>
    <p>Xem một ngày rơi vào cung nào của lá số này, và lịch dân gian nói gì về ngày ấy. Miễn phí, không dùng AI.</p>
    <form method="post" className="tool-form" onSubmit={event=>{event.preventDefault(); void look(on);}}>
      <label>Ngày muốn xem<input type="date" required min="1900-02-01" max="2100-12-31" value={on} aria-invalid={issue?.field==="on"||undefined}
        onChange={event=>setOn(event.currentTarget.value)}/></label>
      <button type="submit" className="primary" disabled={busy}>Xem ngày</button>
    </form>
    {issue && <p role="alert" tabIndex={-1} ref={alert}>{issue.message}</p>}
    <p role="status">{busy?"Đang tính…":""}</p>
    {found && <DayResult found={found} title={title} go={step=>void look(addDays(found.on,step),false)}
      ask={()=>ask({text:dayQuestion(found),about:found.day.id as SubjectId})}/>}
  </section>;
}

function DayResult({found,title,go,ask}:{found:PersonalDay;title:React.Ref<HTMLHeadingElement>;go:(step:number)=>void;ask:()=>void}) {
  const {info}=found;
  return <div data-day={found.on}>
    <h3 tabIndex={-1} ref={title}>{weekdays[info.thu]}, {solarText(found.on)} · {lunarText(info.lunar)} âm lịch</h3>
    <div className="profile-tools-kinds"><button type="button" className="plain" onClick={()=>go(-1)}>Ngày trước</button>
      <button type="button" className="plain" onClick={()=>go(1)}>Ngày sau</button></div>
    <ul>
      <li><strong>Cung của ngày:</strong> {seatText(found.day)}</li>
      <li><strong>Cung của tháng âm:</strong> {seatText(found.month)}</li>
      <li><strong>Hạn năm (tiểu hạn):</strong> {seatText(found.year)}</li>
      <li><strong>Đại vận {found.major.start_age}–{found.major.end_age} tuổi:</strong> {seatText(found.major.palace)}</li>
      <li><strong>Ngày {info.can_chi.ngay}</strong> với tuổi {found.born}: {found.relation}</li>
      <li><strong>Ngày {info.ngay_dao.hoang_dao?"hoàng đạo":"hắc đạo"}</strong> ({info.ngay_dao.ten}), trực {info.truc}, sao {info.tu.ten}
        {info.ngay_ky.length>0 && `. Dân gian kiêng: ${info.ngay_ky.join(", ")}`}</li>
      <li><strong>Giờ hoàng đạo:</strong> {info.gio_hoang_dao.map(one=>`${one.chi} (${one.khung})`).join(", ")}</li>
    </ul>
    <button type="button" className="plain" data-ask-day="" onClick={ask}>Hỏi thêm về cung {found.day.name}</button>
    <p className="tool-note">Quy tắc chưa được chuyên gia đối chứng, chỉ để tham khảo. Trang nêu cung và sao, không chấm điểm ngày tốt xấu.</p>
    {found.warnings.map(item=><p key={item} className="tool-note">{item}</p>)}
  </div>;
}
