import {palaceSlots} from "./chart-layout.ts";
import type {Chart,Flight,Hoa,Palace,Star} from "./chart.ts";
import {basisRows,birthRows,flightText,groupStars,heavenRows,hoaKeys,incomingFlights,landingText,originRows,palaceName,
  pillarRows,ringLabels,ruleRows,type Row} from "./chart-facts.ts";
import type {PeriodView,TransitStar} from "./periods.ts";

export type BoardLayers=Partial<Pick<PeriodView,"annotations"|"transit"|"hoa"|"year">> & {
  rings?:boolean; flights?:boolean;
};
type BoardProps=BoardLayers & {
  chart:Chart; grid:boolean; selected:string|null; lines:boolean; onSelect:(id:string)=>void;
};

// Miniature map of the twelve branches. Lines show the selected palace's trine and opposite
// palaces. Dotted curves show where its four transformations fly.
function Connections({palaces,active,flights}:{palaces:Palace[];active?:Palace;flights:boolean}) {
  const point=(id:string)=>palaceSlots[palaces.findIndex(p=>p.id===id)]!;
  const start=active && point(active.id);
  return <svg data-chart-lines="" viewBox="0 0 240 222" aria-hidden="true" fill="none">
    <circle cx="120" cy="111" r="71" stroke="currentColor" opacity=".55"/>
    <circle cx="120" cy="111" r="62" stroke="currentColor" strokeDasharray="1 5"/>
    {!active && <path d="M120 69 Q122 109 162 111 Q122 113 120 153 Q118 113 78 111 Q118 109 120 69" fill="currentColor"/>}
    {active && start && [...active.trine,active.opposite].map(id=>{
      const end=point(id);
      return <line key={id} data-from={active.id} data-to={id}
        x1={start[2]} y1={start[3]} x2={end[2]} y2={end[3]}
        stroke={id===active.opposite?"white":"currentColor"} strokeWidth="2"
        strokeDasharray={id===active.opposite?"5 4":undefined}/>;
    })}
    {active && start && flights && active.flights.map((flight,i)=>{
      if (flight.to===active.id)
        return <circle key={i} data-flight={hoaKeys[flight.type]} data-flight-to={flight.to}
          cx={start[2]} cy={start[3]} r={15+i*3} strokeWidth="2" strokeDasharray="2 3"/>;
      const end=point(flight.to);
      // Bend each curve by a different amount so flights to the same palace stay apart.
      const bend=.12+i*.07;
      const cx=(start[2]+end[2])/2+(end[3]-start[3])*bend;
      const cy=(start[3]+end[3])/2-(end[2]-start[2])*bend;
      return <path key={i} data-flight={hoaKeys[flight.type]} data-flight-to={flight.to}
        d={`M${start[2]} ${start[3]} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${end[2]} ${end[3]}`}
        strokeWidth="2" strokeDasharray="2 3"/>;
    })}
    {palaces.map((p,i)=>{
      const [,,x,y]=palaceSlots[i]!;
      const selected=active?.id===p.id;
      const linked=active?.trine.includes(p.id) || active?.opposite===p.id;
      return <g key={p.id} transform={`translate(${x} ${y})`}>
        <rect width="46" height="22" x="-23" y="-11" rx="11"
          fill={selected?"currentColor":"#074a47"} stroke={linked?"currentColor":"none"}/>
        <text y="4.5" fontSize="13" textAnchor="middle" fill={selected?"#172f37":"#fffefa"}>{p.branch}</text>
      </g>;
    })}
  </svg>;
}

function HoaBadge({type,children}:{type:Hoa;children?:React.ReactNode}) {
  return <span className="hoa" data-hoa={hoaKeys[type]}>{children??type}</span>;
}

type AnyStar=Pick<Star,"name"|"brightness"> & {kind:"major"|"minor"|"transit";hoa?:Hoa|null};
// One star. The grid abbreviates brightness to its initial, the list and the detail spell it out.
function StarItem({star,compact,hook}:{star:AnyStar;compact:boolean;hook:boolean}) {
  const {brightness}=star;
  return <span className="chart-star" data-kind={star.kind}>
    <span className="star-name" data-star={hook?star.name:undefined}>{star.name}</span>
    {brightness && <>{" "}{compact ?
      <abbr className="brightness" title={brightness}>({[...brightness][0]})</abbr> :
      <span className="brightness">({brightness})</span>}</>}
    {star.hoa && <>{" "}<HoaBadge type={star.hoa}>{compact?star.hoa:`Hóa ${star.hoa}`}</HoaBadge></>}
  </span>;
}

