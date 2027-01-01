/** The staff side of the shop: the switch, prices, orders, money that came in and money that goes back. */
import {accountRequests,AccountRequestError,hasId} from "./accounts.ts";
import {refuse} from "./admin.ts";
import {number,when} from "./format.ts";
import {count,flag,id,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";

export const modes={off:"Tắt",paused:"Tạm dừng",open:"Mở bán"} as const;
export type Mode=keyof typeof modes;
/** What customers meet in each of them. */
export const modeTexts:Record<Mode,string>={
  off:"Không bán gì. Mọi thứ miễn phí trong lượt hằng ngày, như khi chưa có cửa hàng.",
  paused:"Không nhận đơn mới. Đồ khách đã mua vẫn dùng được, phần chưa mua thì vẫn khóa.",
  open:"Khách đặt được đơn mới, và phải mở phần nào thì mới xin được bài phần đó.",
};
/** The server sends their names. */
export const products=["tron_la_so","mot_phan","cau_hoi","the_30_ngay","nap_nho","nap_vua","nap_lon"] as const;
export type Product=typeof products[number];
export const orderStates={
  quoted:"Mới báo giá",waiting:"Đang chờ tiền",expired:"Quá hạn chuyển tiền",paid:"Đã trả",canceled:"Đã hủy",
} as const;
export const transferStates={
  unknown:"Chưa rõ của ai",paid:"Đã trả cho đơn",converted:"Đã đổi thành xu",refunding:"Đang hoàn",refunded:"Đã hoàn",
  out:"Tiền ra chưa khớp yêu cầu hoàn",ignored:"Đã bỏ qua",
} as const;
export type TransferState=keyof typeof transferStates;
export const reasonNames={
  on_time:"Đúng số, đúng hạn",
  late:"Đúng số, về muộn",
  short:"Chuyển thiếu",
  over:"Chuyển thừa",
  second:"Đơn đã được trả trước đó",
  conflict:"Nội dung đã mở từ trước, hoặc hồ sơ đã xóa",
  tiny:"Dưới 1.000đ, không đủ một xu",
  twin:"Nghi là một khoản được báo hai lần",
} as const;

export type Price={product:Product;name:string;xu:number;since:string;next:{xu:number;starts_at:string}|null};
export type SalesBoard={
  settings:{mode:Mode;revision:number;changed_at:string};
  test:true;prices:Price[];
  pending:{unknown_transfers:number;unknown_out:number;open_refunds:number;waiting_orders:number};
  month:{received_vnd:number;refunded_vnd:number;paid_orders:number;converted_xu:number;spent_xu:number;returned_xu:number};
  bank:{bank:string;account_end:string;last_transfer_at:string|null;listed_at:string|null};
};
export type Refund={id:string;code:string;amount_vnd:number;xu:number;state:"waiting"|"done"|"canceled";created_at:string;
  finished_at:string|null};
/** content is what the payer wrote. It may hold a name, so it is shown and goes nowhere else. */
export type Transfer={id:string;direction:"in"|"out";amount_vnd:number;reference:string;booked_at:string;state:TransferState;
  why:keyof typeof reasonNames|null;order_code:string|null;content:string|null;webhook:boolean;listed:boolean;xu:number;
  refund:Refund|null};
export type TransferList={items:Transfer[];total:number};
export type SalesOrder={id:string;code:string|null;state:keyof typeof orderStates;product:Product;product_name:string;
  pay:"bank"|"xu";total_xu:number;total_vnd:number;opened:number;delivered:number;returned:number;created_at:string;
  expires_at:string;paid_at:string|null;transfers:Transfer[]};

const some:Guard<number>=(value):value is number=>count(value) && value>0;
const moment:Guard<string>=(value):value is string=>text(value) && !Number.isNaN(Date.parse(value));
const code=(start:string):Guard<string>=>(value):value is string=>text(value) &&
  value.startsWith(start) && /^TV[AR][2-9A-HJ-NP-Z]{8}$/.test(value);
const product=one(...products);
const isBoard=shape<SalesBoard>({
  settings:shape<SalesBoard["settings"]>({mode:one(...names(modes)),revision:some,changed_at:moment}),
  // The page promises that no money is real. A server that sells for real needs another page.
  test:(value):value is true=>value===true,
  prices:list(shape<Price>({product,name:text,xu:some,since:moment,
    next:maybe(shape<NonNullable<Price["next"]>>({xu:some,starts_at:moment}))})),
  pending:shape<SalesBoard["pending"]>({unknown_transfers:count,unknown_out:count,open_refunds:count,waiting_orders:count}),
  month:shape<SalesBoard["month"]>({received_vnd:count,refunded_vnd:count,paid_orders:count,converted_xu:count,spent_xu:count,
    returned_xu:count}),
  bank:shape<SalesBoard["bank"]>({bank:text,account_end:text,last_transfer_at:maybe(moment),listed_at:maybe(moment)}),
});
const isTransfer=shape<Transfer>({id,direction:one("in","out"),amount_vnd:some,reference:text,booked_at:moment,
  state:one(...names(transferStates)),why:maybe(one(...names(reasonNames))),order_code:maybe(code("TVA")),content:maybe(text),
  webhook:flag,listed:flag,xu:count,
  refund:maybe(shape<Refund>({id,code:code("TVR"),amount_vnd:some,xu:count,state:one("waiting","done","canceled"),
    created_at:moment,finished_at:maybe(moment)})),
});
const isTransfers=shape<TransferList>({items:list(isTransfer),total:count});
const isOrders=shape<{items:SalesOrder[]}>({items:list(shape<SalesOrder>({id,code:maybe(code("TVA")),
  state:one(...names(orderStates)),product,product_name:text,pay:one("bank","xu"),total_xu:some,total_vnd:some,opened:count,
  delivered:count,returned:count,created_at:moment,expires_at:moment,paid_at:maybe(moment),transfers:list(isTransfer)}))});

export type Voucher={id:string;code:string;campaign:string;xu:number;uses:number;used:number;starts_at:string;ends_at:string;
  closed_at:string|null};
const isVouchers=shape<{items:Voucher[]}>({items:list(shape<Voucher>({id,code:text,campaign:text,xu:some,uses:some,used:count,
  starts_at:moment,ends_at:moment,closed_at:maybe(moment)}))});
export type VoucherDraft={code:string;campaign:string;xu:number;uses:number;ends_at:string};
/** What a code is worth at this moment to somebody who types it. */
export function voucherState({closed_at,starts_at,ends_at,used,uses}:Voucher,now=Date.now()) {
  if (closed_at) return "Đã đóng";
  if (Date.parse(ends_at)<=now) return "Hết hạn";
  if (used>=uses) return "Hết lượt";
  return Date.parse(starts_at)>now?"Chưa tới ngày":"Đang dùng được";
}

const sentences:Record<string,string>={
  VOUCHER_EXISTS:"Đã có mã này, kể cả mã đã đóng. Hãy chọn mã khác.",
  SETTINGS_CHANGED:"Người khác vừa đổi chế độ bán. Trang đã lấy chế độ mới, hãy xem lại rồi chọn lại nếu vẫn cần.",
  PRICE_EXISTS:"Sản phẩm này đã có một giá đặt đúng lúc đó. Hãy chọn giờ khác.",
  ALREADY_SETTLED:"Khoản này vừa được xử lý ở nơi khác. Trang đã tải lại, hãy xem trạng thái mới trước khi làm tiếp.",
  CODE_UNKNOWN:"Không có đơn nào hoặc yêu cầu hoàn nào đang chờ khớp mã này. Với tiền ra, số tiền cũng phải đúng bằng số cần hoàn.",
  ALREADY_OPEN:"Khách đã mua lại phần này sau khi yêu cầu hoàn được mở, nên không bỏ yêu cầu được nữa. Hãy hoàn tiền như đã mở.",
  XU_SPENT:"Khách đã tiêu xu nhận từ khoản này, số dư không còn đủ để lấy lại, nên không hoàn được.",
  NOTHING_LEFT:"Khách đã trả lại mọi phần của đơn này để lấy xu, nên không còn tiền để hoàn.",
  // Every address of the shop also answers so while the server has it turned off.
  NOT_FOUND:"Không thấy khoản tiền hoặc yêu cầu hoàn này, hoặc cửa hàng vừa bị tắt trên máy chủ. Hãy làm mới trang.",
  VALIDATION_ERROR:"Có ô chưa đúng. Hãy xem lại mã, giá, ngày giờ và lý do rồi gửi lại.",
  DEPENDENCY_UNAVAILABLE:"Máy chủ bán hàng chưa trả lời được. Hãy thử lại sau ít phút.",
};
async function refuseSale(response:Response) {
  const failure=await refuse(response);
  failure.message=sentences[failure.code]??failure.message;
  return failure;
}

export const codeHint="Mã gồm TVA hoặc TVR và 8 ký tự. Trong mã không có số 0, số 1, chữ I và chữ O.";
/** The code in what somebody typed or pasted, or null. */
export function tidyCode(typed:string) {
  const tidy=typed.replace(/[\s-]/g,"").toUpperCase();
  return code("TV")(tidy)?tidy:null;
}
class CodeError extends AccountRequestError {
  constructor(text:string) {
    super(422);
    this.message=text;
  }
}

/** The start of the code that settles a transfer, or null when there is nothing left to settle. Somebody who ignored one
 *  by mistake can still name its order, but less than one xu buys nothing. */
export function settleCode({direction,state,why}:Transfer) {
  if (direction==="out") return state==="out" || state==="ignored"?"TVR":null;
  return state==="unknown" || state==="ignored" && why!=="tiny"?"TVA":null;
}
export const refundable=({direction,state}:Transfer)=>direction==="in" &&
  (state==="unknown" || state==="ignored" || state==="paid" || state==="converted");

export function salesClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuseSale);
  const at=(thing:"transfers"|"refunds"|"vouchers",ident:string,action:string)=>{
    if (!hasId(ident)) throw new AccountRequestError(422);
    return `/v1/admin/${thing}/${ident}/${action}`;
  };
  const transfers=(state:TransferState|"",signal?:AbortSignal)=>
    json("/v1/admin/transfers"+(state && `?state=${state}`),{signal},isTransfers);
  return {
    transfers,
    board:(signal?:AbortSignal)=>json("/v1/admin/sales",{signal},isBoard),
    setMode:(mode:Mode,revision:number,reason:string,signal?:AbortSignal)=>
      json("/v1/admin/sales",{method:"PUT",body:{mode,revision,reason},signal},isBoard),
    /** starts_at null is right now. */
    setPrice:(product:Product,xu:number,starts_at:string|null,reason:string,signal?:AbortSignal)=>
      json("/v1/admin/prices",{method:"POST",body:{product,xu,starts_at,reason},signal},isBoard),
    /** The last 50, or the one behind a code. */
    async orders(typed:string,signal?:AbortSignal) {
      const tidy=tidyCode(typed);
      if (typed && !tidy) throw new CodeError(codeHint);
      return json("/v1/admin/orders"+(tidy?`?code=${tidy}`:""),{signal},isOrders);
    },
    /** A transfer has no address of its own. Null when a hundred newer ones came after it. */
    async transfer(ident:string,signal?:AbortSignal) {
      return (await transfers("",signal)).items.find(item=>item.id===ident)??null;
    },
    /** typed null leaves the transfer to nobody. */
    async settle(transfer:Transfer,typed:string|null,reason:string,signal?:AbortSignal) {
      const tidy=typed===null?null:tidyCode(typed);
      const start=transfer.direction==="in"?"TVA":"TVR";
      if (typed!==null && !tidy?.startsWith(start)) throw new CodeError(wrongCode(start));
      return json(at("transfers",transfer.id,"settle"),{method:"POST",body:{code:tidy,reason},signal},isTransfer);
    },
    async refund(ident:string,reason:string,signal?:AbortSignal) {
      return json(at("transfers",ident,"refund"),{method:"POST",body:{reason},signal},isTransfer);
    },
    vouchers:(signal?:AbortSignal)=>json("/v1/admin/vouchers",{signal},isVouchers).then(({items})=>items),
    /** It begins at once. */
    makeVoucher:(draft:VoucherDraft,reason:string,signal?:AbortSignal)=>
      json("/v1/admin/vouchers",{method:"POST",body:{...draft,starts_at:null,reason},signal},isVouchers).then(({items})=>items),
    closeVoucher:async(ident:string,reason:string,signal?:AbortSignal)=>
      json(at("vouchers",ident,"close"),{method:"POST",body:{reason},signal},isVouchers).then(({items})=>items),
    async cancelRefund(ident:string,reason:string,signal?:AbortSignal) {
      return json(at("refunds",ident,"cancel"),{method:"POST",body:{reason},signal},isTransfer);
    },
  };
}
export const salesApi=salesClient();

