"use client";

import {useCallback,useState} from "react";
import {number,when,type Staff} from "../lib/admin";
import {aiApi,budgetState,cents,dollars,fitsReader,gateText,isDoubt,problemNames,reasonNames,type AiBoard,type AiModel,type AiSettings,
  type AiTrial,type AiWeek} from "../lib/ai";
import {places} from "../lib/knowledge";
import {allStatements,palaces,stateNames,subjectText,topicNames,type SubjectId} from "../lib/readings";
import {AccountError,useAccountOperation} from "./account-access";
import {LoadState,Notice,Refresh,refreshing,useLoaded,type Guarded} from "./loaded";

type Shared={sessionLost:()=>void;guarded:Guarded};
type Change=Shared & {data:AiBoard;onDone:(value:AiBoard)=>void};
/** While something is being written the numbers change by themselves. */
const follow=({queue}:AiBoard)=>queue.waiting+queue.running===0?0:2000;
const price=({name,input_cents,output_cents}:AiModel)=>
  `${name}, ${number(input_cents/100)} USD vào và ${number(output_cents/100)} USD ra mỗi triệu token`;
const unfit="Mô hình viết và mô hình đọc lại phải cùng là thật hoặc cùng là giả lập. Hai mô hình thật phải khác nhau.";
/** Tells the form about a pair the server would refuse, before anything is sent. */
function checkPair(form:HTMLFormElement,models:AiModel[]) {
  const reader=form.elements.namedItem("reader") as HTMLSelectElement;
  const model=(form.elements.namedItem("model") as HTMLSelectElement).value;
  reader.setCustomValidity(fitsReader(models,model,reader.value)?"":unfit);
}
const tally=(items:{code:string;count:number}[],names:Record<string,string>)=>
  items.map(({code,count})=>`${names[code]??code}: ${number(count)}`);
const weekText=({ready,repaired,needs_review,canceled,median_seconds}:AiWeek,one:string)=>
  `${number(ready)} ${one} xong, trong đó ${number(repaired)} ${one} phải sửa một lần. ${number(needs_review)} ${one} không hiện `+
  `được, ${number(canceled)} ${one} dừng.`+
  (median_seconds===null?"":` Một nửa số ${one} xong trong ${number(median_seconds)} giây`);

export function AiArea({staff,sessionLost,guarded}:Shared & {staff:Staff}) {
  const load=useCallback((signal:AbortSignal)=>guarded(aiApi.board(signal)),[guarded]);
  const {data,setData,error,loading,reload,refresh}=useLoaded(load,sessionLost,follow);
  const [saved,setSaved]=useState({times:0,text:""});
  const manages=staff.permissions.includes("ai:manage");
  const shared={sessionLost,guarded:refreshing(guarded,refresh)};
  const latest=data?.trials[0];
  return <>
    <section className="account-card" aria-label="Tình trạng AI viết bài">
      <h2>AI viết bài</h2>
      <Notice text={saved.text}/>
      <LoadState ready={data!==null} error={error} reload={reload}/>
      {data && <Status data={data}/>}
      {data && <div className="account-actions"><Refresh loading={loading} reload={reload}/></div>}
      {data && manages && <Settings key={saved.times} data={data} onSend={()=>setSaved({...saved,text:""})}
        onDone={value=>{
          setData(value);
          setSaved({times:saved.times+1,text:`Đã lưu cài đặt lúc ${when(value.settings.changed_at)}.`});
        }} {...shared}/>}
    </section>
    {data && <section className="account-card" aria-label="Thử mô hình">
      <h2>Thử mô hình</h2>
      <p>Chạy trên lá số mẫu do máy sinh, không dùng dữ liệu khách. Chạy được cả khi AI đang tắt với khách, và vẫn tính
        vào ngân sách.</p>
      {manages && <Try data={data} onDone={setData} {...shared}/>}
      <p role="status">{latest?`Lần thử mới nhất: mẫu ${latest.sample}, ${
        subjectText(latest.palace,latest.palace_name)}, ${latest.model}. ${stateNames[latest.state]}.`:"Chưa có lần thử nào."}</p>
      {latest && <ul className="ai-trials" data-ai-trials="">{data.trials.map(trial=>
        <Trial key={trial.id} trial={trial}/>)}</ul>}
    </section>}
  </>;
}

