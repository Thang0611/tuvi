"use client";

import {useEffect,useRef,useState} from "react";
import {birthBody,emptyBirth,type Sent} from "../../lib/birth";
import {isLuck,type Luck} from "../../lib/luck";
import {callTool} from "../../lib/tools";
import {BirthFields} from "../birth-fields";
import {LuckResult,type MonthPick} from "./luck-result";
import "../tools.css";

type Ask={birth:Sent;year:number;month:MonthPick|null};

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
    {found && asked && <LuckResult found={found} chosen={asked.month} title={title} go={part=>void ask({...asked,month:null,...part},false)}/>}
  </article>;
}
