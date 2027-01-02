"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {accountApi,aiNotice,purposes,type Consents,type Impact,
  type Profile,type ProfileDetail,type Purpose,type Receipt,type Sort} from "../lib/accounts";
import {readSavedChart} from "../lib/chart";
import {day,isoDay} from "../lib/format";
import {stepFor,type ReadingBoard,type SubjectId} from "../lib/readings";
import {chartPath,readChart,readSection,sectionName} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import {goTo} from "./chart-overview";
import {ChartReader} from "./chart-reader";
import {GoogleLink} from "./google-link";
import {LoadState,onReturn,useLoaded} from "./loaded";
import {ProfileChat,type Draft} from "./profile-chat";
import {ProfileReading,type Wanted} from "./profile-reading";
import {ProfileTools} from "./profile-tools";
import {PublicLink} from "./public-shell";
import {ProfileReports} from "./report-block";
import {SharePanel} from "./share-panel";
import {ShopDoor} from "./shop-parts";

type SessionLost=()=>void;
const purposeLabels:Record<Purpose,string>={
  profile_storage:"Lưu hồ sơ",
  ai_processing:"Xử lý dữ liệu bằng AI",
  marketing:"Nhận thông tin tiếp thị",
};

/** What the parts below the choices need from them. consents is null until they are loaded. agree gives the consent to
 *  AI from further down the page. */
export type Agreement={consents:Consents|null;agree:()=>void;busy:boolean;error:string;refresh:()=>void};
const boxTitle="Quyền dữ liệu và AI";

/** Both ways to answer live here, so closing a profile never loses an answer that is on its way. What somebody came for
 *  stands first. The box opens by itself while nothing may be saved, unless quiet says that the page asks for that itself. */
export function AccountConsents({sessionLost,quiet=false,children}:{sessionLost:SessionLost;quiet?:boolean;
  children:(agreement:Agreement)=>React.ReactNode}) {
  const {data:consents,setData,error,reload,refresh}=useLoaded(accountApi.consents,sessionLost,onReturn);
  const choice=useAccountOperation(sessionLost);
  const agreement=useAccountOperation(sessionLost);
  const [opened,setOpened]=useState<boolean|null>(null);
  const open=opened ?? (!quiet && (error!=="" || consents?.choices.profile_storage===false));
  const save=(operation:typeof choice,purpose:Purpose,granted:boolean)=>
    void operation.run(signal=>accountApi.saveConsent(purpose,granted,signal),setData);

  return <>
    {children({consents,agree:()=>save(agreement,"ai_processing",true),busy:agreement.busy,error:agreement.error,
      refresh})}
    <section className="account-card" aria-label="Quyền sử dụng dữ liệu">
      {/* What opened by itself stays open once somebody answers in it. */}
      <details data-account-rights="" open={open} onToggle={event=>setOpened(event.currentTarget.open)}>
      <summary><h2>{boxTitle}</h2></summary>
      <p>Bạn chọn riêng từng mục đích. Tắt quyền lưu sẽ chặn việc lưu thêm. Hồ sơ đã lưu được giữ đến khi bạn xóa.</p>
      <LoadState ready={consents!==null} error={error} reload={reload}/>
      {consents && <>
        <fieldset disabled={choice.busy || agreement.busy} className="account-consents">
          <legend>Đồng ý theo mục đích</legend>
          {purposes.map(purpose=><div key={purpose}>
            <label>
              <input type="checkbox" data-account-consent={purpose} checked={consents.choices[purpose]}
                aria-describedby={purpose==="ai_processing"?"ai-notice":undefined}
                onChange={event=>save(choice,purpose,event.currentTarget.checked)}/>
              {purposeLabels[purpose]}
            </label>
            {purpose==="ai_processing" && <p id="ai-notice">{aiNotice}</p>}
          </div>)}
        </fieldset>
        <p className="account-small">Phiên bản thông báo: {purposes.map(purpose=>
          `${purposeLabels[purpose]} ${consents.notice_versions[purpose]}`).join(", ")}.</p>
        {choice.busy && <p role="status">Đang lưu lựa chọn…</p>}
        <AccountError message={choice.error}/>
      </>}
      </details>
    </section>
  </>;
}

