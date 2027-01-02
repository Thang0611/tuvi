"use client";

import {useCallback,useEffect,useId,useRef,useState} from "react";
import {accountApi,AccountRequestError,aiNotice,type Profile} from "../lib/accounts";
import {when} from "../lib/format";
import {amountText,readingApi,RefusedError,subjectText} from "../lib/readings";
import {buyPath,changeText,chartPath,dongText,goOn,isComplete,isTopUp,isTrading,cardText,needsChart,opensParts,orderPath,packText,payNames,price,
  productIds,productOf,quoteEnd,readChoice,sectionName,shelf,shopApi,sumText,topUpFor,topUps,xuText,type Choice,type Order,type Product,type ProductId,type ProductList,
  type Quoting} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {NothingForSale,Paused} from "./shop-parts";

type SessionLost=()=>void;
/** came: when the quote arrived, on the clock of this reader. change: what is different from the one before. */
type Quote={order:Order;asked:Quoting;came:number;change:string};

const load=async(signal:AbortSignal)=>{
  const [shop,wallet]=await Promise.all([shopApi.products(signal),shopApi.wallet(signal)]);
  return {shop,wallet};
};

export function BuyPanel() {
  return <AccountPanel>{sessionLost=><Buying sessionLost={sessionLost}/>}</AccountPanel>;
}

/** Two steps: choose, then confirm exactly what the server offers. Nothing is ordered before the second.
 *  An address that already says everything goes to the second, and the first is one button away. */
function Buying({sessionLost}:{sessionLost:SessionLost}) {
  const {data,error,reload,refresh}=useLoaded(load,sessionLost,onReturn);
  // Only what is signed in gets here, so there is a window. The address keeps the choice through signing in again.
  const [choice,setChoice]=useState(()=>readChoice(location.search));
  const [arriving,setArriving]=useState(()=>isComplete(choice));
  const [refused,setRefused]=useState("");
  const [quote,setQuote]=useState<Quote|null>(null);
  const [consent,setConsent]=useState<"given"|"needed"|null>(null);
  const agreeing=useAccountOperation(sessionLost);
  /** The title that takes the keyboard when the step changes. */
  const [moved,setMoved]=useState(0);
  const operation=useAccountOperation(sessionLost);

  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {shop,wallet}=data;
  if (!isTrading(shop) || !wallet || wallet.mode==="off") return <NothingForSale/>;
  if (shop.mode==="paused") return <Paused/>;

  const change=(next:Choice)=>{
    setChoice(next);
    setConsent(null);
    setRefused("");
    operation.clearError();
    history.replaceState(null,"",buyPath(next));
  };
  const ask=(asked:Quoting,before?:Order)=>{
    setRefused("");
    void operation.run(signal=>shopApi.quote(asked,signal).catch(failure=>{
      setArriving(false);
      if (failure instanceof RefusedError) {
        setRefused(failure.code);
        if (failure.code==="CONSENT_REQUIRED") setConsent("needed");
        // The price list may say by now why there is no quote.
        if (failure.code==="SHOP_CLOSED") refresh();
      }
      throw failure;
    }),order=>{
      setArriving(false);
      setQuote({order,asked,came:Date.now(),change:before?changeText(before,order):""});
    });
  };
  /** What the choice comes to as a question. An affordable single thing is paid from the purse unless the address says otherwise. */
  const asking=(wanted:Choice):Quoting=>{
    const {xu,pay:ways,per_section}=productOf(shop,wanted.product!);
    return {product:wanted.product!,profile_id:needsChart(wanted.product)?wanted.profile:null,
      section:wanted.product==="mot_phan"?wanted.section as Quoting["section"]:null,
      pay:ways.find(item=>item===wanted.pay) ?? (ways.includes("xu") && (!per_section || wanted.product==="mot_phan") && wallet.balance>=xu?"xu":ways[0]!)};
  };

  if (quote) return <Confirm key={quote.order.id} quote={quote} shop={shop} choice={choice} operation={operation} again={ask} closed={refresh}
    back={()=>{
      operation.clearError();
      setQuote(null);
      setMoved(moved+1);
    }}/>;
  if (arriving) return <Arrive begin={()=>ask(asking(choice))}/>;
  return <Choose shop={shop} balance={wallet.balance} choice={choice} change={change} moved={moved}
    operation={operation} ask={wanted=>ask(asking(wanted))} sessionLost={sessionLost}>
    {refused==="ALREADY_OPEN" && choice.profile && opensParts(choice.product) && <p>
      <PublicLink className="primary" href={chartPath(choice.profile,choice.section)}>
        {choice.section?`Đọc ${sectionName(choice.section)}`:"Mở lá số này"}</PublicLink></p>}
    {consent==="needed" && <div className="shop-consent" data-buy-consent="">
      <h3>Quyền xử lý bằng AI</h3>
      <p>{aiNotice}</p>
      <AccountError message={agreeing.error}/>
      <button type="button" className="primary" disabled={operation.busy || agreeing.busy} onClick={()=>
        void agreeing.run(signal=>accountApi.saveConsent("ai_processing",true,signal),()=>{
          // The offer was all that was waited for.
          setConsent("given");
          operation.clearError();
          ask(asking(choice));
        })}>Đồng ý và xem báo giá</button>
    </div>}
    <Notice text={consent==="given"?"Đã lưu lựa chọn. Bây giờ bạn xem báo giá được.":""}/>
  </Choose>;
}

