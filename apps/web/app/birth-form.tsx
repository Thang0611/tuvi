"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { branches, exampleDraft, initialDraft, kinds, leapAllowed, pad, postPreview, prepare, removePreview,
  type Draft, type Issue, type Preview } from "../lib/preview";
import { Icon } from "./symbols";
import { chartRequest,type ChartResult } from "../lib/chart";
import { ChartReader } from "./chart-reader";
import { ClaimAccess } from "./account-panel";

const subscribe = () => () => {};
const canSubmit = () => location.protocol==="https:" ||
  (location.protocol==="http:" && ["localhost","127.0.0.1"].includes(location.hostname));
const server = () => false;
const sex = {female:"Nữ",male:"Nam"};
const work = {studying:"Đang học",working:"Đang làm việc",other:"Khác"};
const relationship = {single:"Độc thân",partnered:"Có đôi",other:"Khác"};

function Confirmation({preview:p,draft:d}:{preview:Preview;draft:Draft}) {
  const {day,month,year,is_leap_month}=p.lunar;
  return <section id="confirmation" aria-labelledby="review">
    <h2 id="review" tabIndex={-1}>Xác nhận thông tin</h2>
    <p>Bạn đã nhập {d.calendar==="solar"?"dương lịch":"âm lịch"}. Hãy kiểm tra hai ngày dưới đây.</p>
    <dl>
      <dt>Dương lịch</dt><dd id="solar-date">{p.solar}</dd>
      <dt>Âm lịch</dt><dd id="lunar-date">{pad(day)}/{pad(month)}/{year}{is_leap_month?" nhuận":""}</dd>
      <dt>Giờ Việt Nam</dt><dd>{kinds[p.time_precision]} {["estimated","exact"].includes(d.kind) && d.local}</dd>
      <dt>Giờ địa chi</dt><dd id="hour-branch">{p.hour_branch ? branches[p.hour_branch] : "Chưa biết"}</dd>
      <dt>Giới tính</dt><dd>{sex[d.sex as keyof typeof sex]}</dd>
      <dt>Năm xem</dt><dd>{d.target_year}</dd>
      {d.nickname.trim() && <><dt>Biệt danh</dt><dd>{d.nickname.trim()}</dd></>}
      {d.work && <><dt>Công việc</dt><dd>{work[d.work as keyof typeof work]}</dd></>}
      {d.relationship && <><dt>Quan hệ</dt><dd>{relationship[d.relationship as keyof typeof relationship]}</dd></>}
      <dt>Phiên bản lịch</dt><dd>{p.calendar_version}</dd>
      <dt>Quy tắc an sao</dt><dd>{p.rules_version}</dd>
      <dt>Hết hạn (giờ Việt Nam)</dt><dd>{new Date(p.expires_at).toLocaleString("vi-VN",{timeZone:"Asia/Ho_Chi_Minh"})}</dd>
    </dl>
    {p.warnings.map((warning,i)=><p key={i}>{warning}</p>)}
  </section>;
}