/** canSave is false until somebody has agreed to be stored. Then the button says both, and does both. */
export function DraftClaim({previewId,suggestedName,about,sessionLost,canSave,agreed}:{
  previewId:string;suggestedName:string;about?:SubjectId|null;sessionLost:SessionLost;canSave:boolean;agreed:()=>void;
}) {
  const [saved,setSaved]=useState("");
  const operation=useAccountOperation(sessionLost);
  return <section className="account-card" aria-label="Lưu hồ sơ này">
    <h2>Lưu lá số này</h2>
    {saved?<>
      <p role="status">Đã lưu lá số.</p>
      {about && <p><PublicLink className="primary" data-claim-next="" href={chartPath(saved,about)}>Đọc tiếp {sectionName(about)}</PublicLink></p>}
      <p><PublicLink className={about?"":"primary"} href={chartPath(saved)}>Mở lá số đã lưu</PublicLink></p>
    </>:<form method="post" data-account-claim="" onSubmit={event=>{
        event.preventDefault();
        const name=String(new FormData(event.currentTarget).get("name")??"").trim();
        void operation.run(async signal=>{
          if (!canSave) await accountApi.saveConsent("profile_storage",true,signal);
          return accountApi.claim(previewId,name,signal);
        },profile=>{
          setSaved(profile.id);
          if (!canSave) agreed();
        });
      }}>
        <label>Tên lá số
          <input name="name" required maxLength={60} defaultValue={suggestedName || "Lá số của tôi"}/>
        </label>
        {!canSave && <p>Lưu nghĩa là bạn đồng ý cho trang giữ ngày giờ sinh và lá số này trong tài khoản, đến khi bạn xóa.
          Bạn đổi lựa chọn được ở mục “{boxTitle}”.</p>}
        <button type="submit" className="primary" disabled={operation.busy}>{canSave?"Lưu lá số":"Đồng ý và lưu lá số"}</button>
        {operation.busy && <p role="status">Đang lưu lá số…</p>}
        <AccountError message={operation.error}/>
      </form>}
  </section>;
}

type Filter={search:string;sort:Sort;page:number;group:string};
const fewCharts=3;
const firstPage:Filter={search:"",sort:"newest",page:1,group:""};