function Marks({palace}:{palace:Palace}) {
  const marks=palace.markers.filter(marker=>marker!=="Vô chính diệu");
  return marks.length ? <span className="void-marks">
    {marks.map(marker=><span className="void-mark" key={marker}>{marker}</span>)}
  </span> : null;
}

type Layer={rings:boolean; flights:boolean; transit:TransitStar[]; hoa:PeriodView["hoa"][string]};
type CellProps=Layer & {palace:Palace; active?:Palace; annotations:string[]};

function selfFlights(palace:Palace) {
  return palace.flights.filter(flight=>flight.to===palace.id);
}

// Dense cell of the traditional board: majors on top, lucky minors left, unlucky right.
function GridCell({palace:p,active,rings,flights,transit,hoa,annotations}:CellProps) {
  const stars=groupStars(p);
  const landed:Flight[]=flights && active && active.id!==p.id ? active.flights.filter(f=>f.to===p.id) : [];
  const own=flights ? selfFlights(p) : [];
  const item=(star:AnyStar,i:number)=><StarItem key={i} star={star} compact hook/>;
  return <>
    <span className="cell-major">
      {stars.major.map(item)}
      {!stars.major.length && <span className="no-major">Vô chính diệu</span>}
    </span>
    <span className="cell-minor">
      <span className="cell-col" data-nature="good">{stars.good.map(item)}</span>
      <span className="cell-col" data-nature="bad">{stars.bad.map(item)}</span>
    </span>
    {rings && stars.thai_tue.length+stars.bac_si.length>0 && <span className="cell-rings">
      <span className="cell-col" data-ring="thai_tue">{stars.thai_tue.map(item)}</span>
      <span className="cell-col" data-ring="bac_si">{stars.bac_si.map(item)}</span>
    </span>}
    {transit.length+hoa.length>0 && <span className="cell-transit">
      {transit.map(item)}
      {hoa.map(entry=><span className="year-hoa" key={entry.type}>
        <HoaBadge type={entry.type}>Lưu {entry.type}</HoaBadge> {entry.star}
      </span>)}
    </span>}
    {own.length+landed.length>0 && <span className="cell-flights">
      {own.map(f=><span className="flight" data-flight={hoaKeys[f.type]} data-self="" key={"s"+f.type}>
        <HoaBadge type={f.type}>Tự hóa {f.type}</HoaBadge> {f.star}
      </span>)}
      {landed.map(f=><span className="flight" data-flight={hoaKeys[f.type]} key={"l"+f.type}>
        <HoaBadge type={f.type}>{active!.name} phi {f.type}</HoaBadge> {f.star}
      </span>)}
    </span>}
    {annotations.map(label=><span className="chart-marker" key={label}>{label}</span>)}
    <span className="cell-foot"><Marks palace={p}/><span className="life-stage">{p.life_stage}</span></span>
  </>;
}

function Group({label,kind,children}:{label:string;kind?:string;children:React.ReactNode}) {
  return <span className="star-group" data-group={kind}>
    <span className="star-kind">{label}</span>{children}
  </span>;
}

