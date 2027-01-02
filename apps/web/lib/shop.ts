/** What is sold: prices, quotes, orders and the purse of xu. Every sum comes from the server, the page only says it. */
import {accountRequests,AccountRequestError} from "./accounts.ts";
import {number,when} from "./format.ts";
import {palaceWords} from "./chart-map.ts";
import {count,flag,id,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {some,words} from "./overview.ts";
import {isSubject,isTopic,path,refusing,silent,subjectText,topicNames,type PalaceChoice,type ReadingBoard,type SubjectId,type TopicChoice} from "./readings.ts";

export const productIds=["tron_la_so","mot_phan","cau_hoi","the_30_ngay","nap_nho","nap_vua","nap_lon"] as const;
export type ProductId=typeof productIds[number];
export const topUps=["nap_nho","nap_vua","nap_lon"] as const satisfies readonly ProductId[];
/** What opens parts of one saved chart. */
export const opensParts=(product:ProductId|null)=>product==="tron_la_so" || product==="mot_phan";
/** What is for one saved chart: its parts, or questions about it every day. */
export const needsChart=(product:ProductId|null)=>opensParts(product) || product==="the_30_ngay";
export const payNames={bank:"Chuyển khoản",xu:"Xu trong ví"} as const;
export type PayWith=keyof typeof payNames;
/** off: nothing is for sale and articles are free. paused: what was bought still works. */
export type ShopMode="off"|"paused"|"open";
export type Product={id:ProductId;version:number;name:string;summary:string;
  /** The price, of one section when per_section. One number for both ways to pay, because one xu is 1,000 dong. */
  xu:number;per_section:boolean;questions:number;tops_up:number;
  /** Of a card: its questions are the same number on each of these days. */
  card_days:number|null;pay:PayWith[];since:string};
export type Section={id:SubjectId;name:string};
/** test is true as long as no money is real. Every page with a price has to say so. */
export type ProductList={mode:ShopMode;test:true;xu_vnd:1000;typical_sections:number;products:Product[];sections:Section[];
  /** Not for sale. They open with a chart that is bought whole. */
  gifts:Section[]};
export type Quoting={product:ProductId;profile_id:string|null;section:SubjectId|null;pay:PayWith};
export const stateNames={
  quoted:"Chưa xác nhận",
  waiting:"Chờ chuyển khoản",
  expired:"Quá hạn chuyển khoản",
  paid:"Đã trả",
  canceled:"Đã hủy",
} as const;
export type OrderState=keyof typeof stateNames;
/** Only the server moves an order to paid, and for a transfer that means that the money has come. */
export const stateText=({state,pay}:Pick<OrderSummary,"state"|"pay">)=>state==="paid" && pay==="bank"?"Đã nhận tiền":stateNames[state];
export type OrderSummary={id:string;state:OrderState;product:ProductId;product_name:string;
  /** Null when the product belongs to no chart, or when the chart was deleted. */
  profile:{id:string;name:string}|null;
  sections:Section[];questions:number;tops_up:number;card_days:number|null;total_xu:number;total_vnd:number;pay:PayWith;created_at:string;
  paid_at:string|null};
export type Payment={bank:string;account_number:string;account_holder:string;amount_vnd:number;content:string;
  /** Rows of the code, 1 is dark. The quiet zone is not in it. */
  qr:string[];pretend:boolean};
/** Either a section or a number of questions. xu is what comes back, 0 for questions that came along. ends_at is of a card. */
export type Grant={id:string;section:Section|null;questions:number|null;questions_left:number|null;ends_at:string|null;xu:number;
  state:"open"|"returned"|"refunded";returnable:boolean};
const whys=["on_time","late","short","over","second","conflict","tiny","twin"] as const;
export type Received={amount_vnd:number;booked_at:string;outcome:"paid"|"converted"|"ignored"|"refunding"|"refunded";
  why:typeof whys[number]|null;xu:number};
/** code: the words of the transfer, for as long as the order is there. Somebody who paid late still has to name them. */
export type Order=OrderSummary & {code:string|null;product_version:number;unit_xu:number;expires_at:string;balance:number;
  payment:Payment|null;grants:Grant[];received:Received[]};
export const entryNames={
  topped_up:"Nạp xu",
  spent:"Mua hàng",
  returned:"Trả lại phần chưa dùng",
  converted:"Tiền không khớp đơn, đổi thành xu",
  taken_back:"Lấy lại để hoàn tiền",
  restored:"Trả lại ví vì không hoàn tiền nữa",
  gifted:"Nhận từ mã tặng",
} as const;
export type Entry={id:number;kind:keyof typeof entryNames;amount:number;at:string;order_id:string|null};
/** A card that still runs. */
export type Card={per_day:number;left_today:number;questions_left:number;ends_at:string};
export type Wallet={mode:ShopMode;balance:number;questions_left:number;
  cards:(Card & {profile:{id:string;name:string}})[];entries:Entry[]};
export type Gift={xu:number;balance:number};

const some1:Guard<number>=(value):value is number=>count(value) && value>0;
const moment:Guard<string>=(value):value is string=>text(value) && !Number.isNaN(Date.parse(value));
const whole:Guard<number>=(value):value is number=>Number.isSafeInteger(value);
const like=(pattern:RegExp):Guard<string>=>(value):value is string=>text(value) && pattern.test(value);
const isMode=one<ShopMode>("off","paused","open");
const isPay=one(...names(payNames));
const isSections=list(shape<Section>({id:isSubject,name:words}));
const isProduct=shape<Product>({id:one(...productIds),version:some1,name:words,summary:words,xu:some1,per_section:flag,
  questions:count,tops_up:count,card_days:maybe(some1),pay:some(isPay),since:moment});
const isListShape=shape<ProductList>({mode:isMode,
  test:(value):value is true=>value===true,
  xu_vnd:(value):value is 1000=>value===1000,
  typical_sections:some1,products:list(isProduct),sections:isSections,gifts:isSections});
const isProducts=(value:unknown):value is ProductList=>isListShape(value) && value.products.length===productIds.length &&
  productIds.every(wanted=>value.products.some(item=>item.id===wanted));

const summary={id,state:one(...names(stateNames)),product:one(...productIds),product_name:words,
  profile:maybe(shape<NonNullable<OrderSummary["profile"]>>({id,name:text})),sections:isSections,questions:count,
  tops_up:count,card_days:maybe(some1),total_xu:some1,total_vnd:some1,pay:isPay,created_at:moment,paid_at:maybe(moment)};
const isCode=(value:unknown):value is string[]=>list(like(/^[01]{21,97}$/))(value) && value.length>=21 &&
  value.every(row=>row.length===value.length);
const payCode=like(/^TVA[2-9A-HJ-NP-Z]{8}$/);
const isPayment=shape<Payment>({bank:words,account_number:like(/^[0-9A-Z]{6,19}$/),account_holder:words,amount_vnd:some1,
  content:payCode,qr:isCode,pretend:flag});
const isGrantShape=shape<Grant>({id,section:maybe(shape<Section>({id:isSubject,name:words})),questions:maybe(some1),
  questions_left:maybe(count),ends_at:maybe(moment),xu:count,state:one("open","returned","refunded"),returnable:flag});
const isGrant=(value:unknown):value is Grant=>isGrantShape(value) &&
  (value.section===null)===(value.questions!==null) && (value.questions===null)===(value.questions_left===null);
const isReceived=shape<Received>({amount_vnd:some1,booked_at:moment,
  outcome:one("paid","converted","ignored","refunding","refunded"),why:maybe(one(...whys)),xu:count});
const isOrderShape=shape<Order>({...summary,code:maybe(payCode),product_version:some1,unit_xu:some1,expires_at:moment,balance:count,
  payment:maybe(isPayment),grants:list(isGrant),received:list(isReceived)});
/** Sums that do not add up are worse than no page: somebody would pay by them. */
const isOrder=(value:unknown):value is Order=>{
  if (!isOrderShape(value)) return false;
  const {state,code,pay,payment,sections,product,total_xu,total_vnd,unit_xu,paid_at}=value;
  return total_vnd===total_xu*1000 && total_xu===unit_xu*(product==="tron_la_so"?sections.length:1) &&
    (sections.length>0)===opensParts(product) && (paid_at!==null)===(state==="paid") &&
    (code!==null)===(pay==="bank" && state!=="quoted") && (payment!==null)===(state==="waiting") &&
    (payment===null || payment.amount_vnd===total_vnd && payment.content===code);
};
const isQuote=(value:unknown):value is Order=>isOrder(value) && value.state==="quoted";
const isPlaced=(value:unknown):value is Order=>isOrder(value) && value.state!=="quoted";
const isOrders=shape<{items:OrderSummary[]}>({items:list(shape<OrderSummary>(summary))});
const ofCard={per_day:some1,left_today:count,questions_left:count,ends_at:moment};
export const isCard=shape<Card>(ofCard);
const isGift=shape<Gift>({xu:some1,balance:count});
const isWallet=shape<Wallet>({mode:isMode,balance:count,questions_left:count,
  cards:list(shape<Wallet["cards"][number]>({...ofCard,profile:shape<{id:string;name:string}>({id,name:text})})),entries:list(shape<Entry>({
  id:some1,kind:one(...names(entryNames)),amount:whole,at:moment,order_id:maybe(id)}))});

const refusals:Record<string,string>={
  SHOP_CLOSED:"Trang đang tạm dừng nhận đơn mới. Đơn cũ và những phần đã mở vẫn dùng được.",
  NOT_FOUND:"Không tìm thấy đơn này trong tài khoản của bạn.",
  ALREADY_PAID:"Đơn này đã được trả nên không hủy nữa.",
  ORDER_CLOSED:"Đơn này đã hủy nên không trả được nữa. Hãy đặt đơn mới.",
  DELIVERED:"Phần này đã có bài hoặc đã dùng câu hỏi nên không trả lại được.",
  READING_RUNNING:"Bài của phần này đang được viết. Hãy chờ bài xong rồi xem lại.",
  QUESTIONS_USED:"Câu hỏi kèm phần này đã dùng nên không trả lại được.",
};
const ofQuotes={...refusals,
  NOT_FOUND:"Không còn thấy lá số này trong tài khoản của bạn. Hãy chọn lá số khác.",
  ALREADY_OPEN:"Những gì bạn chọn đều đã mở cho lá số này, hoặc thẻ của lá số này chưa hết hạn, nên không cần mua nữa.",
  NOT_ENOUGH_EVIDENCE:"Chưa đủ căn cứ để mở lựa chọn này ở lá số của bạn nên trang không bán. Hãy chọn phần khác.",
  CONSENT_REQUIRED:"Bài luận và lời đáp do AI viết, nên bạn cần đồng ý cho xử lý dữ liệu bằng AI trước khi mua.",
  AI_OFF:"Phần viết bài đang tạm tắt. Mua lúc này thì chưa đọc được, nên trang chưa nhận.",
  AI_BUDGET_REACHED:"Đã chạm mức chi cho AI của tháng này. Mua lúc này thì chưa đọc được, nên trang chưa nhận.",
};
const ofOrders={...refusals,
  NOT_FOUND:"Không còn thấy báo giá này. Nếu bạn đã bấm xác nhận trước đó thì đơn có thể đã có: hãy xem trang Đơn hàng "+
    "trước khi đặt lại.",
  QUOTE_EXPIRED:"Báo giá đã hết hạn nên đơn chưa được tạo.",
  XU_SHORT:"Ví không đủ xu nên đơn chưa được tạo và máy chưa trừ xu nào.",
  ALREADY_OPEN:"Một phần trong báo giá vừa được mở ở nơi khác nên đơn chưa được tạo. Hãy xem báo giá mới.",
  TOO_MANY_ORDERS:"Bạn đang có 10 đơn chờ chuyển khoản. Hãy trả hoặc hủy bớt ở trang Đơn hàng rồi đặt tiếp.",
};

const ofCodes={...refusals,
  VOUCHER_UNKNOWN:"Không có mã này. Hãy xem lại từng chữ và số.",
  VOUCHER_USED:"Bạn đã dùng mã này rồi. Mỗi tài khoản dùng một mã một lần.",
  VOUCHER_EARLY:"Mã này chưa tới ngày dùng.",
  VOUCHER_EXPIRED:"Mã này đã hết hạn.",
  VOUCHER_GONE:"Mã này đã hết lượt.",
  VOUCHER_TRIES:"Bạn đã thử nhiều mã. Hãy đợi 15 phút rồi thử lại.",
  VALIDATION_ERROR:"Mã gồm 6 đến 20 chữ cái không dấu và chữ số.",
};

/** Where no shop was set up none of its routes exist. What belongs to everybody, or to the account as a whole, is null then. */
const orNone=(failure:unknown)=>{
  if (failure instanceof AccountRequestError && failure.status===404) return null;
  throw failure;
};

export function shopClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refusing(refusals));
  const quoting=accountRequests(send,refusing(ofQuotes));
  const ordering=accountRequests(send,refusing(ofOrders));
  const redeeming=accountRequests(send,refusing(ofCodes));
  return {
    /** For everybody, signed in or not. */
    products:(signal?:AbortSignal)=>json("/v1/products",{signal},isProducts).catch(orNone),
    quote:(body:Quoting,signal?:AbortSignal)=>quoting.json("/v1/quotes",{method:"POST",body,signal},isQuote),
    /** Sent twice it is still one order. The answer may be one that was there before, with an ID of its own. */
    async confirm(quote_id:string,signal?:AbortSignal) {
      if (!id(quote_id)) throw new AccountRequestError(422);
      return ordering.json("/v1/orders",{method:"POST",body:{quote_id},signal},isPlaced);
    },
    orders:(signal?:AbortSignal)=>json("/v1/orders",{signal},isOrders).then(({items})=>items).catch(orNone),
    order:async(order:string,signal?:AbortSignal)=>json(path(order,"/v1/orders/"),{signal},isOrder),
    cancel:async(order:string,signal?:AbortSignal)=>
      json(path(order,"/v1/orders/","/cancel"),{method:"POST",body:{},signal},isPlaced),
    /** Where no money moves: the customer says it is paid and it counts. Twice is still once. */
    pretendPaid:async(order:string,signal?:AbortSignal)=>
      json(path(order,"/v1/orders/","/pretend-payment"),{method:"POST",body:{},signal},isPlaced),
    giveBack:async(grant:string,signal?:AbortSignal)=>
      json(path(grant,"/v1/grants/","/return"),{method:"POST",body:{},signal},isPlaced),
    wallet:(signal?:AbortSignal)=>json("/v1/wallet",{signal},isWallet).catch(orNone),
    redeem:(code:string,signal?:AbortSignal)=>
      redeeming.json("/v1/wallet/vouchers",{method:"POST",body:{code},signal},isGift),
  };
}
export const shopApi=shopClient();

