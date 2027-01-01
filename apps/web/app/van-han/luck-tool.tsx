"use client";

import {useEffect,useRef,useState} from "react";
import {birthBody,emptyBirth,plainDate,type Sent} from "../../lib/birth";
import {isLuck,monthName,seatText,type Luck} from "../../lib/luck";
import {callTool} from "../../lib/tools";
import {BirthFields} from "../birth-fields";
import "../tools.css";

type Ask={birth:Sent;year:number;month:{month:number;leap:boolean}|null};

export function LuckTool() {
  const [birth,setBirth]=useState(emptyBirth);
  const [year,setYear]=useState(()=>String(new Date().getFullYear()));
  const [asked,setAsked]=useState<Ask|null>(null);
  const [found,setFound]=useState<Luck|null>(null);
  const [issue,setIssue]=useState<{message:string;field:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const title=useRef<HTMLHeadingElement>(null), alert=useRef<HTMLParagraphElement>(null);
  const turn=useRef<AbortController|null>(null);
  useEffect(()=>()=>turn.current?.abort(),[]);

  // Only the newest question may answer, so quick changes of the year never mix.
  async function ask(next:Ask,focus:boolean) {
    turn.current?.abort();
    const mine=turn.current=new AbortController();
    setBusy(true); setIssue(null);
    const reply=await callTool("van-han",{...birthBody(next.birth),year:next.year,...(next.month?{month:next.month}:{})},isLuck,mine.signal);
    if (mine.signal.aborted) return;
    setBusy(false);
    if (reply.ok) {
      setFound(reply.data); setAsked(next); setYear(String(next.year));
      if (focus) requestAnimationFrame(()=>title.current?.focus());
    } else {
      setIssue(reply);
      requestAnimationFrame(()=>alert.current?.focus());
    }
  }
  const go=(part:Partial<Ask>)=>asked && void ask({...asked,month:null,...part},false);
  const chosen=asked?.month;

  return <article className="tool">
    <h1>Vận hạn theo năm và tháng</h1>
    <p>Nhập ngày giờ sinh để xem mười năm đại vận, từng năm, từng tháng âm và từng ngày rơi vào cung nào của lá số. Trang không lưu ngày sinh.</p>
    <form method="post" className="tool-form" onSubmit={event=>{event.preventDefault(); void ask({birth,year:Number(year),month:null},true);}}>
      <BirthFields value={birth} change={setBirth} wrong={issue?.field}/>
      <label>Năm muốn xem<input type="number" inputMode="numeric" required min={1900} max={2100} value={year} aria-invalid={issue?.field==="year"||undefined}
        onChange={event=>setYear(event.currentTarget.value)}/></label>
      <button type="submit" className="primary" disabled={busy}>Xem vận hạn</button>
    </form>
    {issue && <p role="alert" tabIndex={-1} ref={alert}>{issue.message}</p>}
    <p role="status">{busy?"Đang tính…":""}</p>
    {found && <div data-luck={found.year}>
      <h2 tabIndex={-1} ref={title}>Năm {found.year} ({found.can_chi}), {found.age} tuổi</h2>
      <ul>
        <li><strong>Đại vận:</strong> {found.major.start_age}–{found.major.end_age} tuổi, cung {seatText(found.major.palace)}</li>
        <li><strong>Hạn năm (tiểu hạn):</strong> cung {seatText(found.minor)}</li>
      </ul>
      <p className="tool-note">{found.birth.polarity}, {found.birth.cuc}. Quy tắc chưa được chuyên gia đối chứng, chỉ để tham khảo. Trang nêu cung và sao, không chấm điểm năm tốt xấu.</p>

      <h2>Các đại vận</h2>
      <div className="tool-scroll"><table><thead><tr><th scope="col">Tuổi</th><th scope="col">Năm</th><th scope="col">Cung</th><th scope="col">Chính tinh</th></tr></thead>
        <tbody>{found.decades.map(item=><tr key={item.start_age} data-now={item.now||undefined}>
          <th scope="row">{item.start_age}–{item.end_age} {item.now && <span className="tool-tag">đang xem</span>}</th>
          <td>{item.start_year<=2100 && asked && item.start_age>0
            ?<button type="button" className="tool-link" onClick={()=>go({year:item.start_year})}>{item.start_year}–{item.end_year}</button>
            :`${item.start_year}–${item.end_year}`}</td>
          <td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>)}</tbody></table></div>

      <h2>Từng năm trong đại vận này</h2>
      <div className="tool-scroll"><table><thead><tr><th scope="col">Năm</th><th scope="col">Tuổi</th><th scope="col">Cung hạn năm</th><th scope="col">Chính tinh</th></tr></thead>
        <tbody>{found.years.map(item=><tr key={item.year} data-now={item.year===found.year||undefined}>
          <th scope="row"><button type="button" className="tool-link" aria-pressed={item.year===found.year} onClick={()=>go({year:item.year})}>{item.year}</button> {item.can_chi}</th>
          <td>{item.age}</td><td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>)}</tbody></table></div>

      <h2>Các tháng âm của năm {found.year}</h2>
      <p>Bấm vào một tháng để xem từng ngày.</p>
      <div className="tool-scroll"><table><thead><tr><th scope="col">Tháng</th><th scope="col">Từ ngày đến ngày</th><th scope="col">Cung</th><th scope="col">Chính tinh</th></tr></thead>
        <tbody>{found.months.map(item=>{
          const on=chosen?.month===item.month && chosen.leap===item.leap;
          return <tr key={item.month+(item.leap?"n":"")} data-now={on||undefined}>
            <th scope="row"><button type="button" className="tool-link" aria-pressed={on} onClick={()=>go({month:{month:item.month,leap:item.leap}})}>{monthName(item)}</button></th>
            <td>{plainDate(item.from)} – {plainDate(item.to)}</td><td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>;})}</tbody></table></div>

      {found.days.length>0 && chosen && <><h2>Từng ngày của {monthName(chosen).toLowerCase()}</h2>
        <div className="tool-scroll"><table><thead><tr><th scope="col">Ngày âm</th><th scope="col">Ngày dương</th><th scope="col">Can Chi</th><th scope="col">Cung</th></tr></thead>
          <tbody>{found.days.map(item=><tr key={item.day}><th scope="row">{item.day}</th><td>{plainDate(item.date)}</td><td>{item.can_chi}</td>
            <td>{item.palace.name} ({item.palace.branch})</td></tr>)}</tbody></table></div></>}
      {found.warnings.map(item=><p key={item} className="tool-note">{item}</p>)}
    </div>}
  </article>;
}
