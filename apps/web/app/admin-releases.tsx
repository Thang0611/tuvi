"use client";

import {useCallback,useEffect,useState} from "react";
import {adminApi,branches,changeText,hoaStars,hoaTypes,number,optionNames,releaseStates,ruleDocument,tableNames,
  when,type Release,type ReleaseDetail,type Releases,type RuleOptions,type RuleRow,type RuleTables,
  type Staff} from "../lib/admin";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,useAdminData,type Guarded} from "./admin-data";

type Shared={sessionLost:()=>void;guarded:Guarded};
const shares=[5,10,25,50,100];

export function ReleaseBoard({staff,sessionLost,guarded}:Shared & {staff:Staff}) {
  const can=(name:string)=>staff.permissions.includes(name);
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.releases(signal)),[guarded]);
  const {data,setData,error,reload}=useAdminData(load,sessionLost);
  const [open,setOpen]=useState<string|null>(null);
  const [drafting,setDrafting]=useState(false);
  const shared={sessionLost,guarded};
  return <>
    <section className="account-card" aria-label="Bản đang phục vụ">
      <h2>Bản đang phục vụ</h2>
      <LoadState ready={data!==null} error={error} reload={reload}/>
      {data && <>
        <p data-admin-stable={data.channel.stable}>Khách đang dùng <strong>{data.channel.stable}</strong>
          {data.channel.stable===data.channel.builtin && " (bảng trong mã nguồn)"}.
          {data.channel.candidate && <> Đang thử <strong>{data.channel.candidate}</strong> với {data.channel.percent}% khách.</>}</p>
        <p>Lá số đã lập giữ nguyên phiên bản quy tắc lúc lập.</p>
        {data.approved_samples===0 && <p className="account-impact" data-admin-unverified="">
          Chưa có mẫu nào có đáp án từ sách. Lượt chạy mẫu chỉ kiểm cấu trúc và số lá số bị ảnh hưởng, chưa chứng minh quy tắc đúng.</p>}
        {can("releases:publish") && <Rollback data={data} {...shared} onDone={setData}/>}
      </>}
    </section>
    {data && <section className="account-card" aria-label="Thay đổi quy tắc">
      <h2>Thay đổi quy tắc</h2>
      {can("releases:draft") && !drafting && <div className="account-actions">
        <button className="plain" type="button" onClick={()=>{setOpen(null);setDrafting(true);}}>Soạn thay đổi mới</button>
      </div>}
      {data.items.length===0?<p>Chưa có thay đổi nào.</p>:<ul className="admin-list" data-admin-releases="">
        {data.items.map(item=><li key={item.id} data-state={item.state}>
          <div><strong>{item.version}</strong><p>{releaseStates[item.state]}. {item.author}, {when(item.created_at)}</p></div>
          <button className="plain" type="button" aria-label={`Xem ${item.version}`} aria-expanded={open===item.id}
            onClick={()=>{setDrafting(false);setOpen(open===item.id?null:item.id);}}>{open===item.id?"Đóng":"Xem"}</button>
        </li>)}
      </ul>}
    </section>}
    {drafting && <DraftEditor {...shared} onCancel={()=>setDrafting(false)} onSaved={release=>{
      setDrafting(false);
      setOpen(release.id);
      reload();
    }}/>}
    {data && open && <ReleaseView key={open} id={open} staff={staff} revision={data.channel.revision}
      onChange={reload} {...shared}/>}
  </>;
}