const faults=(week:AiWeek)=>week.problems.filter(({code})=>!isDoubt(code));
const doubts=(week:AiWeek)=>week.problems.filter(({code})=>isDoubt(code));

function Status({data}:{data:AiBoard}) {
  const {settings,month,queue,week,week_questions:questions}=data;
  const {share,level}=budgetState(data);
  const [model,reader]=[settings.model,settings.reader].map(id=>data.models.find(item=>item.id===id));
  const lists=([["Vì sao bài dừng",tally(week.reasons,reasonNames)],["Vì sao câu hỏi dừng",tally(questions.reasons,reasonNames)],
    ["Lỗi máy bắt được trong bài viết",tally(faults(week),problemNames)],
    ["Lỗi máy bắt được trong lời đáp",tally(faults(questions),problemNames)],
    ["Chỗ máy nghi, người đọc lại quyết",tally([...doubts(week),...doubts(questions)],problemNames)]] as [string,string[]][])
    .filter(([,lines])=>lines.length>0);
  const facts:[string,string][]=[
    ["Mô hình viết",model?.name??`${settings.model}, bản này không có`],
    ["Mô hình đọc lại",reader?.name??`${settings.reader}, bản này không có`],
    ["Chi tháng này",`${dollars(month.spent_micro)} đã dùng, ${dollars(month.reserved_micro)} đang giữ cho bài chờ, trên
      ${dollars(settings.monthly_budget_cents*10000)}. ${number(month.calls)} lần gọi`],
    ["Hàng chờ",queue.waiting+queue.running===0?"Trống":`${number(queue.waiting)} bài và câu hỏi đang chờ, ${number(queue.running)}
      đang viết. Lâu nhất đã ${number(queue.oldest_seconds??0)} giây`],
    ["Bài luận, bảy ngày qua",weekText(week,"bài")],
    ["Câu hỏi, bảy ngày qua",weekText(questions,"câu")],
  ];
  return <>
    <p role="status" data-ai-state={data.state} className={data.state!=="on" && settings.enabled?"error":undefined}>
      <strong>Bài luận: </strong>{gateText(data)}</p>
    <p role="status" data-ai-chat-state={data.chat_state}
      className={data.chat_state!=="on" && settings.chat_enabled?"error":undefined}>
      <strong>Hỏi đáp: </strong>{gateText(data,true)}</p>
    {model?.simulated && <p className="account-impact">Mô hình này là giả lập: chỉ để thử đường đi, không gọi ra ngoài và
      không tốn tiền thật. Số tiền dưới đây tính theo giá giả định.</p>}
    {model && !model.simulated && <p className="account-impact">Mô hình này gọi ra ngoài qua một dịch vụ trung gian và tốn tiền
      thật. Chỉ dùng với dữ liệu giả.</p>}
    <label>Ngân sách tháng đã dùng {share}%<progress max={100} value={Math.min(share,100)} data-ai-budget={level}/></label>
    {level!=="ok" && <p role="alert" className="error">{level==="full"?
      "Đã dùng hết ngân sách tháng.":"Đã dùng hơn 80% ngân sách tháng."}</p>}
    {(queue.oldest_seconds??0)>300 && <p role="alert" className="error">Có bài hoặc câu hỏi chờ quá năm phút. Hãy kiểm
      tra dịch vụ viết bài trên máy chủ.</p>}
    <dl className="admin-facts">{facts.map(([name,value])=><div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    {lists.map(([title,lines])=><details key={title}><summary>{title}</summary>
      <ul className="admin-lines">{lines.map(line=><li key={line}>{line}</li>)}</ul></details>)}
    {week.problems.length+questions.problems.length>0 && <p>Mỗi bài hoặc lời đáp tính một lần cho mỗi loại lỗi, kể cả khi đã
      sửa xong.</p>}
  </>;
}

function Settings({data,sessionLost,guarded,onSend,onDone}:Change & {onSend:()=>void}) {
  const operation=useAccountOperation(sessionLost);
  const {models,prompts}=data;
  // What a half-filled form started from. The page follows the server, and somebody else's save must not wipe it.
  const [begun,setBegun]=useState<AiSettings|null>(null);
  const settings=begun??data.settings;
  return <details data-ai-settings="">
    <summary>Đổi cài đặt</summary>
    <p>Có hiệu lực ngay với bài và câu hỏi mới. Tắt phần nào thì phần đó đang chờ sẽ dừng lại và khách không mất lượt.</p>
    {settings.revision!==data.settings.revision && <div role="alert" data-ai-outdated="">
      <p className="error">Cài đặt vừa được đổi ở nơi khác, nên phần đang nhập dưới đây không lưu được nữa.</p>
      <button className="plain" type="button" onClick={event=>{
        // The button goes away, so the keyboard moves to the title of the form.
        event.currentTarget.closest("details")?.querySelector("summary")?.focus();
        operation.clearError();
        setBegun(null);
      }}>Bỏ phần đang nhập, lấy giá trị mới</button>
    </div>}
    <form key={settings.revision} method="post" onChange={event=>{
      setBegun(settings);
      checkPair(event.currentTarget,models);
    }} onSubmit={event=>{
      event.preventDefault();
      onSend();
      const fields=new FormData(event.currentTarget);
      const whole=(name:string)=>Number(fields.get(name));
      const values={
        enabled:fields.has("enabled"),chat_enabled:fields.has("chat_enabled"),
        model:String(fields.get("model")),reader:String(fields.get("reader")),
        prompt:String(fields.get("prompt")),max_tokens:whole("max_tokens"),timeout_seconds:whole("timeout_seconds"),
        daily_turns:whole("daily_turns"),daily_questions:whole("daily_questions"),
        monthly_budget_cents:cents(String(fields.get("budget")))??0,
      };
      void operation.run(signal=>
        guarded(aiApi.change(values,settings.revision,String(fields.get("reason")),signal)),onDone);
    }}>
      <fieldset className="admin-checks">
        <legend>Công tắc</legend>
        <label><input type="checkbox" name="enabled" defaultChecked={settings.enabled}/><span>Nhận bài mới từ khách</span></label>
        <label><input type="checkbox" name="chat_enabled" defaultChecked={settings.chat_enabled}/><span>Nhận câu hỏi về lá số từ
          khách</span></label>
      </fieldset>
      <label>Mô hình viết<select name="model" defaultValue={settings.model}>
        {models.map(model=><option key={model.id} value={model.id}>{price(model)}</option>)}
      </select></label>
      <label>Mô hình đọc lại<select name="reader" defaultValue={settings.reader}>
        {models.map(model=><option key={model.id} value={model.id}>{price(model)}</option>)}
      </select></label>
      <label>Lời nhắc<select name="prompt" defaultValue={settings.prompt}>
        {prompts.map(name=><option key={name}>{name}</option>)}
      </select></label>
      <label>Ngân sách mỗi tháng (USD)<input name="budget" required inputMode="decimal" autoComplete="off"
        defaultValue={(settings.monthly_budget_cents/100).toFixed(2).replace(".",",")} pattern="(10000|\d{1,4})([.,]\d{1,2})?"
        title="Từ 0 đến 10000, tối đa hai số lẻ"/></label>
      <label>Số bài luận mỗi khách trong 24 giờ<input name="daily_turns" type="number" required min={0} max={100}
        defaultValue={settings.daily_turns}/></label>
      <label>Số câu hỏi mỗi khách trong 24 giờ<input name="daily_questions" type="number" required min={0} max={100}
        defaultValue={settings.daily_questions}/></label>
      <label>Độ dài tối đa của một lần viết (token)<input name="max_tokens" type="number" required min={500} max={16000}
        defaultValue={settings.max_tokens}/></label>
      <label>Chờ mô hình tối đa (giây)<input name="timeout_seconds" type="number" required min={10} max={180}
        defaultValue={settings.timeout_seconds}/></label>
      <label>Lý do<input name="reason" required maxLength={500}/></label>
      <AccountError message={operation.error}/>
      <button className="primary" type="submit" disabled={operation.busy}>Lưu cài đặt</button>
    </form>
  </details>;
}

function Try({data,sessionLost,guarded,onDone}:Change) {
  const operation=useAccountOperation(sessionLost);
  return <form method="post" data-ai-try="" onChange={event=>checkPair(event.currentTarget,data.models)} onSubmit={event=>{
    event.preventDefault();
    const fields=new FormData(event.currentTarget);
    const word=(name:string)=>String(fields.get(name));
    void operation.run(signal=>guarded(aiApi.trial({sample:Number(fields.get("sample")),palace:word("palace") as SubjectId,
      model:word("model"),reader:word("reader"),prompt:word("prompt")},signal)),onDone);
  }}>
    <label>Lá số mẫu, từ 1 đến 240<input name="sample" type="number" required min={1} max={240} defaultValue={1}/></label>
    <label>Cung hoặc chuyên đề<select name="palace">
      <optgroup label="Cung">{palaces.map(id=><option key={id} value={id}>{places[id]}</option>)}</optgroup>
      <optgroup label="Chuyên đề">{Object.entries(topicNames).map(([id,name])=><option key={id} value={id}>{name}</option>)}</optgroup>
    </select></label>
    <label>Mô hình viết thử<select name="model" defaultValue={data.settings.model}>
      {data.models.map(model=><option key={model.id} value={model.id}>{model.name}</option>)}
    </select></label>
    <label>Mô hình đọc lại thử<select name="reader" defaultValue={data.settings.reader}>
      {data.models.map(model=><option key={model.id} value={model.id}>{model.name}</option>)}
    </select></label>
    <label>Lời nhắc thử<select name="prompt" defaultValue={data.settings.prompt}>
      {data.prompts.map(name=><option key={name}>{name}</option>)}
    </select></label>
    <AccountError message={operation.error}/>
    <button className="primary" type="submit" disabled={operation.busy}>Chạy thử</button>
  </form>;
}

function Trial({trial}:{trial:AiTrial}) {
  const {state,reason,problems,article,draft}=trial;
  const quotes=allStatements(trial.evidence);
  return <li data-ai-trial={state}>
    <p><strong>Mẫu {trial.sample}, {subjectText(trial.palace,trial.palace_name)}, {trial.model}: {stateNames[state]}</strong></p>
    <p>{when(trial.created_at)}, {trial.prompt}{trial.reader && `, ${trial.reader} đọc lại`}. {number(trial.calls)} lần gọi,
      {" "}{number(trial.input_tokens)} token vào, {number(trial.output_tokens)} token ra, {dollars(trial.cost_micro)},
      {" "}{number(trial.milliseconds)} mili giây.{reason && ` ${reasonNames[reason]}.`}</p>
    {problems.length>0 && <ul className="admin-lines">{problems.map(({code,at,detail},index)=>
      <li key={index} data-ai-problem={code}><strong>{problemNames[code]??code}</strong>{at && ` (${at})`}. {detail}</li>)}</ul>}
    {article?.summary && <p>{article.version===2?article.summary:article.summary.text}</p>}
    {article && <ol className="admin-lines">{article.version===2?article.sections.map(({title,paragraphs},index)=>
      <li key={index}><strong>{title}.</strong> {paragraphs.join(" ")}</li>):article.claims.map((claim,index)=>
      <li key={index}><strong>{claim.title}.</strong> {claim.interpretation} {claim.insight} {claim.advice}</li>)}</ol>}
    {quotes.length>0 && <details><summary>Câu sách của lần thử: {quotes.length}</summary>
      <ul className="admin-lines">{quotes.map(item=><li key={item.id}>{item.quote}</li>)}</ul></details>}
    {draft && <details><summary>Nguyên văn trả lời cuối</summary><pre className="ai-draft">{draft}</pre></details>}
  </li>;
}