/** Whether there are prices to show. While paused they still stand, but nobody can order. */
export const isTrading=(shop:ProductList|null):shop is ProductList=>shop!==null && shop.mode!=="off";
export const productOf=({products}:ProductList,wanted:ProductId)=>products.find(item=>item.id===wanted)!;

export const xuText=(xu:number)=>`${number(xu)} xu`;
export const dongText=(dong:number)=>`${number(dong)} đồng`;
/** One xu is 1,000 dong. People know what a dong is worth, so that comes first. */
export const price=(xu:number)=>`${dongText(xu*1000)} (${xuText(xu)})`;
/** What an order costs, in what it is paid with. */
export const sumText=({pay,total_xu,total_vnd}:Pick<OrderSummary,"pay"|"total_xu"|"total_vnd">)=>
  pay==="xu"?xuText(total_xu):`${dongText(total_vnd)} (${xuText(total_xu)})`;
export const entryText=(amount:number)=>`${amount<0?"−":"+"}${xuText(Math.abs(amount))}`;
/** The whole chart for somebody in the middle. */
export function example(shop:ProductList) {
  const {xu,questions}=productOf(shop,"tron_la_so");
  const sections=shop.typical_sections;
  return {sections,xu:sections*xu,questions:sections*questions};
}

/** What a card gives, in words. */
export const cardText=(questions:number,days:number)=>`${questions/days} câu mỗi ngày trong ${days} ngày, chỉ cho lá số này`;
export const cardLeft=({left_today,per_day,questions_left,ends_at}:Card)=>
  `Hôm nay còn ${left_today} trong ${per_day} câu. Cả thẻ còn ${questions_left} câu, dùng đến ${when(ends_at)}.`;
