"use client";

import {useCallback,useEffect,useState} from "react";
import {accountApi,AccountRequestError,purposes,type Consents,type History,type Impact,
  type Profile,type ProfileDetail,type Purpose,type Receipt,type Sort} from "../lib/accounts";
import {readSavedChart} from "../lib/chart";
import {AccountError,useAccountOperation} from "./account-access";
import {ChartReader} from "./chart-reader";
import {PublicLink} from "./public-shell";

type SessionLost=()=>void;
const purposeLabels:Record<Purpose,string>={
  profile_storage:"Lưu hồ sơ",
  ai_processing:"Xử lý dữ liệu bằng AI",
  marketing:"Nhận thông tin tiếp thị",
};

function errorMessage(error:unknown) {
  return error instanceof AccountRequestError?error.message:"Chưa tải được dữ liệu. Hãy thử lại.";
}

export function AccountConsents({sessionLost,children}:{sessionLost:SessionLost;children?:(consents:Consents)=>React.ReactNode}) {
  const [data,setData]=useState<Consents|null>(null);
  const [error,setError]=useState("");
  const [version,retry]=useState(0);
  const operation=useAccountOperation(sessionLost);

  useEffect(()=>{
    const controller=new AbortController();
    accountApi.consents(controller.signal).then(value=>{
      if (!controller.signal.aborted) setData(value);
    }).catch(failure=>{
      if (controller.signal.aborted) return;
      if (failure instanceof AccountRequestError && failure.status===401) sessionLost();
      else setError(errorMessage(failure));
    });
    return ()=>controller.abort();
  },[sessionLost,version]);

  return <>
    <section className="account-card" aria-label="Quyền sử dụng dữ liệu">
      <h2>Quyền sử dụng dữ liệu</h2>
      <p>Bạn chọn riêng từng mục đích. Tắt quyền lưu sẽ chặn việc lưu thêm. Hồ sơ đã lưu được giữ đến khi bạn xóa.</p>
      {error && <>
        <AccountError message={error}/>
        <button className="plain" type="button" onClick={()=>{setError("");retry(version+1);}}>Tải lại quyền sử dụng</button>
      </>}
      {!data && !error && <p role="status">Đang tải lựa chọn…</p>}
      {data && <>
        <p>Phiên bản thông báo {data.notice_version}</p>
        <fieldset disabled={operation.busy} className="account-consents">
          <legend>Đồng ý theo mục đích</legend>
          {purposes.map(purpose=><label key={purpose}>
            <input type="checkbox" data-account-consent={purpose} checked={data.choices[purpose]}
              onChange={event=>{
                const granted=event.currentTarget.checked;
                void operation.run(signal=>accountApi.saveConsent(purpose,granted,signal),setData);
              }}/>
            {purposeLabels[purpose]}
          </label>)}
        </fieldset>
        {operation.busy && <p role="status">Đang lưu lựa chọn…</p>}
        <AccountError message={operation.error}/>
      </>}
    </section>
    {data && children?.(data)}
  </>;
}

export function DraftClaim({previewId,suggestedName,sessionLost,canSave}:{
  previewId:string;suggestedName:string;sessionLost:SessionLost;canSave:boolean;
}) {
  const [saved,setSaved]=useState(false);
  const operation=useAccountOperation(sessionLost);
  return <section className="account-card" aria-label="Lưu hồ sơ mẫu">
    <h2>Lưu hồ sơ mẫu</h2>
    {saved?<p role="status">Đã lưu hồ sơ mẫu. Bạn có thể tiếp tục ở đây hoặc <a href="/ho-so">mở thư viện cá nhân</a>.</p>:
      canSave?<form method="post" data-account-claim="" onSubmit={event=>{
        event.preventDefault();
        const name=String(new FormData(event.currentTarget).get("name")??"").trim();
        void operation.run(signal=>accountApi.claim(previewId,name,signal),()=>setSaved(true));
      }}>
        <label>Tên hồ sơ
          <input name="name" required maxLength={60} defaultValue={suggestedName || "Hồ sơ mẫu"}/>
        </label>
        <button type="submit" className="primary" disabled={operation.busy}>Lưu vào thư viện</button>
        {operation.busy && <p role="status">Đang lưu hồ sơ mẫu…</p>}
        <AccountError message={operation.error}/>
      </form>:<p>Chọn “Lưu hồ sơ” ở phần quyền sử dụng dữ liệu để tiếp tục.</p>}
  </section>;
}

type Filter={search:string;sort:Sort;page:number};
const firstPage:Filter={search:"",sort:"newest",page:1};