/** Asks once for the offer the address names. */
export function Arrive({begin}:{begin:()=>void}) {
  const first=useRef(begin);
  useEffect(()=>first.current(),[]);
  return <p role="status" data-buy="arriving">Đang lấy báo giá…</p>;
}

type Operation=ReturnType<typeof useAccountOperation>;
const groups:{name:string;products:readonly ProductId[]}[]=[
  {name:"Mở phần của một lá số",products:productIds.filter(opensParts)},
  {name:"Mua thêm câu hỏi",products:["cau_hoi","the_30_ngay"]},
  {name:"Nạp xu vào ví",products:topUps},
];

function Choose({shop,balance,choice,change,moved,operation,ask,sessionLost,children}:{
  shop:ProductList;balance:number;choice:Choice;change:(choice:Choice)=>void;
  moved:number;operation:Operation;ask:(wanted:Choice)=>void;sessionLost:SessionLost;children:React.ReactNode;
}) {
  // Who came for one kind of thing sees that kind. The rest is one button away.
  const [only,setOnly]=useState(()=>groups.find(({products})=>products.some(id=>id===choice.product)));
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if (moved) title.current?.focus();
  },[moved]);
  const hint=useId();
  /** What the chosen chart still has for sale. Null until it is known. */
  const [stock,setStock]=useState<Stock|null>(null);
  const chosen=choice.product?productOf(shop,choice.product):null;
  const ways=chosen?.pay??[];
  const way=ways.find(item=>item===choice.pay) ?? ways[0];
  const inChart=needsChart(choice.product);
  // The stock of another chart says nothing about this one.
  const here=stock?.profile===choice.profile?stock:null;
  const part=here?.parts.find(item=>item.id===choice.section);
  const ready=chosen!==null && way!==undefined && (!inChart || (opensParts(choice.product)?here!==null && here.parts.length>0:choice.profile!=="")) &&
    (choice.product!=="mot_phan" || part!==undefined);

  const option=(id:ProductId)=>{
    const item=productOf(shop,id);
    return <label key={id}>
      <input type="radio" name="product" value={id} required checked={choice.product===id}
        onChange={()=>change({...choice,product:id,section:id==="mot_phan"?choice.section:"",next:null,picked:[]})}/>
      <span><strong>{item.name}</strong> <span className="shop-option-price">{optionPrice(item)}</span>
        <span>{item.summary}</span></span>
    </label>;
  };
  const more=only && <button type="button" className="plain" data-buy-all="" onClick={()=>{
    setOnly(undefined);
    title.current?.focus();
  }}>Xem mọi thứ có bán</button>;
  if (only?.products===topUps) return <section className="shop-form" data-buy="choose" data-buy-top-up="">
    <h2 tabIndex={-1} ref={title}>Nạp xu vào ví</h2>
    <p>Ví đang có {xuText(balance)}. Chọn một gói để xem lại số tiền trước khi đặt.
      {goOn(choice) && ` Nạp xong bạn quay lại ${goOn(choice)!.text}.`}</p>
    <ul className="shop-packs">{topUps.map(id=>productOf(shop,id)).map(item=><li key={item.id}>
      <button type="button" data-pack={item.id} aria-current={choice.product===item.id?"true":undefined} disabled={operation.busy} onClick={()=>{
        const wanted={...choice,product:item.id};
        change(wanted);
        ask(wanted);
      }}><Pack item={item}/></button></li>)}</ul>
    <AccountError message={operation.error}/>
    {children}
    {operation.busy && <p role="status">Đang lấy báo giá…</p>}
    <p>{more}</p>
  </section>;
  return <form method="post" className="shop-form" data-buy="choose" onSubmit={event=>{
    event.preventDefault();
    if (ready) ask({...choice,section:choice.product==="mot_phan"?part!.id:"",pay:way});
  }}>
    <h2 tabIndex={-1} ref={title}>Chọn nội dung</h2>
    {(only?[only]:groups).map(({name,products})=><fieldset key={name} className="shop-choices"><legend>{name}</legend>{products.map(option)}</fieldset>)}
    {more}

    {inChart && <ChartPicker profile={choice.profile} pick={profile=>change({...choice,profile,section:""})} sessionLost={sessionLost}>
      {profile=>opensParts(choice.product) && <Parts key={profile} profile={profile} choice={choice} change={change}
        product={choice.product!} shop={shop} stock={here} setStock={setStock} hint={hint} sessionLost={sessionLost}/>}
    </ChartPicker>}

    {chosen && ways.length>1 && <fieldset className="shop-choices shop-pay-with">
      <legend>Cách trả</legend>
      {ways.map(item=><label key={item}>
        <input type="radio" name="pay" value={item} checked={item===way} onChange={()=>change({...choice,pay:item})}/>
        <span><strong>{payNames[item]}</strong>{item==="xu" && <span>Ví đang có {xuText(balance)}.</span>}</span>
      </label>)}
    </fieldset>}
    {chosen && ways.length===1 && <p>{way==="xu"?`Trả bằng xu trong ví. Ví đang có ${xuText(balance)}.`:"Trả bằng chuyển khoản."}</p>}

    <AccountError message={operation.error}/>
    {children}
    <button type="submit" className="primary" disabled={operation.busy || (chosen!==null && !ready)}>Xem báo giá</button>
    {operation.busy && <p role="status">Đang gửi yêu cầu…</p>}
    <p className="shop-small">Xem báo giá chưa phải là đặt mua. Bạn xác nhận ở bước sau.</p>
  </form>;
}
/** What is paid and what comes of it, side by side. */
export function Pack({item}:{item:Product}) {
  return <><strong>{dongText(item.xu*1000)}</strong><span>{packText(item)}</span></>;
}
const optionPrice=({per_section,xu,tops_up}:Product)=>tops_up?dongText(xu*1000):`${price(xu)}${per_section?" mỗi phần":""}`;

