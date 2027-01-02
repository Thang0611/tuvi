"use client";

import {useEffect,useRef,useState} from "react";
import {batTuRequest,emptyDraft,formField,isBatTu,type BatTu,type BatTuDraft} from "../../lib/bat-tu";
import {branches,kinds,type Issue} from "../../lib/preview";
import {callTool} from "../../lib/tools";
import {BatTuResult} from "./bat-tu-result";

const sexes={female:"Nữ",male:"Nam"};
const calendars={solar:"Dương lịch",lunar:"Âm lịch"};

/** sample is there until somebody has a result of their own. */
export function BatTuTool({sample}:{sample:React.ReactNode}) {
  const [draft,setDraft]=useState(emptyDraft);
  const [issue,setIssue]=useState<Issue|null>(null);
  const [result,setResult]=useState<BatTu|null>(null);
  const [busy,setBusy]=useState(false);
  const request=useRef<AbortController|null>(null);

  useEffect(()=>()=>request.current?.abort(),[]);
  useEffect(()=>{
    if (issue) document.getElementById(issue.field==="body"?"bat-tu-error":issue.field)?.focus();
    else if (result) document.getElementById("bat-tu-told")?.focus();
  },[issue,result]);

  function change(patch:Partial<BatTuDraft>) {
    // A result or a reply still on its way belongs to the old input.
    request.current?.abort();
    request.current=null;
    setDraft({...draft,...patch});
    setIssue(null);
    setResult(null);
    setBusy(false);
  }

  async function submit(event:React.FormEvent) {
    event.preventDefault();
    request.current?.abort();
    const checked=batTuRequest(draft);
    if (checked.issue) return setIssue(checked.issue);
    const current=request.current=new AbortController();
    setIssue(null);
    setResult(null);
    setBusy(true);
    const reply=await callTool("bat-tu",checked.body,isBatTu,current.signal);
    if (request.current!==current) return;
    setBusy(false);
    if (reply.ok) setResult(reply.data);
    else setIssue({field:formField(reply.field,draft),message:reply.message});
  }

  function field(key:Exclude<keyof BatTuDraft,"leap">,label:string,options?:Record<string,string>,placeholder?:string) {
    const invalid=issue?.field===key;
    const props={id:key,value:draft[key],"aria-invalid":invalid,"aria-describedby":invalid?"bat-tu-error":undefined,
      onChange:(event:React.ChangeEvent<HTMLInputElement|HTMLSelectElement>)=>change({[key]:event.target.value})};
    return <div>
      <label htmlFor={key}>{label}</label>
      {options ? <select {...props}>
        {!(key==="calendar" || key==="kind") && <option value="">Chọn…</option>}
        {Object.entries(options).map(([value,text])=><option key={value} value={value}>{text}</option>)}
      </select> : <input {...props} placeholder={placeholder} spellCheck={false}
        inputMode={key==="local"?"text":"numeric"}/>}
    </div>;
  }

  return <>
    <form className="tool-form" method="post" autoComplete="off" noValidate onSubmit={submit}>
      {field("calendar","Loại lịch",calendars)}
      {field("day","Ngày sinh",undefined,"DD")}
      {field("month","Tháng sinh",undefined,"MM")}
      {field("year","Năm sinh",undefined,"YYYY")}
      {draft.calendar==="lunar" && <label className="bat-tu-leap"><input type="checkbox" id="leap" checked={draft.leap}
        aria-invalid={issue?.field==="leap"} onChange={event=>change({leap:event.target.checked})}/>Tháng nhuận</label>}
      {field("kind","Cách nhập giờ",kinds)}
      {draft.kind==="branch" ? field("branch","Khung giờ sinh",branches) :
        draft.kind!=="unknown" && field("local","Giờ sinh",undefined,"Ví dụ 14:30")}
      {field("sex","Giới tính",sexes)}
      {field("target_year","Năm xem (tùy chọn)",undefined,"YYYY")}
      <p className="tool-wide">Giờ theo đồng hồ Việt Nam, không chỉnh theo nơi sinh. Ngày sinh từ 02/1900 đến 12/2100. Giờ 23:00–23:59 được
        tính sang ngày hôm sau.</p>
      {issue && <p className="tool-wide" id="bat-tu-error" role="alert" tabIndex={-1}>{issue.message}</p>}
      <button className="primary" type="submit" disabled={busy}>Lập bốn trụ</button>
      <p className="tool-wide" role="status">{busy?"Đang tính…":""}</p>
    </form>
    {result?<BatTuResult data={result}/>:sample}
  </>;
}
