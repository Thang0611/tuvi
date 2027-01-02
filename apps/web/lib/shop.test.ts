import assert from "node:assert/strict";
import test from "node:test";
import board from "../../../contracts/examples/readings.json" with {type:"json"};
import listed from "../../../contracts/examples/orders.json" with {type:"json"};
import paid from "../../../contracts/examples/order-paid.json" with {type:"json"};
import prices from "../../../contracts/examples/products.json" with {type:"json"};
import purse from "../../../contracts/examples/wallet.json" with {type:"json"};
import quoted from "../../../contracts/examples/order-quoted.json" with {type:"json"};
import wanted from "../../../contracts/examples/quote-create.json" with {type:"json"};
import waits from "../../../contracts/examples/order-waiting.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {RefusedError,type ReadingBoard} from "./readings.ts";
import {alongside,basketPath,buyPath,changeText,chartPath,codePixels,goOn,isComplete,packText,readSection,readWish,topUpFor,entryNames,entryText,cardLeft,example,grantText,isTrading,openPath,orderPath,payFields,price,productOf,qrPath,
  quoteEnd,readChart,readChoice,receiptText,shelf,shopClient,stateNames,stateText,sumText,wholeIsBetter,wishOf,type Order,type OrderSummary,type ProductList,
  type Quoting,type Wallet} from "./shop.ts";

const shop=prices as unknown as ProductList;
const quote=quoted as unknown as Order;
const waiting=waits as unknown as Order;
const done=paid as unknown as Order;
const wallet=purse as unknown as Wallet;
const profile="00000000-0000-4000-8000-0000000000a1";
const client=(body:unknown,status=200)=>shopClient(async()=>Response.json(body,{status}));
const status=(wrong:number)=>(error:AccountRequestError)=>error.status===wrong;
const brief=(value:unknown)=>JSON.stringify(value)?.slice(0,120);

test("FR-57 FR-58 uses one path for each step, and sends what the contract names",async()=>{
  const sent:[string,string|undefined,unknown,string|null][]=[];
  const replies:unknown[]=[shop,quote,waiting,done,listed,{...waiting,state:"canceled",payment:null},done,wallet,done];
  const api=shopClient(async(input,options)=>{
    const {method,body,headers}=options!;
    sent.push([String(input),method,body && JSON.parse(String(body)),new Headers(headers).get("X-Tuvi-Account")]);
    return Response.json(replies.shift());
  });
  const grant=done.grants[1]!.id;
  assert.deepEqual(await api.products(),shop);
  assert.deepEqual(await api.quote(wanted as Quoting),quote);
  assert.deepEqual(await api.confirm(quote.id),waiting);
  assert.deepEqual(await api.order(done.id),done);
  assert.equal((await api.orders())!.length,2);
  assert.equal((await api.cancel(waiting.id)).state,"canceled");
  assert.deepEqual(await api.giveBack(grant),done);
  assert.deepEqual(await api.wallet(),wallet);
  assert.deepEqual(await api.pretendPaid(waiting.id),done);
  assert.deepEqual(sent,[
    ["/v1/products","GET",undefined,null],
    ["/v1/quotes","POST",wanted,"1"],
    ["/v1/orders","POST",{quote_id:quote.id},"1"],
    [`/v1/orders/${done.id}`,"GET",undefined,null],
    ["/v1/orders","GET",undefined,null],
    [`/v1/orders/${waiting.id}/cancel`,"POST",{},"1"],
    [`/v1/grants/${grant}/return`,"POST",{},"1"],
    ["/v1/wallet","GET",undefined,null],
    [`/v1/orders/${waiting.id}/pretend-payment`,"POST",{},"1"],
  ]);
  for (const call of [()=>api.order("../me"),()=>api.cancel("x"),()=>api.pretendPaid("x"),()=>api.giveBack("x"),()=>api.confirm("x")])
    await assert.rejects(call,status(422));
  assert.equal(sent.length,9);
});

test("FR-57 takes a missing route for no shop, and nothing else",async()=>{
  const none=client({code:"NOT_FOUND"},404);
  for (const call of [none.products(),none.orders(),none.wallet()]) assert.equal(await call,null);
  // One order that is not there is an order that is not there.
  await assert.rejects(none.order(done.id),status(404));
  await assert.rejects(client({},503).products(),status(503));
  await assert.rejects(shopClient(async()=>{throw new TypeError("offline");}).products(),status(0));
  assert.deepEqual([null,{...shop,mode:"off" as const},{...shop,mode:"paused" as const},shop].map(isTrading),[false,false,true,true]);
});