/** Several parts one by one against the whole chart. The whole costs less, or as much, and opens more. */
export const wholeIsBetter=(shop:ProductList,picked:number,locked:number)=>picked>0 && locked>picked &&
  locked*productOf(shop,"tron_la_so").xu<=picked*productOf(shop,"mot_phan").xu;

/** What the address of the order page may say. IDs only: never a name or a date of birth. */
export type Choice={product:ProductId|null;profile:string;section:SubjectId|"";pay:PayWith|null;
  /** Of a top-up: what somebody was about to open when the purse was short. profile, section and picked are about that. */
  next:Next|null;
  /** What was ticked in the basket. */
  picked:BasketItem[]};
export type Next=Exclude<ProductId,typeof topUps[number]>|"gio";
export type BasketItem=SubjectId|"the_30_ngay"|"cau_hoi";
export const isProductId=one(...productIds);
export const isTopUp=one<ProductId>(...topUps);
const isNext=one<Next>("tron_la_so","mot_phan","cau_hoi","the_30_ngay","gio");
const isBasketItem=(value:unknown):value is BasketItem=>isSubject(value) || value==="the_30_ngay" || value==="cau_hoi";
/** The name of a part where no server has said it yet. */
export const sectionName=(section:SubjectId)=>subjectText(section,isTopic(section)?topicNames[section]:palaceWords[section].name);
const fields=(search:string)=>{
  const given=new URLSearchParams(search);
  return <T extends string>(name:string,guard:Guard<T>)=>{
    const value=given.get(name);
    return guard(value)?value:null;
  };
};
/** One part is bought by itself, except the one that only comes with the whole chart. */
const opener=<T extends ProductId|Next|null>(product:T,section:SubjectId|""|null)=>product==="mot_phan" && section===silent?"tron_la_so":product;
export function readChoice(search:string):Choice {
  const field=fields(search);
  const section=field("phan",isSubject);
  const product=opener(field("goi",isProductId) ?? (section?"mot_phan":null),section);
  return {product,profile:field("ho-so",id)??"",section:section??"",pay:field("tra",isPay),
    next:isTopUp(product)?field("tiep",isNext):null,picked:readPicked(search)};
}
const readPicked=(search:string)=>[...new Set((new URLSearchParams(search).get("chon")??"").split(".").filter(isBasketItem))];
function query({product,profile,section,pay,next,picked}:Partial<Choice>) {
  const said=new URLSearchParams();
  if (product) said.set("goi",product);
  if (profile) said.set("ho-so",profile);
  if (section) said.set("phan",section);
  if (pay) said.set("tra",pay);
  if (next) said.set("tiep",next);
  if (picked?.length) said.set("chon",picked.join("."));
  return said.size?`?${said}`:"";
}
export const buyPath=(choice:Partial<Choice>):`/mua${string}`=>`/mua${query(choice)}`;
/** pay says that the offer is wanted at once. */
export const basketPath=({profile,picked,pay}:Partial<Choice>):`/gio${string}`=>`/gio${query({profile,pay,picked})}`;
/** The offer that opens one part of a chart. The part stays in the address, so that paying leads back to it. */
export const openPath=(profile:string,section:SubjectId)=>buyPath({product:opener("mot_phan",section) as ProductId,profile,section});
/** Nothing is missing, so the offer can be asked for at once. */
export const isComplete=({product,profile,section}:Choice)=>product!==null &&
  (!needsChart(product) || profile!=="" && (product!=="mot_phan" || section!==""));
