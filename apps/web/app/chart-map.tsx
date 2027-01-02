"use client";

import {useEffect,useRef,useState} from "react";
import type {Chart} from "../lib/chart";
import {coverageNames,firstPoints,loadMap,type ChartMap as MapData,type MapPalace,type MapPoint,type MapResult,type PalaceId}
  from "../lib/chart-map";
import "./chart-map.css";

/** Wide enough for the list and a palace side by side. Then one palace is always open. */
export const isWide=()=>window.matchMedia("(min-width: 60rem)").matches;

/** Which palace is open and where the reader came from. turn grows with each request, also for the same palace. */
export type Opened={palace:PalaceId;from:"map"|"chart";turn:number};

/**
 * The chart in everyday words: up to three things that stand out, then a question and an answer for each palace.
 * It loads by itself, so a failure here never touches the chart. The open palace is kept by the page around it, because
 * the chart can open one as well.
 */
export function ChartMap({chart,profile,opened,open,toChart,toReading,toYear,toPillars,back}:{
  chart:Chart;profile:string|null;opened:Opened|null;open:(palace:PalaceId|null)=>void;
  toChart:(palace:PalaceId)=>void;toReading:()=>void;toYear?:()=>void;toPillars?:()=>void;back:()=>void;
}) {
  const [result,setResult]=useState<MapResult|null>(null);
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    void loadMap(chart,profile,controller.signal).then(value=>{
      if (value) setResult(value);
    });
    return ()=>controller.abort();
  },[chart,profile,attempt]);

  return <section className="overview chart-map" aria-labelledby="map-title" data-map={result?.status??"loading"}>
    <h2 id="map-title" tabIndex={-1}>Bản đồ của tôi</h2>
    <p role="status" className={result?"sr":undefined}>{result?result.status==="ready"?"Đã đọc xong bản đồ lá số.":"":
      "Đang đọc 12 cung…"}</p>
    {result && result.status!=="ready" && <div>
      <p role="alert">{result.message}</p>
      {result.status==="retry" && <button type="button" className="plain" data-map-retry="" onClick={()=>{
        // The button goes away, so the keyboard keeps its place on the heading.
        document.getElementById("map-title")?.focus();
        setResult(null);
        setAttempt(attempt+1);
      }}>Thử lại bản đồ</button>}
    </div>}
    {result?.status==="ready" && <Drawn map={result.map} opened={opened} open={open} toChart={toChart}
      toReading={toReading} toYear={toYear} toPillars={toPillars} back={back}/>}
  </section>;
}

function Drawn({map,opened,open,toChart,toReading,toYear,toPillars,back}:{
  map:MapData;opened:Opened|null;open:(palace:PalaceId|null)=>void;toChart:(palace:PalaceId)=>void;toReading:()=>void;
  toYear?:()=>void;toPillars?:()=>void;back:()=>void;
}) {
  const title=useRef<HTMLHeadingElement>(null);
  const turn=opened?.turn;
  useEffect(()=>{
    // Nobody asked for the palace that stands open at first.
    if (!turn) return;
    title.current?.focus({preventScroll:true});
    title.current?.scrollIntoView({block:"start"});
  },[turn]);

  return <>
    <ol className="map-highlights" aria-label="Điều nổi bật trong lá số của bạn">
      {map.highlights.map(item=><li key={item.palace+item.title} data-map-highlight={item.palace}>
        <h3>{item.title}</h3>
        <p>{item.text}</p>
        <button type="button" className="plain" onClick={()=>open(item.palace)}>Đọc cung {item.name}</button>
      </li>)}
    </ol>
    <h3 className="map-heading">Mười hai cung của bạn</h3>
    <ul className="map-palaces">
      {map.palaces.map(palace=>{
        const here=opened?.palace===palace.id;
        return <li key={palace.id} data-map-palace={palace.id}>
          <button type="button" aria-expanded={here} aria-controls={here?"map-open":undefined}
            onClick={()=>open(here && !isWide()?null:palace.id)}>
            <b>{palace.name}</b>
            <span>{palace.question}</span>
            <small data-coverage={palace.coverage}>{coverageNames[palace.coverage]}</small>
          </button>
          {here && <PalaceReading palace={palace} title={title} toChart={toChart} toReading={toReading}
            back={opened?.from==="chart"?back:null}/>}
        </li>;
      })}
    </ul>
    <p className="overview-small">Phần này do máy ghép từ lá số của bạn theo bộ luận điểm của Tử Vi AI, không dùng AI lúc bạn mở trang.
      Chưa có người am hiểu Tử Vi duyệt, nên hãy đọc để tham khảo. Bản {map.points_version}.</p>
    {(toYear || toPillars) && <div className="map-onward">
      {toYear && <button type="button" onClick={toYear}><b>Năm nay của bạn</b><span>Chuyện chính của năm, mười hai tháng và nền mười năm</span></button>}
      {toPillars && <button type="button" onClick={toPillars}><b>Bát Tự của bạn</b><span>Tám chữ và năm hành, từ cùng ngày giờ sinh</span></button>}
    </div>}
  </>;
}

function PalaceReading({palace,title,toChart,toReading,back}:{
  palace:MapPalace;title:React.RefObject<HTMLHeadingElement|null>;toChart:(palace:PalaceId)=>void;toReading:()=>void;
  back:(()=>void)|null;
}) {
  const first=palace.points.slice(0,firstPoints),rest=palace.points.slice(firstPoints);
  return <section id="map-open" aria-labelledby="map-open-title" data-map-open={palace.id}>
    {back && <button type="button" className="plain" data-map-back="" onClick={back}>
      <span aria-hidden="true">‹</span>Quay lại lá số</button>}
    <h4 id="map-open-title" tabIndex={-1} ref={title}>{palace.question}</h4>
    <p>{palace.about}</p>
    {palace.points.length===0 && <p data-map-empty="">Chưa có lời giải nghĩa đủ căn cứ cho cung này. Dữ kiện trên lá số ở ngay
      dưới.</p>}
    {first.map(point=><Point key={point.id} point={point}/>)}
    {rest.length>0 && <details className="map-rest">
      <summary>Đọc thêm {rest.length} ý về cung {palace.name}</summary>
      {rest.map(point=><Point key={point.id} point={point}/>)}
    </details>}
    {palace.limits && <p className="overview-note" data-map-limits="">{palace.limits}</p>}
    <details>
      <summary>Cung {palace.name} có gì trên lá số</summary>
      <ul className="map-facts">{palace.facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul>
    </details>
    <div className="map-actions">
      <button type="button" className="plain" data-map-chart="" onClick={()=>toChart(palace.id)}>Xem cung này trên lá số</button>
      <button type="button" className="plain" data-map-article="" onClick={toReading}>Đọc bài luận dài hơn</button>
    </div>
  </section>;
}

function Point({point}:{point:MapPoint}) {
  return <section className="map-point" data-map-point={point.id} data-tone={point.tone}>
    <h5>{point.title}</h5>
    <p>{point.text}</p>
    {point.example && <p className="map-example"><strong>Ví dụ:</strong> {point.example}</p>}
    {point.tip && <p><strong>Bạn có thể làm:</strong> {point.tip}</p>}
    <details>
      <summary>Vì sao luận như vậy?</summary>
      {point.why && <p>{point.why}</p>}
      <ul className="map-facts">{point.facts.map(fact=><li key={fact.id} data-fact={fact.id}>{fact.text}</li>)}</ul>
    </details>
  </section>;
}