test("FR-57 shows no price list that is half there",async()=>{
  const [first]=shop.products;
  const withFirst=(patch:object)=>({...shop,products:[{...first,...patch},...shop.products.slice(1)]});
  // The page says that no money is real. Real money needs another page.
  for (const wrong of [null,{...shop,mode:"closed"},{...shop,test:false},{...shop,test:undefined},{...shop,xu_vnd:100},
    {...shop,typical_sections:0},{...shop,products:shop.products.slice(1)},{...shop,products:[first,...shop.products.slice(0,5)]},
    withFirst({xu:0}),withFirst({xu:9.5}),withFirst({name:" "}),withFirst({pay:[]}),withFirst({pay:["card"]}),withFirst({id:"pdf"}),
    withFirst({since:null}),withFirst({per_section:undefined}),{...shop,sections:[{id:"than",name:"Thân"}]}])
    await assert.rejects(client(wrong).products(),status(502),brief(wrong));
});

test("FR-58 shows no order whose parts do not fit together",async()=>{
  const pay=waiting.payment!;
  const [section,,,along]=done.grants;
  const withPayment=(patch:object)=>({...waiting,payment:{...pay,...patch}});
  const withGrant=(grant:object,patch:object)=>({...done,grants:[{...grant,...patch}]});
  for (const wrong of [null,{...waiting,state:"open"},{...waiting,payment:null},{...done,payment:pay},{...waiting,paid_at:waiting.created_at},
    {...done,paid_at:null},
    // One xu is 1,000 dong, and the instruction asks for what the order costs.
    {...waiting,total_vnd:26000},withPayment({amount_vnd:26000}),{...waiting,unit_xu:10},{...waiting,sections:[]},
    // The words to pay with are the code of this order.
    withPayment({content:"TVA0000"}),withPayment({content:"TVA22222222"}),{...waiting,code:null},{...done,code:null},withPayment({account_number:"12 34"}),withPayment({bank:""}),
    withPayment({pretend:null}),withPayment({qr:[]}),withPayment({qr:pay.qr.slice(1)}),withPayment({qr:pay.qr.map(row=>row.replace("0","2"))}),
    {...waiting,profile:{id:"x",name:"A"}},{...waiting,balance:-1},{...waiting,pay:"card"},{...waiting,expires_at:null},
    withGrant(section!,{section:null}),withGrant(along!,{questions_left:null}),withGrant(section!,{state:"lost"}),
    withGrant(section!,{returnable:"yes"}),
    {...done,received:[{...done.received[0],outcome:"unknown"}]},{...done,received:[{...done.received[0],why:"other"}]}])
    await assert.rejects(client(wrong).order(waiting.id),status(502),brief(wrong));
  // A chart that was deleted leaves its order behind, without a name.
  assert.equal((await client({...done,profile:null}).order(done.id)).profile,null);
  await assert.rejects(client({items:[{...listed.items[0],state:"lost"}]}).orders(),status(502));
  await assert.rejects(client({...wallet,balance:"114"}).wallet(),status(502));
  await assert.rejects(client({...wallet,entries:[{...wallet.entries[0],kind:"gift"}]}).wallet(),status(502));
});

test("FR-58 takes a quote for a quote and an order for an order, never one for the other",async()=>{
  await assert.rejects(client(waiting,201).quote(wanted as Quoting),status(502));
  await assert.rejects(client(quote).confirm(quote.id),status(502));
  // From a second tab the server answers with the order that is there already.
  assert.equal((await client({...waiting,id:done.grants[0]!.id}).confirm(quote.id)).id,done.grants[0]!.id);
});

