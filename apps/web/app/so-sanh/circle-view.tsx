"use client";

import {useCallback,useState} from "react";
import {atWork,circleApi,contexts,noHiring,roleNames,soundText,relationText,stateNames,statusNames,topicNames,
  type Chart,type Circle,type Pair,type ReadPalace} from "../../lib/circles";
import {when} from "../../lib/format";
import {AccountError,useAccountOperation} from "../account-access";
import {LoadState,Notice,onReturn,useLoaded} from "../loaded";

type SessionLost=()=>void;
const who=(circle:Circle,seat:number)=>{
  const found=circle.seats.find(one=>one.seat===seat);
  return found?.name??found?.label??`Chỗ ${seat}`;
};
const role=(circle:Circle,seat:number)=>roleNames[circle.seats.find(one=>one.seat===seat)?.role??""]??"";
const stars=(palace:ReadPalace)=>palace.stars.length===0?"Không có chính tinh":
  palace.stars.map(star=>star.brightness?`${star.name} (${star.brightness})`:star.name).join(", ");

export function CircleView({id,sessionLost,changed,removed}:{id:string;sessionLost:SessionLost;
  changed:()=>void;removed:()=>void}) {
  const load=useCallback((signal:AbortSignal)=>circleApi.read(id,signal),[id]);
  const {data:circle,error,reload,refresh}=useLoaded(load,sessionLost,onReturn);
  const [asked,setAsked]=useState<"withdraw"|"remove"|null>(null);
  const [notice,setNotice]=useState("");
  const operation=useAccountOperation(sessionLost);
  const joined=circle?.seats.some(seat=>seat.mine && seat.state==="accepted");
  const done=(said:string)=>()=>{setAsked(null);setNotice(said);refresh();changed();};

  return <section className="account-card" aria-label="Vòng đang xem">
    <h2>{circle?contexts[circle.context]:"Vòng đang xem"}</h2>
    <LoadState ready={circle!==null} error={error} reload={reload}/>
    {/* A circle that cannot be asked about again shows nothing: somebody may have left it. */}
    {circle && !error && <>
      {atWork(circle.context) && <p className="compare-note">{noHiring}</p>}
      <p><strong>{statusNames[circle.status]}.</strong>
        {circle.status==="closed" && " Hệ thống đã được khôi phục từ bản sao lưu nên mọi vòng đều đóng. Bạn hãy tạo vòng mới."}
        {circle.status==="withdrawn" && " Phần đối chiếu đã đóng với tất cả mọi người."}
        {circle.status==="declined" && " Vòng này không đối chiếu được. Bạn có thể tạo vòng mới."}</p>
      <ul className="compare-seats">{circle.seats.map(seat=><li key={seat.seat}>
        {who(circle,seat.seat)} · {roleNames[seat.role]} · {stateNames[seat.state]}{seat.mine && " · của bạn"}
        {seat.expires_at && `, hạn ${when(seat.expires_at)}`}
      </li>)}</ul>
      <div className="account-actions">
        <button type="button" className="plain" onClick={reload}>Làm mới</button>
        {circle.mine && circle.seats.length===2 && circle.status!=="closed" && new Set(circle.seats.map(seat=>seat.role)).size>1 &&
          <button type="button" className="plain" disabled={operation.busy}
            onClick={()=>void operation.run(signal=>circleApi.swap(id,signal),done("Đã đổi vai."))}>Đổi vai</button>}
        {joined && circle.status!=="closed" && <button type="button" className="plain account-danger"
          disabled={operation.busy} onClick={()=>setAsked("withdraw")}>Rút khỏi vòng</button>}
        {circle.mine && <button type="button" className="plain account-danger" disabled={operation.busy}
          onClick={()=>setAsked("remove")}>Xóa vòng</button>}
      </div>
      {asked && <div className="account-impact">
        <p>{asked==="withdraw"?"Mọi người sẽ không xem được phần đối chiếu nữa. Bạn không vào lại vòng này được.":
          "Vòng biến mất với tất cả mọi người. Lượt tạo trong ngày không được trả lại."}</p>
        <div className="account-actions">
          <button type="button" className="primary" disabled={operation.busy} onClick={()=>asked==="withdraw"?
            void operation.run(signal=>circleApi.withdraw(id,signal),done("Bạn đã rút khỏi vòng.")):
            void operation.run(signal=>circleApi.remove(id,signal),removed)}>
            {asked==="withdraw"?"Xác nhận rút":"Xác nhận xóa"}</button>
          <button type="button" className="plain" disabled={operation.busy} onClick={()=>setAsked(null)}>Thôi</button>
        </div>
      </div>}
      <Notice text={notice}/>
      <AccountError message={operation.error}/>
      {circle.status==="ready" && <Comparison circle={circle}/>}
    </>}
  </section>;
}

