"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { branches, exampleDraft, initialDraft, kinds, leapAllowed, pad, postPreview, prepare, removePreview,
  type Draft, type Issue, type Preview } from "../lib/preview";
import { isPalaceId,palaceWords,type PalaceId } from "../lib/chart-map";
import { StartContext } from "./birth-start";
import { Icon,Sky } from "./symbols";
import { chartRequest,type ChartResult } from "../lib/chart";
import { day,when } from "../lib/format";
import { ChartReader } from "./chart-reader";
import { ClaimAccess } from "./account-panel";
import { ReadingTeaser } from "./reading-teaser";

const subscribe = () => () => {};
const canSubmit = () => location.protocol==="https:" ||
  (location.protocol==="http:" && ["localhost","127.0.0.1"].includes(location.hostname));
const addressed = () => new URLSearchParams(location.search).get("cung");
const nowhere = () => null;
const sex = {female:"Nữ",male:"Nam"};
const work = {studying:"Đang học",working:"Đang làm việc",other:"Khác"};
/** What somebody may leave alone. A mistake in one of them opens the part that holds it. */
const optional=["target_year","nickname","work","relationship"];
const thisYear=()=>new Intl.DateTimeFormat("en",{timeZone:"Asia/Ho_Chi_Minh",year:"numeric"}).format();
const relationship = {single:"Độc thân",partnered:"Có đôi",other:"Khác"};
const calendars = {solar:"Dương lịch",lunar:"Âm lịch"};
/** The ways to give an hour. Each leads to the field it asks for. "estimated" is a mark on an hour that was typed. */
const hourWays = [["exact","Nhập giờ phút","local"],["branch","Chọn khung giờ","branch"],["unknown","Chưa biết giờ","kind"]] as const;
/** From 23:00 on the lunar day is the next one. */
const isLate = (d:Draft) => d.kind==="branch"?d.branch==="ty_late":d.kind!=="unknown" && /^23:/.test(d.local);

function Confirmation({preview:p,draft:d}:{preview:Preview;draft:Draft}) {
  const {is_leap_month,...lunar}=p.lunar;
  return <section id="confirmation" aria-labelledby="review">
    <h2 id="review" tabIndex={-1}>Xác nhận thông tin</h2>
    <p>Bạn đã nhập {d.calendar==="solar"?"dương lịch":"âm lịch"}. Hãy kiểm tra hai ngày dưới đây.</p>
    <dl>
      <div><dt>Dương lịch</dt><dd id="solar-date">{day(p.solar)}</dd></div>
      <div><dt>Âm lịch</dt><dd id="lunar-date">{pad(lunar.day)}/{pad(lunar.month)}/{lunar.year}{is_leap_month?" nhuận":""}</dd></div>
      <div><dt>Giờ Việt Nam</dt><dd>{kinds[p.time_precision]} {["estimated","exact"].includes(d.kind) && d.local}</dd></div>
      <div><dt>Giờ địa chi</dt><dd id="hour-branch">{p.hour_branch ? branches[p.hour_branch] : "Chưa biết"}</dd></div>
      <div><dt>Giới tính</dt><dd>{sex[d.sex as keyof typeof sex]}</dd></div>
      <div><dt>Năm xem</dt><dd>{d.target_year}</dd></div>
      {d.nickname.trim() && <div><dt>Biệt danh</dt><dd>{d.nickname.trim()}</dd></div>}
      {d.work && <div><dt>Công việc</dt><dd>{work[d.work as keyof typeof work]}</dd></div>}
      {d.relationship && <div><dt>Quan hệ</dt><dd>{relationship[d.relationship as keyof typeof relationship]}</dd></div>}
    </dl>
    {p.warnings.map((warning,i)=><p key={i}>{warning}</p>)}
  </section>;
}