test("FR-58 gives every refusal a sentence of its own",async()=>{
  const api=(code:string,number:number)=>client({code},number);
  const told=async(call:Promise<unknown>,code:string)=>{
    const error=await call.then(()=>assert.fail("must refuse"),(failure:unknown)=>failure);
    assert.ok(error instanceof RefusedError);
    assert.equal(error.code,code);
    return error.message;
  };
  const asked:[string,number,RegExp][]=[["SHOP_CLOSED",409,/tạm dừng/],["ALREADY_OPEN",409,/đã mở/],
    ["NOT_ENOUGH_EVIDENCE",409,/căn cứ/],["CONSENT_REQUIRED",403,/đồng ý/],["AI_OFF",503,/tạm tắt/],
    ["AI_BUDGET_REACHED",503,/mức chi/],["NOT_FOUND",404,/lá số/]];
  const confirmed:[string,number,RegExp][]=[["QUOTE_EXPIRED",410,/hết hạn.*chưa được tạo/],["XU_SHORT",409,/chưa trừ xu/],
    ["ALREADY_OPEN",409,/báo giá mới/],["TOO_MANY_ORDERS",429,/10 đơn/],["NOT_FOUND",404,/Đơn hàng/]];
  const later:[string,number,RegExp][]=[["DELIVERED",409,/không trả lại được/],["READING_RUNNING",409,/đang được viết/],
    ["QUESTIONS_USED",409,/kèm.*đã dùng/],["NOT_FOUND",404,/tài khoản/]];
  const seen=new Set<string>();
  const check=async(cases:[string,number,RegExp][],call:(api:ReturnType<typeof client>)=>Promise<unknown>)=>{
    for (const [code,number,words] of cases) {
      const text=await told(call(api(code,number)),code);
      assert.match(text,words);
      assert.ok(!seen.has(text),text);
      seen.add(text);
    }
  };
  await check(asked,it=>it.quote(wanted as Quoting));
  await check(confirmed,it=>it.confirm(quote.id));
  await check(later,it=>it.giveBack(profile));
  assert.match(await told(api("ALREADY_PAID",409).cancel(profile),"ALREADY_PAID"),/đã được trả/);
  // The reply never chooses the words.
  assert.equal(await told(api("<b>x</b>",503).cancel(profile),"<b>x</b>"),new AccountRequestError(503).message);
});

test("FR-57 writes every price with its unit",()=>{
  assert.equal(price(27),"27.000 đồng (27 xu)");
  assert.equal(price(1300),"1.300.000 đồng (1.300 xu)");
  // What is asked for comes first: dong for a transfer, xu from the purse.
  assert.equal(sumText(waiting),"27.000 đồng (27 xu)");
  assert.equal(sumText({...waiting,pay:"xu"}),"27 xu");
  assert.deepEqual(example(shop),{sections:11,xu:99,questions:22});
  assert.equal(productOf(shop,"cau_hoi").xu,20);
});

test("FR-58 reads the choice from the address and trusts none of it",()=>{
  const rest={pay:null,next:null,picked:[]};
  const none={product:null,profile:"",section:"",...rest};
  assert.deepEqual(readChoice(`?goi=mot_phan&ho-so=${profile}&phan=menh`),{product:"mot_phan",profile,section:"menh",...rest});
  // A section alone is a choice of product too.
  assert.deepEqual(readChoice(`?phan=quan_loc`),{product:"mot_phan",profile:"",section:"quan_loc",...rest});
  for (const wrong of ["","?goi=pdf&ho-so=1&phan=than","?goi=__proto__","?ho-so=../me"]) assert.deepEqual(readChoice(wrong),none,wrong);
  const choice={product:"mot_phan",profile,section:"cong_viec",...rest} as const;
  assert.deepEqual(readChoice(buyPath(choice).slice("/mua".length)),choice);
  assert.equal(buyPath({}),"/mua");
  assert.equal(buyPath({product:"cau_hoi"}),"/mua?goi=cau_hoi");
  assert.equal(orderPath(quote.id),`/don-hang/${quote.id}`);
  assert.equal(readChart(chartPath(profile).slice("/ho-so".length)),profile);
  assert.equal(readChart("?ho-so=x"),"");
});

test("FR-58 a top-up keeps what it was for, and only what it was for",()=>{
  const short={product:"nap_vua",next:"mot_phan",profile,section:"tai_bach"} as const;
  const back=readChoice(buyPath(short).slice("/mua".length));
  assert.deepEqual(goOn(back),{path:`/mua?goi=mot_phan&ho-so=${profile}&phan=tai_bach&tra=xu`,text:"mở Cung Tài Bạch"});
  // The page of the order has it from its own address.
  const order=orderPath(quote.id,{profile,section:"tai_bach",next:"mot_phan"});
  assert.deepEqual(readWish(order.slice(order.indexOf("?"))),goOn(back));
  assert.equal(goOn({...back,next:"tron_la_so",section:""})?.text,"mở Trọn lá số");
  assert.equal(goOn({...back,next:"cau_hoi",profile:"",section:""})?.path,"/mua?goi=cau_hoi&tra=xu");
  // The basket comes back with everything that was ticked, and nothing else.
  const basket=basketPath({profile,picked:["quan_loc","tai_bach","the_30_ngay"]});
  assert.deepEqual(readChoice(basket.slice("/gio".length)).picked,["quan_loc","tai_bach","the_30_ngay"]);
  assert.deepEqual(readWish(`?tiep=gio&ho-so=${profile}&chon=quan_loc.quan_loc.http://x.nap_lon`),
    {path:`/gio?ho-so=${profile}&tra=xu&chon=quan_loc`,text:"mua 1 món đã chọn"});
  // Half an address, a foreign one or a top-up after a top-up leads nowhere.
  for (const wrong of ["","?tiep=mot_phan&phan=menh",`?tiep=mot_phan&ho-so=${profile}`,`?tiep=nap_lon&ho-so=${profile}`,`?tiep=gio&ho-so=${profile}`,
    "?tiep=https://example.test","?tiep=tron_la_so&ho-so=../me"]) assert.equal(readWish(wrong),null,wrong);
  // Only a top-up carries a wish.
  assert.equal(readChoice(`?goi=cau_hoi&tiep=mot_phan`).next,null);
});

