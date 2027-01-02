"use client";

import {useEffect,useRef,useState} from "react";
import {cellLunar,firstMonth,isMonth,keyStep,lastMonth,lunarText,shiftMonth,solarText,vietnamToday,weekdays,
  type CalendarDay,type Month} from "../../lib/days";
import {callTool} from "../../lib/tools";

const short=["T2","T3","T4","T5","T6","T7","CN"];

export function MonthCalendar() {
  const [today,setToday]=useState("");
  const [month,setMonth]=useState("");
  const [selected,setSelected]=useState("");
  const [loaded,setLoaded]=useState<Month|null>(null);
  const [error,setError]=useState("");
  const [tries,setTries]=useState(0);
  const grid=useRef<HTMLDivElement>(null);
  const detail=useRef<HTMLElement>(null);

  // The day is only known in the browser, so the server draws no month.
  useEffect(()=>{
    const now=vietnamToday();
    setToday(now); setMonth(now.slice(0,7)); setSelected(now);
  },[]);

  useEffect(()=>{
    if (!month) return;
    const stop=new AbortController();
    const [year,number]=month.split("-").map(Number);
    void callTool("lich-thang",{year,month:number},isMonth,stop.signal).then(reply=>{
      if (stop.signal.aborted) return;
      if (reply.ok) { setLoaded(reply.data); setError(""); }
      else setError(reply.message);
    });
    return ()=>stop.abort();
  },[month,tries]);

  function show(next:string) {
    if (next===month) return;
    setMonth(next); setError("");
    setSelected(next===today.slice(0,7)?today:next+"-01");
  }

  const ready=loaded && `${loaded.year}-${String(loaded.month).padStart(2,"0")}`===month?loaded:null;
  const days=ready?.days ?? [];
  const chosen=days.find(day=>day.date===selected) ?? days[0];

  /** On a small screen the day stands under the month, so it comes into view by itself. */
  function pick(date:string) {
    setSelected(date);
    requestAnimationFrame(()=>detail.current?.scrollIntoView({block:"nearest"}));
  }

  function move(event:React.KeyboardEvent,index:number) {
    const next=keyStep(event.key,index,days.length);
    if (next===null) return;
    event.preventDefault();
    setSelected(days[next]?.date ?? selected);
    grid.current?.querySelectorAll("button")[next]?.focus();
  }

  const [year,number]=(month||"0-0").split("-").map(Number);
  return <>
    <div className="lich-bar">
      <h2 aria-live="polite">{month?`Tháng ${number} năm ${year}`:"Đang mở lịch…"}</h2>
      <div>
        <button type="button" disabled={!month || month<=firstMonth} onClick={()=>show(shiftMonth(month,-1))} aria-label="Tháng trước">‹</button>
        <button type="button" disabled={!today} onClick={()=>{show(today.slice(0,7)); setSelected(today);}}>Hôm nay</button>
        <button type="button" disabled={!month || month>=lastMonth} onClick={()=>show(shiftMonth(month,1))} aria-label="Tháng sau">›</button>
        <label><span className="sr">Chọn tháng</span><input type="month" min={firstMonth} max={lastMonth} value={month}
          onChange={event=>{const value=event.target.value; if (value>=firstMonth && value<=lastMonth) show(value);}}/></label>
      </div>
    </div>
    {error && <p className="tool-note" role="alert">{error} <button type="button" onClick={()=>{setError(""); setTries(tries+1);}}>Thử lại</button></p>}
    {!ready && !error && month && <p role="status">Đang tải…</p>}
    {ready && <div className="lich-layout"><div className="lich-month">
      <div className="lich-grid" aria-hidden="true">{short.map(name=><span key={name} className="lich-head">{name}</span>)}</div>
      <div className="lich-grid" ref={grid} role="group" aria-label={`Các ngày của tháng ${number}. Dùng phím mũi tên để chuyển ngày.`}>
        {days.map((day,index)=><button key={day.date} type="button" className="lich-day"
          style={index===0?{gridColumnStart:day.thu+1}:undefined}
          tabIndex={day.date===chosen?.date?0:-1} aria-pressed={day.date===chosen?.date}
          aria-current={day.date===today?"date":undefined} aria-label={spoken(day)}
          onClick={()=>pick(day.date)} onKeyDown={event=>move(event,index)}>
          <strong>{index+1}</strong>
          <span>{cellLunar(day.lunar)}</span>
          <span className="lich-marks" aria-hidden="true">{day.ngay_dao.hoang_dao?<i className="lich-good">●</i>:<i>○</i>}
            {day.ngay_ky.length>0 && <i className="lich-taboo">!</i>}
            {day.tiet_khi && <i className="lich-term">◆</i>}</span>
        </button>)}
      </div>
      </div>{chosen && <DayDetail day={chosen} today={chosen.date===today} place={detail}/>}
      <div className="lich-more">
      <ul className="lich-legend">
        <li>Số lớn là ngày dương, số nhỏ là ngày âm (n: tháng nhuận)</li>
        <li><i className="lich-good">●</i> Ngày hoàng đạo</li>
        <li><i>○</i> Ngày hắc đạo</li>
        <li><i className="lich-taboo">!</i> Ngày kiêng theo dân gian</li>
        <li><i className="lich-term">◆</i> Bắt đầu một tiết khí</li>
      </ul>
      <Marks days={days} pick={pick}/>
    </div></div>}
  </>;
}