export const wrongCode=(start:"TVA"|"TVR")=>start==="TVA"?
  "Tiền vào cần mã đơn: TVA và 8 ký tự, không có số 0, số 1, chữ I và chữ O.":
  "Tiền ra cần mã hoàn: TVR và 8 ký tự, không có số 0, số 1, chữ I và chữ O.";

/** One xu is 1,000 dong, in every price. */
const xuVnd=1000;
export const dong=(amount:number)=>`${number(amount)}đ`;
export const xuText=(amount:number)=>`${number(amount)} xu`;
/** tron_la_so is asked for every section it opens. */
export const priceText=(product:Product,xu:number)=>
  `${xuText(xu)} (${dong(xu*xuVnd)})${product==="tron_la_so"?" mỗi phần":""}`;
/** Sections of a chart in the middle, as typical_sections of /v1/products says. */
export const typicalSections=11;

/** What a new price means to a customer. starts null is right now. Empty when it is no price. */
export function pricePreview({product,name,xu,next}:Price,wanted:number,starts:string|null) {
  if (!Number.isInteger(wanted) || wanted<1 || wanted>10000) return "";
  const after=next!==null && starts!==null && Date.parse(starts)>=Date.parse(next.starts_at);
  const before=after?next.xu:xu;
  const times=product==="tron_la_so"?typicalSections:1;
  const what=product==="tron_la_so"?`Một lá số ${typicalSections} phần`:name;
  const [old,fresh]=[before,wanted].map(value=>dong(value*times*xuVnd));
  return `${what}: ${old}${before===wanted?", không đổi":` → ${fresh}`}.`+
    (product.startsWith("nap_")?" Số xu khách nhận được không đổi.":"")+
    // Prices are only ever added, so the one that is waiting stays.
    (next && !after?` Giá đã hẹn ${xuText(next.xu)} vẫn thay giá này từ ${when(next.starts_at)}.`:"");
}