test("FR-58 asks for the offer at once when the address leaves nothing open",()=>{
  for (const [search,whole] of [[`?phan=menh&ho-so=${profile}`,true],["?phan=menh",false],[`?goi=tron_la_so&ho-so=${profile}`,true],
    ["?goi=tron_la_so",false],["?goi=nap_lon",true],["?goi=cau_hoi",true],["",false],[`?goi=mot_phan&ho-so=${profile}`,false]] as const)
    assert.equal(isComplete(readChoice(search)),whole,search);
  assert.equal(readSection(chartPath(profile,"tat_ach").slice("/ho-so".length)),"tat_ach");
  assert.equal(readSection("?phan=than"),null);
  assert.equal(topUpFor(shop,6),"nap_nho");
  assert.equal(topUpFor(shop,productOf(shop,"nap_nho").tops_up+1),"nap_vua");
  assert.equal(topUpFor(shop,9999),"nap_lon");
  assert.equal(packText({xu:100,tops_up:105}),"nhận 105 xu, tặng 5 xu");
  assert.equal(packText({xu:50,tops_up:50}),"nhận 50 xu");
});

test("FR-58 draws the code it was given, dark on light, with four empty modules around it",()=>{
  const {qr}=waiting.payment!;
  const drawn=new Set<string>();
  for (const [,x,y,length,back] of qrPath(qr).matchAll(/M(\d+) (\d+)h(\d+)v1H(\d+)z/g)) {
    assert.equal(x,back);
    for (let at=0;at<Number(length);at++) drawn.add(`${Number(x)+at} ${y}`);
  }
  const dark=qr.flatMap((row,y)=>[...row].flatMap((cell,x)=>cell==="1"?[`${x+4} ${y+4}`]:[]));
  assert.deepEqual([...drawn].sort(),dark.sort());
  assert.equal(qrPath(qr).replace(/M\d+ \d+h\d+v1H\d+z/g,""),"");
});

test("FR-58 offers every field of the instruction to copy, the amount as a bank takes it",()=>{
  const fields=payFields(waiting.payment!);
  assert.deepEqual(fields.map(field=>field.copy),["Ngân hàng thử","0000000001","TUVI THU NGHIEM","27000","TVA2345ABCD"]);
  assert.equal(fields[3]!.shown,"27.000 đồng");
});

test("FR-57 counts the life of a quote from when it came, whatever the clock of the reader says",()=>{
  assert.equal(quoteEnd(quote,1000),1000+15*60*1000);
  assert.equal(quoteEnd({...quote,expires_at:"?"},1000),1000);
});

test("FR-57 says what changed when a quote was asked for again",()=>{
  assert.equal(changeText(quote,quote),"");
  assert.match(changeText(quote,{...quote,total_xu:30}),/từ 27 xu thành 30 xu/);
  const fewer={...quote,total_xu:18,sections:quote.sections.slice(1)};
  assert.match(changeText(quote,fewer),/từ 27 xu thành 18 xu.*từ 3 phần thành 2 phần/);
  const other={...quote,sections:[...quote.sections.slice(1),{id:"phu_the" as const,name:"Phu Thê"}]};
  assert.match(changeText(quote,other),/danh sách phần/i);
});

