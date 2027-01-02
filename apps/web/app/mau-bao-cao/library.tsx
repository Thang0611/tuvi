"use client";

import {reportApi,systemNames,type ReportTemplate} from "../../lib/reports";
import {LoadState,useLoaded} from "../loaded";
import {samples} from "./samples";
import "./templates.css";

const nobody=()=>{};
const load=async(signal:AbortSignal)=>({list:await reportApi.templates(signal)});

export function TemplateLibrary() {
  const {data,error,reload}=useLoaded(load,nobody);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  if (!data.list) return <p>Nơi này chưa làm báo cáo PDF.</p>;
  return <>
    <ul className="templates">
      {data.list.map(item=><li key={item.id} data-template={item.id}><Card item={item}/></li>)}
      <li data-template="hai-nguoi">
        <h2>Hai người</h2>
        <p>Báo cáo đặt lá số của hai người cạnh nhau.</p>
        <p><strong>Sẽ có sau khi hai bên đồng ý chia sẻ.</strong> Hiện chưa chọn được.</p>
        <dl><dt>Số lá số cần</dt><dd>2</dd></dl>
      </li>
    </ul>
    <p><a href="/ho-so">Mở hồ sơ để làm báo cáo</a></p>
  </>;
}

function Card({item}:{item:ReportTemplate}) {
  return <>
    <h2>{item.name}</h2>
    <p>{item.summary}</p>
    <dl>
      <dt>Số lá số cần</dt><dd>{item.charts}</dd>
      <dt>Hệ cần dùng</dt><dd>{item.systems.map(system=>systemNames[system]).join(", ")}</dd>
      <dt>Điều kiện</dt><dd>{item.conditions}</dd>
    </dl>
    <h3>Mục lục</h3>
    <ol>{item.contents.map(chapter=><li key={chapter}>{chapter}</li>)}</ol>
    <details>
      <summary>Xem mẫu giả lập: {item.name}</summary>
      <p className="shop-small">Toàn bộ là dữ liệu bịa, chỉ để thấy cách trình bày. Không phải lá số của ai.</p>
      {(samples[item.id]??[]).map(page=><section key={page.title} className="template-page">
        <h3>{page.title}</h3>
        {page.lines.map(line=><p key={line}>{line}</p>)}
      </section>)}
    </details>
  </>;
}
