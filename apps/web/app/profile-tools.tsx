"use client";

import {useEffect,useRef,useState} from "react";
import {isBatTu,type BatTu} from "../lib/bat-tu";
import {addDays,lunarText,solarText,vietnamToday,weekdays} from "../lib/days";
import type {Guard} from "../lib/guards";
import {dayQuestion,isLuck,isPersonalDay,seatText,type Luck,type PersonalDay} from "../lib/luck";
import type {SubjectId} from "../lib/readings";
import {callSavedTool} from "../lib/tools";
import {BatTuResult} from "./bat-tu/bat-tu-result";
import type {Draft} from "./profile-chat";
import {LuckResult,type MonthPick} from "./van-han/luck-result";
import "./tools.css";
import "./bat-tu/bat-tu.css";

type Found={kind:"ngay-ca-nhan";data:PersonalDay}|{kind:"van-han";data:Luck;month:MonthPick|null}|{kind:"bat-tu";data:BatTu};
type Kind=Found["kind"];
const names:Record<Kind,string>={"ngay-ca-nhan":"Xem theo ngày","van-han":"Vận hạn","bat-tu":"Bát Tự"};

/** The public tools on this chart. The server reads the birth, so nothing is typed twice (FR-38, FR-49). */
export function ProfileTools({profile,sessionLost,ask}:{profile:string;sessionLost:()=>void;ask:(draft:Draft)=>void}) {
  const [kind,setKind]=useState<Kind>("ngay-ca-nhan");
  const [found,setFound]=useState<Found|null>(null);
  const [issue,setIssue]=useState<{message:string;field:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const [on,setOn]=useState(()=>vietnamToday());
  const [year,setYear]=useState(()=>vietnamToday().slice(0,4));
  const [local,setLocal]=useState("");
  const turn=useRef<AbortController|null>(null);
  const title=useRef<HTMLHeadingElement>(null), alert=useRef<HTMLParagraphElement>(null);
  useEffect(()=>()=>turn.current?.abort(),[]);

  // Only the newest question may answer, so a quick change never shows the day before.
  async function run<T>(tool:Kind,body:object,guard:Guard<T>,keep:(data:T)=>Found,focus=true) {
    turn.current?.abort();
    const mine=turn.current=new AbortController();
    setBusy(true); setIssue(null);
    const reply=await callSavedTool(profile,tool,body,guard,mine.signal);
    if (mine.signal.aborted) return;
    setBusy(false);
    if (reply.ok) {
      setFound(keep(reply.data));
      if (focus) requestAnimationFrame(()=>title.current?.focus());
    } else if (reply.ended) sessionLost();
    else {
      setFound(null); setIssue(reply);
      requestAnimationFrame(()=>alert.current?.focus());
    }
  }
  const day=(date:string,focus=true)=>{
    setOn(date);
    void run("ngay-ca-nhan",{on:date},isPersonalDay,data=>({kind:"ngay-ca-nhan",data}),focus);
  };
  const luck=(year:number,month:MonthPick|null,focus=true)=>{
    setYear(String(year));
    void run("van-han",{year,...(month?{month}:{})},isLuck,data=>({kind:"van-han",data,month}),focus);
  };
  const pillars=()=>void run("bat-tu",{target_year:Number(year),...(local?{local}:{})},isBatTu,data=>({kind:"bat-tu",data}));
  const choose=(next:Kind)=>{turn.current?.abort(); setBusy(false); setKind(next); setFound(null); setIssue(null);};

  return <section className="tool profile-tools" aria-labelledby="tools-title" data-profile-tools={kind}>
    <h2 id="tools-title" tabIndex={-1}>Ngày, vận hạn và Bát Tự</h2>
    <p>Tính từ ngày giờ sinh đã lưu của lá số này, không cần nhập lại. Miễn phí, không dùng AI.</p>
    <div className="profile-tools-kinds" role="group" aria-label="Chọn công cụ">
      {(Object.keys(names) as Kind[]).map(one=><button key={one} type="button" className="plain" aria-pressed={one===kind}
        onClick={()=>choose(one)}>{names[one]}</button>)}
    </div>
    <form method="post" className="tool-form" onSubmit={event=>{
      event.preventDefault();
      if (kind==="ngay-ca-nhan") day(on);
      else if (kind==="van-han") luck(Number(year),null);
      else pillars();
    }}>
      {kind==="ngay-ca-nhan"?
        <label>Ngày muốn xem<input type="date" required min="1900-02-01" max="2100-12-31" value={on} aria-invalid={issue?.field==="on"||undefined}
          onChange={event=>setOn(event.currentTarget.value)}/></label>:
        <label>Năm muốn xem<input type="number" inputMode="numeric" required min={1900} max={2100} value={year}
          aria-invalid={issue?.field==="year"||issue?.field==="target_year"||undefined} onChange={event=>setYear(event.currentTarget.value)}/></label>}
      {kind==="bat-tu" && (local || issue?.field==="time" || issue?.field==="local") && <label>Giờ phút sinh
        <input type="time" value={local} aria-invalid={issue?.field==="time"||issue?.field==="local"||undefined} onChange={event=>setLocal(event.currentTarget.value)}/></label>}
      <button type="submit" className="primary" disabled={busy}>{kind==="bat-tu"?"Lập bốn trụ":"Xem"}</button>
    </form>
    {issue && <p role="alert" tabIndex={-1} ref={alert}>{issue.message}</p>}
    <p role="status">{busy?"Đang tính…":""}</p>
    {found?.kind==="ngay-ca-nhan" && <DayResult found={found.data} title={title} go={step=>day(addDays(found.data.on,step),false)}
      ask={()=>ask({text:dayQuestion(found.data),about:found.data.day.id as SubjectId})}/>}
    {found?.kind==="van-han" && <LuckResult found={found.data} chosen={found.month} title={title}
      go={part=>luck(part.year??found.data.year,part.month??null,false)}/>}
    {found?.kind==="bat-tu" && <div><h3 tabIndex={-1} ref={title}>Bốn trụ của lá số này</h3><BatTuResult data={found.data}/></div>}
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