/** What a top-up was for, to go on with at the price and the rights of that moment. Null when it was for nothing else,
 *  or when the address does not say all of it. */
export function goOn({next,profile,section,picked}:Pick<Choice,"next"|"profile"|"section"|"picked">):{
  path:`/mua${string}`|`/gio${string}`;text:string}|null {
  if (!next) return null;
  if (next==="gio") return profile && picked.length?{path:basketPath({profile,picked,pay:"xu"}),text:`mua ${picked.length} món đã chọn`}:null;
  const wanted:Choice={product:opener(next,section) as ProductId,profile,section,pay:"xu",next:null,picked:[]};
  if (!isComplete(wanted)) return null;
  return {path:buyPath(wanted),text:next==="mot_phan" && section!==silent?`mở ${sectionName(section as SubjectId)}`:
    {mot_phan:"mở Trọn lá số",tron_la_so:"mở Trọn lá số",cau_hoi:"mua câu hỏi",the_30_ngay:"mua Thẻ 30 ngày"}[next]};
}
/** wish: what a top-up was for. It stays in the address until the order is paid. */
export const orderPath=(order:string,wish:Partial<Choice>={}):`/don-hang/${string}`=>`/don-hang/${order}${query(wish)}`;
export const wishOf=(search:string):Pick<Choice,"next"|"profile"|"section"|"picked">=>{
  const field=fields(search);
  return {next:field("tiep",isNext),profile:field("ho-so",id)??"",section:field("phan",isSubject)??"",picked:readPicked(search)};
};
export const readWish=(search:string)=>goOn(wishOf(search));
/** The library with one chart open, and there the article about one part. */
export const chartPath=(profile:string,section?:SubjectId|""):`/ho-so?${string}`=>`/ho-so?ho-so=${profile}${section?`&phan=${section}`:""}`;
export const readChart=(search:string)=>fields(search)("ho-so",id)??"";
export const readSection=(search:string)=>fields(search)("phan",isSubject);
/** The smallest top-up that covers what is missing, or the largest there is. */
export const topUpFor=(shop:ProductList,missing:number)=>topUps.find(item=>productOf(shop,item).tops_up>=missing)??"nap_lon";
/** What is paid, what comes into the purse and how much of that is a present. */
export const packText=({xu,tops_up}:Pick<Product,"xu"|"tops_up">)=>
  `nhận ${xuText(tops_up)}${tops_up>xu?`, tặng ${xuText(tops_up-xu)}`:""}`;

