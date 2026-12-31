"use client";

import {useCallback,useRef,useState} from "react";
import {number,today,when,type Staff} from "../lib/admin";
import {filters,kinds,knowledgeApi,latestPacks,nextVersion,places,problems,servingText,type Board,type Filter,type Kind,
  type Source,type Unit} from "../lib/knowledge";
import {authorships,editions,pageText,verdicts} from "../lib/sources";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,Refresh,refreshing,useLoaded,type Guarded} from "./loaded";

type Shared={sessionLost:()=>void;guarded:Guarded};
type Change=Shared & {data:Board;onDone:(value:Board)=>void};
const kindNames=Object.keys(kinds) as Kind[];
const reasonOf=(form:HTMLFormElement)=>String(new FormData(form).get("reason")??"");

export function KnowledgeArea({staff,sessionLost,guarded}:Shared & {staff:Staff}) {
  const load=useCallback((signal:AbortSignal)=>guarded(knowledgeApi.board(signal)),[guarded]);
  const {data,setData,error,loading,reload,refresh}=useLoaded(load,sessionLost);
  const [open,setOpen]=useState<string|null>(null);
  // A form that did its work closes. One that was refused stays as it is, also when the page has caught up.
  const [changes,setChanges]=useState(0);
  const canPublish=staff.permissions.includes("knowledge:publish");
  const shared={sessionLost,guarded:refreshing(guarded,refresh),onDone:(value:Board)=>{
    setData(value);
    setChanges(changes+1);
  }};
  const serving=data?.releases.find(item=>item.serving);
  const used=data?.packs.filter(item=>serving?.packs.includes(item.id))??[];
  return <>
    <section className="account-card" aria-label="Tri thức đang phục vụ">
      <h2>Tri thức đang phục vụ</h2>
      <LoadState ready={data!==null} error={error} reload={reload}/>
      {data && <>
        <p role="status" data-knowledge-version={data.channel.version??""}>{servingText(data).text}</p>
        {used.length>0 && used.every(item=>item.verified===0) && <p className="account-impact" data-knowledge-unverified="">
          Chưa có đoạn nào được người có chuyên môn xác minh. Bộ kiểm chỉ cho biết máy đọc đúng câu chữ của sách,
          không cho biết sách đúng.</p>}
        <div className="account-actions"><Refresh loading={loading} reload={reload}/></div>
        {canPublish && <Publish key={`publish-${changes}`} data={data} {...shared}/>}
        {canPublish && <Rollback key={`rollback-${changes}`} data={data} {...shared}/>}
      </>}
    </section>
    {data && <section className="account-card" aria-label="Nguồn sách">
      <h2>Nguồn sách</h2>
      {data.sources.length===0?<p>Chưa nhập sách nào. Sách được nhập bằng lệnh trên máy chủ, cách làm ở README.</p>:
        <ul className="admin-list" data-knowledge-sources="">{data.sources.map(source=>
          <li key={source.id} data-source={source.id} data-revoked={source.revoked_at!==null}>
            <div>
              <strong>{source.title}</strong>
              <p role="status">{source.revoked_at?`Đã thu hồi ${when(source.revoked_at)}. ${source.revoked_reason}`:
                "Được dùng"}</p>
              {canPublish && <SourceSwitch key={changes} source={source} data={data} {...shared}/>}
            </div>
          </li>)}</ul>}
    </section>}
    {data && data.packs.length>0 && <section className="account-card" aria-label="Gói đã nhập">
      <h2>Gói đã nhập</h2>
      <ul className="admin-list" data-knowledge-packs="">{data.packs.map(item=><li key={item.id} data-pack={item.id}>
        <div>
          <strong>{item.title}</strong>
          <p>Nhập {when(item.imported_at)}. {number(kindNames.reduce((sum,kind)=>sum+item.kinds[kind],0))} đoạn dùng
            được, {number(item.quarantined)} bị cách ly.{!item.ready && " Không phát hành được nữa."}</p>
        </div>
        <button className="plain" type="button" aria-expanded={open===item.id}
          aria-label={`Xem gói ${item.title} nhập ${when(item.imported_at)}`}
          onClick={()=>setOpen(open===item.id?null:item.id)}>{open===item.id?"Đóng":"Xem"}</button>
      </li>)}</ul>
    </section>}
    {open && <PackView key={open} id={open} sessionLost={sessionLost} guarded={guarded}/>}
  </>;
}

