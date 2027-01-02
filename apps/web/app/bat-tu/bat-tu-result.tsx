"use client";

import {useState} from "react";
import {PillarsTold} from "../pillars-reading";
import {readDate,type BatTu,type Count,type Parts,type Pillar,type PillarKey,type Relation} from "../../lib/bat-tu";

const short={year:"Năm",month:"Tháng",day:"Ngày",hour:"Giờ"};
const names:Record<string,string>={...short,annual:"Năm xem"};
const sources={can:"Thiên can",chi:"Địa chi",tang_can:"Tàng can"};

const hidden=(parts:Parts)=>parts.hidden.map(item=><span key={item.stem} className="bat-tu-line">
  {item.stem} ({item.element}) · {item.ten_god}</span>);

function Relations({items}:{items:Relation[]}) {
  if (!items.length) return <p>Không thấy cặp hợp, xung, hình, hại nào.</p>;
  return <ul>{items.map((item,index)=><li key={index}><b>{item.kind}</b>: {item.pillars.map((key,i)=>
    `${item.names[i]} (${names[key]??key})`).join(" – ")}</li>)}</ul>;
}

/** The eight signs, and how many of them belong to each element. */
export function EightSigns({pillars,elements}:{
  pillars:Pick<Pillar,"key"|"stem"|"branch"|"stem_element"|"branch_element">[];elements:Pick<Count,"element"|"visible"|"hidden">[];
}) {
  const most=Math.max(1,...elements.map(item=>item.visible+item.hidden));
  return <div className="bat-tu-signs">
    <ol className="bat-tu-eight" aria-label="Bốn trụ">{pillars.map(item=><li key={item.key} data-me={item.key==="day"||undefined}>
      <span>{short[item.key]}</span><b data-element={item.stem_element}>{item.stem}</b><b data-element={item.branch_element}>{item.branch}</b>
      <small>{item.stem_element} · {item.branch_element}</small></li>)}</ol>
    <ul className="bat-tu-five" aria-label="Số chữ của mỗi hành, kể cả tàng can">{elements.map(item=><li key={item.element}>
      <span>{item.element}</span><i data-element={item.element} style={{width:`${100*(item.visible+item.hidden)/most}%`}}/>
      <b>{item.visible+item.hidden} chữ</b></li>)}</ul>
  </div>;
}