/** children follow the form for as long as nothing has been sent. */
export function BirthForm({children}:{children:React.ReactNode}) {
  const supportedOrigin=useSyncExternalStore<boolean|null>(subscribe,canSubmit,nowhere);
  const [draft,setDraft]=useState(initialDraft);
  const [preview,setPreview]=useState<Preview|null>(null);
  const [issue,setIssue]=useState<Issue|null>(null);
  // What is on its way, in the words the reader sees.
  const [busy,setBusy]=useState("");
  const [retry,setRetry]=useState<string|null>(null);
  const [notice,setNotice]=useState("");
  const [result,setResult]=useState<ChartResult|"loading"|null>(null);
  const requestRef=useRef<ReturnType<typeof chartRequest>|null>(null);
  const revision=useRef(0);
  // What the chart was asked with, for the tools beside it. It stays in this page and is never written down.
  const [birth,setBirth]=useState<Record<string,unknown>|null>(null);
  const [more,setMore]=useState(false);
  // The palace to open first: pressed on this page, or named by the link that led here.
  const [chosen,setChosen]=useState<PalaceId|null>(null);
  const named=useSyncExternalStore(subscribe,addressed,nowhere);
  /** The palace that was read last. Saving the chart leads back to it. */
  const [read,setRead]=useState<PalaceId|null>(null);
  const start=chosen ?? (isPalaceId(named)?named:null);
  const dirty=draft!==initialDraft;
  const example=supportedOrigin!==false && !busy && !preview && !retry ? exampleDraft(draft) : null;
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
      setIssue({field:"body",message:"Bản nháp đã hết hạn. Hãy bấm “Kiểm tra ngày giờ sinh” lại."});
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
      setBusy("Đang xóa bản nháp…");
      await discard(id,edit?"Đã hủy bản xác nhận cũ.":"Đã xóa nháp.");
      setBusy("");
    } else setNotice("Đã xóa nháp.");
    if (!edit || preview) document.getElementById("calendar")?.focus();
  }

  function refuse(wrong:Issue) {
    if (optional.includes(wrong.field)) setMore(true);
    setIssue(wrong);
  }

  async function submit(event:React.FormEvent) {
    event.preventDefault();
    if (!supportedOrigin || busy || retry || preview) return;
    setNotice("");
    const whole=draft.target_year.trim()?draft:{...draft,target_year:thisYear()};
    const request=prepare(whole);
    if (request.issue) return refuse(request.issue);
    setDraft(whole);
    const current=revision.current;
    setBusy("Đang kiểm tra ngày giờ sinh…");
    setIssue(null);
    const send=async()=>{
      if (current!==revision.current) return;
      const response=await postPreview(request.payload);
      if (current!==revision.current) {
        if (response.preview) await discard(response.preview.preview_id,"Đã hủy kết quả cũ. Hãy đối chiếu lại.");
      } else if (response.issue) refuse(response.issue);
      else {
        const {calendar,date,lunar,is_leap_month,time,zone,sex}=request.payload;
        setBirth({calendar,...(date?{date,is_leap_month}:{lunar}),time,zone,sex});
        setPreview(response.preview);
      }
    };
    try {
      // Serialize first visits across tabs until the browser applies the HttpOnly guest cookie.
      if (navigator.locks) await navigator.locks.request("tuvi-guest-preview",send);
      else await send();
    } catch {
      setIssue({field:"body",message:"Không thể gửi yêu cầu. Hãy thử lại."});
    } finally {
      setBusy("");
    }
  }

  function askHour(kind:string,to:string) {
    change({kind});
    // The button that was pressed goes away.
    requestAnimationFrame(()=>document.getElementById(to)?.focus());
  }

  function field(key:Exclude<keyof Draft,"leap"|"calendar"|"kind">,label:string,options?:Record<string,string>,placeholder?:string) {
    const invalid=issue?.field===key;
    const props={id:key,value:draft[key],"aria-invalid":invalid,"aria-describedby":invalid?"birth-error":undefined,
      onChange:(event:React.ChangeEvent<HTMLInputElement|HTMLSelectElement>)=>change({[key]:event.target.value})};
    return <div>
      <label htmlFor={key}>{label}</label>
      {options ? <select {...props}>
        <option value="">Chọn…</option>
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

  const clearActions=(dirty || preview || retry) && <button type="button" className="plain" disabled={!!busy}
    onClick={()=>reset(false)}>{preview?"Nhập cho người khác":"Xóa nháp"}</button>;
  const editAction=<button type="button" className={preview?.can_create?"plain":"primary"} aria-label="Sửa thông tin"
    disabled={!!busy} onClick={()=>reset(true)}><span>Sửa<span className="wide-only"> thông tin</span></span></button>;
  // Offered with the chart and not before: what is kept earlier holds no chart to read later.
  const claim=preview?.can_create?<ClaimAccess key={preview.preview_id} previewId={preview.preview_id}
    suggestedName={draft.nickname.trim()} about={read ?? start}/>:null;
  if (preview?.can_create && result && result!=="loading" && result.status==="ready")
    return <ChartReader key={result.chart.chart_version_id} chart={result.chart}
        identity={{nickname:draft.nickname.trim(),
          birth:`${day(preview.solar)} · ${draft.kind==="branch"?branches[preview.hour_branch]:draft.local} (giờ Việt Nam)`}}
        source={birth?{birth}:undefined} start={start} claim={claim} reading={<ReadingTeaser about={read ?? start}/>} onPalace={setRead} another={clearActions}>
        {editAction}
      </ChartReader>;

  return <StartContext value={setChosen}><div className="birth-layout" data-step={preview?"confirm":"form"}>
    <div className="birth-sky"><Sky/></div>
    <div className="birth-intro">
      <h1>Lá số Tử Vi của bạn<span className="wide-only">, kể bằng lời thường</span></h1>
      <p className="birth-lead">Bạn mạnh ở đâu, hay vướng ở đâu trong công việc, tiền bạc và tình cảm? Năm nay nên đẩy việc gì, nên canh
        việc gì? Nhập ngày giờ sinh là đọc được ngay.</p>
      <p className="birth-free"><Icon name="check"/><span><span className="small-only">Đủ 12 cung, </span><span className="small-only">miễn phí</span><span
        className="wide-only">Miễn phí, không cần tài khoản</span></span> <a className="small-only" href="#bai-mau">Xem mẫu</a></p>
    </div>
    {supportedOrigin===false ? <p className="https-note">Hãy mở trang qua HTTPS để lập lá số.</p> :
      // Until the scripts are there the form is only to look at, so nothing typed is lost and nothing is sent.
      <form id="birth" method="post" inert={supportedOrigin===null} autoComplete="off" onSubmit={submit} noValidate>
        {preview ? <>
          <Confirmation preview={preview} draft={draft}/>
          {preview.can_create && <>
            {result && result!=="loading" && result.status!=="ready" && <p role="alert">{result.message}</p>}
          </>}
          <div className="birth-confirm">
            {preview.can_create && (!result || result==="loading" || result.status==="retry") &&
              <button type="button" className="primary" disabled={result==="loading"}
                data-chart-retry={result && result!=="loading"?"":undefined} onClick={openChart}>
                {result && result!=="loading"?"Thử lại":"Mở lá số"}
              </button>}
            {editAction}
          </div>
          <p className="version">Giữ đến {when(preview.expires_at)}. Lịch {preview.calendar_version}, quy tắc {preview.rules_version}.</p>
        </> : <>
          <div className="birth-heading">
            <h2>Ngày giờ sinh của bạn</h2>
            {example && <button type="button" className="plain" disabled={!supportedOrigin} onClick={()=>{
              change(example);
              document.getElementById("calendar")?.focus();
              setNotice("Đã điền dữ liệu giả. Hãy bấm “Kiểm tra ngày giờ sinh”.");
            }}>Điền ví dụ</button>}
          </div>
          {start && <p className="birth-first" data-birth-start={start}>Lập xong, trang mở ngay cung <b>{palaceWords[start].name}</b>: {palaceWords[start].ask}</p>}
          <fieldset className="birth-calendar">
            <legend className="sr">Loại lịch</legend>
            {Object.entries(calendars).map(([value,text])=><label key={value}>
              <input type="radio" name="calendar" value={value} checked={draft.calendar===value}
                id={draft.calendar===value?"calendar":undefined} onChange={()=>change({calendar:value})}/>{text}</label>)}
          </fieldset>
          <div className="birth-date">
            {field("day","Ngày",undefined,"DD")}
            {field("month","Tháng",undefined,"MM")}
            {field("year","Năm sinh",undefined,"YYYY")}
          </div>
          {draft.calendar==="lunar" && <div className="birth-lunar">
            <label className="leap"><input type="checkbox" id="leap" checked={draft.leap}
              aria-invalid={issue?.field==="leap"} aria-describedby={issue?.field==="leap"?"birth-error":undefined}
              onChange={e=>change({leap:e.target.checked})}/>Tháng nhuận</label>
            <p>Năm sinh ở trên là năm âm lịch.</p>
            {issue?.field==="leap" && <p id="birth-error" role="alert">{issue.message}</p>}
          </div>}
          <div className="birth-pair">
            {draft.kind==="branch" ? field("branch","Khung giờ sinh",branches) :
              draft.kind==="unknown" ? <div className="birth-nohour"><b>Giờ sinh</b><span>Chưa biết</span></div> :
              field("local","Giờ sinh",undefined,"Ví dụ 14:30")}
            {field("sex","Giới tính",sex)}
          </div>
          <div className="birth-ways" id="kind" role="group" aria-label="Cách nhập giờ" tabIndex={-1}>
            {hourWays.filter(([kind])=>kind!==(draft.kind==="estimated"?"exact":draft.kind)).map(([kind,text,to])=>
              <button key={kind} type="button" className="plain" data-hour={kind} onClick={()=>askHour(kind,to)}>{text}</button>)}
          </div>
          {issue?.field==="kind" && <p id="birth-error" role="alert">{issue.message}</p>}
          {draft.kind==="unknown" && <p>Chưa biết giờ sinh thì chỉ đổi được ngày âm dương, chưa lập được lá số.</p>}
          {isLate(draft) && <p data-late-hour="">Sinh từ 23:00 được tính sang ngày âm hôm sau.</p>}
          <details className="birth-more" open={more} onToggle={event=>setMore(event.currentTarget.open)}>
            <summary>Tùy chọn<span>: tên, năm xem, bối cảnh</span></summary>
            {(draft.kind==="exact" || draft.kind==="estimated") && <label className="leap"><input type="checkbox" id="estimated"
              checked={draft.kind==="estimated"} onChange={event=>change({kind:event.target.checked?"estimated":"exact"})}/>
              Giờ sinh này chỉ là ước lượng</label>}
            {field("nickname","Biệt danh",undefined,"Tối đa 60 ký tự")}
            {field("target_year","Năm xem",undefined,"Để trống là năm nay")}
            <div className="birth-pair">
              {field("work","Công việc",work)}
              {field("relationship","Quan hệ",relationship)}
            </div>
            <p>Công việc và quan hệ không làm đổi vị trí sao.</p>
          </details>
          <button className="primary" disabled={!supportedOrigin || !!busy || !!retry} type="submit">Kiểm tra ngày giờ sinh</button>
          <p>Tính theo giờ Việt Nam. Máy chủ giữ bản nháp đã mã hóa tối đa 24 giờ. Bạn xóa được ngay trong phiên này.</p>
        </>}
        {issue?.field==="body" && <p tabIndex={-1} id="birth-error" role="alert">{issue.message}</p>}
        {retry && <button className="plain" disabled={!!busy} type="button" onClick={()=>reset(true)}>Thử xóa lại</button>}
        <p role="status">{result==="loading"?"Đang lập lá số…":busy || notice}</p>
        {clearActions && <div className="birth-actions">{clearActions}</div>}
      </form>}
    <div className="birth-after">
      <ol>
        <li><b>Nhập ngày giờ sinh</b><span>Dương lịch hay âm lịch đều được. Chỉ nhớ khoảng giờ cũng lập được.</span></li>
        <li><b>Đọc lá số của bạn</b><span>Bản đồ 12 cung, năm xem và Bát Tự mở ra cùng lúc, kèm ví dụ đời thường.</span></li>
        <li><b>Đi sâu nếu muốn</b><span>Bài luận cho từng cung và hỏi đáp về điều bạn đang phân vân.</span></li>
      </ol>
      <p><a href="#bai-mau">Bấm thử trước khi nhập<Icon name="arrow"/></a> <a href="/mau" {...linkProps}>Xem lá số mẫu</a></p>
      <p className="caveat">Chỉ để tham khảo. Cách an sao chưa được chuyên gia đối chứng.</p>
    </div>
  </div>{!preview && children}</StartContext>;
}
