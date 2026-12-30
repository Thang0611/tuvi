"use client";

import {useCallback,useState} from "react";
import {adminApi,alertNames,everyDay,missingNames,number,scaleTop,today,when,type BackupRun,
  type Day} from "../lib/admin";
import {LoadState,useAdminData,type Guarded} from "./admin-data";

const ranges=[7,30,90];
const short=(day:string)=>`${day.slice(8)}/${day.slice(5,7)}`;

export function AdminMetrics({sessionLost,guarded}:{sessionLost:()=>void;guarded:Guarded}) {
  const [days,setDays]=useState(7);
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.metrics(days,signal)),[guarded,days]);
  const {data,error,reload}=useAdminData(load,sessionLost);
  const daily=data?everyDay(data.daily,data.days,today()):[];
  const rate=data?.requests.error_rate;
  return <section className="account-card admin-metrics" aria-label="Vận hành"
    aria-busy={data!==null && data.days!==days}>
    <h2>Vận hành</h2>
    <div className="account-actions">
      <label>Khoảng thời gian
        <select value={days} onChange={event=>setDays(Number(event.currentTarget.value))}>
          {ranges.map(value=><option key={value} value={value}>{value} ngày gần nhất</option>)}
        </select>
      </label>
      <button className="plain" type="button" onClick={reload}>Làm mới</button>
    </div>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && <>
      <h3>Cảnh báo</h3>
      {data.alerts.length===0?<p data-admin-alerts="0">Không có cảnh báo.</p>:
        <ul className="admin-alerts" data-admin-alerts={data.alerts.length}>
          {data.alerts.map(code=><li key={code} data-alert={code}>
            <span aria-hidden="true">!</span>
            <span><strong>{alertNames[code]??code}</strong> <small>Mục {code} trong ops/recovery.md</small></span>
          </li>)}
        </ul>}
      <dl className="admin-tiles">
        <div><dt>Yêu cầu</dt><dd>{number(data.requests.total)}</dd></div>
        <div><dt>Lỗi máy chủ</dt><dd>{number(data.requests.errors)}</dd></div>
        <div><dt>Tỷ lệ lỗi</dt><dd>{rate==null?"Chưa có":`${(rate*100).toLocaleString("vi-VN",{maximumFractionDigits:2})}%`}</dd></div>
        <div><dt>Yêu cầu xóa đang chờ</dt><dd>{number(data.operations.deletions_pending)}</dd></div>
      </dl>
      <DayChart title="Lỗi máy chủ mỗi ngày" unit="lỗi" days={daily} field="errors"/>
      <DayChart title="Yêu cầu mỗi ngày" unit="yêu cầu" days={daily} field="requests"/>
      <details>
        <summary>Bảng số liệu theo ngày</summary>
        <DataTable label="Số liệu theo ngày" head={["Ngày","Yêu cầu","Lỗi máy chủ","Xem trước","Lá số mới"]}
          rows={daily.toReversed().map(item=>[item.day.split("-").reverse().join("/"),
            item.requests,item.errors,item.preview,item.chart])}/>
      </details>
      <h3>Theo phiên bản quy tắc</h3>
      {data.events.length===0?<p>Chưa có lượt dùng trong khoảng này.</p>:
        <DataTable label="Lượt dùng theo phiên bản quy tắc"
          head={["Phiên bản","Xem trước","Lá số mới","Đọc lá số","Đọc vận","Lưu hồ sơ","Mở hồ sơ"]}
          rows={data.events.map(item=>[item.rules_version,item.preview,item.chart,item.chart_read,
            item.period_read,item.profile,item.profile_read])}/>}
      <h3>Theo đường dẫn API</h3>
      {data.routes.length===0?<p>Chưa có yêu cầu trong khoảng này.</p>:
        <DataTable label="Yêu cầu theo đường dẫn" head={["Đường dẫn","Bản dựng","Yêu cầu","Lỗi","95% nhanh hơn"]}
          rows={data.routes.map(item=>[item.route,item.build.slice(0,8),item.requests,item.errors,
            item.p95_ms===null?"Chưa có":item.p95_ms>2000?"Trên 2.000 ms":`${number(item.p95_ms)} ms`])}/>}
      <h3>Sao lưu và phục hồi</h3>
      <Run name="Sao lưu" run={data.operations.backup}/>
      <Run name="Bản sao ngoài máy chủ" run={data.operations.offsite}/>
      <Run name="Diễn tập phục hồi" run={data.operations.drill}/>
      <p>Chưa có số liệu về {data.not_available.map(name=>missingNames[name]??name).join(", ")}.
        {" "}Các phần đó chưa được xây dựng, không phải bằng 0.</p>
    </>}
  </section>;
}