/** Every fact of one palace, with a label for each group. Shared by the list and the detail. */
export function PalaceFacts({chart,palace:p,rings=true,flights=true,transit=[],hoa=[],detail=false}:
    Partial<Layer> & {chart:Chart; palace:Palace; detail?:boolean}) {
  const stars=groupStars(p);
  const item=(star:AnyStar,i:number)=><StarItem key={i} star={star} compact={false} hook={!detail}/>;
  const incoming=detail ? incomingFlights(chart,p.id) : [];
  return <>
    <span className="palace-meta">
      <span>Đại vận của cung: {p.major_period.start_age}–{p.major_period.end_age} tuổi</span>
      <span>Tràng sinh: <span className="life-stage">{p.life_stage}</span></span>
    </span>
    <Marks palace={p}/>
    <Group label="Chính tinh" kind="major">
      {stars.major.map(item)}
      {!stars.major.length && <span className="no-major">Vô chính diệu</span>}
    </Group>
    {stars.good.length>0 && <Group label="Phụ tinh cát" kind="good">{stars.good.map(item)}</Group>}
    {stars.bad.length>0 && <Group label="Phụ tinh hung" kind="bad">{stars.bad.map(item)}</Group>}
    {rings && (["thai_tue","bac_si"] as const).map(ring=>stars[ring].length>0 &&
      <Group key={ring} label={ringLabels[ring]} kind={ring}>{stars[ring].map(item)}</Group>)}
    {transit.length>0 && <Group label="Lưu tinh" kind="transit">{transit.map(item)}</Group>}
    {hoa.length>0 && <Group label="Lưu tứ hóa" kind="year-hoa">
      {hoa.map(entry=><span className="year-hoa" key={entry.type}>
        <HoaBadge type={entry.type}>Lưu Hóa {entry.type}</HoaBadge> {entry.star}
      </span>)}
    </Group>}
    {flights && <Group label="Phi hóa từ cung này" kind="flights">
      {p.flights.map(f=><span className="flight" data-flight={hoaKeys[f.type]} data-self={f.to===p.id?"":undefined} key={f.type}>
        {flightText(chart,p,f)}
      </span>)}
    </Group>}
    {detail && <Group label="Phi hóa đến cung này" kind="incoming">
      {incoming.map(({from,flight})=><span className="flight" data-flight={hoaKeys[flight.type]} key={from.id+flight.type}>
        {from.name}: Hóa {flight.type} ({flight.star})
      </span>)}
      {!incoming.length && <span className="flight">Không có cung nào phi hóa đến.</span>}
    </Group>}
  </>;
}

// Label and value pairs, two to a line when both are short. "inline" runs them together
// as one paragraph for facts that are read rarely.
function Rows({rows,inline=false}:{rows:Row[];inline?:boolean}) {
  return <dl className={inline?"heaven-inline":undefined}>{rows.map((row,i)=>
    <div key={i} data-wide={!inline && row.label.length+row.text.length>24?"":undefined}>
      <dt>{row.label}</dt><dd>{row.text}</dd>
    </div>)}</dl>;
}

// Four short facts side by side: the pillars, or the four transformations.
function Tiles({items}:{items:{label:string;text:string;note?:string;hoa?:Hoa}[]}) {
  return <dl className="heaven-tiles">{items.map((item,i)=><div key={i}>
    <dt>{item.hoa?<HoaBadge type={item.hoa}>{item.label}</HoaBadge>:item.label}</dt>
    <dd>{item.text}{item.note && <span>{item.note}</span>}</dd>
  </div>)}</dl>;
}

/** The full table of the middle part. The tight board opens it in a tray. */
export function Heaven({chart,year,children}:{chart:Chart;year:BoardLayers["year"];children?:React.ReactNode}) {
  return <section className="heaven" aria-label="Thiên bàn">
    <div className="heaven-head">
      <div>
        <h2>Thiên bàn</h2>
        <p className="heaven-year">Năm {chart.target_year} · {year && <>{year.can_chi} · </>}{chart.heaven.age} tuổi</p>
      </div>
      {children}
    </div>
    <div className="heaven-facts">
      <div className="heaven-group">
        <h3>Thông tin sinh</h3>
        <Rows rows={birthRows(chart)}/>
        <Tiles items={pillarRows(chart)}/>
        <Rows rows={basisRows(chart)}/>
      </div>
      <div className="heaven-group">
        <h3>Mệnh bàn</h3>
        <Rows rows={heavenRows(chart)}/>
      </div>
      <div className="heaven-group">
        <h3>Tứ hóa năm sinh</h3>
        <Tiles items={chart.tu_hoa.natal.map(item=>({
          label:"Hóa "+item.type,text:item.star,note:palaceName(chart,item.palace_id),hoa:item.type}))}/>
        <Rows rows={originRows(chart)}/>
      </div>
      {year && year.hoa.length>0 && <div className="heaven-group">
        <h3>Lưu tứ hóa năm {chart.target_year}</h3>
        <Rows inline rows={year.hoa.map(item=>({label:item.type,text:landingText(chart,item)}))}/>
      </div>}
      <div className="heaven-group">
        <h3>Quy ước và phiên bản</h3>
        <Rows inline rows={ruleRows(chart)}/>
      </div>
    </div>
  </section>;
}

