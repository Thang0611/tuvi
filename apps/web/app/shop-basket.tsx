"use client";

import {useCallback,useEffect,useRef,useState} from "react";
import {accountApi,AccountRequestError,aiNotice} from "../lib/accounts";
import {when} from "../lib/format";
import {isSubject,readingApi,RefusedError,subjectText,type SubjectId} from "../lib/readings";
import {basketPath,buyPath,cardText,chartPath,dongText,isTrading,orderPath,packText,price,productOf,readChoice,shelf,shopApi,topUpFor,wholeIsBetter,
  xuText,type BasketItem,type Order,type ProductList,type Quoting,type Wallet} from "../lib/shop";
import {AccountError,useAccountOperation} from "./account-access";
import {AccountPanel} from "./account-panel";
import {LoadState,Notice,onReturn,useLoaded} from "./loaded";
import {PublicLink} from "./public-shell";
import {Arrive,ChartPicker} from "./shop-buy";
import {NothingForSale,Paused} from "./shop-parts";

type SessionLost=()=>void;
type Picked={sections:SubjectId[];card:boolean;pack:boolean};
/** made: the order, once it is paid. failed: why it was not. */
type Line={quote:Order;name:string;made?:Order;failed?:string};
const nothing:Picked={sections:[],card:false,pack:false};
/** The address keeps what was ticked, through signing in and through a top-up. */
const toAddress=({sections,card,pack}:Picked):BasketItem[]=>[...sections,...(card?["the_30_ngay" as const]:[]),...(pack?["cau_hoi" as const]:[])];
const fromAddress=(items:BasketItem[]):Picked=>({sections:items.filter(item=>isSubject(item)),card:items.includes("the_30_ngay"),
  pack:items.includes("cau_hoi")});

const load=async(signal:AbortSignal)=>{
  const [shop,wallet]=await Promise.all([shopApi.products(signal),shopApi.wallet(signal)]);
  return {shop,wallet};
};

export function BasketPanel() {
  return <AccountPanel>{sessionLost=><Basket sessionLost={sessionLost}/>}</AccountPanel>;
}

/** Several things for one chart, paid from the purse one after the other. Each stays an order of its own, so each can go back. */
function Basket({sessionLost}:{sessionLost:SessionLost}) {
  const {data,error,reload,refresh}=useLoaded(load,sessionLost,onReturn);
  const [profile,setProfile]=useState(()=>readChoice(location.search).profile);
  const [picked,setPicked]=useState(()=>fromAddress(readChoice(location.search).picked));
  // Back from a top-up, the offer is what somebody came for.
  const [arriving,setArriving]=useState(()=>readChoice(location.search).pay!==null && profile!=="" && toAddress(picked).length>0);
  const [lines,setLines]=useState<Line[]|null>(null);
  const [consent,setConsent]=useState<"given"|"needed"|null>(null);
  const operation=useAccountOperation(sessionLost);

  if (!data) return <LoadState ready={false} error={error} reload={reload}/>;
  const {shop,wallet}=data;
  if (!isTrading(shop) || !wallet || wallet.mode==="off") return <NothingForSale/>;
  if (shop.mode==="paused") return <Paused/>;

  const tick=(next:Picked,of=profile)=>{
    setPicked(next);
    history.replaceState(null,"",basketPath({profile:of,picked:toAddress(next)}));
  };
  const pick=(next:string)=>{
    setProfile(next);
    operation.clearError();
    tick(nothing,next);
  };
  const quote=()=>void operation.run(async signal=>{
    const wanted:Quoting[]=[
      ...picked.sections.map(section=>({product:"mot_phan" as const,profile_id:profile,section,pay:"xu" as const})),
      ...(picked.card?[{product:"the_30_ngay" as const,profile_id:profile,section:null,pay:"xu" as const}]:[]),
      ...(picked.pack?[{product:"cau_hoi" as const,profile_id:null,section:null,pay:"xu" as const}]:[]),
    ];
    const made:Line[]=[];
    for (const one of wanted) {
      const order=await shopApi.quote(one,signal).catch(failure=>{
        setArriving(false);
        if (failure instanceof RefusedError && failure.code==="CONSENT_REQUIRED") setConsent("needed");
        if (failure instanceof RefusedError && ["SHOP_CLOSED","ALREADY_OPEN"].includes(failure.code)) refresh();
        throw failure;
      });
      const [section]=order.sections;
      made.push({quote:order,name:section?subjectText(section.id,section.name):order.product_name});
    }
    return made;
  },made=>{
    setArriving(false);
    setLines(made);
  });

  if (lines) return <Checkout lines={lines} setLines={setLines} shop={shop} picked={toAddress(picked)} operation={operation} back={bought=>{
    setLines(null);
    if (bought) tick(nothing);
    operation.clearError();
    refresh();
  }}/>;
  if (arriving) return <Arrive begin={quote}/>;
  return <form method="post" className="shop-form" data-basket="choose" onSubmit={event=>{
    event.preventDefault();
    quote();
  }}>
    <h2>Chọn lá số rồi đánh dấu những gì muốn mua</h2>
    <p>Trả một lần bằng xu trong ví. Ví đang có {xuText(wallet.balance)}.</p>
    <ChartPicker profile={profile} pick={pick} sessionLost={sessionLost}>{chosen=>
      <Goods key={chosen} profile={chosen} shop={shop} wallet={wallet} picked={picked} setPicked={tick}
        busy={operation.busy} sessionLost={sessionLost}>
    <AccountError message={operation.error}/>
    {consent==="needed" && <div className="shop-consent" data-buy-consent="">
      <h3>Quyền xử lý bằng AI</h3>
      <p>{aiNotice}</p>
      <button type="button" className="primary" disabled={operation.busy} onClick={()=>
        void operation.run(signal=>accountApi.saveConsent("ai_processing",true,signal),()=>setConsent("given"))}>
        Đồng ý cho xử lý bằng AI</button>
    </div>}
    <Notice text={consent==="given"?"Đã lưu lựa chọn. Bây giờ bạn xem báo giá được.":""}/>
    {operation.busy && <p role="status">Đang gửi yêu cầu…</p>}
      </Goods>}</ChartPicker>
    <p className="shop-small">Xem báo giá chưa phải là đặt mua. Bạn xác nhận ở bước sau.</p>
  </form>;
}