function Run({name,run}:{name:string;run:BackupRun|null}) {
  return <p data-admin-run={run?run.ok?"ok":"failed":"none"}><strong>{name}.</strong> {run?
    `${run.ok?"Thành công":"Bị lỗi"} lúc ${when(run.finished_at)}, ${run.seconds.toLocaleString("vi-VN")} giây${
      run.bytes===null?"":`, ${number(Math.ceil(run.bytes/1024))} KB`}.`:"Chưa chạy lần nào."}</p>;
}

export function DataTable({label,head,rows}:{label:string;head:string[];rows:(string|number)[][]}) {
  return <div className="admin-table" role="region" aria-label={label} tabIndex={0}>
    <table>
      <thead><tr>{head.map((name,i)=><th key={name} scope="col"
        className={i>0 && typeof rows[0]?.[i]==="number"?"admin-number":undefined}>{name}</th>)}</tr></thead>
      <tbody>{rows.map(row=><tr key={row.slice(0,2).join(" ")}>{row.map((cell,i)=>i===0?
        <th key={i} scope="row">{cell}</th>:
        <td key={i} className={typeof cell==="number"?"admin-number":undefined}>
          {typeof cell==="number"?number(cell):cell}</td>)}</tr>)}</tbody>
    </table>
  </div>;
}

/** One series per chart. Pointer and arrow keys read a day; the table below holds every value. */
function DayChart({title,unit,days,field}:{title:string;unit:string;days:Day[];field:"requests"|"errors"}) {
  const [active,setActive]=useState<number|null>(null);
  const values=days.map(day=>day[field]);
  const top=scaleTop(values);
  const total=values.reduce((sum,value)=>sum+value,0);
  const last=days.length-1;
  const current=active===null?undefined:days[active];
  return <figure className="admin-chart" data-field={field}>
    <figcaption>{title}</figcaption>
    <div className="admin-plot" tabIndex={0} role="img"
      aria-label={`${title}. Tổng ${number(total)} ${unit}, ngày cao nhất ${number(Math.max(0,...values))}.${
        current?` Ngày ${short(current.day)}: ${number(current[field])} ${unit}.`:""}`}
      onPointerMove={event=>{
        const box=event.currentTarget.getBoundingClientRect();
        const index=Math.floor((event.clientX-box.left)/box.width*days.length);
        setActive(Math.min(last,Math.max(0,index)));
      }}
      onPointerLeave={()=>setActive(null)} onBlur={()=>setActive(null)}
      onKeyDown={event=>{
        const step={ArrowLeft:-1,ArrowRight:1}[event.key];
        if (event.key==="Escape") setActive(null);
        if (!step) return;
        event.preventDefault();
        setActive(active===null?last:Math.min(last,Math.max(0,active+step)));
      }}>
      <span className="admin-scale">{number(top)}</span>
      {days.map((day,i)=><span key={day.day} className="admin-slot">
        <span className={active===i?"admin-bar active":"admin-bar"} style={{blockSize:`${day[field]/top*100}%`}}/>
      </span>)}
      {active!==null && current && <span className="admin-tip"
        style={{insetInlineStart:`${(active+.5)/days.length*100}%`}}
        data-side={active<days.length/3?"start":active>days.length*2/3?"end":"middle"}>
        <strong>{number(current[field])}</strong> {unit}, {short(current.day)}
      </span>}
    </div>
    <div className="admin-days" aria-hidden="true"><span>{short(days[0]?.day??"")}</span><span>{short(days[last]?.day??"")}</span></div>
  </figure>;
}