test("FR-64 tells where every sum went",()=>{
  const item=done.received[0]!;
  const text=(patch:object)=>receiptText({...item,...patch});
  assert.match(text({}),/Đúng số tiền/);
  assert.match(text({why:"late"}),/sau hạn.*vẫn/);
  const converted={outcome:"converted",xu:20,amount_vnd:20000};
  for (const [why,words] of [["short",/ít hơn/],["over",/nhiều hơn/],["second",/đã trả/],["conflict",/đã mở.*bị xóa/]] as const) {
    assert.match(text({...converted,why}),words);
    assert.match(text({...converted,why}),/20 xu/);
  }
  assert.match(text({...converted,why:null}),/20 xu/);
  assert.match(text({...converted,why:"over",amount_vnd:20500}),/500 đồng lẻ/);
  assert.doesNotMatch(text({...converted,why:"over"}),/lẻ/);
  assert.match(text({outcome:"ignored",why:"tiny",amount_vnd:900}),/Dưới 1\.000 đồng/);
  assert.match(text({outcome:"refunding",why:"over"}),/đang/i);
  assert.match(text({outcome:"refunded",why:"over"}),/Đã chuyển trả/);
});

test("FR-64 says what giving back a section takes along",()=>{
  const [ready,idle,returned,along]=done.grants;
  // Six questions came with three sections.
  assert.equal(alongside(done,idle!),2);
  assert.equal(alongside({...done,questions:0},idle!),0);
  assert.equal(alongside(done,along!),0);
  assert.equal(grantText(ready!),"Đang mở");
  assert.equal(grantText(returned!),"Đã trả lại, nhận 9 xu");
  assert.equal(grantText(along!),"Còn 3 trong 4 câu");
  assert.match(grantText({...ready!,state:"refunded"}),/hoàn tiền/);
  // What came along for free was never worth any xu.
  assert.equal(grantText({...along!,state:"returned"}),"Đã đóng cùng phần trả lại");
});

test("FR-61 names every change of the purse",()=>{
  assert.deepEqual(wallet.entries.map(entry=>entryText(entry.amount)),["+9 xu","+105 xu"]);
  assert.equal(entryText(-27),"−27 xu");
  assert.equal(new Set(Object.values(entryNames)).size,7);
  for (const words of Object.values(stateNames)) assert.ok(words);
  const {state}=listed.items[0] as unknown as OrderSummary;
  assert.equal(stateNames[state],"Đã trả");
});

test("FR-60 sorts the parts of a chart into open, for sale and not for sale",()=>{
  const desk=board as unknown as ReadingBoard;
  // Nothing is sold: nothing is locked.
  assert.equal(shelf(desk),null);
  const sold={...desk,shop:{mode:"open" as const,open:["menh" as const],balance:0}};
  const ids=(items:{id:string}[])=>items.map(item=>item.id);
  const view=shelf(sold)!;
  // Tật Ách can be written about, and nobody can buy it alone.
  assert.deepEqual([ids(view.open),ids(view.locked),view.missing.length,view.gift?.id],
    [["menh"],["cong_viec","quan_loc"],9,"tat_ach"]);
  assert.equal(shelf({...sold,shop:{...sold.shop,open:["menh","tat_ach"]}})!.gift,null);
  // An old article keeps its section open, also when the books of today have too little to write another.
  const old=shelf({...sold,shop:{...sold.shop,open:["menh","quan_loc"]}})!;
  assert.deepEqual([ids(old.open),old.missing.length],[["menh","quan_loc"],9]);
});