type Stock={profile:string;parts:{id:Quoting["section"] & string;name:string}[]};

/** Which chart of the library, and then what is asked about it. */
export function ChartPicker({profile,pick,sessionLost,children}:{
  profile:string;pick:(profile:string)=>void;sessionLost:SessionLost;children:(profile:string)=>React.ReactNode;
}) {
  const [pages,setPages]=useState(1);
  // The chart the address names may stand on a later page of the library.
  const [named]=useState(profile);
  const load=useCallback(async(signal:AbortSignal)=>{
    const lists=await Promise.all(Array.from({length:pages},(_,at)=>accountApi.history("","newest",at+1,signal)));
    const items:Profile[]=lists.flatMap(list=>list.items);
    if (named && !items.some(item=>item.id===named)) {
      const found=await accountApi.profile(named,signal).catch(failure=>{
        if (failure instanceof AccountRequestError && failure.status===404) return null;
        throw failure;
      });
      if (found) items.unshift(found);
    }
    return {items,more:lists.at(-1)!.has_more};
  },[pages,named]);
  const {data,error,loading,reload}=useLoaded(load,sessionLost,onReturn);
  // With one chart there is nothing to choose.
  const single=data && !data.more && data.items.length===1?data.items[0]!.id:"";
  const first=useRef(pick);
  useEffect(()=>{first.current=pick;});
  useEffect(()=>{
    if (single && !profile) first.current(single);
  },[single,profile]);
  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {items,more}=data;
  if (!items.length) return <p className="shop-state" data-buy-charts="none">Bạn chưa lưu lá số nào.{" "}
    <PublicLink href="/">Lập một lá số rồi lưu lại</PublicLink>, sau đó quay lại đây.</p>;
  const picked=items.find(item=>item.id===profile);
  return <div className="shop-chart" data-buy-charts={items.length}>
    <LoadState ready error={error} reload={reload}/>
    <label>Lá số
      <select name="profile" required value={picked?.id??""} onChange={event=>pick(event.currentTarget.value)}>
        <option value="" disabled>Chọn một lá số đã lưu</option>
        {items.map(item=><option key={item.id} value={item.id}>{item.name}, sinh {item.birth_date}</option>)}
      </select>
    </label>
    {more && <button type="button" className="plain" disabled={loading} onClick={()=>setPages(pages+1)}>
      {loading?"Đang tải…":"Tải thêm lá số cũ hơn"}</button>}
    {picked && children(picked.id)}
  </div>;
}

