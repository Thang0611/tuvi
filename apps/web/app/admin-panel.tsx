"use client";

import {useCallback,useState} from "react";
import {AccountRequestError} from "../lib/accounts";
import {adminApi,AdminRequestError,roles,type Enrolment,type Staff} from "../lib/admin";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {AiArea} from "./admin-ai";
import {AuditTrail,DeletionLookup,StaffRoles} from "./admin-people";
import {LoadState,useLoaded,type Guarded} from "./loaded";
import {KnowledgeArea} from "./admin-knowledge";
import {AdminMetrics} from "./admin-metrics";
import {SalesArea} from "./admin-sales";
import {TicketDesk} from "./admin-tickets";
import {ReleaseBoard} from "./admin-releases";
import "./admin.css";

export function AdminPanel() {
  return <AccountPanel>{sessionLost=><StaffArea sessionLost={sessionLost}/>}</AccountPanel>;
}

function StaffArea({sessionLost}:{sessionLost:()=>void}) {
  const load=useCallback(async(signal:AbortSignal)=>{
    try {
      return await adminApi.me(signal);
    } catch (failure) {
      if (failure instanceof AccountRequestError && failure.status===403) return "none" as const;
      throw failure;
    }
  },[]);
  const {data:staff,error,reload}=useLoaded<Staff|"none">(load,sessionLost);
  // Asking for a new code must not throw away a half-written draft, so the area stays mounted.
  const [entered,setEntered]=useState<Staff|null>(null);
  if (staff && staff!=="none" && staff.mfa==="ok" && staff!==entered) setEntered(staff);
  const guarded=useCallback<Guarded>(request=>request.catch(failure=>{
    if (failure instanceof AdminRequestError && failure.code==="MFA_REQUIRED") reload();
    throw failure;
  }),[reload]);

  if (!staff) return <LoadState ready={false} error={error} reload={reload}/>;
  if (staff==="none") return <section className="account-card" aria-label="Không có quyền">
    <h2>Không có quyền quản trị</h2>
    <p>Tài khoản này chưa được cấp vai trò nào. Hãy nhờ quản trị viên cấp quyền.</p>
  </section>;
  return <>
    <LoadState ready error={error} reload={reload}/>
    <p data-admin-roles="">Vai trò {staff.roles.map(role=>roles[role]).join(", ")}</p>
    {staff.mfa==="enrol" && <EnrolDevice sessionLost={sessionLost} onDone={reload}/>}
    {staff.mfa==="required" && <EnterCode sessionLost={sessionLost} onDone={reload}/>}
    {entered && <div hidden={staff.mfa!=="ok"}>
      <StaffTabs staff={entered} sessionLost={sessionLost} guarded={guarded}/>
    </div>}
  </>;
}

function EnrolDevice({sessionLost,onDone}:{sessionLost:()=>void;onDone:()=>void}) {
  const [device,setDevice]=useState<Enrolment|null>(null);
  const operation=useAccountOperation(sessionLost);
  if (device) return <section className="account-card" aria-label="Khóa cho ứng dụng tạo mã">
    <h2>Thêm khóa vào ứng dụng tạo mã</h2>
    <p>Khóa chỉ hiện một lần. Nhập khóa này vào ứng dụng xác thực trên điện thoại, rồi nhập mã 6 số bên dưới.</p>
    <p><code data-admin-secret={device.secret}>{device.secret.match(/.{4}/g)?.join(" ")}</code></p>
    <p><a href={device.uri}>Mở bằng ứng dụng trên thiết bị này</a></p>
    <CodeForm sessionLost={sessionLost} onDone={onDone}/>
  </section>;
  return <section className="account-card" aria-label="Đăng ký thiết bị tạo mã">
    <h2>Đăng ký thiết bị tạo mã</h2>
    <p>Khu quản trị cần thêm mã một lần từ ứng dụng xác thực. Nhập lại mật khẩu để nhận khóa.</p>
    <form method="post" data-admin-enrol="" onSubmit={event=>{
      event.preventDefault();
      const password=String(new FormData(event.currentTarget).get("password")??"");
      event.currentTarget.reset();
      void operation.run(signal=>adminApi.enrol(password,signal),setDevice);
    }}>
      <label>Nhập lại mật khẩu<input type="password" name="password" autoComplete="current-password"
        required minLength={12} maxLength={128}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Nhận khóa</button>
    </form>
  </section>;
}

function EnterCode({sessionLost,onDone}:{sessionLost:()=>void;onDone:()=>void}) {
  return <section className="account-card" aria-label="Nhập mã một lần">
    <h2>Nhập mã một lần</h2>
    <p>Lấy mã 6 số trong ứng dụng xác thực. Mã có hiệu lực một giờ cho phiên này.</p>
    <CodeForm sessionLost={sessionLost} onDone={onDone}/>
  </section>;
}

function CodeForm({sessionLost,onDone}:{sessionLost:()=>void;onDone:()=>void}) {
  const operation=useAccountOperation(sessionLost);
  return <form method="post" data-admin-code="" onSubmit={event=>{
    event.preventDefault();
    const code=String(new FormData(event.currentTarget).get("code")??"");
    event.currentTarget.reset();
    void operation.run(signal=>adminApi.pass(code,signal),onDone);
  }}>
    <label>Mã 6 số<input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}"
      minLength={6} maxLength={6} required/></label>
    <AccountError message={operation.error}/>
    <button className="primary" type="submit" disabled={operation.busy}>Xác nhận mã</button>
  </form>;
}

const tabs=[
  ["releases:read","Quy tắc"],
  ["knowledge:read","Kho tri thức"],
  ["ai:read","AI"],
  ["tickets:read","Phản ánh"],
  ["orders:read","Bán hàng"],
  ["metrics:read","Vận hành"],
  ["deletions:read","Yêu cầu xóa"],
  ["staff:manage","Nhân sự"],
  ["audit:read","Nhật ký"],
] as const;

function StaffTabs({staff,sessionLost,guarded}:{staff:Staff;sessionLost:()=>void;guarded:Guarded}) {
  const allowed=tabs.filter(([permission])=>staff.permissions.includes(permission));
  const [tab,setTab]=useState<string>(allowed[0]?.[0]??"");
  const shared={sessionLost,guarded};
  return <>
    <nav className="modes admin-tabs" aria-label="Khu quản trị">
      {allowed.map(([permission,label])=><button key={permission} type="button"
        aria-pressed={tab===permission} onClick={()=>setTab(permission)}>{label}</button>)}
    </nav>
    {tab==="releases:read" && <ReleaseBoard staff={staff} {...shared}/>}
    {tab==="knowledge:read" && <KnowledgeArea staff={staff} {...shared}/>}
    {tab==="ai:read" && <AiArea staff={staff} {...shared}/>}
    {tab==="tickets:read" && <TicketDesk staff={staff} {...shared}/>}
    {tab==="orders:read" && <SalesArea staff={staff} {...shared}/>}
    {tab==="metrics:read" && <AdminMetrics {...shared}/>}
    {tab==="deletions:read" && <DeletionLookup {...shared}/>}
    {tab==="staff:manage" && <StaffRoles {...shared}/>}
    {tab==="audit:read" && <AuditTrail {...shared}/>}
  </>;
}