export function AccountLibrary({sessionLost}:{sessionLost:SessionLost}) {
  const [filters,setFilters]=useState(firstPage);
  const [view,setView]=useState<History|null>(null);
  const [error,setError]=useState("");
  const [revision,retry]=useState(0);
  const [detail,setDetail]=useState<ProfileDetail|null>(null);
  const [receipt,setReceipt]=useState<Receipt|null>(null);
  const open=useAccountOperation(sessionLost);
  const closeDetail=useCallback(()=>setDetail(null),[]);
  const refresh=useCallback(()=>retry(value=>value+1),[]);

  useEffect(()=>{
    const controller=new AbortController();
    accountApi.history(filters.search,filters.sort,filters.page,controller.signal).then(result=>{
      if (controller.signal.aborted) return;
      setView(result);
      setError("");
    }).catch(failure=>{
      if (controller.signal.aborted) return;
      if (failure instanceof AccountRequestError && failure.status===401) sessionLost();
      else {
        setView(null);
        setError(errorMessage(failure));
      }
    });
    return ()=>controller.abort();
  },[filters,sessionLost,revision]);

  function changeFilters(next:Filter) {
    setView(null);
    setError("");
    setDetail(null);
    setFilters(next);
  }

  return <div className="account-library">
    <section className="account-card" aria-label="Thư viện cá nhân">
      <h2>Thư viện cá nhân</h2>
      <form method="post" className="account-filters" onSubmit={event=>{
        event.preventDefault();
        const fields=new FormData(event.currentTarget);
        changeFilters({search:String(fields.get("search")??"").trim(),sort:fields.get("sort") as Sort,page:1});
      }}>
        <label>Tìm theo tên hoặc ngày sinh
          <input name="search" maxLength={60} placeholder="Tên hoặc YYYY-MM-DD" defaultValue={filters.search}/>
        </label>
        <label>Sắp xếp
          <select name="sort" defaultValue={filters.sort}>
            <option value="newest">Mới nhất</option>
            <option value="oldest">Cũ nhất</option>
            <option value="name">Tên hồ sơ</option>
          </select>
        </label>
        <button className="plain" type="submit" disabled={open.busy}>Tìm hồ sơ</button>
      </form>
      {!view && !error && <p role="status">Đang tải thư viện…</p>}
      {error && <>
        <AccountError message={error}/>
        <button className="plain" type="button" onClick={()=>{setError("");refresh();}}>Tải lại thư viện</button>
      </>}
      {view && (view.items.length===0?
        <p>{filters.search?"Không tìm thấy hồ sơ phù hợp.":"Bạn chưa lưu hồ sơ nào."} <PublicLink href="/">Đối chiếu ngày sinh</PublicLink></p>:
        <ul className="account-profile-list" data-account-history="">
          {view.items.map(profile=><li key={profile.id}>
            <div><strong>{profile.name}</strong><p>Ngày sinh {profile.birth_date}</p></div>
            <button className="plain" type="button" disabled={open.busy}
              data-account-open="" aria-label={`Mở hồ sơ ${profile.name}`}
              onClick={()=>{
                setDetail(null);
                void open.run(signal=>accountApi.profile(profile.id,signal),setDetail);
              }}>Mở hồ sơ</button>
          </li>)}
        </ul>)}
      {open.busy && <p role="status">Đang mở hồ sơ…</p>}
      <AccountError message={open.error}/>
      {view && (view.page>1 || view.has_more) && <div className="account-actions">
        <button className="plain" type="button" disabled={view.page<=1 || open.busy}
          onClick={()=>changeFilters({...filters,page:view.page-1})}>Trang trước</button>
        <p>Trang {view.page}</p>
        <button className="plain" type="button" disabled={!view.has_more || open.busy}
          onClick={()=>changeFilters({...filters,page:view.page+1})}>Trang sau</button>
      </div>}
    </section>
    {detail && <ProfilePanel key={detail.id} initial={detail} sessionLost={sessionLost} close={closeDetail}
      onRename={profile=>{setDetail({...detail,...profile});refresh();}}
      onDelete={value=>{
        setReceipt(value);
        setDetail(null);
        changeFilters({...filters,page:1});
      }}/>}
    {receipt && <DeletionReceipt initial={receipt} key={receipt.id} sessionLost={sessionLost}/>}
  </div>;
}