/** The dark modules as one path, a run at a time. Scanners need four empty modules around the code. */
export const quiet=4;
export const qrPath=(rows:string[])=>rows.flatMap((row,y)=>[...row.matchAll(/1+/g)].map(({0:run,index})=>
  `M${index+quiet} ${y+quiet}h${run.length}v1H${index+quiet}z`)).join("");
/** The same code as a picture of its own: whole pixels for each module, so nothing is blurred, and the white border. */
export function codePixels(rows:string[],scale=12) {
  const size=(rows.length+2*quiet)*scale;
  const dark=rows.flatMap((row,y)=>[...row.matchAll(/1+/g)].map(({0:run,index})=>
    [(index+quiet)*scale,(y+quiet)*scale,run.length*scale,scale] as const));
  return {size,dark};
}
/** copy is what a banking app takes, shown is what people read. */
export const payFields=({bank,account_number,account_holder,amount_vnd,content}:Payment)=>[
  {label:"Ngân hàng",shown:bank,copy:bank},
  {label:"Số tài khoản",shown:account_number,copy:account_number},
  {label:"Chủ tài khoản",shown:account_holder,copy:account_holder},
  {label:"Số tiền",shown:dongText(amount_vnd),copy:String(amount_vnd)},
  {label:"Nội dung chuyển khoản",shown:content,copy:content},
];

