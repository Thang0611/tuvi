"use client";

import {useCallback,useState} from "react";
import {actionNames,adminApi,roles,when,type AuditEntry,type DeletionStatus,type Role,
  type StaffMember} from "../lib/admin";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,useLoaded,type Guarded} from "./loaded";

type Shared={sessionLost:()=>void;guarded:Guarded};
const roleNames=Object.keys(roles) as Role[];
const roleWork:Record<Role,string>={
  editor:"soạn thay đổi quy tắc, đọc kho tri thức và phiếu phản ánh, xem tình trạng AI",
  support:"đọc và trả lời phiếu phản ánh, tra đơn hàng, tra trạng thái yêu cầu xóa",
  finance:"tra đơn hàng, xử lý khoản tiền chưa rõ và hoàn tiền, xem số liệu vận hành và chi phí AI",
  admin:"soạn, phát hành, quay lui, thu hồi nguồn sách, đặt ngân sách và tắt AI, mở bán và đặt giá, trả lời phiếu phản ánh, cấp quyền, xem nhật ký",
};

export function StaffRoles({sessionLost,guarded}:Shared) {
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.members(signal)),[guarded]);
  const {data,setData,error,reload}=useLoaded(load,sessionLost);
  const [chosen,setChosen]=useState<{email:string;roles:Role[]}>({email:"",roles:[]});
  const [notice,setNotice]=useState("");
  const operation=useAccountOperation(sessionLost);

  function submit(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=event.currentTarget;
    const reason=String(new FormData(form).get("reason")??"");
    const email=chosen.email.trim();
    setNotice("");
    void operation.run(signal=>guarded(adminApi.setRoles(email,chosen.roles,reason,signal)),result=>{
      setData(result);
      form.reset();
      setChosen({email:"",roles:[]});
      setNotice(`Đã cập nhật vai trò của ${email}.`);
    });
  }

  return <section className="account-card" aria-label="Nhân sự">
    <h2>Nhân sự</h2>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && <ul className="admin-list" data-admin-staff="">
      {data.items.map((person:StaffMember)=><li key={person.email}>
        <div>
          <strong>{person.email}</strong>
          <p>{person.roles.map(role=>roles[role]).join(", ")}. {person.mfa?"Đã có thiết bị tạo mã.":"Chưa có thiết bị tạo mã."}</p>
        </div>
        <button type="button" className="plain" aria-label={`Sửa vai trò của ${person.email}`}
          onClick={()=>{setNotice("");setChosen({email:person.email,roles:person.roles});}}>Sửa vai trò</button>
      </li>)}
    </ul>}
    <h3>Đặt vai trò</h3>
    <form method="post" data-admin-roles-form="" onSubmit={submit}>
      <label>Email đã xác minh<input type="email" name="email" required maxLength={254} value={chosen.email}
        autoComplete="off" onChange={event=>setChosen({...chosen,email:event.currentTarget.value})}/></label>
      <fieldset className="admin-checks">
        <legend>Vai trò. Bỏ hết để rút quyền</legend>
        {roleNames.map(role=><label key={role}>
          <input type="checkbox" name={role} checked={chosen.roles.includes(role)} onChange={event=>{
            const on=event.currentTarget.checked;
            setChosen({...chosen,roles:roleNames.filter(item=>item===role?on:chosen.roles.includes(item))});
          }}/>
          <span><strong>{roles[role]}.</strong> Được {roleWork[role]}</span>
        </label>)}
      </fieldset>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      {notice && <p role="status">{notice}</p>}
      <button className="primary" type="submit" disabled={operation.busy}>Lưu vai trò</button>
    </form>
  </section>;
}

export function AuditTrail({sessionLost,guarded}:Shared) {
  const [before,setBefore]=useState<number|null>(null);
  const load=useCallback((signal:AbortSignal)=>guarded(adminApi.audit(before,signal)),[guarded,before]);
  const {data,error,reload}=useLoaded(load,sessionLost);
  const last=data?.items.at(-1);
  return <section className="account-card" aria-label="Nhật ký">
    <h2>Nhật ký</h2>
    <p>Chỉ thêm, không sửa hay xóa được. Mỗi lần xem cũng được ghi lại.</p>
    <LoadState ready={data!==null} error={error} reload={reload}/>
    {data && <div className="admin-table" role="region" aria-label="Các dòng nhật ký" tabIndex={0}>
      <table data-admin-audit="">
        <thead><tr><th scope="col">Lúc</th><th scope="col">Người làm</th><th scope="col">Việc</th>
          <th scope="col">Đối tượng</th><th scope="col">Lý do</th></tr></thead>
        <tbody>{data.items.map((item:AuditEntry)=><tr key={item.id} data-action={item.action}>
          <td>{when(item.at)}</td>
          <td>{item.actor??(item.action==="staff.bootstrap"?"Máy chủ":"Tài khoản không còn")}</td>
          <td>{actionNames[item.action]??item.action}</td>
          <td>{item.object}</td>
          <td>{item.reason || "Không cần"}</td>
        </tr>)}</tbody>
      </table>
    </div>}
    <div className="account-actions">
      <button className="plain" type="button" disabled={before===null} onClick={()=>setBefore(null)}>Mới nhất</button>
      <button className="plain" type="button" disabled={!last || data!.items.length<50}
        onClick={()=>last && setBefore(last.id)}>Cũ hơn</button>
    </div>
  </section>;
}

export function DeletionLookup({sessionLost,guarded}:Shared) {
  const [result,setResult]=useState<DeletionStatus|null>(null);
  const operation=useAccountOperation(sessionLost);
  return <section className="account-card" aria-label="Yêu cầu xóa">
    <h2>Tra yêu cầu xóa</h2>
    <p>Khách đọc mã hồ sơ trên biên nhận xóa. Trang này không hiện tên, ngày sinh hay chủ hồ sơ.</p>
    <form method="post" data-admin-deletion="" onSubmit={event=>{
      event.preventDefault();
      const id=String(new FormData(event.currentTarget).get("id")??"").trim().toLowerCase();
      setResult(null);
      void operation.run(signal=>guarded(adminApi.deletion(id,signal)),setResult);
    }}>
      <label>Mã hồ sơ<input name="id" required minLength={36} maxLength={36} spellCheck={false} autoComplete="off"/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Tra trạng thái</button>
    </form>
    {result && <p role="status" data-admin-deletion-status={result.status}>
      Yêu cầu lúc {when(result.requested_at)}. {result.completed_at?`Đã dọn dữ liệu lúc ${when(result.completed_at)}.`:"Đang chờ dọn dữ liệu."}
    </p>}
  </section>;
}
