"use client";

import {useEffect,useRef,useState} from "react";
import {addDays,choose,compareBody,hours,isCompared,isFound,lunarText,searchBody,solarText,sumText,
  vietnamToday,weekdays,works,type Compared,type Criteria,type Found,type Judged,type Work} from "../../lib/days";
import {callTool} from "../../lib/tools";

const firstDays=6;
const empty:Criteria={viec:"cuoi_hoi",from:"",to:"",year:"",hour:"",clear:false};

export function DayChooser() {
  const [form,setForm]=useState<Criteria>(empty);
  // What the results on screen were asked with, so that a comparison uses the same conditions.
  const [asked,setAsked]=useState<Criteria|null>(null);
  const [found,setFound]=useState<Found|null>(null);
  const [chosen,setChosen]=useState<string[]>([]);
  const [compared,setCompared]=useState<Compared|null>(null);
  const [error,setError]=useState({message:"",field:""});
  const [busy,setBusy]=useState(false);
  const [all,setAll]=useState(false);
  const running=useRef<AbortController|null>(null);

  useEffect(()=>{
    const today=vietnamToday();
    const first={...empty,from:today,to:addDays(today,29)};
    setForm(first);
    // The next thirty days for the first work stand there at once, so the page shows what it does.
    const stop=running.current=new AbortController();
    void callTool("tim-ngay",searchBody(first),isFound,stop.signal).then(reply=>{
      if (stop.signal.aborted || !reply.ok) return;
      setAsked(first); setFound(reply.data);
    });
    return ()=>running.current?.abort();
  },[]);

  const set=(patch:Partial<Criteria>)=>setForm(old=>({...old,...patch}));
  const wrong=(field:string)=>error.field===field?true:undefined;

  function start() {
    running.current?.abort();
    const next=new AbortController();
    running.current=next;
    setBusy(true); setAll(false); setError({message:"",field:""});
    return next.signal;
  }

  async function search(event:React.FormEvent) {
    event.preventDefault();
    const signal=start(), criteria=form;
    const reply=await callTool("tim-ngay",searchBody(criteria),isFound,signal);
    if (signal.aborted) return;
    setBusy(false); setCompared(null);
    if (!reply.ok) { setError(reply); return; }
    setAsked(criteria); setFound(reply.data); setChosen([]);
  }

  async function compare() {
    if (!asked) return;
    const signal=start();
    const reply=await callTool("so-ngay",compareBody(asked,[...chosen].sort()),isCompared,signal);
    if (signal.aborted) return;
    setBusy(false); setAll(all);
    if (reply.ok) setCompared(reply.data); else setError(reply);
  }

  function toggle(date:string) { setChosen(old=>choose(old,date)); setCompared(null); }

  const card=(day:Judged)=><li key={day.date}>
    <Verdict day={day} short/>
    <label className="chon-pick"><input type="checkbox" checked={chosen.includes(day.date)}
      disabled={chosen.length>=3 && !chosen.includes(day.date)} onChange={()=>toggle(day.date)}/> So sánh ngày {solarText(day.date)}</label>
  </li>;

  return <>
    <form className="tool-form" onSubmit={search} noValidate>
      <label>Việc cần làm<select value={form.viec} aria-invalid={wrong("viec")} onChange={e=>set({viec:e.target.value as Work})}>
        {Object.entries(works).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select></label>
      <label>Từ ngày<input type="date" min="1900-02-01" max="2100-12-31" value={form.from} aria-invalid={wrong("from")}
        onChange={e=>set({from:e.target.value})}/></label>
      <label>Đến ngày<input type="date" min="1900-02-01" max="2100-12-31" value={form.to} aria-invalid={wrong("to")}
        onChange={e=>set({to:e.target.value})}/></label>
      <label>Năm sinh âm (tùy chọn)<input inputMode="numeric" autoComplete="off" maxLength={4} value={form.year}
        aria-invalid={wrong("nam_sinh_am")} aria-describedby="chon-year" placeholder="YYYY" onChange={e=>set({year:e.target.value.replace(/\D/g,"")})}/></label>
      <label>Giờ định làm (tùy chọn)<select value={form.hour} aria-invalid={wrong("gio")} onChange={e=>set({hour:e.target.value})}>
        <option value="">Chưa chọn giờ</option>
        {hours.map(([key,name,span])=><option key={key} value={key}>{name} ({span})</option>)}</select></label>
      <p className="chon-wide" id="chon-year">Sinh trước Tết thì tính là năm âm lịch trước đó.</p>
      <label className="chon-wide"><input type="checkbox" checked={form.clear}
        onChange={e=>set({clear:e.target.checked})}/>Chỉ hiện ngày không có điều kỵ nào</label>
      <button className="primary" type="submit" disabled={busy || !form.from}>{busy?"Đang xem…":"Tìm ngày"}</button>
    </form>
    {error.message && <p className="tool-note" role="alert">{error.message}</p>}

    {found && asked && <section aria-label="Kết quả">
      <h2 role="status">{found.results.length?`${found.results.length} ngày cho việc ${found.ten_viec.toLowerCase()}`:"Chưa có ngày phù hợp"}</h2>
      {found.ghi_chu && <p>{found.ghi_chu}</p>}
      {!found.results.length && <p className="tool-note">Các lựa chọn của bạn vẫn còn nguyên. Bạn có thể
        {asked.clear && " bỏ chọn “chỉ hiện ngày không có điều kỵ”,"} mở rộng khoảng ngày (tối đa 62 ngày) hoặc xem các ngày bị loại ở dưới.</p>}
      <p>Ngày ít điều kỵ hơn đứng trước. Trang không chấm điểm vì chưa có nguồn nào nói điều nào nặng hơn điều nào.</p>
      {found.an_di>0 && <p>Đã ẩn {found.an_di} ngày có ít nhất một điều kỵ.</p>}
      {(found.results.length>0 || found.chua_du.length>0) && <div className="chon-bar">
        <span>Đã chọn {chosen.length}/3 ngày để so.</span>
        <button type="button" className="primary" disabled={busy || chosen.length<2} onClick={()=>void compare()}>So sánh</button>
      </div>}
      {compared && <section className="chon-compare" aria-label="So sánh">
        <h2 role="status">So sánh cho việc {compared.ten_viec.toLowerCase()}</h2>
        <ul>{compared.days.map(day=><li key={day.date}><Verdict day={day}/></li>)}</ul>
      </section>}
      <ol className="chon-list">{(all?found.results:found.results.slice(0,firstDays)).map(card)}</ol>
      {!all && found.results.length>firstDays && <button type="button" className="chon-rest" onClick={()=>setAll(true)}>
        Xem thêm {found.results.length-firstDays} ngày</button>}
      {found.chua_du.length>0 && <details>
        <summary>{found.chua_du.length} ngày chưa đủ căn cứ cho việc này</summary>
        <ul className="chon-list">{found.chua_du.map(card)}</ul>
      </details>}
      {found.loai.length>0 && <details>
        <summary>{found.loai.length} ngày đã loại vì kiêng kỵ</summary>
        <ul>{found.loai.map(day=><li key={day.date}>{solarText(day.date)} (âm {lunarText(day.lunar)}): {day.ly_do.join(", ")}</li>)}</ul>
      </details>}
    </section>}
  </>;
}

/** short keeps the reasons behind a line. Side by side they stand open, for they are what is compared. */
function Verdict({day,short=false}:{day:Judged;short?:boolean}) {
  const reasons=([["Điều nên",day.ung_ho],["Điều kỵ",day.can_tro]] as const).map(([title,items])=><div key={title}>
      <h4>{title}</h4>
      {items.length?<ul>{items.map(item=><li key={item}>{item}</li>)}</ul>:<p>Không có mục nào.</p>}
    </div>);
  const missing=day.thieu.length>0 && <ul className="chon-missing">{day.thieu.map(item=><li key={item}>{item}</li>)}</ul>;
  return <>
    <h3>{weekdays[day.thu]}, {solarText(day.date)}</h3>
    <p>Âm lịch {lunarText(day.lunar)}, ngày {day.can_chi_ngay}</p>
    <p className="chon-sum"><span data-good="">{day.ung_ho.length} nên</span><span data-bad={day.can_tro.length>0||undefined}>{day.can_tro.length} kỵ</span>
      {!day.du_can_cu && <span>{sumText(day)}</span>}</p>
    {day.ky.length>0 && <p><span className="tool-tag" data-tone="bad">Ngày kiêng: {day.ky.join(", ")}</span></p>}
    {day.tuoi && <p>Tuổi {day.tuoi.nam_sinh}{day.tuoi.tuoi_am!==null && ` (${day.tuoi.tuoi_am} tuổi âm)`}: chi ngày {day.tuoi.quan_he} với chi tuổi.</p>}
    {short?<details><summary>Vì sao</summary>{reasons}{missing}</details>:<>{reasons}{missing}</>}
  </>;
}