/** When a quote that came at a moment of the reader's clock runs out on that same clock, which may be wrong. */
export function quoteEnd({created_at,expires_at}:Pick<Order,"created_at"|"expires_at">,came:number) {
  const life=Date.parse(expires_at)-Date.parse(created_at);
  return came+(life>0?life:0);
}
/** What is different in a new quote for the same thing, or nothing. */
export function changeText(before:Order,now:Order) {
  const changes=[];
  if (before.total_xu!==now.total_xu) changes.push(`giá từ ${xuText(before.total_xu)} thành ${xuText(now.total_xu)}`);
  if (before.sections.length!==now.sections.length)
    changes.push(`từ ${before.sections.length} phần thành ${now.sections.length} phần`);
  else if (before.sections.some(({id:old})=>!now.sections.some(item=>item.id===old))) changes.push("danh sách phần sẽ mở");
  return changes.length?`So với báo giá trước, đã đổi: ${changes.join(", ")}.`:"";
}

/** Where a sum went, and why. */
export function receiptText({outcome,why,xu,amount_vnd}:Received) {
  if (outcome==="paid") return why==="late"?"Về sau hạn nhưng đúng số tiền, nên vẫn trả xong đơn này.":
    "Đúng số tiền, đã dùng để trả đơn này.";
  if (outcome==="refunding") return "Trang đang chuyển trả khoản này về ngân hàng của bạn.";
  if (outcome==="refunded") return "Đã chuyển trả khoản này về ngân hàng của bạn.";
  if (outcome==="ignored") return why==="tiny"?"Dưới 1.000 đồng nên không đổi được thành xu.":"Không tính vào đơn này.";
  const reason=why==="short"?"Số tiền ít hơn đơn nên chưa trả được đơn. ":why==="over"?"Số tiền nhiều hơn đơn nên không dùng để trả đơn. ":
    why==="second"?"Đơn đã trả trước đó. ":why==="conflict"?"Nội dung đã mở từ trước, hoặc hồ sơ đã bị xóa. ":"";
  const rest=amount_vnd%1000;
  return `${reason}Khoản này đã đổi thành ${xuText(xu)} trong ví.${rest?` Còn ${dongText(rest)} lẻ không đổi được.`:""}`;
}