function DeletionReceipt({initial,sessionLost}:{initial:Receipt;sessionLost:SessionLost}) {
  const [receipt,setReceipt]=useState(initial);
  const operation=useAccountOperation(sessionLost);
  return <section className="account-card" aria-label="Biên nhận xóa hồ sơ" data-account-receipt={receipt.status}>
    <h2>Biên nhận xóa hồ sơ</h2>
    <p role="status">{receipt.status==="completed"?"Đã dọn dữ liệu.":"Đã thu hồi quyền đọc. Dữ liệu đang chờ dọn."}</p>
    <p>Mã hồ sơ <code>{receipt.id}</code></p>
    {receipt.status==="pending" && <button className="plain" type="button" disabled={operation.busy}
      onClick={()=>void operation.run(signal=>accountApi.deletion(receipt.id,signal),setReceipt)}>Kiểm tra tiến độ xóa</button>}
    <AccountError message={operation.error}/>
  </section>;
}

function ProfilePanel({initial,sessionLost,close,onRename,onDelete}:{
  initial:ProfileDetail;sessionLost:SessionLost;close:()=>void;onRename:(profile:Profile)=>void;onDelete:(receipt:Receipt)=>void;
}) {
  const [action,setAction]=useState<"rename"|"export"|"delete"|null>(null);
  const [impact,setImpact]=useState<Impact|null>(null);
  const [notice,setNotice]=useState("");
  const operation=useAccountOperation(sessionLost);
  const chart=readSavedChart(initial.chart);

  function begin(next:typeof action) {
    setAction(next);
    setNotice("");
    setImpact(null);
    operation.clearError();
    if (next==="delete") void operation.run(signal=>accountApi.impact(initial.id,signal),setImpact);
  }

  function authorize(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form=event.currentTarget;
    const password=String(new FormData(form).get("password")??"");
    form.reset();
    if (action==="export") {
      void operation.run(signal=>accountApi.exportProfile(initial.id,password,signal),file=>{
        const url=URL.createObjectURL(file);
        const link=document.createElement("a");
        link.href=url;
        link.download="du-lieu-ho-so.json";
        link.click();
        window.setTimeout(()=>URL.revokeObjectURL(url),1000);
        setNotice("Đã tạo bản xuất dữ liệu.");
        setAction(null);
      });
    } else if (action==="delete" && impact) {
      void operation.run(signal=>accountApi.deleteProfile(initial.id,password,signal),onDelete);
    }
  }

  return <section className="account-card" aria-label="Chi tiết hồ sơ" data-account-detail="">
    <h2>{initial.name}</h2>
    <p>Ngày sinh {initial.birth_date}</p>
    <div className="account-actions">
      <button className="plain" type="button" onClick={close}>Đóng hồ sơ</button>
      <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("rename")}>Đổi tên</button>
      <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("export")}>Xuất dữ liệu</button>
      <button className="plain account-danger" type="button" disabled={operation.busy} onClick={()=>begin("delete")}>Xóa hồ sơ</button>
    </div>
    {notice && <p role="status">{notice}</p>}
    {action==="rename" && <form method="post" data-account-rename="" onSubmit={event=>{
      event.preventDefault();
      const name=String(new FormData(event.currentTarget).get("name")??"").trim();
      void operation.run(signal=>accountApi.rename(initial.id,name,signal),profile=>{
        onRename(profile);
        setAction(null);
        setNotice("Đã đổi tên hồ sơ.");
      });
    }}>
      <label>Tên hồ sơ mới<input name="name" maxLength={60} defaultValue={initial.name} required/></label>
      <button className="primary" type="submit" disabled={operation.busy}>Lưu tên</button>
    </form>}
    {action==="delete" && <div className="account-impact">
      <h3>Ảnh hưởng khi xóa</h3>
      <p>Quyền truy cập bị thu hồi ngay. Dữ liệu sẽ được dọn sau đó.</p>
      {impact && <p data-account-impact="">Chat {impact.chat} · Cặp {impact.pairs} · PDF {impact.pdfs}</p>}
    </div>}
    {(action==="export" || (action==="delete" && impact)) && <form method="post" key={action}
      data-account-reauth={action} onSubmit={authorize}>
      <label>Nhập lại mật khẩu<input type="password" name="password" autoComplete="current-password"
        required minLength={12} maxLength={128}/></label>
      <button className="primary" type="submit" disabled={operation.busy}>
        {action==="export"?"Tải bản xuất JSON":"Xác nhận xóa hồ sơ"}
      </button>
    </form>}
    {action && <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin(null)}>Hủy thao tác</button>}
    {operation.busy && <p role="status">Đang xử lý hồ sơ…</p>}
    <AccountError message={operation.error}/>
    {chart && <ChartReader key={chart.chart_version_id} chart={chart} saved
      identity={{nickname:initial.name,birth:initial.birth_date}}>{null}</ChartReader>}
  </section>;
}
