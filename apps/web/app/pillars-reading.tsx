import type {PillarPart,PillarsReading} from "../lib/bat-tu";
import "./year.css";

/** What the four pillars say, before any table. The tables below are where it was read from. */
export function PillarsTold({told}:{told:PillarsReading}) {
  const [first,...rest]=told.parts;
  return <div className="year pillars-told" data-pillars={told.version}>
    {first && <div className="year-lead">
      <h3>{first.title}</h3>
      <p>{first.text}</p>
      {first.example && <p className="year-lead-example">{first.example}</p>}
      <dl className="year-do"><div><dt>Nên</dt><dd>{first.tip}</dd></div>
        {first.watch && <div><dt>Tránh</dt><dd>{first.watch}</dd></div>}</dl>
    </div>}
    {(told.decade || told.year) && <div className="pillars-now">
      {told.year && <section><p className="year-kicker">Năm {told.year.year}</p><Told part={told.year}/>
        {told.year.ties.length>0 && <Ties items={told.year.ties}/>}</section>}
      {told.decade && <section><p className="year-kicker">Mười năm {told.decade.from_year}–{told.decade.to_year}</p><Told part={told.decade}/></section>}
    </div>}
    <h3>Bốn điều tám chữ cho biết</h3>
    <ul className="year-points">{rest.map(part=><li key={part.id} data-pillar-part={part.id}><Told part={part}/></li>)}
      {told.ties.length>0 && <li><h4>Các trụ kéo và đẩy nhau</h4><Ties items={told.ties}/></li>}</ul>
    <p className="year-note">Máy ghép từ bốn trụ theo bộ luận điểm của Tử Vi AI, không dùng AI. Phần này dựa trên hiểu biết chung về Bát Tự,
      chưa đối chiếu với sách và chưa có người am hiểu duyệt. Máy không kết luận mạnh yếu hay dụng thần.</p>
  </div>;
}

function Told({part}:{part:PillarPart}) {
  return <>
    <h4>{part.title}</h4>
    <p>{part.text}</p>
    <p><strong>Nên làm:</strong> {part.tip}</p>
    {part.watch && <p><strong>Nên tránh:</strong> {part.watch}</p>}
    <details><summary>Vì sao luận như vậy?</summary><p>{part.why}</p></details>
  </>;
}

const Ties=({items}:{items:{mark:string;text:string}[]})=><ul className="year-lines">{items.map((item,i)=>
  <li key={i}><span>{item.mark}</span><p>{item.text}</p></li>)}</ul>;
