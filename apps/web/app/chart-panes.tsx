"use client";

import {useEffect,useRef,useState} from "react";
import {isBatTu,type BatTu} from "../lib/bat-tu";
import {vietnamToday} from "../lib/days";
import {isLuck,type Luck} from "../lib/luck";
import type {SubjectId} from "../lib/readings";
import {callSavedTool,callTool,type ToolReply} from "../lib/tools";
import {BatTuResult} from "./bat-tu/bat-tu-result";
import {goTo} from "./chart-overview";
import type {Draft} from "./profile-chat";
import {LuckTables,type MonthPick} from "./van-han/luck-result";
import {YearView} from "./year-reading";
import "./tools.css";
import "./bat-tu/bat-tu.css";

/** How a chart asks for more about the same birth. A saved chart names itself; a chart of this visit sends what was typed for it. */
export type Source={saved:string;sessionLost:()=>void;ask:(draft:Draft)=>void}|{birth:Record<string,unknown>};
type Tool="van-han"|"bat-tu";

function request<T>(source:Source,tool:Tool,body:Record<string,unknown>,guard:(value:unknown)=>value is T,signal:AbortSignal):Promise<ToolReply<T>> {
  if ("saved" in source) return callSavedTool(source.saved,tool,body,guard,signal);
  const {local,...asked}=body;
  const birth=local?{...source.birth,time:{kind:"exact",local}}:source.birth;
  return callTool(tool,{...birth,...asked},guard,signal);
}

/** Only the newest question may answer, so quick changes of the year never mix. */
function useTool<T>(source:Source,tool:Tool,guard:(value:unknown)=>value is T,first:Record<string,unknown>) {
  const [found,setFound]=useState<T|null>(null);
  const [issue,setIssue]=useState<{message:string;field:string}|null>(null);
  const [busy,setBusy]=useState(true);
  const turn=useRef<AbortController|null>(null);
  async function run(body:Record<string,unknown>) {
    turn.current?.abort();
    const mine=turn.current=new AbortController();
    setBusy(true); setIssue(null);
    const reply=await request(source,tool,body,guard,mine.signal);
    if (mine.signal.aborted) return;
    setBusy(false);
    if (reply.ok) setFound(reply.data);
    else if (reply.ended && "saved" in source) source.sessionLost();
    else setIssue(reply);
  }
  const begin=useRef(()=>run(first));
  useEffect(()=>{
    void begin.current();
    return ()=>turn.current?.abort();
  },[]);
  return {found,issue,busy,run};
}

export function YearPick({year,min,max,go,busy}:{year:number;min:number;max:number;go:(year:number)=>void;busy?:boolean}) {
  return <div className="year-pick">
    <button type="button" aria-label="Năm trước" disabled={year<=min} onClick={()=>go(year-1)}><span aria-hidden="true">‹</span></button>
    <label><span className="sr">Năm xem</span><select value={year} onChange={event=>go(Number(event.currentTarget.value))}>
      {Array.from({length:max-min+1},(_,i)=><option key={i}>{min+i}</option>)}</select></label>
    <button type="button" aria-label="Năm sau" disabled={year>=max} onClick={()=>go(year+1)}><span aria-hidden="true">›</span></button>
    <p role="status" className={busy?undefined:"sr"}>{busy?"Đang tính…":`Đang xem năm ${year}`}</p>
  </div>;
}

/** The year of a saved chart, with its tables of years, months and days. */
export function SavedYear({source,range}:{source:Extract<Source,{saved:string}>;range:{min:number;max:number}}) {
  const now=Math.min(range.max,Math.max(range.min,Number(vietnamToday().slice(0,4))));
  const [year,setYear]=useState(now);
  const [month,setMonth]=useState<MonthPick|null>(null);
  const {found,issue,busy,run}=useTool<Luck>(source,"van-han",isLuck,{year:now});
  const go=(next:number,pick:MonthPick|null=null)=>{
    setYear(next); setMonth(pick);
    void run({year:next,...(pick?{month:pick}:{})});
  };
  return <section className="tool year-pane" aria-labelledby="year-title">
    <div className="year-heading"><h2 id="year-title" tabIndex={-1}>Năm của bạn</h2>
      <YearPick year={year} min={range.min} max={range.max} go={next=>go(next)} busy={busy}/></div>
    {issue && <div><p role="alert">{issue.message}</p><button type="button" className="plain" onClick={()=>go(year)}>Thử lại</button></div>}
    {found && <>
      <YearView key={found.year} reading={found.reading} canChi={found.can_chi} age={found.age} go={go}
        ask={(palace,name)=>source.ask({text:`Năm ${found.year}, cung ${name} của tôi nên lưu ý điều gì?`,about:palace as SubjectId})}/>
      <details className="year-tables"><summary>Bảng đại vận, từng năm, từng tháng và từng ngày</summary>
        <LuckTables found={found} chosen={month} go={part=>go(part.year??found.year,part.month??null)}/></details>
    </>}
  </section>;
}

/** Bát Tự of the same birth, so nobody types it twice. The minute is asked for only when the hour is not enough. */
export function PillarsPane({source}:{source:Source}) {
  const now=Number(vietnamToday().slice(0,4));
  const [year,setYear]=useState(now);
  const [local,setLocal]=useState("");
  const {found,issue,busy,run}=useTool<BatTu>(source,"bat-tu",isBatTu,{target_year:now});
  const needsMinute=issue?.field==="time" || issue?.field==="local";
  const go=(next:number)=>{setYear(next); void run({target_year:next,...(local?{local}:{})});};
  // The form that asked for the minute goes away with its answer, so the keyboard goes to what it brought.
  const waited=useRef(false);
  useEffect(()=>{
    if (!found || !waited.current) return;
    waited.current=false;
    goTo("pillars-title");
  },[found]);
  const born=found?Number(found.birth.solar.slice(0,4)):year;
  return <section className="tool year-pane" aria-labelledby="pillars-title">
    <div className="year-heading"><h2 id="pillars-title" tabIndex={-1}>Bát Tự của bạn</h2>
      {found && <YearPick year={year} min={Math.max(1900,born)} max={Math.min(2100,born+119)} go={go} busy={busy}/>}</div>
    {!found && !issue && <p role="status">Đang lập bốn trụ…</p>}
    {issue && <div><p role="alert">{issue.message}</p>
      {needsMinute?<form className="tool-form" onSubmit={event=>{event.preventDefault(); waited.current=true; go(year);}}>
        <label>Giờ phút sinh<input type="time" required value={local} onChange={event=>setLocal(event.currentTarget.value)}/></label>
        <button type="submit" className="primary">Lập bốn trụ</button></form>:
        <button type="button" className="plain" onClick={()=>go(year)}>Thử lại</button>}</div>}
    {found && <BatTuResult data={found} inside/>}
    <p>Cùng ngày giờ sinh, xem theo cách khác: tám chữ và năm hành. Bát Tự và Tử Vi là hai cách độc lập, trang không trộn kết quả của nhau.</p>
  </section>;
}