test("FR-31 FR-60 reads cards and gifts, and shows neither when half of it is there",async()=>{
  const card={profile:{id:profile,name:"An"},per_day:3,left_today:2,questions_left:80,ends_at:"2027-01-31T05:00:00Z"};
  const mine={...wallet,cards:[card],entries:[{id:9,kind:"gifted" as const,amount:10,at:card.ends_at,order_id:null}]};
  assert.deepEqual(await client(mine).wallet(),mine);
  for (const wrong of [{...mine,cards:undefined},{...mine,cards:[{...card,ends_at:null}]},{...mine,cards:[{...card,per_day:0}]},
    {...mine,cards:[{...card,profile:null}]}]) await assert.rejects(client(wrong).wallet(),status(502));
  assert.match(cardLeft(card),/còn 2 trong 3 câu.*80 câu/);

  const sold={...quote,product:"the_30_ngay",product_name:"Thẻ 30 ngày",sections:[],questions:90,card_days:30,unit_xu:49,total_xu:49,
    total_vnd:49000} as Order;
  assert.deepEqual(await client(sold,201).quote(wanted as Quoting),sold);
  await assert.rejects(client({...sold,sections:quote.sections},201).quote(wanted as Quoting),status(502));
  const grant={id:profile,section:null,questions:90,questions_left:80,xu:49,state:"open" as const,returnable:false};
  assert.match(grantText({...grant,ends_at:"2999-01-01T00:00:00Z"}),/Còn 80 trong 90 câu, dùng đến/);
  assert.match(grantText({...grant,ends_at:"2020-01-01T00:00:00Z"}),/hết hạn/);

  const sent:unknown[]=[];
  const api=shopClient(async(input,options)=>{
    sent.push([String(input),JSON.parse(String(options!.body))]);
    return Response.json({xu:10,balance:12});
  });
  assert.deepEqual(await api.redeem("tet 2027"),{xu:10,balance:12});
  assert.deepEqual(sent,[["/v1/wallet/vouchers",{code:"tet 2027"}]]);
  for (const [code,number,words] of [["VOUCHER_UNKNOWN",404,/Không có mã/],["VOUCHER_USED",409,/đã dùng mã/],["VOUCHER_EARLY",409,/chưa tới/],
    ["VOUCHER_EXPIRED",410,/hết hạn/],["VOUCHER_GONE",409,/hết lượt/],["VOUCHER_TRIES",429,/15 phút/]] as const)
    await assert.rejects(client({code},number).redeem("ABCDEF"),words);
});

test("FR-58 says when the whole chart costs no more than its parts",()=>{
  // 15 xu for one part, 9 for each part of the whole.
  assert.deepEqual([[0,11],[6,11],[7,11],[3,5],[2,5],[4,4]].map(([picked,locked])=>wholeIsBetter(shop,picked!,locked!)),
    [false,false,true,true,false,false]);
});

test("FR-58 draws the picture of a code from whole pixels, with a white border of four modules",()=>{
  const rows=waiting.payment!.qr,scale=3,{size,dark}=codePixels(rows,scale);
  assert.equal(size,(rows.length+8)*scale);
  const grid=Array.from({length:size},()=>Array<string>(size).fill("0"));
  for (const [x,y,width,height] of dark) for (let j=y;j<y+height;j++) for (let i=x;i<x+width;i++) grid[j]![i]="1";
  const blank="0".repeat(size);
  assert.deepEqual(grid.map(row=>row.join("")),[...Array<string>(4*scale).fill(blank),
    ...rows.flatMap(row=>Array<string>(scale).fill([..."0000"+row+"0000"].map(dot=>dot.repeat(scale)).join(""))),...Array<string>(4*scale).fill(blank)]);
  // A telephone and a scanner have enough of it.
  assert(codePixels(rows).size>=300);
});

test("FR-58 says that money came only where a bank was asked, and keeps what a top-up was for",()=>{
  assert.equal(stateText({state:"paid",pay:"bank"}),"Đã nhận tiền");
  assert.equal(stateText({state:"paid",pay:"xu"}),stateNames.paid);
  assert.equal(stateText({state:"waiting",pay:"bank"}),stateNames.waiting);
  const wish=`?tiep=mot_phan&ho-so=${profile}&phan=phu_the`;
  const again=buyPath({...wishOf(wish),product:"nap_vua"});
  assert.deepEqual(readWish(again.slice(again.indexOf("?"))),readWish(wish));
  for (const foreign of ["?tiep=https://example.test","?tiep=//example.test&ho-so=x","?tiep=mot_phan&ho-so=../../x&phan=tat_ach","?tiep=nap_vua"])
    assert(!readWish(foreign) || readWish(foreign)!.path.startsWith("/"),foreign);
});

test("FR-58 opens Tật Ách with the whole chart, and keeps the palace on the way",()=>{
  assert.equal(openPath(profile,"quan_loc"),`/mua?goi=mot_phan&ho-so=${profile}&phan=quan_loc`);
  assert.equal(openPath(profile,"tat_ach"),`/mua?goi=tron_la_so&ho-so=${profile}&phan=tat_ach`);
  // An address from elsewhere comes to the same.
  const choice=readChoice(`?ho-so=${profile}&phan=tat_ach`);
  assert.equal(choice.product,"tron_la_so");
  assert.equal(choice.section,"tat_ach");
  const wish=readWish(`?tiep=mot_phan&ho-so=${profile}&phan=tat_ach`)!;
  assert.equal(wish.path,`/mua?goi=tron_la_so&ho-so=${profile}&phan=tat_ach&tra=xu`);
  assert.match(wish.text,/Trọn lá số/);
});