/** Questions that go back along with a section: the same part for each. */
export const alongside=({questions,sections}:Pick<Order,"questions"|"sections">,{section}:Pick<Grant,"section">)=>
  section && sections.length?questions/sections.length:0;
export function grantText({section,questions,questions_left,ends_at,xu,state}:Grant) {
  if (state==="refunded") return "Đã đóng vì hoàn tiền";
  if (state==="returned") return xu?`Đã trả lại, nhận ${xuText(xu)}`:"Đã đóng cùng phần trả lại";
  if (ends_at && state==="open") return Date.parse(ends_at)<=Date.now()?`Đã hết hạn lúc ${when(ends_at)}`:
    `Còn ${questions_left} trong ${questions} câu, dùng đến ${when(ends_at)}`;
  return section?"Đang mở":`Còn ${questions_left} trong ${questions} câu`;
}

type Part=PalaceChoice|TopicChoice;
/** What of one chart is open, for sale and not for sale. Null where nothing is sold: nothing is locked then. */
export function shelf({shop,topics,palaces}:Pick<ReadingBoard,"shop"|"topics"|"palaces">) {
  if (!shop) return null;
  const parts:Part[]=[...topics,...palaces];
  const isOpen=(part:Part)=>shop.open.includes(part.id);
  const isGift=(part:Part)=>part.id===silent;
  return {
    open:parts.filter(isOpen),
    locked:parts.filter(part=>!isOpen(part) && part.enough && !isGift(part)),
    missing:parts.filter(part=>!isOpen(part) && !part.enough),
    /** Tật Ách is never sold. It opens with the whole chart, once an essay can be written about it. */
    gift:parts.find(part=>isGift(part) && !isOpen(part) && part.enough)??null,
  };
}