function Parts({profile,choice,change,product,shop,stock,setStock,hint,sessionLost}:{
  profile:string;choice:Choice;change:(choice:Choice)=>void;product:ProductId;shop:ProductList;stock:Stock|null;
  setStock:(stock:Stock)=>void;hint:string;sessionLost:SessionLost;
}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.board(profile,signal),[profile]);
  const {data:board,error,reload}=useLoaded(load,sessionLost,onReturn);
  const view=board && shelf(board);
  useEffect(()=>{
    if (board) setStock({profile,parts:shelf(board)?.locked??[]});
  },[board,profile,setStock]);
  if (!view || !stock) return <LoadState ready={false} error={error} reload={reload}/>;
  const {locked,open,missing}=view;
  const left=missing.length>0 && ` ${missing.length} phần chưa đủ căn cứ nên không bán.`;
  if (!locked.length) return <p className="shop-state" role="status" data-buy-parts="0">
    {open.length?`Mọi phần đọc được của lá số này đều đã mở (${open.length} phần).`:"Chưa phần nào của lá số này có đủ căn cứ."}
    {left}</p>;
  const unit=productOf(shop,product).xu;
  if (product==="tron_la_so") return <p role="status" data-buy-parts={locked.length}>Lá số này còn {locked.length} phần mở được:{" "}
    {locked.length} × {xuText(unit)} = {price(locked.length*unit)}.{open.length>0 && ` ${open.length} phần đã mở, không tính tiền lại.`}
    {left} Báo giá ở bước sau ghi đủ tên từng phần.</p>;
  return <>
    <label>Phần muốn mở
      <select name="section" required value={locked.some(item=>item.id===choice.section)?choice.section:""} aria-describedby={hint}
        onChange={event=>change({...choice,section:event.currentTarget.value as Choice["section"]})}>
        <option value="" disabled>Chọn một phần</option>
        {locked.map(item=><option key={item.id} value={item.id}>{subjectText(item.id,item.name)} ({amountText(item)})</option>)}
      </select>
    </label>
    <p id={hint} className="shop-small" data-buy-parts={locked.length}>Danh sách chỉ có phần chưa mở.{left}</p>
  </>;
}

