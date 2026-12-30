import {heavenLabels,type Chart,type Palace} from "./chart.ts";

type BoardProps={
  chart:Chart; grid:boolean; selected:string|null; lines:boolean;
  onSelect:(id:string)=>void;
};

// The API returns Tý through Hợi. These are drawing coordinates only, shared
// by the outer cells and the miniature map in the central four cells.
const slots=[
  [3,4,144,201],[2,4,96,201],[1,4,54,177],[1,3,30,135],
  [1,2,30,87],[1,1,54,45],[2,1,96,21],[3,1,144,21],
  [4,1,186,45],[4,2,210,87],[4,3,210,135],[4,4,186,177]
] as const;

function Connections({palaces,active}:{palaces:Palace[];active?:Palace}) {
  const point=(id:string)=>slots[palaces.findIndex(p=>p.id===id)]!;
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
    {palaces.map((p,i)=>{
      const [,,x,y]=slots[i]!;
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

export function Stars({palace,detail=false}:{palace:Palace;detail?:boolean}) {
  const {stars,markers}=palace;
  const empty=!stars.some(s=>s.kind==="major") && !markers.includes("Vô chính diệu");
  return <>
    {empty && <span className="chart-marker">Vô chính diệu</span>}
    {stars.map((star,i)=>{
      const transit=star.kind==="transit";
      const previous=stars[i-1];
      const group=!previous || (previous.kind==="transit")!==transit;
      return <span className="chart-star" key={i} data-kind={star.kind}>
        {group && <span className="star-kind">{transit?"Lưu tinh":"Sao gốc"}</span>}
        <span className="star-name" data-star={detail?undefined:star.name}>{star.name}</span>{" "}
        <span className="brightness">({star.brightness})</span>
        {detail && !transit && <span> · {star.kind==="major"?"Chính tinh":"Phụ tinh"}</span>}
      </span>;
    })}
    {markers.length>0 && <span className="chart-marker">{markers.join(" · ")}</span>}
  </>;
}

export function ChartBoard({chart,grid,selected,lines,onSelect}:BoardProps) {
  const {palaces,heaven}=chart;
  const active=palaces.find(p=>p.id===selected);
  return <div data-chart-view={grid?"grid":"list"}>
    <section className="heaven" aria-label="Thiên bàn">
      <h2>Thiên bàn</h2>
      <p>Năm {chart.target_year} · {heaven.age} tuổi</p>
      {grid && lines && <Connections palaces={palaces} active={active}/>}
      <dl>
        {Object.entries(heavenLabels).map(([k,label])=>
          <div key={k}><dt>{label}</dt><dd>{heaven[k as keyof typeof heavenLabels]}</dd></div>)}
      </dl>
    </section>
    {palaces.map((p,i)=>{
      const [col,row]=slots[i]!;
      const relation=active?.trine.includes(p.id)?"trine":active?.opposite===p.id?"opposite":undefined;
      return <button key={p.id} type="button" data-palace={p.id} data-relation={relation}
        style={grid?{gridColumn:col,gridRow:row}:undefined} aria-pressed={p.id===selected}
        onClick={()=>onSelect(p.id)}>
        <span className="branch">{p.branch}
          {p.id===selected && <span>Đang xem</span>}
          {relation && <span>{relation==="trine"?"Tam hợp":"Xung chiếu"}</span>}
        </span>
        <strong>{p.name}</strong>
        {p.body && <span className="body-palace">Cung Thân</span>}
        <Stars palace={p}/>
      </button>;
    })}
  </div>;
}