function Publish({data,sessionLost,guarded,onDone}:Change) {
  const operation=useAccountOperation(sessionLost);
  const ready=latestPacks(data.packs);
  // By source, so that a pack imported meanwhile takes the place of the older one.
  const [left,setLeft]=useState<string[]>([]);
  const chosen=ready.filter(item=>!left.includes(item.source)).map(item=>item.id);
  if (ready.length===0) return null;
  return <details data-knowledge-publish="" open={data.channel.version===null}>
    <summary>Phát hành bản mới</summary>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      const fields=new FormData(event.currentTarget);
      void operation.run(signal=>guarded(knowledgeApi.publish(String(fields.get("version")).trim(),chosen,
        data.channel.revision,String(fields.get("reason")),signal)),onDone);
    }}>
      <fieldset className="admin-checks">
        <legend>Sách dùng trong bản này</legend>
        {ready.map(item=><label key={item.id}>
          <input type="checkbox" checked={chosen.includes(item.id)} onChange={event=>{
            const others=left.filter(source=>source!==item.source);
            setLeft(event.currentTarget.checked?others:[...others,item.source]);
          }}/>
          <span>{item.title}, nhập {when(item.imported_at)}</span>
        </label>)}
      </fieldset>
      <label>Tên bản<input name="version" required minLength={3} maxLength={60} autoComplete="off" spellCheck={false}
        defaultValue={nextVersion(data.releases,today())} pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,59}"
        title="Chữ không dấu, số, dấu chấm, gạch nối, từ 3 ký tự"/></label>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy || chosen.length===0}>Phát hành</button>
    </form>
  </details>;
}

function Rollback({data,sessionLost,guarded,onDone}:Change) {
  const operation=useAccountOperation(sessionLost);
  const targets=data.releases.filter(item=>!item.serving).map(item=>item.version);
  const serving=data.channel.version!==null;
  if (!serving && targets.length===0) return null;
  return <details data-knowledge-rollback="">
    <summary>Quay lui hoặc tạm dừng</summary>
    <p>Có hiệu lực ngay từ lần đọc kế tiếp. Lá số không đổi.</p>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      const version=String(new FormData(event.currentTarget).get("version"));
      const reason=reasonOf(event.currentTarget);
      void operation.run(signal=>guarded(knowledgeApi.rollback(version || null,data.channel.revision,reason,signal)),onDone);
    }}>
      <label>Chuyển về<select name="version">
        {targets.map(version=><option key={version}>{version}</option>)}
        {serving && <option value="">Không dùng tri thức nào</option>}
      </select></label>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Chuyển</button>
    </form>
  </details>;
}

function SourceSwitch({source,data,sessionLost,guarded,onDone}:Change & {source:Source}) {
  const operation=useAccountOperation(sessionLost);
  const revoke=source.revoked_at===null;
  const name=revoke?"Thu hồi":"Dùng lại";
  return <details>
    <summary aria-label={`${name} ${source.title}`}>{name}</summary>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      const reason=reasonOf(event.currentTarget);
      void operation.run(signal=>guarded(knowledgeApi.setSource(source.id,revoke,data.channel.revision,reason,signal)),onDone);
    }}>
      <p>{revoke?"Mọi lần đọc sau đó sẽ không còn câu nào của sách này.":
        "Sách có mặt trở lại trong bản đang phục vụ, nếu bản đó có dùng."}</p>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>{name} sách này</button>
    </form>
  </details>;
}

const everything:Filter={scope:"",kind:"",after:null};

