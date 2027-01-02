import {plainDate} from "../../lib/birth";
import {monthName,type Luck} from "../../lib/luck";
import {YearView} from "../year-reading";

export type MonthPick={month:number;leap:boolean};
type Go=(part:{year?:number;month?:MonthPick})=>void;

/** The periods of one life around a year: first what the year says, then the tables. go asks for another year or the days of a month. */
export function LuckResult({found,chosen,title,go}:{found:Luck;chosen:MonthPick|null;title:React.Ref<HTMLHeadingElement>;go:Go}) {
  return <div data-luck={found.year}>
    <h2 tabIndex={-1} ref={title}>Năm {found.year} ({found.can_chi}), {found.age} tuổi</h2>
    <YearView key={found.year} reading={found.reading} canChi={found.can_chi} age={found.age} go={year=>go({year})}/>
    <details className="year-tables" open={chosen!==null||undefined}><summary>Bảng đại vận, từng năm, từng tháng và từng ngày</summary>
      <LuckTables found={found} chosen={chosen} go={go}/></details>
  </div>;
}

export function LuckTables({found,chosen,go}:{found:Luck;chosen:MonthPick|null;go:Go}) {
  return <>
    <p className="tool-note">{found.birth.polarity}, {found.birth.cuc}. Quy tắc chưa được chuyên gia đối chứng, chỉ để tham khảo. Trang nêu cung và sao, không chấm điểm năm tốt xấu.</p>
    <h3>Các đại vận</h3>
    <div className="tool-scroll"><table><thead><tr><th scope="col">Tuổi</th><th scope="col">Năm</th><th scope="col">Cung</th><th scope="col">Chính tinh</th></tr></thead>
      <tbody>{found.decades.map(item=><tr key={item.start_age} data-now={item.now||undefined}>
        <th scope="row">{item.start_age}–{item.end_age} {item.now && <span className="tool-tag">đang xem</span>}</th>
        <td>{item.start_year<=2100 && item.start_age>0
          ?<button type="button" className="tool-link" onClick={()=>go({year:item.start_year})}>{item.start_year}–{item.end_year}</button>
          :`${item.start_year}–${item.end_year}`}</td>
        <td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>)}</tbody></table></div>

    <h3>Từng năm trong đại vận này</h3>
    <div className="tool-scroll"><table><thead><tr><th scope="col">Năm</th><th scope="col">Tuổi</th><th scope="col">Cung hạn năm</th><th scope="col">Chính tinh</th></tr></thead>
      <tbody>{found.years.map(item=><tr key={item.year} data-now={item.year===found.year||undefined}>
        <th scope="row"><button type="button" className="tool-link" aria-pressed={item.year===found.year} onClick={()=>go({year:item.year})}>{item.year}</button> {item.can_chi}</th>
        <td>{item.age}</td><td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>)}</tbody></table></div>

    <h3>Các tháng âm của năm {found.year}</h3>
    <p>Bấm vào một tháng để xem từng ngày.</p>
    <div className="tool-scroll"><table><thead><tr><th scope="col">Tháng</th><th scope="col">Từ ngày đến ngày</th><th scope="col">Cung</th><th scope="col">Chính tinh</th></tr></thead>
      <tbody>{found.months.map(item=>{
        const on=chosen?.month===item.month && chosen.leap===item.leap;
        return <tr key={item.month+(item.leap?"n":"")} data-now={on||undefined}>
          <th scope="row"><button type="button" className="tool-link" aria-pressed={on} onClick={()=>go({month:{month:item.month,leap:item.leap}})}>{monthName(item)}</button></th>
          <td>{plainDate(item.from)} – {plainDate(item.to)}</td><td>{item.palace.name} ({item.palace.branch})</td><td>{item.palace.stars.join(", ")||"Không có"}</td></tr>;})}</tbody></table></div>

    {found.days.length>0 && chosen && <><h3>Từng ngày của {monthName(chosen).toLowerCase()}</h3>
      <div className="tool-scroll"><table><thead><tr><th scope="col">Ngày âm</th><th scope="col">Ngày dương</th><th scope="col">Can Chi</th><th scope="col">Cung</th></tr></thead>
        <tbody>{found.days.map(item=><tr key={item.day}><th scope="row">{item.day}</th><td>{plainDate(item.date)}</td><td>{item.can_chi}</td>
          <td>{item.palace.name} ({item.palace.branch})</td></tr>)}</tbody></table></div></>}
    {found.warnings.map(item=><p key={item} className="tool-note">{item}</p>)}
  </>;
}