export function AccountLibrary({sessionLost,agreement}:{sessionLost:SessionLost;agreement:Agreement}) {
  const [filters,setFilters]=useState(firstPage);
  const load=useCallback((signal:AbortSignal)=>
    accountApi.history(filters.search,filters.sort,filters.page,signal,filters.group),[filters]);
  const {data,current,error,reload,refresh}=useLoaded(load,sessionLost,onReturn);
  // The profiles of an earlier search are no answer to this one.
  const view=current?data:null;
  // Nobody searches among a few.
  const filtering=filters!==firstPage || view?.has_more===true || (view?.items.length??0)>fewCharts || (data?.groups.length??0)>0;
  const [detail,setDetail]=useState<ProfileDetail|null>(null);
  const [receipt,setReceipt]=useState<Receipt|null>(null);
  const open=useAccountOperation(sessionLost);
  /** The chart an order leads back to. The address holds its ID alone, and only until it is closed. */
  const [named,setNamed]=useState(()=>readChart(location.search));
  /** The part of it somebody came to read. */
  const [about,setAbout]=useState(()=>readSection(location.search));
  const shown=detail!==null || named!=="";
  const left=useRef(false);
  const closeDetail=useCallback(()=>{
    left.current=true;
    setDetail(null);
    setNamed("");
    setAbout(null);
    if (location.search) history.replaceState(null,"",location.pathname);
  },[]);
  const arrive=useCallback((found:ProfileDetail)=>{
    setDetail(found);
    setNamed("");
  },[]);
  const seen=detail?.id;
  useEffect(()=>{
    // Whoever came for an article is led to it by the articles themselves.
    if (seen) goTo(about?"reading-title":"profile-title");
    else if (left.current) goTo("library-title");
    left.current=false;
  },[seen,named,about]);

  function changeFilters(next:Filter) {
    setDetail(null);
    setFilters(next);
  }

  return <div className="account-library">
    {/* One chart or the list of them, never both on top of each other. */}
    <section className="account-card" aria-label="Thư viện cá nhân" hidden={shown}>
      <div className="account-actions account-session">
        <h2 id="library-title" tabIndex={-1}>Lá số đã lưu</h2>
        <PublicLink className="primary" href="/">Lập lá số mới</PublicLink>
      </div>
      <form method="post" className="account-filters" hidden={!filtering} onSubmit={event=>{
        event.preventDefault();
        const fields=new FormData(event.currentTarget);
        changeFilters({search:isoDay(String(fields.get("search")??"").trim()),sort:fields.get("sort") as Sort,page:1,
          group:String(fields.get("group")??"")});
      }}>
        <label>Tìm theo tên hoặc ngày sinh
          <input name="search" maxLength={60} placeholder="Tên hoặc 22/01/2023" defaultValue={filters.search}/>
        </label>
        <label>Sắp xếp
          <select name="sort" defaultValue={filters.sort}>
            <option value="newest">Mới nhất</option>
            <option value="oldest">Cũ nhất</option>
            <option value="name">Tên hồ sơ</option>
          </select>
        </label>
        {((data?.groups.length??0)>0 || filters.group) && <label>Nhóm
          <select name="group" defaultValue={filters.group}>
            <option value="">Mọi nhóm</option>
            {[...new Set([...(data?.groups??[]),...(filters.group?[filters.group]:[])])].map(group=>
              <option key={group} value={group}>{group}</option>)}
          </select>
        </label>}
        <button className="plain" type="submit" disabled={open.busy}>Tìm hồ sơ</button>
      </form>
      <LoadState ready={view!==null} error={error} reload={reload}/>
      {view && (view.items.length===0?
        <p>{filters.search || filters.group?"Không tìm thấy lá số phù hợp.":"Bạn chưa lưu lá số nào. Hãy lập lá số rồi bấm “Lưu lá số”."}</p>:
        <ul className="account-profile-list" data-account-history="">
          {view.items.map(profile=><li key={profile.id}>
            <div><strong>{profile.name}</strong>{profile.pinned && <span className="account-tag" data-pinned="">Đang ghim</span>}
              {profile.group && <span className="account-tag">{profile.group}</span>}<p>Ngày sinh {day(profile.birth_date)}</p></div>
            <button className="plain account-open" type="button" disabled={open.busy}
              data-account-open="" aria-label={`Mở hồ sơ ${profile.name}`}
              onClick={()=>{
                setDetail(null);
                setNamed("");
                setAbout(null);
                void open.run(signal=>accountApi.profile(profile.id,signal),setDetail);
              }}>Mở</button>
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
      <p><a href="/so-sanh">So sánh hai người hoặc nhóm</a></p>
      <ShopDoor/>
    </section>
    {named && <NamedChart id={named} found={arrive} close={closeDetail} sessionLost={sessionLost}/>}
    {detail && <ProfilePanel key={detail.id} initial={detail} sessionLost={sessionLost} close={closeDetail}
      agreement={agreement} first={about}
      onRename={profile=>{setDetail({...detail,...profile});refresh();}}
      onDelete={value=>{
        setReceipt(value);
        setDetail(null);
        changeFilters({...filters,page:1});
      }}/>}
    {!shown && <GoogleLink sessionLost={sessionLost}/>}
    {receipt && <DeletionReceipt initial={receipt} key={receipt.id} sessionLost={sessionLost}/>}
  </div>;
}

function NamedChart({id,found,close,sessionLost}:{id:string;found:(profile:ProfileDetail)=>void;close:()=>void;sessionLost:SessionLost}) {
  const load=useCallback((signal:AbortSignal)=>accountApi.profile(id,signal),[id]);
  const {data,error,reload}=useLoaded(load,sessionLost);
  useEffect(()=>{
    if (data) found(data);
  },[data,found]);
  return <section className="account-card" aria-label="Lá số vừa chọn">
    <LoadState ready={false} error={error} reload={reload}/>
    {error && <div><BackToList close={close}/></div>}
  </section>;
}

function BackToList({close}:{close:()=>void}) {
  return <button className="plain" type="button" data-account-close="" onClick={close}>
    <span aria-hidden="true">‹</span> Về danh sách lá số</button>;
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

function ProfilePanel({initial,first,sessionLost,close,agreement,onRename,onDelete}:{initial:ProfileDetail;first:SubjectId|null;
  sessionLost:SessionLost;close:()=>void;agreement:Agreement;onRename:(profile:Profile)=>void;
  onDelete:(receipt:Receipt)=>void}) {
  const [action,setAction]=useState<"rename"|"group"|"share"|"export"|"delete"|null>(null);
  const [impact,setImpact]=useState<Impact|null>(null);
  const [notice,setNotice]=useState("");
  const [offer,setOffer]=useState<Draft|null>(null);
  const operation=useAccountOperation(sessionLost);
  const chart=readSavedChart(initial.chart);
  const [wanted,setWanted]=useState<Wanted|null>(()=>first && {about:first,turn:1});
  /** What the articles know, for the chart beside them. Null until they know it. */
  const [board,setBoard]=useState<ReadingBoard|null>(null);
  const read=(about:SubjectId)=>{
    setWanted(last=>({about,turn:(last?.turn??0)+1}));
    goTo("reading-title");
  };

  function begin(next:typeof action) {
    setAction(next);
    setNotice("");
    setImpact(null);
    operation.clearError();
    if (next==="delete") void operation.run(signal=>accountApi.impact(initial.id,signal),setImpact);
  }

  function place(pinned:boolean,group:string,said:string) {
    setNotice("");
    void operation.run(signal=>accountApi.place(initial.id,pinned,group,signal),profile=>{
      onRename(profile);
      setAction(null);
      setNotice(said);
    });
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
    <div><BackToList close={close}/></div>
    <div>
      <h2 id="profile-title" tabIndex={-1}>{initial.name}</h2>
      <p>Ngày sinh {day(initial.birth_date)}</p>
    </div>
    <details className="account-manage" data-account-manage="">
    <summary>Quản lý lá số</summary>
    <div className="account-actions">
      <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("rename")}>Đổi tên</button>
      <button className="plain" type="button" disabled={operation.busy} data-pin="" onClick={()=>
        place(!initial.pinned,initial.group,initial.pinned?"Đã bỏ ghim.":"Đã ghim. Đây là lá số của bạn, lá ghim trước đó được bỏ ghim.")}>
        {initial.pinned?"Bỏ ghim":"Ghim là lá số của tôi"}</button>
      <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("group")}>Xếp nhóm</button>
      {chart && <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("share")}>Chia sẻ</button>}
      <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin("export")}>Xuất dữ liệu</button>
      <button className="plain account-danger" type="button" disabled={operation.busy} onClick={()=>begin("delete")}>Xóa hồ sơ</button>
    </div>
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
    {action==="group" && <form method="post" data-account-group="" onSubmit={event=>{
      event.preventDefault();
      place(initial.pinned,String(new FormData(event.currentTarget).get("group")??"").trim(),"Đã xếp nhóm.");
    }}>
      <label>Nhóm, ví dụ Gia đình hoặc Bạn bè. Bỏ trống để ra khỏi nhóm
        <input name="group" maxLength={30} defaultValue={initial.group}/></label>
      <button className="primary" type="submit" disabled={operation.busy}>Lưu nhóm</button>
    </form>}
    {action==="share" && <SharePanel profile={initial.id} sessionLost={sessionLost}/>}
    {action==="delete" && <div className="account-impact">
      <h3>Ảnh hưởng khi xóa</h3>
      <p>Quyền truy cập bị thu hồi ngay. Dữ liệu sẽ được dọn sau đó.</p>
      {impact && <p data-account-impact="">Bài luận {impact.readings} · Câu hỏi {impact.chat} · Cặp {impact.pairs} · PDF {impact.pdfs}</p>}
      {impact && impact.paid>0 && <p data-account-paid={impact.paid}>Bạn đã mua {impact.paid} phần hoặc thẻ cho lá số này. Xóa hồ sơ là mất các
        thứ đó, không đổi lại thành xu. Phần nào chưa có bài thì hãy trả lại trước ở trang{" "}
        <PublicLink href="/don-hang">Đơn hàng</PublicLink> để nhận lại xu.</p>}
    </div>}
    {(action==="export" || (action==="delete" && impact)) && <form method="post" key={action}
      data-account-reauth={action} onSubmit={authorize}>
      <label>Nhập lại mật khẩu<input type="password" name="password" autoComplete="current-password"
        required minLength={12} maxLength={128}/></label>
      <button className="primary" type="submit" disabled={operation.busy}>
        {action==="export"?"Tải bản xuất JSON":"Xác nhận xóa hồ sơ"}
      </button>
    </form>}
    {action && <button className="plain" type="button" disabled={operation.busy} onClick={()=>begin(null)}>{action==="share"?"Đóng phần chia sẻ":"Hủy thao tác"}</button>}
    </details>
    {notice && <p role="status">{notice}</p>}
    {operation.busy && <p role="status">Đang xử lý hồ sơ…</p>}
    <AccountError message={operation.error}/>
    {!chart && <div data-account-chartless="">
      <p>Ngày giờ sinh này được lưu khi chưa lập lá số, nên chưa có gì để đọc. Hãy lập lại từ trang đầu, mở lá số rồi bấm “Lưu lá số”.</p>
      <p><PublicLink className="primary" href="/">Lập lá số</PublicLink></p>
    </div>}
    {chart && <ChartReader key={chart.chart_version_id} chart={chart} profile={initial.id}
      source={{saved:initial.id,sessionLost,ask:next=>{setOffer(next);goTo("chat-title");}}}
      identity={{nickname:initial.name,birth:day(initial.birth_date)}}
      toReading={read} articleOf={palace=>board && stepFor(board,palace).kind}
      reading={<>
        <ProfileReading profile={initial.id} sessionLost={sessionLost} agreement={agreement} wanted={wanted} onBoard={setBoard}
          toChat={next=>{setOffer(next);goTo("chat-title");}}/>
        <ProfileReports profile={initial.id} sessionLost={sessionLost} agreement={agreement}/>
      </>}
      chat={<ProfileChat profile={initial.id} sessionLost={sessionLost} agreement={agreement} offer={offer}/>}
      more={<ProfileTools profile={initial.id} sessionLost={sessionLost} ask={next=>{setOffer(next);goTo("chat-title");}}/>}/>}
  </section>;
}
