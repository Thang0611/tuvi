"use client";

import {useEffect,useRef,useState} from "react";
import {ChartBoard,Stars} from "../lib/chart-board";
import type {Chart} from "../lib/chart";
import {Icon} from "./symbols";
import "./chart.css";

export function ChartReader({chart,children}:{chart:Chart;children:React.ReactNode}) {
  const [grid,setGrid]=useState(()=>window.matchMedia("(min-width: 48rem)").matches);
  const [zoom,setZoom]=useState(false);
  const [lines,setLines]=useState(true);
  const [selected,setSelected]=useState<string|null>(null);
  const active=chart.palaces.find(p=>p.id===selected);
  const heading=useRef<HTMLHeadingElement>(null);
  const viewport=useRef<HTMLDivElement>(null);
  const detail=useRef<HTMLHeadingElement>(null);

  useEffect(()=>{heading.current?.focus();},[]);
  useEffect(()=>{
    if (selected) detail.current?.focus();
  },[selected]);

  function select(id:string) {
    if (selected===id) detail.current?.focus();
    else setSelected(id);
  }

  function close() {
    const button=viewport.current?.querySelector<HTMLButtonElement>('[data-palace][aria-pressed="true"]');
    setSelected(null);
    button?.focus({preventScroll:true});
    button?.scrollIntoView({block:"nearest",inline:"nearest"});
  }

  function view(next:boolean) {
    setGrid(next);
    if (viewport.current) viewport.current.scrollLeft=0;
  }

  return <article data-chart="" onKeyDown={event=>{
    if (event.key==="Escape" && active) {
      event.preventDefault();
      close();
    }
  }}>
    <div className="chart-heading">
      <div>
        <h1 tabIndex={-1} ref={heading}>Lá số mẫu</h1>
        <p>Mẫu tổng hợp để thử cách đọc 12 cung. Đây không phải lá số cá nhân.</p>
      </div>
      <div className="chart-actions">{children}</div>
    </div>
    <div className="chart-tools">
      <div className="modes" role="group" aria-label="Cách xem lá số">
        <button type="button" data-view="grid" aria-pressed={grid} onClick={()=>view(true)}>Lưới</button>
        <button type="button" data-view="list" aria-pressed={!grid} onClick={()=>view(false)}>Danh sách</button>
      </div>
      {grid && <div className="chart-actions">
        <button type="button" className="plain" data-chart-zoom="" onClick={()=>setZoom(!zoom)}>
          <span aria-hidden="true">{zoom?"−":"+"}</span>{zoom?"Thu nhỏ":"Phóng to"}
        </button>
        <button type="button" className="plain" data-toggle-lines="" onClick={()=>setLines(!lines)}>
          <Icon name={lines?"hide":"eye"}/>{lines?"Tắt đường nối":"Bật đường nối"}
        </button>
      </div>}
    </div>
    <p className="chart-help">Chọn một cung để xem sao và các cung liên hệ.
      {grid && <span> Nếu cần, cuộn ngang trong lưới để xem đủ bốn cột.</span>}</p>
    <div className="chart-layout">
      <div className="chart-viewport" ref={viewport} data-zoomed={grid && zoom}
        role="region" tabIndex={grid?0:undefined} aria-label={grid?"Lưới 12 cung":"Danh sách 12 cung"}>
        <ChartBoard chart={chart} grid={grid} lines={lines} selected={selected} onSelect={select}/>
      </div>
      <div className="chart-notes">
        {active && <section data-chart-detail="" aria-labelledby="detail-title">
          <h2 tabIndex={-1} ref={detail} id="detail-title">{active.name} · {active.branch}</h2>
          <button type="button" className="plain" data-close-detail="" onClick={close}>
            <Icon name="close"/>Đóng chi tiết
          </button>
          {active.body && <span className="body-palace">Cung Thân</span>}
          <Stars palace={active} detail/>
          <dl>
            <dt>Tam hợp</dt>
            <dd>{active.trine.map(id=>chart.palaces.find(p=>p.id===id)!.name).join(" và ")}</dd>
            <dt>Xung chiếu</dt>
            <dd>{chart.palaces.find(p=>p.id===active.opposite)!.name}</dd>
          </dl>
        </section>}
        <section className="chart-key">
          <h2>Chú giải</h2>
          <p><b>Sao gốc</b> gồm chính tinh in đậm và phụ tinh. <b>Lưu tinh</b> ứng với năm {chart.target_year}.</p>
          <p>Chữ trong ngoặc ghi độ sáng của sao. “Vô chính diệu” nghĩa là cung không có chính tinh.</p>
          <p><b>Tam hợp</b> có viền xanh và nét liền. <b>Xung chiếu</b> có viền nâu và nét đứt.</p>
          <p>Mệnh là một trong 12 cung. Nhãn “Cung Thân” đánh dấu nơi an Thân.</p>
        </section>
      </div>
    </div>
    <p className="chart-version">Quy tắc mẫu {chart.rules_version} · Lịch {chart.calendar_version}</p>
  </article>;
}