/** What the server offers, word for word. Anything that could have changed means another quote, never another price. */
function Confirm({quote:{order,asked,came,change},shop,choice,operation,again,closed,back}:{
  quote:Quote;shop:ProductList;choice:Choice;operation:Operation;again:(asked:Quoting,before:Order)=>void;closed:()=>void;back:()=>void;
}) {
  const title=useRef<HTMLHeadingElement>(null);
  const [over,setOver]=useState(false);
  const [refused,setRefused]=useState("");
  const [placed,setPlaced]=useState(false);
  const ends=quoteEnd(order,came);
  useEffect(()=>title.current?.focus(),[]);
  useEffect(()=>{
    const timer=setTimeout(()=>setOver(true),Math.max(0,ends-Date.now()));
    return ()=>clearTimeout(timer);
  },[ends]);

  const {id,product_name,profile,sections,card_days,questions,tops_up,unit_xu,total_xu,total_vnd,pay,balance,expires_at}=order;
  const missing=pay==="xu"?Math.max(0,total_xu-balance):0;
  const topUp=productOf(shop,topUpFor(shop,missing));
  const ways=productOf(shop,order.product).pay;
  const filling=isTopUp(order.product);
  const after=filling?goOn(choice):null;
  const {profile:chart,section,next,picked}=choice;

  function confirm() {
    // A tab that slept may not have heard the timer yet.
    if (over || Date.now()>=ends) {
      setOver(true);
      if (over) again(asked,order);
      return;
    }
    setRefused("");
    void operation.run(signal=>shopApi.confirm(id,signal).catch(failure=>{
      if (failure instanceof RefusedError) {
        setRefused(failure.code);
        if (["QUOTE_EXPIRED","ALREADY_OPEN","XU_SHORT"].includes(failure.code)) setOver(true);
        if (failure.code==="SHOP_CLOSED") closed();
      }
      throw failure;
    }),made=>{
      setPlaced(true);
      // This page leaves the history, so going back never stands on a button that orders.
      location.replace(orderPath(made.id,after?{profile:chart,section,next,picked}:made.product==="tron_la_so"?{section}:{}));
    });
  }

  return <section className="shop-confirm" aria-labelledby="confirm-title" data-buy="confirm" data-quote={over?"over":"live"}>
    <h2 id="confirm-title" tabIndex={-1} ref={title}>{filling?"Xác nhận nạp xu":"Xác nhận đặt mua"}</h2>
    {change && <p role="status" className="shop-changed" data-quote-change="">{change}</p>}
    <dl className="shop-bill">
      <div><dt>{filling?"Gói nạp":"Sản phẩm"}</dt><dd>{product_name}</dd></div>
      {profile && <div><dt>Lá số</dt><dd data-quote-chart="">{profile.name}</dd></div>}
      {sections.length>0 && <div className="shop-bill-list"><dt>{sections.length} phần sẽ mở</dt>
        <dd><ul>{sections.map(item=><li key={item.id} data-section={item.id}>{subjectText(item.id,item.name)}</li>)}</ul></dd></div>}
      {sections.length>1 && <div><dt>Giá mỗi phần</dt><dd>{price(unit_xu)}</dd></div>}
      {questions>0 && <div><dt>{sections.length?"Câu hỏi kèm theo":"Câu hỏi"}</dt>
        <dd>{card_days?cardText(questions,card_days):`${questions} câu${sections.length?" cho lá số này":", dùng cho lá số nào cũng được"}`}</dd></div>}
      {tops_up>0 && <div><dt>Ví nhận</dt><dd>{xuText(tops_up)}{tops_up>total_xu && `, gồm ${xuText(tops_up-total_xu)} tặng`}</dd></div>}
      {ways.length===1 && <div><dt>Cách trả</dt><dd>{payNames[pay]}</dd></div>}
      <div className="shop-sum"><dt>Tổng</dt><dd>{pay==="xu"?xuText(total_xu):dongText(total_vnd)}
        {!filling && <span>{pay==="xu"?dongText(total_vnd):xuText(total_xu)}</span>}</dd></div>
      {pay==="xu" && !missing && <>
        <div><dt>Ví trước khi trả</dt><dd data-balance-before="">{xuText(balance)}</dd></div>
        <div><dt>Ví sau khi trả</dt><dd data-balance-after="">{xuText(balance-total_xu)}</dd></div>
      </>}
    </dl>
    {ways.length>1 && <div className="shop-ways" role="group" aria-label="Cách trả">{ways.map(item=><button key={item} type="button"
      data-pay-with={item} aria-pressed={item===pay} disabled={operation.busy || placed}
      onClick={()=>{if (item!==pay) again({...asked,pay:item},order);}}>{payNames[item]}<span>{item==="xu"?`đang có ${xuText(balance)}`:"quét mã QR"}</span></button>)}</div>}
    {missing>0 && <div className="shop-state" data-quote-short={missing}>
      <p>Ví có {xuText(balance)}, còn thiếu {xuText(missing)}. Nạp thêm rồi quay lại đúng báo giá này{ways.length>1 && ", hoặc trả bằng chuyển khoản"}.</p>
      <div className="shop-actions">
        <PublicLink className="primary" data-quote-top-up="" href={buyPath({product:topUp.id,profile:asked.profile_id??"",section:asked.section??"",
          next:asked.product as Choice["next"]})}>Nạp {dongText(topUp.xu*1000)}, {packText(topUp)}</PublicLink>
      </div>
    </div>}
    {filling && <p data-quote-next="">Khoản này chỉ cộng xu vào ví. {after?`Nạp xong bạn quay lại ${after.text} và xác nhận riêng ở bước đó.`:
      "Bạn dùng xu để mở bài hoặc mua câu hỏi lúc nào cũng được."}</p>}
    <p role="status">{over?"Báo giá này không còn dùng được. Hãy xem báo giá mới, giá và danh sách phần có thể đã khác.":
      `Báo giá giữ đến ${when(expires_at)}.`}</p>
    <AccountError message={operation.error}/>
    {["TOO_MANY_ORDERS","NOT_FOUND"].includes(refused) && operation.error && <p><PublicLink href="/don-hang">Mở trang Đơn hàng</PublicLink></p>}
    <div className="shop-actions">
      {/* One button for both, so the keyboard stays where it is when the quote runs out. */}
      {(!missing || over) && <button type="button" className="primary" data-buy-confirm="" disabled={operation.busy || placed} onClick={confirm}>
        {over?"Xem báo giá mới":pay==="xu"?`Trả ${xuText(total_xu)}`:filling?`Nạp ${dongText(total_vnd)}`:`Đặt mua ${sumText(order)}`}</button>}
      <button type="button" className="plain" disabled={operation.busy || placed} data-buy-back="" onClick={back}>Đổi lựa chọn</button>
    </div>
    {!over && !missing && pay==="bank" && <p className="shop-small">Bấm nút trên để nhận mã QR và thông tin chuyển khoản. Bạn chưa mất tiền ở bước này.</p>}
    {(operation.busy || placed) && <p role="status">{placed?"Đã có đơn, đang mở trang đơn hàng…":"Đang gửi yêu cầu…"}</p>}
  </section>;
}