function Rollback({data,sessionLost,guarded,onDone}:Shared & {data:Releases;onDone:(value:Releases)=>void}) {
  const {channel}=data;
  const operation=useAccountOperation(sessionLost);
  // The serving version is a target only while a trial runs: it means ending the trial.
  const targets=[channel.builtin,...data.items.filter((item:Release)=>
    item.state==="retired" || item.state==="stable").map(item=>item.version)]
    .filter(version=>version!==channel.stable || channel.candidate!==null);
  if (targets.length===0) return null;
  return <details data-admin-rollback="">
    <summary>Quay lui</summary>
    <p>Đổi con trỏ về bản cũ, có hiệu lực ngay với lần xem trước kế tiếp. Không phục hồi cơ sở dữ liệu.</p>
    <form method="post" onSubmit={event=>{
      event.preventDefault();
      const fields=new FormData(event.currentTarget);
      void operation.run(signal=>guarded(adminApi.rollback(String(fields.get("version")),channel.revision,
        String(fields.get("reason")),signal)),onDone);
    }}>
      <label>Bản cần quay về<select name="version">{targets.map(version=>
        <option key={version} value={version}>{version===channel.stable?`${version} (dừng bản thử)`:version}</option>)}</select></label>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Quay lui</button>
    </form>
  </details>;
}

function ReleaseView({id,staff,revision,onChange,sessionLost,guarded}:Shared & {
  id:string;staff:Staff;revision:number;onChange:()=>void;
}) {
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.release(id,signal)),[guarded,id]);
  const {data,setData,error,reload}=useAdminData(load,sessionLost);
  const operation=useAccountOperation(sessionLost);
  const checking=data?.review==="checking";
  const can=(name:string)=>staff.permissions.includes(name);

  // The worker runs one batch every few seconds. The list follows once the run ends.
  useEffect(()=>{
    if (!checking) return;
    const timer=window.setInterval(reload,2000);
    return ()=>{window.clearInterval(timer);onChange();};
  },[checking,reload,onChange]);

  function send(request:(signal:AbortSignal)=>Promise<ReleaseDetail>) {
    void operation.run(signal=>guarded(request(signal)),value=>{setData(value);onChange();});
  }
  const reasonOf=(event:React.FormEvent<HTMLFormElement>)=>{
    event.preventDefault();
    return String(new FormData(event.currentTarget).get("reason")??"");
  };

  if (!data) return <section className="account-card" aria-label="Chi tiết thay đổi">
    <LoadState ready={false} error={error} reload={reload}/>
  </section>;
  const {check}=data;
  const {review}=data;
  const open=data.state!=="stable" && data.state!=="retired";
  const waiting=open && (review==="checked" || review==="approval_void");
  return <section className="account-card" aria-label="Chi tiết thay đổi" data-admin-release={data.state}>
    <h2>{data.version}</h2>
    <p role="status">{releaseStates[data.state]}{data.state==="candidate" && review!=="approved" &&
      `. ${releaseStates[review]} trước khi tăng tỷ lệ`}</p>
    {error && <AccountError message={error}/>}
    <dl className="admin-facts">
      <div><dt>Nguồn</dt><dd>{data.source}</dd></div>
      <div><dt>Người soạn</dt><dd>{data.author}, {when(data.created_at)}</dd></div>
      <div><dt>Bản dựng lúc soạn</dt><dd><code>{data.build.slice(0,8)}</code></dd></div>
      {data.approval && <div><dt>Người duyệt</dt><dd>{data.approval.by}, {when(data.approval.at)}. {data.approval.reason}
        {!data.approval.valid && " (không còn vai trò duyệt)"}</dd></div>}
    </dl>
    <h3>Khác biệt so với {data.compared_with}</h3>
    {data.changes.length===0?<p>Không khác bản đang phục vụ.</p>:
      <div className="admin-table" role="region" aria-label="Các hàng khác biệt" tabIndex={0}>
        <table data-admin-changes="">
          <thead><tr><th scope="col">Hàng</th><th scope="col">Hiện tại</th><th scope="col">Đề nghị</th></tr></thead>
          <tbody>{data.changes.map(change=>{
            const [before,after]=changeText(change);
            return <tr key={change.table+change.row}>
              <th scope="row">{tableNames[change.table]??change.table} {change.table==="options"?
                optionNames[change.row]??change.row:change.row}</th>
              <td><del>{before}</del></td><td><ins>{after}</ins></td>
            </tr>;
          })}</tbody>
        </table>
      </div>}
    <h3>Chạy mẫu</h3>
    <progress max={check.total || 1} value={check.done} aria-label="Tiến độ chạy mẫu"/>
    <p data-admin-check={check.state}>Đã chạy {check.done}/{check.total} mẫu.
      {check.state==="passed" && ` Không có mẫu lỗi. ${number(check.changed)} lá số đổi so với ${check.baseline}.`}
      {check.state==="failed" && ` ${check.failures.length} mẫu lỗi.`}
      {check.state==="passed" && check.approved===0 && " Không mẫu nào có đáp án từ sách."}</p>
    {check.failures.length>0 && <ul>{check.failures.slice(0,10).map(item=>
      <li key={item.id}>{item.id}: {item.fields.join(", ")}</li>)}</ul>}
    {Object.keys(check.impact).length>0 && <details>
      <summary>Phần bị ảnh hưởng</summary>
      <ul>{Object.entries(check.impact).sort((a,b)=>b[1]-a[1]).map(([name,count])=>
        <li key={name}>{name}: {number(count)} lá số</li>)}</ul>
    </details>}
    <AccountError message={operation.error}/>
    {can("releases:draft") && !checking && open && <div className="account-actions">
      <button className="plain" type="button" disabled={operation.busy}
        onClick={()=>send(signal=>adminApi.recheck(id,signal))}>Chạy lại mẫu</button>
    </div>}
    {can("releases:approve") && waiting && (data.author===staff.email?
      <p data-admin-self="">Bạn là người soạn nên không duyệt được. Cần một người khác có vai trò Duyệt.</p>:
      <form method="post" data-admin-approve="" onSubmit={event=>{
        const reason=reasonOf(event);
        send(signal=>adminApi.approve(id,data.digest,data.compared_with,reason,signal));
      }}>
        <label>Căn cứ duyệt<input name="reason" required maxLength={500} placeholder="Đã đối chiếu sách, trang nào"/></label>
        <button className="primary" type="submit" disabled={operation.busy}>Duyệt thay đổi</button>
      </form>)}
    {can("releases:publish") && open && review==="approved" &&
      <form method="post" data-admin-publish="" onSubmit={event=>{
        const percent=Number(new FormData(event.currentTarget).get("percent"));
        const reason=reasonOf(event);
        send(signal=>adminApi.publish(id,percent,revision,reason,signal));
      }}>
        <label>Tỷ lệ khách nhận bản này<select name="percent" defaultValue={10}>{shares.map(value=>
          <option key={value} value={value}>{value===100?"100%, thay bản đang phục vụ":`${value}%, bản thử`}</option>)}</select></label>
        <label>Lý do<input name="reason" required maxLength={500}/></label>
        <button className="primary" type="submit" disabled={operation.busy}>Phát hành</button>
      </form>}
  </section>;
}