/** What the pillars say, then the pillars themselves. inside is under a title of a saved chart, where the tables start closed. */
export function BatTuResult({data,inside=false}:{data:BatTu;inside?:boolean}) {
  const [chosen,setChosen]=useState<PillarKey>("day");
  const {pillars,luck,annual,day_master:master,terms,birth}=data;
  const pillar=pillars.find(item=>item.key===chosen)??pillars[0];
  const most=Math.max(1,...data.elements.map(item=>item.visible+item.hidden));
  const {day,month,year,is_leap_month:leap}=birth.lunar;
  const rows:[string,(parts:Parts)=>React.ReactNode][]=[
    ["Thiên can",p=><><strong>{p.stem}</strong><span className="bat-tu-line">{p.stem_element}</span></>],
    ["Địa chi",p=><><strong>{p.branch}</strong><span className="bat-tu-line">{p.branch_element}</span></>],
    ["Thập Thần",p=>p.ten_god],
    ["Tàng Can",hidden],
    ["Nạp âm",p=>p.nap_am],
  ];
  const tables=<section aria-labelledby="bat-tu-result">
    <h2 id="bat-tu-result">Bốn trụ</h2>
    <p>Sinh ngày {readDate(birth.solar)} dương lịch ({day}/{month}/{year}{leap?" nhuận":""} âm lịch).
      Nhật Chủ, tức chữ đại diện cho bạn, là <b>{master.stem} {master.element}</b> ({master.polarity}).</p>
    {data.warnings.map(warning=><p key={warning} className="tool-note">{warning}</p>)}
    <p>Tiết khí trước giờ sinh: {terms.previous.name}, {readDate(terms.previous.at)}.
      Tiết kế tiếp: {terms.next.name}, {readDate(terms.next.at)}.</p>
    <p>Chọn tên một trụ để xem từng yếu tố đến từ đâu.</p>
    <div className="tool-scroll" role="region" aria-label="Bảng bốn trụ" tabIndex={0}>
      <table className="bat-tu-pillars">
        <thead><tr><th scope="col"><span className="bat-tu-hidden">Yếu tố</span></th>{pillars.map(item=>
          <th scope="col" key={item.key}><button type="button" aria-pressed={item.key===pillar?.key}
            aria-label={item.label} onClick={()=>setChosen(item.key)}>{short[item.key]}</button></th>)}</tr></thead>
        <tbody>{rows.map(([name,show])=><tr key={name}><th scope="row">{name}</th>
          {pillars.map(item=><td key={item.key}>{show(item)}</td>)}</tr>)}</tbody>
      </table>
    </div>
    <p>Thập Thần là tên gọi quan hệ ngũ hành giữa một chữ và Nhật Chủ. Tàng Can là các can ẩn trong địa chi.
      Nạp âm là hành gắn với cả cặp can chi.</p>

    {pillar && <div aria-live="polite">
      <h2>{pillar.label}: {pillar.stem} {pillar.branch}</h2>
      <ul>
        <li>Thiên can {pillar.stem}: hành {pillar.stem_element}, {pillar.polarity}, {pillar.ten_god}.</li>
        <li>Địa chi {pillar.branch}: hành {pillar.branch_element}.</li>
        {pillar.hidden.map(item=><li key={item.stem}>Tàng can {item.stem} trong {pillar.branch}: hành {item.element},
          {" "}{item.ten_god}.</li>)}
        <li>Nạp âm của cặp {pillar.stem} {pillar.branch}: {pillar.nap_am}.</li>
      </ul>
      <Relations items={data.relations.filter(item=>item.pillars.includes(pillar.key))}/>
    </div>}

    <h2>Ngũ hành</h2>
    <p>Đếm số chữ thuộc mỗi hành, chưa tính nặng nhẹ. Tàng can đếm riêng.</p>
    <div className="tool-scroll" role="region" aria-label="Bảng ngũ hành" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Hành</th><th scope="col">Chữ hiện</th><th scope="col">Tàng can</th>
          <th scope="col">Đến từ</th></tr></thead>
        <tbody>{data.elements.map(item=><tr key={item.element}>
          <th scope="row">{item.element}
            <span className="bat-tu-bar" aria-hidden="true">
              <span style={{width:`${100*item.visible/most}%`}}/><span style={{width:`${100*item.hidden/most}%`}}/>
            </span></th>
          <td>{item.visible}</td><td>{item.hidden}</td>
          <td>{item.sources.map((from,index)=><span key={index} className="bat-tu-line">
            {short[from.pillar]}: {sources[from.source]} {from.name}</span>)}{!item.sources.length && "Không có"}</td>
        </tr>)}</tbody>
      </table>
    </div>

    <h2>Hợp, xung, hình, hại giữa các trụ</h2>
    <Relations items={data.relations}/>

    <h2>Đại vận</h2>
    <p>Đại vận là các chặng 10 năm. {luck.reason}</p>
    <p>Khởi vận{luck.approximate?" (ước chừng, vì giờ sinh chưa chính xác)":""}: {luck.years} năm {luck.months} tháng{" "}
      {luck.days} ngày sau khi sinh, từ {readDate(luck.start_date)}. Tính theo khoảng cách tới tiết {luck.term.name},
      ba ngày bằng một năm.</p>
    <ol className="bat-tu-luck">{luck.pillars.map(item=><li key={item.from_year} aria-current={item.current?"true":undefined}>
      <b>{item.stem} {item.branch}</b>
      <span>{item.from_year}–{item.to_year}, từ {item.from_age} tuổi</span>
      <span>{item.ten_god} · {item.nap_am}</span>
      {item.current && <span className="tool-tag">Đang ở năm xem</span>}
    </li>)}</ol>

    {annual && <>
      <h2>Năm xem {annual.year}: {annual.stem} {annual.branch}</h2>
      <p>Năm Bát Tự này tính từ {readDate(annual.starts)} đến {readDate(annual.ends)} (hai lần Lập Xuân).</p>
      <ul>
        <li>Can {annual.stem} ({annual.stem_element}): {annual.ten_god}.</li>
        <li>Chi {annual.branch} ({annual.branch_element}), tàng can:{hidden(annual)}</li>
        <li>Nạp âm: {annual.nap_am}.</li>
      </ul>
      <p>Quan hệ giữa năm xem và bốn trụ:</p>
      <Relations items={annual.relations}/>
    </>}

    <p className="tool-note">{data.strength}</p>
  </section>;
  return <>
    {!inside && <h2 id="bat-tu-told" tabIndex={-1}>Tám chữ của bạn</h2>}
    <EightSigns pillars={pillars} elements={data.elements}/>
    <PillarsTold told={data.reading}/>
    <details className="year-tables"><summary>Bảng bốn trụ, ngũ hành, hợp xung và đại vận</summary>{tables}</details>
  </>;
}