const spoken=(day:CalendarDay)=>[
  `${weekdays[day.thu]} ${solarText(day.date)}`,`âm lịch ${lunarText(day.lunar)}`,
  day.ngay_dao.hoang_dao?"hoàng đạo":"hắc đạo",...day.ngay_ky,day.tiet_khi?`tiết ${day.tiet_khi}`:"",
].filter(Boolean).join(", ");

/** The days of the month people look for first. */
function Marks({days,pick}:{days:CalendarDay[];pick:(date:string)=>void}) {
  const found=days.flatMap(day=>[
    ...(day.lunar.day===1?[[day,`Mùng một tháng ${day.lunar.month}${day.lunar.leap?" nhuận":""}`] as const]:[]),
    ...(day.lunar.day===15?[[day,"Rằm"] as const]:[]),
    ...(day.tiet_khi?[[day,`Tiết ${day.tiet_khi}`] as const]:[]),
  ]);
  return <><h3>Các mốc trong tháng</h3>
    <ul className="lich-stops">{found.map(([day,name])=><li key={day.date+name}><button type="button" onClick={()=>pick(day.date)}>
      <b>{day.date.slice(8)}/{day.date.slice(5,7)}</b>{name}</button></li>)}</ul></>;
}

function DayDetail({day,today,place}:{day:CalendarDay;today:boolean;place:React.Ref<HTMLElement>}) {
  const good=day.ngay_dao.hoang_dao;
  return <section className="lich-detail" ref={place} aria-live="polite" aria-label="Chi tiết ngày đang chọn">
    <div className="lich-big">
      <p>{weekdays[day.thu]}{today && " · Hôm nay"}</p>
      <strong>{Number(day.date.slice(8))}</strong>
      <p>Âm lịch <b>{lunarText(day.lunar)}</b></p>
      <p>Ngày {day.can_chi.ngay}</p>
    </div>
    <h2 className="sr">{weekdays[day.thu]}, {solarText(day.date)}</h2>
    <p className="lich-tags"><span className="tool-tag" data-tone={good?undefined:"bad"}>{good?"Hoàng đạo":"Hắc đạo"} {day.ngay_dao.ten}</span>
      {day.ngay_ky.map(name=><span key={name} className="tool-tag" data-tone="bad">{name}</span>)}
      {day.tiet_khi && <span className="tool-tag">Bắt đầu tiết {day.tiet_khi}</span>}</p>
    <h3>Giờ hoàng đạo</h3>
    <ul className="lich-hours">{day.gio_hoang_dao.map(hour=><li key={hour.chi}><b>{hour.chi}</b>{hour.khung}</li>)}</ul>
    <dl>
      <dt>Tháng, năm</dt><dd>{day.can_chi.thang}, {day.can_chi.nam}</dd>
      <dt>Ngũ hành của ngày</dt><dd>{day.nap_am}</dd>
      <dt>Trực</dt><dd>{day.truc}</dd>
      <dt>Sao (28 tú)</dt><dd>{day.tu.ten} ({day.tu.loai})</dd>
      {!day.ngay_ky.length && <><dt>Ngày kiêng</dt><dd>Không rơi vào Tam nương, Nguyệt kỵ, Dương công</dd></>}
    </dl>
  </section>;
}