const year=365*86400000;
/** The moment behind a day and hour in Vietnam, where the clock never changes, or what is wrong with it. */
export function startsAt(typed:string,now=new Date()):{at:string;problem?:undefined}|{at?:undefined;problem:string} {
  const time=/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(typed)?Date.parse(`${typed}:00+07:00`):NaN;
  // A day that is not in the calendar becomes another one, or none.
  const same=!Number.isNaN(time) && new Date(time+7*3600000).toISOString().startsWith(typed);
  if (!same) return {problem:"Hãy chọn đủ ngày và giờ."};
  if (time<=now.getTime()) return {problem:"Lúc này đã qua, tính theo giờ Việt Nam. Hãy chọn giờ sau."};
  if (time>now.getTime()+year) return {problem:"Chỉ hẹn giá trước được một năm."};
  return {at:new Date(time).toISOString()};
}

/** Whether the worker still compares with the list of the bank. read is when the board came. */
export function bankState({settings,bank}:SalesBoard,read:number) {
  if (settings.mode==="off") return "ok" as const;
  if (bank.listed_at===null) return "never" as const;
  return read-Date.parse(bank.listed_at)>30*60000?"stale" as const:"ok" as const;
}

/** What naming an order, a refund or nobody did to a transfer. */
export function settledText({direction,state,why,order_code,xu}:Transfer) {
  if (direction==="out") return state==="refunded"?"Đã ghép khoản tiền ra này với yêu cầu hoàn. Yêu cầu hoàn đã xong.":
    "Đã bỏ qua khoản tiền ra này.";
  if (state==="paid") return `Đúng số tiền. Đơn ${order_code} đã trả, khách dùng được ngay.`;
  if (state==="converted") return `${why?`${reasonNames[why]}. `:""}Khoản này đã đổi thành ${xuText(xu)} cho người đặt đơn ${order_code}.`;
  if (why==="tiny") return "Khoản này dưới 1.000đ, không đủ một xu, nên máy bỏ qua.";
  return "Đã bỏ qua khoản này. Khách không nhận được gì từ nó.";
}
