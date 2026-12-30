"use client";

import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {ChartBoard,Stars} from "../lib/chart-board";
import type {Chart} from "../lib/chart";
import type {ExportIdentity} from "../lib/chart-export";
import {periodRequest,periodYears,presentPeriod,type Period,type PeriodResult} from "../lib/periods";
import {ChartExport} from "./chart-export";
import {Icon} from "./symbols";
import "./chart.css";

const periodsFeature=process.env.NEXT_PUBLIC_CHART_PERIODS_ENABLED!=="0";
const layerOptions=[
  ["major","Đại vận"],["minor","Tiểu hạn"],["transit","Lưu tinh"],
] as const;

export function ChartReader({chart:base,children,identity,saved=false}:{
  chart:Chart;children:React.ReactNode;identity?:ExportIdentity;saved?:boolean;
}) {
  const periodsEnabled=periodsFeature && !saved;
  const [grid,setGrid]=useState(()=>window.matchMedia("(min-width: 48rem)").matches);
  const [zoom,setZoom]=useState(false);
  const [lines,setLines]=useState(true);
  const [selected,setSelected]=useState<string|null>(null);
  const [year,setYear]=useState(base.target_year);
  const [period,setPeriod]=useState<Period|null>(null);
  const [request,setRequest]=useState<PeriodResult|"loading"|null>(periodsEnabled?"loading":null);
  const [layers,setLayers]=useState({major:periodsEnabled,minor:periodsEnabled,transit:periodsEnabled || saved});
  const loader=useMemo(()=>periodRequest(base),[base]);
  const {chart,annotations}=presentPeriod(base,period,layers);
  const active=chart.palaces.find(p=>p.id===selected);
  const heading=useRef<HTMLHeadingElement>(null);
  const viewport=useRef<HTMLDivElement>(null);
  const detail=useRef<HTMLHeadingElement>(null);

  useEffect(()=>{heading.current?.focus();},[]);
  useEffect(()=>{
    if (selected) detail.current?.focus();
  },[selected]);

  const fetchPeriod=useCallback(async(requestedYear:number)=>{
    const result=await loader.load(requestedYear);
    if (!result) return;
    if (result.status==="ready") setPeriod(result.period);
    setRequest(result);
  },[loader]);
  useEffect(()=>{
    if (periodsEnabled) void fetchPeriod(base.target_year);
    return loader.cancel;
  },[base.target_year,fetchPeriod,loader,periodsEnabled]);

  function loadYear(next:number) {
    setYear(next);
    setRequest("loading");
    void fetchPeriod(next);
  }

  const loading=request==="loading";
  const issue=request && request!=="loading" && request.status!=="ready"?request:null;
  const exportLocked=loading || year!==chart.target_year || issue?.status==="review";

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
        {saved?<h2 tabIndex={-1} ref={heading}>Lá số đã lưu</h2>:<h1 tabIndex={-1} ref={heading}>Lá số mẫu</h1>}
        <p>Mẫu tổng hợp để thử cách đọc 12 cung. Đây không phải lá số cá nhân.</p>
      </div>
      <div className="chart-actions">{children}</div>
    </div>
    {periodsEnabled && <section className="chart-periods" aria-label="Lớp vận theo năm">
      <div className="chart-period-controls">
        <label className="chart-period-year">
          Năm xem
          <select data-period-year="" value={year} onChange={event=>loadYear(Number(event.currentTarget.value))}>
            {periodYears.map(value=><option key={value}>{value}</option>)}
          </select>
        </label>
        <fieldset className="chart-period-layers">
          <legend>Lớp hiển thị</legend>
          {layerOptions.map(([kind,label])=><label key={kind}>
            <input type="checkbox" data-period-layer={kind} checked={layers[kind]}
              onChange={event=>setLayers({...layers,[kind]:event.currentTarget.checked})}/>
            {label}
          </label>)}
        </fieldset>
      </div>
      <p data-period-status="" role="status">
        {loading && <>Đang tải lớp vận năm {year}. </>}
        Đang xem năm {chart.target_year}.
      </p>
      {issue && <div className="chart-period-error">
        <p role="alert">{issue.message}</p>
        {issue.status==="retry" && <button type="button" className="plain" data-period-retry=""
          onClick={()=>loadYear(year)}>Thử lại lớp vận</button>}
      </div>}
    </section>}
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
        <ChartBoard chart={chart} grid={grid} lines={lines} selected={selected} onSelect={select}
          annotations={annotations}/>
      </div>
      <div className="chart-notes">
        {active && <section data-chart-detail="" aria-labelledby="detail-title">
          <h2 tabIndex={-1} ref={detail} id="detail-title">{active.name} · {active.branch}</h2>
          <button type="button" className="plain" data-close-detail="" onClick={close}>
            <Icon name="close"/>Đóng chi tiết
          </button>
          {active.body && <span className="body-palace">Cung Thân</span>}
          <Stars palace={active} detail/>
          {!!annotations[active.id]?.length && <ul data-period-detail="">
            {annotations[active.id]!.map(label=><li key={label}>{label}</li>)}
          </ul>}
          <dl>
            <dt>Tam hợp</dt>
            <dd>{active.trine.map(id=>chart.palaces.find(p=>p.id===id)!.name).join(" và ")}</dd>
            <dt>Xung chiếu</dt>
            <dd>{chart.palaces.find(p=>p.id===active.opposite)!.name}</dd>
          </dl>
        </section>}
        <section className="chart-key">
          <h2>Chú giải</h2>
          <p><b>Sao gốc</b> gồm chính tinh in đậm và phụ tinh.
            {(periodsEnabled || saved) && <> <b>Lưu tinh</b> ứng với năm {chart.target_year}.</>}
          </p>
          <p>Chữ trong ngoặc ghi độ sáng của sao. “Vô chính diệu” nghĩa là cung không có chính tinh.</p>
          <p><b>Tam hợp</b> có viền xanh và nét liền. <b>Xung chiếu</b> có viền nâu và nét đứt.</p>
          <p>Mệnh là một trong 12 cung. Nhãn “Cung Thân” đánh dấu nơi an Thân.</p>
        </section>
      </div>
    </div>
    <ChartExport chart={chart} locked={exportLocked} identity={identity} annotations={annotations}/>
    <p className="chart-version">Quy tắc mẫu {chart.rules_version} · Lịch {chart.calendar_version}
      {period && <> · Lớp vận mẫu {period.version}</>}
    </p>
  </article>;
}