function Goods({profile,shop,wallet,picked,setPicked,busy,sessionLost,children}:{
  profile:string;shop:ProductList;wallet:Wallet;picked:Picked;setPicked:(picked:Picked)=>void;busy:boolean;sessionLost:SessionLost;
  children:React.ReactNode;
}) {
  const load=useCallback((signal:AbortSignal)=>readingApi.board(profile,signal),[profile]);
  const {data:board,error,reload}=useLoaded(load,sessionLost,onReturn);
  const view=board && shelf(board);
  if (!view) return <LoadState ready={false} error={error} reload={reload}/>;
  const {locked,missing}=view;
  const [part,whole,card,pack]=(["mot_phan","tron_la_so","the_30_ngay","cau_hoi"] as const).map(id=>productOf(shop,id));
  // What was opened in another tab since is not for sale any more.
  const sections=picked.sections.filter(id=>locked.some(item=>item.id===id));
  const running=wallet.cards.some(item=>item.profile.id===profile);
  const count=sections.length+Number(picked.card)+Number(picked.pack);
  const total=sections.length*part!.xu+(picked.card?card!.xu:0)+(picked.pack?pack!.xu:0);
  const tick=(name:string,checked:boolean,change:()=>void,cost:number,text?:string)=><label key={name}>
    <input type="checkbox" checked={checked} onChange={change}/>
    <span><strong>{name}</strong> <span className="shop-option-price">{xuText(cost)}</span>{text && <span>{text}</span>}</span>
  </label>;
  return <>
    <fieldset className="shop-choices"><legend>Phần của lá số</legend>
      {locked.map(item=>tick(subjectText(item.id,item.name),sections.includes(item.id),()=>setPicked({...picked,
        sections:sections.includes(item.id)?sections.filter(id=>id!==item.id):[...sections,item.id]}),part!.xu))}
      {!locked.length && <p>Mọi phần đọc được của lá số này đều đã mở.</p>}
      {missing.length>0 && <p className="shop-small">{missing.length} phần chưa đủ căn cứ nên không bán.</p>}
    </fieldset>
    <fieldset className="shop-choices"><legend>Câu hỏi</legend>
      {running?<p>Lá số này đang có thẻ chưa hết hạn.</p>:tick(card!.name,picked.card,()=>setPicked({...picked,sections,card:!picked.card}),
        card!.xu,cardText(card!.questions,card!.card_days ?? 30))}
      {tick(pack!.name,picked.pack,()=>setPicked({...picked,sections,pack:!picked.pack}),pack!.xu,pack!.summary)}
    </fieldset>
    {wholeIsBetter(shop,sections.length,locked.length) && <p className="shop-state" role="status" data-basket-hint="">
      Mở cả {locked.length} phần chỉ hết {xuText(locked.length*whole!.xu)}, không đắt hơn {sections.length} phần mua lẻ.{" "}
      <PublicLink href={buyPath({product:"tron_la_so",profile})}>Xem báo giá trọn lá số</PublicLink></p>}
    {children}
    {/* In sight on a telephone however long the list is. */}
    <div className="shop-bar">
      <p role="status" data-basket-total={total}>{total?<>{count} món: <strong>{price(total)}</strong></>:"Chưa chọn gì."}</p>
      <button type="submit" className="primary" disabled={busy || !total}>Xem báo giá</button>
    </div>
  </>;
}