function Comparison({circle}:{circle:Circle}) {
  const [chosen,setChosen]=useState("");
  const key=(pair:Pair)=>`${pair.a}-${pair.b}`;
  const pair=circle.pairs.find(one=>key(one)===chosen)??circle.pairs[0];
  const seats=circle.seats.map(seat=>seat.seat);
  return <>
    <p className="compare-note">Dưới đây chỉ là dữ kiện. Không nói ai tốt, ai xấu, và không dùng để xếp hạng con người.
      {" "}{circle.score_note}</p>
    {circle.pairs.length>1 && <>
      <h3>Chọn một cặp</h3>
      <ul>{seats.map(seat=><li key={seat}>Số {seat}: {who(circle,seat)}</li>)}</ul>
      <table className="compare-matrix">
        <caption className="sr">Các cặp trong nhóm</caption>
        <thead><tr><td/>{seats.slice(1).map(seat=><th key={seat} scope="col">{seat}</th>)}</tr></thead>
        <tbody>{seats.slice(0,-1).map(row=><tr key={row}>
          <th scope="row">{row}</th>
          {seats.slice(1).map(column=>{
            const found=circle.pairs.find(one=>one.a===row && one.b===column);
            return <td key={column}>{found && <button type="button" className="plain" aria-pressed={found===pair}
              aria-label={`Xem cặp ${who(circle,row)} và ${who(circle,column)}`}
              onClick={()=>setChosen(key(found))}>{row}–{column}</button>}</td>;
          })}
        </tr>)}</tbody>
      </table>
    </>}
    {pair && <PairView key={key(pair)} circle={circle} pair={pair}/>}
  </>;
}

type Side="a"|"b";
const sides:Side[]=["a","b"];
const letter={a:"A",b:"B"};
/** Two charts side by side. On a phone one at a time, and both stay on the page so each keeps its own choice. */
function PairView({circle,pair}:{circle:Circle;pair:Pair}) {
  const [shown,setShown]=useState<Side>("a");
  const title=(side:Side)=>`${letter[side]} · ${who(circle,pair[side])} · ${role(circle,pair[side])}`;
  return <div className="compare-pair">
    <div className="compare-tabs" role="group" aria-label="Chọn lá số đang xem">
      {sides.map(side=><button key={side} type="button" className="plain" aria-pressed={shown===side}
        onClick={()=>setShown(side)}>{title(side)}</button>)}
    </div>
    <div className="compare-charts">
      {sides.map(side=>{
        const chart=circle.charts.find(one=>one.seat===pair[side]);
        return chart && <ChartSide key={side} title={title(side)} chart={chart} off={shown!==side}/>;
      })}
    </div>
    <h3>Theo năm sinh âm lịch</h3>
    <dl className="compare-facts">
      <dt>Can năm</dt><dd>A {pair.stem.a}, B {pair.stem.b}: {relationText(pair.stem.relations)}</dd>
      <dt>Chi năm</dt><dd>A {pair.branch.a}, B {pair.branch.b}: {relationText(pair.branch.relations)}</dd>
      <dt>Mệnh nạp âm</dt><dd>A {pair.element.a.name}, B {pair.element.b.name}: {soundText(pair.element)}</dd>
    </dl>
    <h3>Mười một mục</h3>
    <p>Cách gán mỗi mục vào cung là lựa chọn của trang này, chưa được đối chứng.</p>
    {pair.topics.map(topic=><details key={topic.id}>
      <summary>{topicNames[topic.id]??topic.id}</summary>
      <div className="compare-topic">
        {sides.map(side=><div key={side}>
          <strong>{letter[side]} · {who(circle,pair[side])}</strong>
          {topic[side].map(palace=><p key={palace.name}>Cung {palace.name} ({palace.branch}): {stars(palace)}</p>)}
        </div>)}
      </div>
    </details>)}
  </div>;
}

function ChartSide({title,chart,off}:{title:string;chart:Chart;off:boolean}) {
  const [chosen,setChosen]=useState("menh");
  const palace=chart.palaces.find(one=>one.id===chosen)??chart.palaces[0]!;
  return <section className="compare-side" data-off={off||undefined} aria-label={title}>
    <h3>{title}</h3>
    <div className="compare-palaces">
      {chart.palaces.map(one=><button key={one.id} type="button" aria-pressed={one.id===palace.id}
        onClick={()=>setChosen(one.id)}>{one.name}<span>{one.branch}</span></button>)}
    </div>
    <p aria-live="polite"><strong>Cung {palace.name}{palace.body && " (an Thân)"}</strong> ở {palace.branch}. {stars(palace)}</p>
  </section>;
}