export function BirthForm({children}:{children:React.ReactNode}) {
  const supportedOrigin=useSyncExternalStore(subscribe,canSubmit,server);
  const [draft,setDraft]=useState(initialDraft);
  const [preview,setPreview]=useState<Preview|null>(null);
  const [issue,setIssue]=useState<Issue|null>(null);
  const [busy,setBusy]=useState(false);
  const [retry,setRetry]=useState<string|null>(null);
  const [notice,setNotice]=useState("");
  const [result,setResult]=useState<ChartResult|"loading"|null>(null);
  const requestRef=useRef<ReturnType<typeof chartRequest>|null>(null);
  const revision=useRef(0);
  const dirty=draft!==initialDraft;
  const example=supportedOrigin && !busy && !preview && !retry ? exampleDraft(draft) : null;
  const linkProps=dirty ? {target:"_blank",rel:"noopener noreferrer"} : {};

  useEffect(()=>{
    if (issue) document.getElementById(issue.field==="body"?"birth-error":issue.field)?.focus();
    else if (preview) document.getElementById("review")?.focus();
  },[issue,preview]);

  useEffect(()=>{
    if (!preview) return;
    const timer=setTimeout(()=>{
      cancelChart();
      setPreview(null);
      setIssue({field:"body",message:"Bản nháp đã hết hạn. Hãy đối chiếu lại."});
    },Math.max(0,Date.parse(preview.expires_at)-Date.now()));
    return ()=>{
      clearTimeout(timer);
      requestRef.current?.cancel();
      requestRef.current=null;
    };
  },[preview]);

  function cancelChart() {
    requestRef.current?.cancel();
    requestRef.current=null;
    setResult(null);
  }

  async function openChart() {
    if (!preview?.can_create || (result && (result==="loading" || result.status!=="retry"))) return;
    const request=requestRef.current??=chartRequest(preview,Number(draft.target_year));
    setResult("loading");
    const next=await request.open();
    if (requestRef.current===request && Date.now()<Date.parse(preview.expires_at)) setResult(next);
  }

  function change(patch:Partial<Draft>) {
    revision.current++;
    const next={...draft,...patch};
    if (!leapAllowed(next)) next.leap=false;
    setDraft(next);
    setIssue(null);
    setNotice("");
  }

  async function discard(id:string,success:string) {
    const result=await removePreview(id);
    if (result==="failed") {
      setRetry(id);
      setIssue({field:"body",message:"Chưa xóa được bản nháp trên máy chủ. Hãy thử xóa lại."});
    } else {
      setRetry(null);
      setNotice(result==="gone"?"Bản nháp đã hết hạn hoặc không còn trong phiên này.":success);
    }
  }

  async function reset(edit:boolean) {
    revision.current++;
    cancelChart();
    const id=preview?.preview_id ?? retry;
    setPreview(null);
    setIssue(null);
    setNotice("");
    if (!edit) setDraft(initialDraft);
    if (id) {
      setBusy(true);
      await discard(id,edit?"Đã hủy bản xác nhận cũ.":"Đã xóa nháp.");
      setBusy(false);
    } else setNotice("Đã xóa nháp.");
    if (!edit || preview) document.getElementById("calendar")?.focus();
  }

  async function submit(event:React.FormEvent) {
    event.preventDefault();
    if (!supportedOrigin || busy || retry || preview) return;
    setNotice("");
    const request=prepare(draft);
    if (request.issue) return setIssue(request.issue);
    const current=revision.current;
    setBusy(true);
    setIssue(null);
    const send=async()=>{
      if (current!==revision.current) return;
      const response=await postPreview(request.payload);
      if (current!==revision.current) {
        if (response.preview) await discard(response.preview.preview_id,"Đã hủy kết quả cũ. Hãy đối chiếu lại.");
      } else if (response.issue) setIssue(response.issue);
      else setPreview(response.preview);
    };
    try {
      // Serialize first visits across tabs until the browser applies the HttpOnly guest cookie.
      if (navigator.locks) await navigator.locks.request("tuvi-guest-preview",send);
      else await send();
    } catch {
      setIssue({field:"body",message:"Không thể gửi yêu cầu. Hãy thử lại."});
    } finally {
      setBusy(false);
    }
  }

  function field(key:Exclude<keyof Draft,"leap">,label:string,options?:Record<string,string>,placeholder?:string) {
    const invalid=issue?.field===key;
    const props={id:key,value:draft[key],"aria-invalid":invalid,"aria-describedby":invalid?"birth-error":undefined,
      onChange:(event:React.ChangeEvent<HTMLInputElement|HTMLSelectElement>)=>change({[key]:event.target.value})};
    return <div>
      <label htmlFor={key}>{label}</label>
      {options ? <select {...props}>
        {!(key==="calendar" || key==="kind") && <option value="">Chọn…</option>}
        {Object.entries(options).map(([value,text])=><option key={value} value={value}>{text}</option>)}
      </select> : <input {...props} placeholder={placeholder} spellCheck={false}
        inputMode={key==="nickname" || key==="local"?"text":"numeric"}
        onPaste={event=>{
          if (!["day","month","year"].includes(key)) return;
          const parts=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(event.clipboardData.getData("text").trim());
          if (parts) {
            event.preventDefault();
            change({day:parts[1],month:parts[2],year:parts[3],leap:false});
          }
        }}/>}
      {invalid && <p id="birth-error" role="alert">{issue.message}</p>}
    </div>;
  }

  const clearActions=<>
    <button type="button" className="plain" disabled={busy} onClick={()=>reset(false)}>Xóa nháp</button>
    <button type="button" className="plain" disabled={busy} onClick={()=>reset(false)}>Nhập cho người khác</button>
  </>;
  const editAction=<button type="button" className={preview?.can_create?"plain":"primary"}
    disabled={busy} onClick={()=>reset(true)}>Sửa thông tin</button>;
  const claim=preview?.can_create?<ClaimAccess key={preview.preview_id} previewId={preview.preview_id}
    suggestedName={draft.nickname.trim()}/>:null;
  if (preview?.can_create && result && result!=="loading" && result.status==="ready")
    return <>
      <ChartReader key={result.chart.chart_version_id} chart={result.chart}
        identity={{nickname:draft.nickname.trim(),
          birth:`${preview.solar} · ${draft.kind==="branch"?branches[preview.hour_branch]:draft.local} (giờ Việt Nam)`}}>
        {editAction}{clearActions}
      </ChartReader>
      {claim}
    </>;

  return <div className="birth-layout">
    <div className="birth-intro">
      <p className="eyebrow">Lịch Việt Nam · Bản phát triển</p>
      <h1>Đối chiếu ngày sinh</h1>
      <p>Đổi giữa âm lịch và dương lịch từ 1900 đến 2100, kiểm tra giờ sinh theo giờ Việt Nam rồi lập lá số 12 cung. Chỉ dùng dữ liệu giả để thử.</p>
      <a href="/mau" {...linkProps}>Xem lá số mẫu <Icon name="arrow" /></a>
      <p className="caveat">Lá số chỉ để tham khảo. Quy tắc an sao chưa được chuyên gia đối chứng.</p>
      {children}
    </div>
    {!supportedOrigin ? <p className="https-note">Hãy mở trang qua HTTPS để đối chiếu ngày sinh.</p> :
      <form id="birth" method="post" autoComplete="off" onSubmit={submit} noValidate>
        {preview ? <>
          <Confirmation preview={preview} draft={draft}/>
          {preview.can_create && <>
            {result && result!=="loading" && result.status!=="ready" && <p role="alert">{result.message}</p>}
            {(!result || result==="loading" || result.status==="retry") &&
              <button type="button" className="primary" disabled={result==="loading"}
                data-chart-retry={result && result!=="loading"?"":undefined} onClick={openChart}>
                {result && result!=="loading"?"Thử lại":"Mở lá số"}
              </button>}
          </>}
          {editAction}
        </> : <>
          <div className="birth-heading">
            <h2>Thông tin sinh</h2>
            {example && <button type="button" className="plain" onClick={()=>{
              change(example);
              document.getElementById("calendar")?.focus();
              setNotice("Đã điền dữ liệu giả. Hãy kiểm tra rồi bấm Đối chiếu ngày sinh.");
            }}>Điền ví dụ</button>}
          </div>
          {field("calendar","Loại lịch",{solar:"Dương lịch",lunar:"Âm lịch"})}
          <p>{draft.calendar==="solar"?"Ngày dương lịch từ 31/01/1900 đến 31/12/2100.":"Năm âm lịch từ 1900 đến 2100. Máy chủ kiểm tra số ngày của tháng và tháng nhuận."}</p>
          <div className="birth-date">
            {field("day","Ngày",undefined,"DD")}
            {field("month","Tháng",undefined,"MM")}
            {field("year","Năm sinh",undefined,"YYYY")}
          </div>
          {draft.calendar==="lunar" && <div>
            <label className="leap"><input type="checkbox" id="leap" checked={draft.leap}
              aria-invalid={issue?.field==="leap"} aria-describedby={issue?.field==="leap"?"birth-error":undefined}
              onChange={e=>change({leap:e.target.checked})}/>Tháng nhuận</label>
            {issue?.field==="leap" && <p id="birth-error" role="alert">{issue.message}</p>}
          </div>}
          <div className="birth-pair">
            {field("kind","Cách nhập giờ",kinds)}
            {draft.kind==="branch" ? field("branch","Khung giờ sinh",branches) :
              draft.kind!=="unknown" && field("local","Giờ sinh (HH:mm)",undefined,"14:30")}
          </div>
          <p>{draft.kind==="unknown"?"Chỉ đối chiếu ngày. Cần biết giờ sinh để lập lá số.":"Chỉ nhập giờ địa phương Việt Nam. Giờ Tý muộn (23:00–23:59) an sao theo ngày âm lịch hôm sau."}</p>
          <div className="birth-pair">
            {field("sex","Giới tính",sex)}
            {field("target_year","Năm xem",undefined,"1900–2100")}
          </div>
          {field("nickname","Biệt danh (tùy chọn)",undefined,"Tối đa 60 ký tự")}
          <h2>Bối cảnh (tùy chọn)</h2>
          <p>Để cá nhân hóa lời giải thích sau này. Bối cảnh không ảnh hưởng đến vị trí sao.</p>
          <div className="birth-pair">
            {field("work","Công việc",work)}
            {field("relationship","Quan hệ",relationship)}
          </div>
          <button type="button" className="plain" onClick={()=>change({work:"",relationship:""})}>Xóa bối cảnh</button>
          <p>Khi gửi, máy chủ giữ bản nháp mã hóa tối đa 24 giờ. Bạn có thể xóa nháp trong phiên này.</p>
          <button className="primary" disabled={busy || !!retry} type="submit">Đối chiếu ngày sinh</button>
        </>}
        {issue?.field==="body" && <p tabIndex={-1} id="birth-error" role="alert">{issue.message}</p>}
        {retry && <button className="plain" disabled={busy} type="button" onClick={()=>reset(true)}>Thử xóa lại</button>}
        <p role="status">{result==="loading"?"Đang lập lá số…":busy?"Đang xử lý…":notice}</p>
        <div className="birth-actions">{clearActions}</div>
      </form>}
    {claim && <div className="birth-claim">{claim}</div>}
  </div>;
}
