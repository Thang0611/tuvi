"use client";

import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {ChartBoard,FitBoard,Heaven,PalaceFacts} from "../lib/chart-board";
import type {Chart} from "../lib/chart";
import type {PalaceId} from "../lib/chart-map";
import {notice} from "../lib/chart-facts";
import type {ExportIdentity} from "../lib/chart-export";
import {periodRange,periodRequest,presentPeriod,type Period,type PeriodResult} from "../lib/periods";
import {ChartExport} from "./chart-export";
import {PillarsPane,SavedYear,YearPick,type Source} from "./chart-panes";
import {ChartMap,isWide,type ArticleOf,type Opened} from "./chart-map";
import {goTo} from "./chart-overview";
import {ChartSheet} from "./chart-sheet";
import {Icon,type IconName} from "./symbols";
import {ChartReport} from "./ticket-form";
import {YearView} from "./year-reading";
import "./chart.css";

const periodsFeature=process.env.NEXT_PUBLIC_CHART_PERIODS_ENABLED!=="0";
const periodLayers=[
  ["major","Đại vận"],["minor","Tiểu hạn"],["transit","Lưu tinh"],
] as const;
const chartLayers=[
  ["flights","Phi hóa"],["rings","Vòng Thái Tuế · Bác Sĩ"],
] as const;

const paneNames={map:"Bản đồ",year:"Năm xem",pillars:"Bát Tự",chart:"Lá số",reading:"Bài luận",chat:"Hỏi đáp",more:"Thêm"} as const;
type Pane=keyof typeof paneNames;
const paneIcons:Record<Pane,IconName>={map:"star",year:"sun",pillars:"pillars",chart:"board",reading:"page",chat:"chat",more:"gift"};
const paneOrder=Object.keys(paneNames) as Pane[];
// A telephone has room for four parts. The others belong to one of those and stand in a row of their own under it.
const family:Partial<Record<Pane,{pane:Pane;name:string}[]>>={
  map:[{pane:"map",name:"12 cung"},{pane:"year",name:"Năm xem"},{pane:"pillars",name:"Bát Tự"}],
  reading:[{pane:"reading",name:"Bài luận"},{pane:"chat",name:"Hỏi tiếp"}],
};
const headOf=(pane:Pane):Pane=>pane==="year" || pane==="pillars"?"map":pane==="chat"?"reading":pane;
/** fit is the whole board in the width of a telephone, grid the board with every star, list one palace under another. */
type View="fit"|"grid"|"list";

/**
 * One part of the page at a time. The others stay in the page out of sight, so nothing that was typed or is on its way is lost.
 * children are more buttons beside the title of a chart of this visit, another is the one that starts over.
 * more comes before what every chart has there.
 * profile is the ID of a saved profile, or null for the chart of this visit. source asks for more about the same birth.
 * start is the palace somebody came for. toReading leads to the long article about a palace, and articleOf says how far it is.
 * onPalace hears which palace somebody reads, so that saving the chart leads back to it.
 */
