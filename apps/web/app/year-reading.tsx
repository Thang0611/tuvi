"use client";

import {useRef,useState} from "react";
import {vietnamToday} from "../lib/days";
import {monthOn,placeOf,shortDate,shortMark,tones,type YearPalace,type YearReading} from "../lib/year";
import "./year.css";

/**
 * One year on the square of the chart: which palace the year stands in, what each of the twelve gets from it, and why.
 * It starts on the palace of the year. go asks for another year and is absent when this year is the only one there is.
 * brief stops after the square: enough to show a visitor what the rest is like.
 */
export function YearView({reading,canChi,age,go,ask,brief=false}:{
  reading:YearReading;canChi:string;age:number;go?:(year:number)=>void;ask?:(palace:string,name:string)=>void;brief?:boolean;
}) {
  const [picked,setPicked]=useState<string|null>(null);
  const panel=useRef<HTMLHeadingElement>(null);
  const {main,decade,palaces,months}=reading;
  const chosen=palaces.find(palace=>palace.id===(picked??main.palace))??palaces[0]!;
  const now=monthOn(months,vietnamToday());
  const born=reading.year-age;
  const pick=(id:string)=>{
    setPicked(id);
    // On a small screen the words are under the square, so they come into view by themselves.
    requestAnimationFrame(()=>{
      panel.current?.focus({preventScroll:true});
      panel.current?.scrollIntoView({block:"nearest"});
    });
  };
  return <div className="year" data-year={reading.year}>
    <div className="year-lead">
      <h3>{reading.headline.title}</h3>
      <p>{reading.headline.text}</p>
    </div>
    <div className="year-top">
      <div>
        <div className="year-board" role="group" aria-label={`Mười hai cung trong năm ${reading.year}`}>
          {palaces.map(palace=>{
            const place=placeOf(palace.branch);
            return <button key={palace.id} type="button" data-year-palace={palace.id} data-tone={palace.tone}
              aria-pressed={palace.id===chosen.id} style={place?{gridColumn:place[0],gridRow:place[1]}:undefined}
              aria-label={`${palace.name}: ${tones[palace.tone]}${palace.id===main.palace?", chuyện chính của năm":""}${
                palace.id===decade.palace?", nền mười năm":""}${palace.lines.length?". "+palace.lines.map(line=>line.mark).join(", "):""}`}
              onClick={()=>pick(palace.id)}>
              <b>{palace.name}</b>
              <span className="year-marks">{palace.lines.map(line=><span key={line.mark} data-tone={line.tone}>{shortMark(line.mark)}</span>)}</span>
              {(palace.id===main.palace || palace.id===decade.palace) && <em>{[palace.id===main.palace && "Năm nay",
                palace.id===decade.palace && "10 năm"].filter(Boolean).join(" · ")}</em>}
            </button>;
          })}
          <div className="year-middle" aria-hidden="true"><strong>{reading.year}</strong><span>{canChi}</span><span>{age} tuổi</span></div>
        </div>
        <ul className="year-key" aria-label="Màu của cung">{(["sang","toi","hai_mat","yen"] as const).map(tone=><li key={tone}>
          <i data-tone={tone} aria-hidden="true"/>{tones[tone]}</li>)}</ul>
      </div>
      <section className="year-panel" aria-live="polite" data-year-open={chosen.id}>
        <p className="year-kicker">Cung {chosen.name} · {chosen.about}</p>
        <h3 tabIndex={-1} ref={panel}>{chosen.id===main.palace?main.title:tones[chosen.tone]}</h3>
        {chosen.id===main.palace && <MainMatter reading={reading}/>}
        <Lines palace={chosen}/>
        <div className="year-natal"><p><strong>Nét sẵn có của bạn ở cung này: {chosen.natal.title}.</strong> {chosen.natal.text}</p></div>
        {ask && <button type="button" className="plain" onClick={()=>ask(chosen.id,chosen.name)}>Hỏi thêm về cung {chosen.name}</button>}
      </section>
    </div>

    {!brief && <>
    <h3>Năm này đi theo lối nào</h3>
    <ul className="year-points">{reading.points.map(point=><li key={point.id} data-tone={point.tone} data-year-point={point.id}>
      <h4>{point.title}</h4>
      <p>{point.text}</p>
      {point.tip && <p><strong>Nên làm:</strong> {point.tip}</p>}
      <details><summary>Vì sao luận như vậy?</summary><p>{point.why}</p></details>
    </li>)}</ul>

    <h3>Nền của chặng {decade.start_age}–{decade.end_age} tuổi: {decade.title.replace(/^Mười năm /,"")}</h3>
    <ol className="year-decade" aria-label="Các năm trong chặng">{Array.from({length:Math.min(12,decade.end_age-decade.start_age+1)},(_,i)=>{
      const turn=decade.start_age+i,year=born+turn;
      return <li key={turn} aria-current={turn===age?"true":undefined}>{go && year>=1900 && year<=2100 && turn!==age?
        <button type="button" onClick={()=>go(year)} aria-label={`Xem năm ${year}, ${turn} tuổi`}><b>{year}</b><span>{turn} tuổi</span></button>:
        <div><b>{year}</b><span>{turn} tuổi</span></div>}</li>;})}</ol>
    <div className="year-ground">
      <div><p>{decade.text}</p>{decade.stars.map(star=><p key={star}>{star}</p>)}</div>
      <DoAvoid tip={decade.tip} watch={decade.watch}/>
    </div>

    <h3>Mười hai tháng âm</h3>
    <ol className="year-months">{months.map(month=><li key={month.month+(month.leap?"n":"")} data-tone={month.tone}
      aria-current={month===now?"date":undefined}>
      <p><b>Tháng {month.month}{month.leap?" nhuận":""}</b> <span>{shortDate(month.from)}–{shortDate(month.to)}</span>
        {month===now && <em>Tháng này</em>}</p>
      <p>{month.text}</p>
    </li>)}</ol>
    {reading.limits && <p className="year-note">{reading.limits}</p>}
    <p className="year-note">Máy ghép từ lá số theo bộ luận điểm của Tử Vi AI, không dùng AI lúc bạn mở trang và không chấm điểm năm tốt xấu.
      Chưa có người am hiểu Tử Vi duyệt, nên hãy đọc để tham khảo. Bản {reading.version}.</p>
    </>}
  </div>;
}

function MainMatter({reading:{main}}:{reading:YearReading}) {
  return <>
    <p>{main.text}</p>
    <p className="year-example">{main.example}</p>
    <DoAvoid tip={main.tip} watch={main.watch}/>
  </>;
}

const DoAvoid=({tip,watch}:{tip:string;watch:string})=><dl className="year-do">
  <div><dt>Nên</dt><dd>{tip}</dd></div><div><dt>Tránh</dt><dd>{watch}</dd></div></dl>;

function Lines({palace}:{palace:YearPalace}) {
  if (!palace.lines.length) return <p>Năm này không có sao lưu nào vào cung {palace.name}. Chuyện {palace.about} đi theo nếp sẵn có.</p>;
  return <ul className="year-lines">{palace.lines.map(line=><li key={line.mark}>
    <span data-tone={line.tone}>{line.mark}</span><p>{line.text}</p></li>)}</ul>;
}