const editable=["tu_hoa","khoi_viet","luu_ha","thien_tru","thien_quan","thien_phuc","brightness"];
const optionChoices:Record<keyof RuleOptions,[string,string][]>={
  tu_hoa:[["vn","Bảng Việt Nam"],["trung_chau","Bảng Trung Châu (tên chờ xác nhận)"]],
  hoa_linh:[["vn","Theo âm dương nam nữ"],["forward","Luôn đi thuận"]],
};

function DraftEditor({sessionLost,guarded,onCancel,onSaved}:Shared & {
  onCancel:()=>void;onSaved:(release:ReleaseDetail)=>void;
}) {
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.tables(signal)),[guarded]);
  const {data,error,reload}=useAdminData<RuleTables>(load,sessionLost);
  const [options,setOptions]=useState<RuleOptions>({tu_hoa:"vn",hoa_linh:"vn"});
  const [rows,setRows]=useState<RuleRow[]>([]);
  const [next,setNext]=useState({table:"tu_hoa",row:""});
  const operation=useAccountOperation(sessionLost);
  const free=Object.keys(data?.tables[next.table]??{}).filter(row=>
    !rows.some(item=>item.table===next.table && item.row===row));
  const chosen=free.includes(next.row)?next.row:free[0]??"";
  const cells=({table,values}:RuleRow)=>table==="brightness"?branches:
    table==="tu_hoa"?hoaTypes:table==="khoi_viet"?["Khôi","Việt"]:values.map(()=>"Cung");
  const choices=(table:string)=>table==="brightness"?["M","V","Đ","B","H"]:table==="tu_hoa"?hoaStars:branches;

  return <section className="account-card" aria-label="Soạn thay đổi" data-admin-draft="">
    <h2>Soạn thay đổi</h2>
    <p>Chọn từng hàng cần khác với bảng trong mã nguồn. Lưu xong thì không sửa được, cần soạn bản mới.</p>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && <>
      <form method="post" className="account-filters" data-admin-add-row="" onSubmit={event=>{
        event.preventDefault();
        const values=data.tables[next.table]?.[chosen];
        if (values) setRows([...rows,{table:next.table,row:chosen,values:[...values]}]);
      }}>
        <label>Bảng<select name="table" value={next.table}
          onChange={event=>setNext({table:event.currentTarget.value,row:""})}>
          {editable.map(table=><option key={table} value={table}>{tableNames[table]}</option>)}</select></label>
        <label>{next.table==="brightness"?"Sao":"Can"}<select name="row" value={chosen}
          onChange={event=>setNext({...next,row:event.currentTarget.value})}>
          {free.map(row=><option key={row}>{row}</option>)}</select></label>
        <button className="plain" type="submit" disabled={!chosen}>Thêm hàng</button>
      </form>
      <form method="post" className="admin-draft" data-admin-save="" onSubmit={event=>{
        event.preventDefault();
        const fields=new FormData(event.currentTarget);
        void operation.run(signal=>guarded(adminApi.create(String(fields.get("version")).trim(),
          ruleDocument(options,rows),String(fields.get("source")),signal)),onSaved);
      }}>
        {rows.map((item,index)=><fieldset key={item.table+item.row} className="admin-row">
          <legend>{tableNames[item.table]} {item.row}</legend>
          <div className="admin-cells">{cells(item).map((label,i)=><label key={label+i}>{label}
            <select value={item.values[i]} onChange={event=>{
              const value=event.currentTarget.value;
              setRows(rows.map((other,j)=>j===index?{...other,values:other.values.map((old,k)=>k===i?value:old)}:other));
            }}>{choices(item.table).map(name=><option key={name}>{name}</option>)}</select>
          </label>)}</div>
          <button className="plain" type="button" aria-label={`Bỏ hàng ${tableNames[item.table]} ${item.row}`}
            onClick={()=>setRows(rows.filter((_,j)=>j!==index))}>Bỏ hàng này</button>
        </fieldset>)}
        {(Object.keys(optionChoices) as (keyof RuleOptions)[]).map(key=><label key={key}>{optionNames[key]}
          <select name={key} value={options[key]} onChange={event=>setOptions({...options,[key]:event.currentTarget.value})}>
            {optionChoices[key].map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>
        </label>)}
        <label>Tên phiên bản<input name="version" required minLength={3} maxLength={60} autoComplete="off" spellCheck={false}
          pattern="[A-Za-z0-9][A-Za-z0-9._\-]{2,59}" title="Chữ không dấu, số, dấu chấm, gạch nối, từ 3 ký tự"/></label>
        <label>Nguồn<input name="source" required maxLength={500} placeholder="Tên sách, tác giả, trang"/></label>
        <AccountError message={operation.error}/>
        <div className="account-actions">
          <button className="primary" type="submit" disabled={operation.busy}>Lưu và chạy mẫu</button>
          <button className="plain" type="button" onClick={onCancel}>Hủy</button>
        </div>
      </form>
    </>}
  </section>;
}