export function ChartReader({chart:base,children,another,claim,reading,chat,more,identity,source,start=null,profile=null,
  toReading=()=>goTo("teaser-title"),articleOf=()=>null,onPalace}:{
  chart:Chart;children?:React.ReactNode;another?:React.ReactNode;claim?:React.ReactNode;reading:React.ReactNode;chat?:React.ReactNode;more?:React.ReactNode;
  identity?:ExportIdentity;source?:Source;
  start?:PalaceId|null;profile?:string|null;
  toReading?:(palace:PalaceId)=>void;articleOf?:ArticleOf;onPalace?:(palace:PalaceId)=>void;
}) {
  const saved=profile!==null;
  const [pane,setPane]=useState<Pane>(saved?"reading":"map");
  // The year and Bát Tự are worked out when somebody first opens them, and stay after that.
  const [seen,setSeen]=useState<ReadonlySet<Pane>>(new Set());
  const periodsEnabled=periodsFeature && !saved;
  const [board,setBoard]=useState<View>(()=>window.matchMedia("(min-width: 48rem)").matches?"grid":"fit");
  const grid=board==="grid",fit=board==="fit";
  const [info,setInfo]=useState(false);
  const [options,setOptions]=useState(false);
  const [zoom,setZoom]=useState(false);
  const [lines,setLines]=useState(true);
  const [selected,setSelected]=useState<string|null>(null);
  const [opened,setOpened]=useState<Opened|null>(()=>start?{palace:start,from:"map",turn:1}:
    isWide()?{palace:"menh",from:"map",turn:0}:null);
  const [year,setYear]=useState(base.target_year);
  const [period,setPeriod]=useState<Period|null>(null);
  const [request,setRequest]=useState<PeriodResult|"loading"|null>(periodsEnabled?"loading":null);
  const [layers,setLayers]=useState({major:periodsEnabled,minor:periodsEnabled,transit:periodsEnabled});
  // A small screen starts with the stars alone. The rest is one tap away.
  const [shown,setShown]=useState({flights:grid,rings:grid});
  const loader=useMemo(()=>periodRequest(base),[base]);
  const view=useMemo(()=>presentPeriod(base,period,layers),[base,period,layers]);
  const exportLayers=useMemo(()=>({...view,...shown}),[view,shown]);
  const {chart,annotations}=view;
  const range=periodRange(base);
  const active=chart.palaces.find(p=>p.id===selected);
  const heading=useRef<HTMLHeadingElement>(null);
  const viewport=useRef<HTMLDivElement>(null);
  const detail=useRef<HTMLHeadingElement>(null);
  const reader=useRef<HTMLButtonElement>(null);
  // How far down the chart somebody was before they went to read a palace.
  const depth=useRef(0);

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
    if (!Number.isInteger(next) || next<range.min || next>range.max) return;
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

  const cell=(id?:string)=>viewport.current?.querySelector<HTMLButtonElement>(`[data-palace="${id}"]`);

  function close() {
    const button=viewport.current?.querySelector<HTMLButtonElement>('[data-palace][aria-pressed="true"]');
    setSelected(null);
    button?.focus({preventScroll:true});
    button?.scrollIntoView({block:"nearest",inline:"nearest"});
  }

  const read=(palace:PalaceId|null,from:Opened["from"]="map")=>{
    if (palace) onPalace?.(palace);
    setOpened(last=>palace && {palace,from,turn:(last?.turn??0)+1});
  };

  function readArticle(palace:PalaceId) {
    if (fit) setSelected(null);
    toReading(palace);
  }

  function readFromChart(palace:PalaceId) {
    depth.current=window.scrollY;
    // The tray stays behind. Whoever comes back finds the whole board.
    if (fit) setSelected(null);
    read(palace,"chart");
    setPane("map");
  }

  /** The palace, the year and the layers never left. The place on the page comes back once the chart is drawn again. */
  function backToChart() {
    setPane("chart");
    requestAnimationFrame(()=>{
      window.scrollTo(0,depth.current);
      (reader.current ?? cell(opened?.palace))?.focus({preventScroll:true});
    });
  }

  function showOnChart(palace:PalaceId) {
    setSelected(palace);
    setPane("chart");
    requestAnimationFrame(()=>detail.current?.focus());
  }

  function show(next:View) {
    setBoard(next);
    if (viewport.current) viewport.current.scrollLeft=0;
  }

  const open=(name:Pane)=>{
    setSeen(last=>last.has(name)?last:new Set(last).add(name));
    setPane(name);
  };
  const there:Record<Pane,boolean>={map:true,year:periodsEnabled || (periodsFeature && !!source && "saved" in source),pillars:!!source,
    chart:true,reading:true,chat:!!chat,more:true};
  const of=(name:Pane)=>({"data-pane":name,hidden:pane!==name});
  const head=headOf(pane);
  const parts=(family[head]??[]).filter(part=>there[part.pane]);
  const named=(id?:string)=>base.palaces.find(p=>p.id===id)?.name;
  const detailHead=active && <h2 tabIndex={-1} ref={detail} id="detail-title">{active.name} · {active.stem} {active.branch}</h2>;
  const written=active && articleOf(active.id as PalaceId)==="read";
  const detailRead=active && <div className="detail-read">
    {written && <button type="button" className="primary" data-read-article="" onClick={()=>readArticle(active.id as PalaceId)}>Đọc bài luận</button>}
    <button type="button" className={written?"plain shop-outlined":"primary"} data-read-palace="" ref={reader}
      onClick={()=>readFromChart(active.id as PalaceId)}>{written?"Đọc ý ngắn":`Đọc cung ${active.name}`}</button>
  </div>;
  const detailFacts=active && <>
    <PalaceFacts chart={chart} palace={active} detail
      transit={view.transit[active.id]} hoa={view.hoa[active.id]}/>
    {!!annotations[active.id]?.length && <ul data-period-detail="">
      {annotations[active.id]!.map(label=><li key={label}>{label}</li>)}
    </ul>}
    <dl>
      <dt>Tam hợp</dt>
      <dd>{active.trine.map(id=>named(id)).join(" và ")}</dd>
      <dt>Xung chiếu</dt>
      <dd>{named(active.opposite)}</dd>
    </dl>
  </>;
  return <article data-chart="" onKeyDown={event=>{
    // The tray closes itself.
    if (event.key==="Escape" && active && !fit && pane==="chart") {
      event.preventDefault();
      close();
    }
  }}>
    <div className="chart-top">
    {!saved && <div className="chart-heading">
      <div>
        <h1 tabIndex={-1} ref={heading}>Lá số của bạn</h1>
        {identity && <p>{identity.nickname && `${identity.nickname}, `}{identity.birth}</p>}
      </div>
      <div className="chart-actions">{another && <span className="wide-only">{another}</span>}{children}</div>
    </div>}
    {claim}
    </div>
    <div className="chart-tabs" role="group" aria-label="Các phần của lá số">
      {paneOrder.filter(name=>there[name]).map(name=><button key={name} type="button" data-tab={name}
        aria-pressed={pane===name} data-holds={head===name && pane!==name?"":undefined}
        {...{[`data-to-${name}`]:""}} onClick={()=>open(name)}><Icon name={paneIcons[name]}/>{paneNames[name]}</button>)}
    </div>
    {parts.length>1 && <div className="chart-parts small-only" role="group" aria-label={`Các phần của ${paneNames[head]}`}>
      {parts.map(part=><button key={part.pane} type="button" data-part={part.pane} aria-pressed={pane===part.pane}
        onClick={()=>open(part.pane)}>{part.name}</button>)}
    </div>}
    <div {...of("map")}><ChartMap chart={base} profile={profile} opened={opened} open={read} toChart={showOnChart} back={backToChart}
      toBoard={()=>open("chart")} toReading={toReading} articleOf={articleOf}
      toYear={there.year?()=>goTo("year-title"):undefined} toPillars={source?()=>goTo("pillars-title"):undefined}/></div>
    {there.year && <div {...of("year")}>{!periodsEnabled?seen.has("year") && source && "saved" in source && <SavedYear source={source} range={range}/>:
      <section className="tool year-pane" aria-labelledby="year-title">
        <div className="year-heading"><h2 id="year-title" tabIndex={-1}>Năm của bạn</h2>
          <YearPick year={year} min={range.min} max={range.max} go={loadYear} busy={loading}/></div>
        {issue && <div><p role="alert">{issue.message}</p>
          {issue.status==="retry" && <button type="button" className="plain" onClick={()=>loadYear(year)}>Thử lại</button>}</div>}
        {period && <YearView key={period.year} reading={period.reading} canChi={period.can_chi} age={period.age} go={loadYear}/>}
      </section>}</div>}
    {source && <div {...of("pillars")}>{seen.has("pillars") && <PillarsPane source={source}/>}</div>}
    <div {...of("chart")}>
    {base.status==="unverified" && <p className="chart-notice" role="note" data-chart-status={base.status}>
      <Icon name="alert"/>{notice}
    </p>}
    <section className="chart-periods" aria-label="Năm xem và lớp hiển thị">
      <div className="chart-period-controls">
        {periodsEnabled && <div className="chart-period-year">
          <button type="button" className="plain" data-period-step="-1" aria-label="Năm trước"
            disabled={year<=range.min} onClick={()=>loadYear(year-1)}><span aria-hidden="true">‹</span></button>
          <label>
            Năm xem
            <select data-period-year="" value={year} onChange={event=>loadYear(Number(event.currentTarget.value))}>
              {Array.from({length:range.max-range.min+1},(_,i)=><option key={i}>{range.min+i}</option>)}
            </select>
          </label>
          <button type="button" className="plain" data-period-step="1" aria-label="Năm sau"
            disabled={year>=range.max} onClick={()=>loadYear(year+1)}><span aria-hidden="true">›</span></button>
        </div>}
        <button type="button" className="plain small-only" data-layers="" aria-expanded={options} aria-controls="chart-layers"
          onClick={()=>setOptions(!options)}>Lớp hiển thị</button>
        <fieldset className="chart-period-layers" id="chart-layers" data-open={options?"":undefined}>
          <legend>Lớp hiển thị</legend>
          {periodsEnabled && periodLayers.map(([kind,label])=><label key={kind}>
            <input type="checkbox" data-period-layer={kind} checked={layers[kind]}
              onChange={event=>setLayers({...layers,[kind]:event.currentTarget.checked})}/>
            {label}
          </label>)}
          {/* The tight board shows no flights and no rings, and the tray always has both. */}
          {!fit && chartLayers.map(([kind,label])=><label key={kind}>
            <input type="checkbox" data-chart-layer={kind} checked={shown[kind]}
              onChange={event=>setShown({...shown,[kind]:event.currentTarget.checked})}/>
            {label}
          </label>)}
        </fieldset>
      </div>
      {periodsEnabled && <p data-period-status="" role="status" data-busy={loading?"":undefined}>
        {loading && <>Đang tải lớp vận năm {year}. </>}
        Đang xem năm {chart.target_year}{view.year && <> ({view.year.can_chi})</>}.
        {" "}Chọn được từ {range.min} đến {range.max}.
      </p>}
      {issue && <div className="chart-period-error">
        <p role="alert">{issue.message}</p>
        {issue.status==="retry" && <button type="button" className="plain" data-period-retry=""
          onClick={()=>loadYear(year)}>Thử lại lớp vận</button>}
      </div>}
    </section>
    <div className="chart-tools">
      <div className="modes" role="group" aria-label="Cách xem lá số">
        <button type="button" className={fit?undefined:"small-only"} data-view="fit" aria-pressed={fit} onClick={()=>show("fit")}>Vừa màn hình</button>
        <button type="button" data-view="grid" aria-pressed={grid} onClick={()=>show("grid")}><span className="wide-only">Lưới</span><span className="small-only">Chi tiết</span></button>
        <button type="button" data-view="list" aria-pressed={board==="list"} onClick={()=>show("list")}>Danh sách</button>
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
    <p className="chart-help">Chọn một cung để đọc ý nghĩa và xem đủ sao, tam hợp, xung chiếu, phi hóa.
      {grid && <span> Nếu cần, cuộn ngang trong lưới để xem đủ bốn cột.</span>}</p>
    <div className="chart-layout">
      <div className="chart-viewport" ref={viewport} data-zoomed={grid && zoom}
        role="region" tabIndex={grid?0:undefined} aria-label={fit?"Bàn số 12 cung":grid?"Lưới 12 cung":"Danh sách 12 cung"}>
        {fit?<FitBoard chart={chart} selected={selected} onSelect={select} onInfo={()=>setInfo(true)} year={view.year}/>:
        <ChartBoard chart={chart} grid={grid} lines={lines} selected={selected} onSelect={select}
          annotations={annotations} transit={view.transit} hoa={view.hoa} year={view.year}
          rings={shown.rings} flights={shown.flights}/>}
      </div>
      {fit && period && <p className="fit-note" data-fit-year="">Năm {period.year}: đại vận (nền mười năm) ở
        cung {named(period.major.palace_id)}, tiểu hạn (riêng năm này) ở cung {named(period.minor.palace_id)}.</p>}
      {fit && active && pane==="chart" && <ChartSheet key={active.id} title="detail-title" closed={close} foot={detailRead}>
        <section data-chart-detail="" aria-labelledby="detail-title">
          {detailHead}
          {active.body && <span className="body-palace">Cung Thân</span>}
          {detailFacts}
        </section>
      </ChartSheet>}
      {fit && info && <ChartSheet title="info-title" closed={()=>{
        setInfo(false);
        viewport.current?.querySelector<HTMLButtonElement>("[data-chart-info]")?.focus({preventScroll:true});
      }}>
        <h2 id="info-title" tabIndex={-1}>Thông tin lá số</h2>
        <Heaven chart={chart} year={view.year}/>
      </ChartSheet>}
      <div className="chart-notes">
        {active && !fit && <section data-chart-detail="" aria-labelledby="detail-title">
          {detailHead}
          <button type="button" className="plain" data-close-detail="" onClick={close}>
            <Icon name="close"/>Đóng chi tiết
          </button>
          {active.body && <span className="body-palace">Cung Thân</span>}
          {detailRead}
          {detailFacts}
        </section>}
        <section className="chart-key">
          <h2>Chú giải</h2>
          <p><b>Chính tinh</b> in đậm, kèm độ sáng: M (Miếu), V (Vượng), Đ (Đắc), B (Bình), H (Hãm).</p>
          <p><b>Phụ tinh</b>: cột trái là cát tinh, cột phải là hung tinh. Hàng kế tiếp là vòng Thái Tuế (trái) và vòng Bác Sĩ (phải).</p>
          <p>Nhãn <b>Lộc, Quyền, Khoa, Kỵ</b> sau tên sao là tứ hóa năm sinh.
            {periodsEnabled && <> Nhãn có chữ <b>Lưu</b> là sao và tứ hóa của năm {chart.target_year}.</>}</p>
          <p>Số ở góc cung là tuổi bắt đầu đại vận của cung. Cuối cung ghi Tuần, Triệt và vòng Tràng sinh.</p>
          <p><b>Tam hợp</b> có viền xanh và nét liền. <b>Xung chiếu</b> có viền nâu và nét đứt. <b>Phi hóa</b> của cung đang xem là nét chấm.</p>
          <p>Nhãn “Thân” đánh dấu cung an Thân. “Vô chính diệu” nghĩa là cung không có chính tinh.</p>
        </section>
      </div>
    </div>
    <p className="chart-version">Quy tắc {chart.rules_version} · Lịch {chart.calendar_version}
      {period && <> · Lớp vận {period.version}</>}
    </p>
    </div>
    <div {...of("reading")}>{reading}</div>
    {chat && <div {...of("chat")}>{chat}</div>}
    <div {...of("more")}>
      <div className="more-links small-only" role="group" aria-label="Các phần khác">
        {(["year","pillars","chat"] as const).filter(name=>there[name]).map(name=>
          <button key={name} type="button" className="plain" onClick={()=>open(name)}><Icon name={paneIcons[name]}/>{paneNames[name]}</button>)}
        {another}
      </div>
      {more}
      <ChartExport chart={chart} locked={exportLocked} identity={identity} layers={exportLayers}/>
      <ChartReport chart={base.chart_version_id}/>
    </div>
  </article>;
}