function label(p:Palace,selected:boolean,relation?:string) {
  const major=p.stars.filter(star=>star.kind==="major").map(star=>star.name).join(", ");
  return [
    `Cung ${p.name}, ${p.stem} ${p.branch}`,
    ...(p.body?["cung Thân"]:[]),
    `chính tinh: ${major || "vô chính diệu"}`,
    ...(selected?["đang xem"]:[]),
    ...(relation?[relation==="trine"?"tam hợp với cung đang xem":"xung chiếu cung đang xem"]:[]),
  ].join(", ")+". Mở chi tiết.";
}

/**
 * The whole board on a telephone: four real columns in the width there is, never a wide board drawn small. A palace
 * keeps its name, its branch and its main stars. Everything else of a palace opens with a tap.
 */
export function FitBoard({chart,selected,onSelect,onInfo,year=null}:{
  chart:Chart;selected:string|null;onSelect:(id:string)=>void;onInfo:()=>void;year?:BoardLayers["year"];
}) {
  const {nap_am,cuc}=chart.heaven;
  return <div data-chart-view="fit">
    <section className="fit-middle" aria-label="Thiên bàn">
      <p><b>{chart.target_year}</b>{year && <span>{year.can_chi}</span>}</p>
      <p><span>{nap_am}</span><span>{cuc}</span></p>
      <button type="button" data-chart-info="" onClick={onInfo}>Thông tin lá số</button>
    </section>
    {chart.palaces.map((p,i)=>{
      const [col,row]=palaceSlots[i]!;
      const major=p.stars.filter(star=>star.kind==="major").slice(0,2);
      const marks=[...(p.body?["Thân"]:[]),...p.markers.filter(marker=>marker!=="Vô chính diệu")];
      return <button key={p.id} type="button" data-palace={p.id} style={{gridColumn:col,gridRow:row}}
        aria-pressed={p.id===selected} aria-label={label(p,p.id===selected)} onClick={()=>onSelect(p.id)}>
        <span className="fit-top"><span>{p.branch}</span>{marks.map(mark=><span className="fit-mark" key={mark}>{mark}</span>)}</span>
        <strong>{p.name}</strong>
        {major.map(star=><span className="fit-star" key={star.name}>{star.name}</span>)}
        {!major.length && <span className="no-major">Vô chính diệu</span>}
      </button>;
    })}
  </div>;
}

export function ChartBoard({chart,grid,selected,lines,onSelect,annotations={},transit={},hoa={},year=null,
    rings=true,flights=true}:BoardProps) {
  const {palaces}=chart;
  const active=palaces.find(p=>p.id===selected);
  return <div data-chart-view={grid?"grid":"list"}>
    <Heaven chart={chart} year={year}>
      {grid && lines && <Connections palaces={palaces} active={active} flights={flights}/>}
    </Heaven>
    {palaces.map((p,i)=>{
      const [col,row]=palaceSlots[i]!;
      const relation=active?.trine.includes(p.id)?"trine":active?.opposite===p.id?"opposite":undefined;
      const layer={palace:p,rings,flights,transit:transit[p.id]??[],hoa:hoa[p.id]??[]};
      return <button key={p.id} type="button" data-palace={p.id} data-relation={relation}
        style={grid?{gridColumn:col,gridRow:row}:undefined} aria-pressed={p.id===selected}
        aria-label={label(p,p.id===selected,relation)} onClick={()=>onSelect(p.id)}>
        <span className="cell-top">
          <span className="branch">{p.stem} {p.branch}</span>
          {p.body && <span className="body-palace">{grid?<><span className="sr">Cung </span>Thân</>:"Cung Thân"}</span>}
          {grid && <span className="cell-age" title="Tuổi bắt đầu đại vận của cung">{p.major_period.start_age}</span>}
        </span>
        <strong>{p.name}</strong>
        {(p.id===selected || relation) && <span className="cell-state">
          {p.id===selected?"Đang xem":relation==="trine"?"Tam hợp":"Xung chiếu"}
        </span>}
        {grid ? <GridCell {...layer} active={active} annotations={annotations[p.id]??[]}/> : <>
          <PalaceFacts chart={chart} {...layer}/>
          {annotations[p.id]?.map(text=><span className="chart-marker" key={text}>{text}</span>)}
        </>}
      </button>;
    })}
  </div>;
}