function PackView({id,sessionLost,guarded}:Shared & {id:string}) {
  const [filter,setFilter]=useState(everything);
  const load=useCallback((signal:AbortSignal)=>guarded(knowledgeApi.pack(id,filter,signal)),[guarded,id,filter]);
  const {data,error,loading,reload}=useLoaded(load,sessionLost);
  const title=useRef<HTMLHeadingElement>(null);
  const turn=(after:number|null)=>{
    // The button may go away, and the new page is read from its top.
    title.current?.focus();
    title.current?.scrollIntoView();
    setFilter({...filter,after});
  };
  if (!data) return <section className="account-card" aria-label="Chi tiết gói">
    <LoadState ready={false} error={error} reload={reload}/>
  </section>;
  const {pack,profile}=data;
  const facts:[string,string][]=[
    ["Tác giả",`${profile.author}, ${authorships[profile.authorship]}`],
    ["Bản chữ",`${editions[profile.edition]}. Máy đã sửa ${number(profile.corrections)} chỗ khi đọc điều kiện, câu trích giữ nguyên.`],
    ["Trường phái",profile.school],
    ["Quyền dùng",profile.rights],
    ["Phạm vi",`${number(pack.lines)} dòng sách, dòng nào cũng có chỗ trong gói`],
    ["Xác minh chuyên môn",pack.verified+pack.rejected===0?"Chưa có đoạn nào":
      `${number(pack.verified)} đoạn đã xác minh, ${number(pack.rejected)} đoạn bị bác bỏ`],
  ];
  return <section className="account-card" aria-label="Chi tiết gói" data-knowledge-pack={pack.id}>
    <h2>{pack.title}</h2>
    <dl className="admin-facts">{facts.map(([name,value])=>
      <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    {profile.differences.length>0 && <details>
      <summary>{profile.differences.length} điểm sách khác máy</summary>
      <p>Câu nào dựa vào các điểm này thì máy để là chưa xét được.</p>
      <ul className="admin-lines">{profile.differences.map(item=><li key={item}>{item}</li>)}</ul>
    </details>}
    <h3 tabIndex={-1} ref={title}>Các đoạn sách</h3>
    <form className="account-filters" onSubmit={event=>event.preventDefault()}>
      <label>Cung<select value={filter.scope} onChange={event=>
        setFilter({...filter,after:null,scope:event.currentTarget.value})}>
        <option value="">Mọi cung</option>
        {Object.entries(places).map(([value,label])=><option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Loại<select value={filter.kind} onChange={event=>
        setFilter({...filter,after:null,kind:event.currentTarget.value})}>
        <option value="">Mọi loại</option>
        {Object.entries(filters).map(([value,label])=><option key={value} value={value}>{label}</option>)}
      </select></label>
    </form>
    <LoadState ready error={error} reload={reload}/>
    <p role="status">{loading?"Đang tải…":data.units.length===0?"Không có đoạn nào.":
      `Trang này có ${data.units.length} đoạn${data.next===null?", là trang cuối":""}.`}</p>
    <ul className="knowledge-units" aria-busy={loading}>{data.units.map(unit=><UnitView key={unit.id} unit={unit}/>)}</ul>
    <div className="account-actions">
      {filter.after!==null && <button className="plain" type="button" disabled={loading}
        onClick={()=>turn(null)}>Về trang đầu</button>}
      {data.next!==null && <button className="plain" type="button" disabled={loading}
        onClick={()=>turn(data.next)}>Trang sau</button>}
    </div>
  </section>;
}

function UnitView({unit}:{unit:Unit}) {
  return <li data-unit={unit.id}>
    <p className="knowledge-place">{unit.scope.map(ident=>places[ident]).join(", ")}, {pageText(unit.pages)}.
      {" "}{unit.path.join(" › ")}</p>
    <blockquote>{unit.quote}</blockquote>
    <p><strong>Điều kiện:</strong> {unit.condition??"không có, chỉ dùng để giải thích"}</p>
    {unit.notes.length>0 && <p><strong>Máy ghi chú:</strong> {unit.notes.join(". ")}</p>}
    {unit.problems.length>0 && <p className="error">Bị cách ly. {unit.problems.map(name=>problems[name]??name).join(". ")}.</p>}
    {unit.expert && <p><strong>{verdicts[unit.expert.verdict]}:</strong> {unit.expert.reviewer}, {unit.expert.reference},
      {" "}{unit.expert.reviewed_on}</p>}
  </li>;
}