/** The sum of what the server offered, and then what became of each. */
function Checkout({lines,setLines,shop,picked,operation,back}:{
  lines:Line[];setLines:(lines:Line[])=>void;shop:ProductList;picked:BasketItem[];operation:ReturnType<typeof useAccountOperation>;
  back:(bought:boolean)=>void;
}) {
  const title=useRef<HTMLHeadingElement>(null);
  const tried=lines.some(({made,failed})=>made || failed);
  useEffect(()=>title.current?.focus(),[tried]);
  const total=lines.reduce((sum,{quote})=>sum+quote.total_xu,0);
  const {balance,expires_at}=lines.at(-1)!.quote;
  const missing=Math.max(0,total-balance);
  const topUp=productOf(shop,topUpFor(shop,missing));
  const chart=lines.find(({quote})=>quote.profile)?.quote.profile;
  const paid=lines.flatMap(({made})=>made??[]);

  const pay=()=>void operation.run(async signal=>{
    const done:Line[]=[];
    for (const line of lines) {
      // One that is refused does not hold up the others. Without an answer nobody knows, and the page of orders does.
      done.push(await shopApi.confirm(line.quote.id,signal).then(made=>({...line,made}),failure=>{
        if (!(failure instanceof AccountRequestError) || failure.status===401) throw failure;
        return {...line,failed:failure instanceof RefusedError?failure.message:
          "Máy chủ chưa trả lời nên chưa rõ đã mua được chưa. Hãy xem trang Đơn hàng trước khi mua lại."};
      }));
    }
    return done;
  },setLines);

  return <section className="shop-confirm" aria-labelledby="basket-title" data-basket={tried?"done":"confirm"}>
    <h2 id="basket-title" tabIndex={-1} ref={title}>{!tried?"Xác nhận đặt mua":paid.length===lines.length?"Đã mua xong":
      `Đã mua ${paid.length} trong ${lines.length} món`}</h2>
    <dl className="shop-bill">
      {lines.map(({quote,name,made,failed})=><div key={quote.id} data-line={made?"made":failed?"failed":"offered"}>
        <dt>{name}{failed && <span className="error"> {failed}</span>}</dt>
        <dd>{made?<PublicLink href={orderPath(made.id)} aria-label={`Xem đơn ${name}`}>Đã trả {xuText(quote.total_xu)}</PublicLink>:
          failed?"Chưa mua":xuText(quote.total_xu)}</dd></div>)}
      <div className="shop-sum"><dt>{tried?"Đã trả":"Tổng"}</dt>
        <dd>{xuText(tried?paid.reduce((sum,{total_xu})=>sum+total_xu,0):total)}</dd></div>
      {!tried && !missing && <div><dt>Ví sau khi trả</dt><dd>{xuText(balance-total)}</dd></div>}
      {paid.length>0 && <div><dt>Ví còn</dt><dd>{xuText(paid.at(-1)!.balance)}</dd></div>}
    </dl>
    {!tried && missing>0 && <div className="shop-state" data-quote-short={missing}>
      <p>Ví có {xuText(balance)}, còn thiếu {xuText(missing)}. Nạp xong bạn quay lại đúng những món này.</p>
      <PublicLink className="primary" data-quote-top-up="" href={buyPath({product:topUp.id,profile:chart?.id,next:chart?"gio":null,picked})}>
        Nạp {dongText(topUp.xu*1000)}, {packText(topUp)}</PublicLink>
    </div>}
    {!tried && <p>Báo giá giữ đến {when(expires_at)}.</p>}
    <AccountError message={operation.error}/>
    <div className="shop-actions">
      {!tried && !missing && <button type="button" className="primary" data-basket-pay="" disabled={operation.busy} onClick={pay}>
        Trả {xuText(total)}</button>}
      {tried && chart && <PublicLink className="primary" href={chartPath(chart.id,paid.flatMap(({sections})=>sections)[0]?.id)}>
        Mở lá số {chart.name}</PublicLink>}
      <button type="button" className="plain" disabled={operation.busy} onClick={()=>back(tried)}>{tried?"Mua thêm":"Đổi lựa chọn"}</button>
    </div>
    {operation.busy && <p role="status">Đang gửi yêu cầu…</p>}
  </section>;
}
