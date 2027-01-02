import assert from "node:assert/strict";
import test from "node:test";
import board from "../../../contracts/examples/readings.json" with {type:"json"};
import sample from "../../../contracts/examples/reading.json" with {type:"json"};
import essaySample from "../../../contracts/examples/essay.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {amountText,askKey,besides,checkedText,isLate,isPending,kept,limitText,ownText,palaceText,progressText,readText,readingClient,
  RefusedError,reworded,soldRefusals,stepFor,stopText,subjectText,turnsText,unavailableText,type Article,type Essay,type Reading,
  type ReadingBoard} from "./readings.ts";

const reading=sample as unknown as Reading & {article:Article};
const written=essaySample as unknown as Reading & {article:Essay};
const desk=board as unknown as ReadingBoard;
const profile="65318b4c-9354-43ab-9b32-93c196c39a25";
const reasons=["failed_check","refused","cut","unavailable","budget","off","overdue","consent","source_revoked",
  "not_in_books","not_told","not_about_chart","need_help"] as const;
const answer=(body:unknown,status=200)=>readingClient(async()=>Response.json(body,{status}));

test("FR-31 asks with a key, so a second click is never a second job",async()=>{
  const sent:[string,RequestInit|undefined][]=[];
  const api=readingClient(async(input,options)=>{
    sent.push([String(input),options]);
    return Response.json(reading,{status:202});
  });
  assert.deepEqual(await api.ask(profile,"menh","key-1"),reading);
  const [path,options]=sent[0]!;
  assert.equal(path,"/v1/readings");
  assert.equal(options?.method,"POST");
  assert.equal(new Headers(options?.headers).get("Idempotency-Key"),"key-1");
  assert.equal(new Headers(options?.headers).get("X-Tuvi-Account"),"1");
  assert.deepEqual(JSON.parse(String(options?.body)),{profile_id:profile,palace:"menh"});
});

test("FR-31 keeps the key of a request until it is answered, and one per palace",()=>{
  let made=0;
  const keys=askKey(()=>`key-${++made}`);
  assert.equal(keys.of("menh"),"key-1");
  // The answer got lost on the way: the same question again.
  assert.equal(keys.of("menh"),"key-1");
  assert.equal(keys.of("quan_loc"),"key-2");
  keys.done("menh");
  assert.equal(keys.of("menh"),"key-3");
  assert.equal(keys.of("quan_loc"),"key-2");
});

test("FR-31 reads the board and one reading from their own paths and no other",async()=>{
  const sent:string[]=[];
  const api=readingClient(async input=>{
    sent.push(String(input));
    return Response.json(sent.length===1?desk:reading);
  });
  assert.deepEqual(await api.board(profile),desk);
  assert.deepEqual(await api.read(reading.id),reading);
  assert.deepEqual(sent,[`/v1/profiles/${profile}/readings`,`/v1/readings/${reading.id}`]);
  for (const call of [()=>api.board("../me"),()=>api.read("x")])
    await assert.rejects(call,(error:AccountRequestError)=>error.status===422);
  assert.equal(sent.length,2);
});

test("FR-31 says before a turn is spent that a palace has nothing about this person",()=>{
  const choice={id:"menh" as const,name:"Mệnh",statements:7,own:0,enough:true};
  assert.match(ownText(choice),/^Chưa có căn cứ nào riêng cho bạn.*cùng chính tinh ở cùng vị trí cung\.$/);
  assert.match(ownText({...choice,own:3}),/^Trong 7 căn cứ có 3 điều riêng của bạn: phụ tinh, Tứ Hóa, .*giới tính\.$/);
  // An essay stands on the chart itself, whatever the library holds.
  assert.match(ownText({...choice,coverage:"ready"}),/trên lá số của bạn/);
  assert.match(ownText({...choice,coverage:"partial"}),/Dữ kiện trên lá số đã đủ.*tính chung/);
});

test("FR-31 says how well an article would be founded",()=>{
  const choice=(statements:number,own:number,enough:boolean)=>({id:"menh" as const,name:"Mệnh",statements,own,enough,coverage:null});
  // A phone shows about thirty letters of the line that was chosen.
  assert.equal(palaceText(choice(7,3,true)),"Mệnh (7 căn cứ)");
  assert.equal(palaceText(choice(1,1,false)),"Mệnh (chưa đủ căn cứ)");
  // The map calls the same thing by the same name.
  const palace=(id:string)=>desk.palaces.find(item=>item.id===id)!;
  assert.equal(palaceText(palace("quan_loc")),"Quan Lộc (sẵn sàng)");
  assert.equal(palaceText(palace("tat_ach")),"Tật Ách (đọc được một phần)");
});

test("FR-31 opens an essay with the reasons and facts of each part",async()=>{
  assert.deepEqual(await answer(written).read(written.id),written);
  const essay=written.article,part=essay.sections[0]!;
  const withPart=(patch:object)=>({...written,article:{...essay,sections:[{...part,...patch}]}});
  for (const wrong of [withPart({facts:[]}),withPart({paragraphs:[]}),withPart({paragraphs:[" "]}),withPart({why:[{title:"x"}]}),
    withPart({title:""}),{...written,article:{...essay,summary:null}},{...written,article:{...essay,coverage:"insufficient"}},
    {...written,article:{...essay,version:3}},{...written,article:{...essay,follow_ups:undefined}},{...written,state:"running"}])
    await assert.rejects(answer(wrong).read(written.id),(error:AccountRequestError)=>error.status===502);
});

test("FR-31 names no book and no source to a reader",()=>{
  const told=[checkedText,readText({simulated:false,reader:"x"}),progressText("running"),ownText(desk.palaces[0]!),
    ...reasons.map(reason=>stopText(reason)),...desk.palaces.map(palaceText)];
  for (const text of told) assert.doesNotMatch(text,/sách|trích/i);
});

test("FR-28 asks for a topic like for a palace, and never calls it one",async()=>{
  const [topic]=desk.topics;
  assert.equal(subjectText(topic!.id,topic!.name),"Chuyên đề Công việc");
  assert.equal(subjectText("quan_loc","Quan Lộc"),"Cung Quan Lộc");
  assert.equal(amountText(topic!),"7 căn cứ");
  assert.equal(amountText({...topic!,enough:false}),"chưa đủ căn cứ");
  assert.match(ownText(topic!),/^Trong 7 căn cứ có 3 điều/);
  const sent:unknown[]=[];
  const about={...reading,palace:topic!.id,palace_name:topic!.name};
  const api=readingClient(async(_,options)=>{
    sent.push(JSON.parse(String(options?.body)));
    return Response.json(about,{status:202});
  });
  assert.deepEqual(await api.ask(profile,topic!.id,"key-1"),about);
  assert.deepEqual(sent,[{profile_id:profile,palace:"cong_viec"}]);
});

test("FR-31 refuses an article whose ground is missing",async()=>{
  const {article}=reading;
  const claim=article.claims[0]!;
  const summary=article.summary!;
  const {related}=reading.evidence;
  const along=(patch:object)=>({...reading,evidence:{...reading.evidence,related:[{...related[0]!,...patch}]}});
  const withClaim=(patch:object)=>({...reading,article:{...article,claims:[{...claim,...patch}]}});
  for (const wrong of [null,{...reading,state:"approved"},{...reading,reason:"other"},{...reading,evidence:undefined},
    {...reading,sources:[]},{...reading,simulated:undefined},{...reading,palace:"than"},{...reading,question:undefined},{...reading,question:" "},
    withClaim({facts:[]}),withClaim({statements:[]}),withClaim({statements:["not-shown"]}),withClaim({interpretation:" "}),
    withClaim({insight:undefined}),withClaim({title:null}),{...reading,reader:undefined},
    {...reading,article:{...article,summary:undefined}},{...reading,article:{...article,summary:{...summary,text:" "}}},
    {...reading,article:{...article,summary:{...summary,statements:["not-shown"]}}},
    // A palace read along comes with the page that says so, and its book is on the list too.
    {...reading,evidence:{...reading.evidence,related:undefined}},along({basis:{source:"sach-gia",page:5}}),
    along({statements:[{...related[0]!.statements[0]!,source:"sach-khac"}]}),
    {...reading,article:{...article,withdrawn:undefined}},
    // An article belongs to a finished reading only, and a finished reading has one.
    {...reading,state:"running"},{...reading,article:null}]) {
    await assert.rejects(answer(wrong).read(reading.id),(error:AccountRequestError)=>error.status===502,
      JSON.stringify(wrong)?.slice(0,100));
  }
  for (const wrong of [{...desk,state:"maybe"},{...desk,consent:"yes"},{...desk,palaces:[{id:"than",name:"Thân"}]},
    {...desk,items:[{id:reading.id}]},
    {...desk,topics:undefined},{...desk,topics:[{...desk.topics[0]!,id:"menh"}]},{...desk,topics:[{...desk.topics[0]!,about:""}]},
    {...desk,turns:{per_day:3}},{...desk,shop:undefined},{...desk,shop:{mode:"off",open:[],balance:0}},
    {...desk,shop:{mode:"open",open:["than"],balance:0}},{...desk,shop:{mode:"open",open:[]}}])
    await assert.rejects(answer(wrong).board(profile),(error:AccountRequestError)=>error.status===502);
});

test("FR-31 still opens an article of the first prompt, which nobody read again",async()=>{
  const {article}=reading;
  const old={...reading,reader:null,prompt:"cung-1",
    article:{...article,summary:null,claims:article.claims.map(claim=>({...claim,title:"",insight:"",advice:""}))}};
  assert.deepEqual(await answer(old).read(reading.id),old);
  assert.match(readText({simulated:false,reader:null}),/không kiểm được/);
  assert.doesNotMatch(readText({simulated:false,reader:null}),/AI khác/);
  assert.match(readText({simulated:false,reader:"x"}),/AI viết từ dữ kiện lá số.*một AI khác đọc lại.*Chưa có người có chuyên môn/);
  assert.match(readText({simulated:true,reader:"x"}),/không có giá trị luận giải/);
});

test("FR-75 says why a request was refused, and that nothing was lost",async()=>{
  const failure=async(status:number,code:string)=>{
    try {
      await answer({code},status).ask(profile,"menh","key-1");
    } catch (error) {
      assert.ok(error instanceof AccountRequestError);
      return [error.status,error.message] as const;
    }
    return assert.fail("must refuse");
  };
  assert.match((await failure(503,"AI_OFF"))[1],/tạm tắt.*Bài đã viết vẫn đọc được/);
  assert.match((await failure(503,"AI_BUDGET_REACHED"))[1],/mức chi.*không mất lượt/);
  assert.match((await failure(429,"NO_TURNS_LEFT"))[1],/hết lượt.*hoặc/);
  assert.match((await failure(403,"CONSENT_REQUIRED"))[1],/đồng ý/);
  assert.match((await failure(409,"NOT_ENOUGH_EVIDENCE"))[1],/căn cứ.*Bản đồ/);
  // An unknown code falls back on the status. The reply never chooses the words.
  assert.equal((await failure(503,"<b>x</b>"))[1],new AccountRequestError(503).message);
  assert.equal((await failure(401,"UNAUTHORIZED"))[0],401);
});

test("FR-75 tells every stop apart and returns the turn",()=>{
  const texts=reasons.map(reason=>stopText(reason));
  assert.equal(new Set(texts).size,reasons.length);
  for (const text of texts) assert.match(text,/không mất lượt/);
  assert.equal(isPending("queued") && isPending("running"),true);
  assert.equal(isPending("ready") || isPending("needs_review") || isPending("canceled"),false);
  assert.match(stopText("overdue"),/nửa giờ/);
  assert.match(progressText("queued"),/chờ/);
  assert.match(progressText("running"),/kiểm/);
});

test("FR-75 counts turns and says when the next one comes",()=>{
  assert.match(turnsText({per_day:3,left:2,next_at:null}),/Còn 2 trong 3 lượt/);
  assert.match(turnsText({per_day:3,left:0,next_at:"2026-12-31T05:00:00Z"}),/hết 3 lượt.*12:00/);
  // The server also limits how often somebody asks, whatever comes of it, and does not say which limit it was.
  assert.match(turnsText({per_day:3,left:0,next_at:null}),/hoặc đã xin rất nhiều lần/);
  assert.match(turnsText({per_day:0,left:0,next_at:null}),/chưa mở/);
  assert.equal(unavailableText(desk),null);
  assert.match(unavailableText({...desk,state:"off"})!,/tạm tắt/);
  assert.match(unavailableText({...desk,state:"budget"})!,/mức chi/);
  const shut=<T,>(items:T[])=>items.map(item=>({...item,enough:false}));
  // A topic can be open where no palace is.
  assert.equal(unavailableText({...desk,palaces:shut(desk.palaces)}),null);
  assert.match(unavailableText({...desk,palaces:shut(desk.palaces),topics:shut(desk.topics)})!,/Chưa phần nào.*Bản đồ/);
});

test("FR-31 promises no more checking than the code does",()=>{
  // Code knows IDs, quotation marks and words. A second model reads for sense, and it can be wrong as well.
  assert.match(checkedText,/Cả hai đều có thể sót và không thay được người có chuyên môn/);
  for (const text of [checkedText,progressText("running"),stopText("failed_check")])
    assert.doesNotMatch(text,/từng câu|khớp căn cứ|khớp với căn cứ/);
});

test("FR-75 says when an article waits longer than usual",()=>{
  const now=Date.parse("2026-12-31T05:10:00Z");
  assert.equal(isLate("2026-12-31T05:06:00Z",now),false);
  assert.equal(isLate("2026-12-31T05:04:59Z",now),true);
  // A clock that is wrong or a time nobody can read is no reason to worry anybody.
  assert.equal(isLate("2026-12-31T06:00:00Z",now),false);
  assert.equal(isLate("?",now),false);
});

test("FR-60 reads what is open for a chart, or that nothing is sold",async()=>{
  const shop={mode:"paused",open:["menh","cong_viec"],balance:12};
  assert.deepEqual((await answer({...desk,shop}).board(profile)).shop,shop);
  assert.equal((await answer(desk).board(profile)).shop,null);
});

test("FR-60 says that a section has to be opened first, in the words of the page",async()=>{
  for (const call of [answer({code:"PAYMENT_REQUIRED"},402).ask(profile,"menh","key-1"),
    answer({code:"PAYMENT_REQUIRED"},402).read(reading.id)])
    await assert.rejects(call,(error:RefusedError)=>error.code==="PAYMENT_REQUIRED" && /chưa mở/.test(error.message));
  assert.doesNotMatch(new AccountRequestError(402).message,/Máy chủ/);
});

test("FR-60 speaks of what was bought, never of free turns, where sections are sold",()=>{
  for (const reason of reasons) {
    assert.match(stopText(reason,kept.section),/vẫn mở/);
    assert.doesNotMatch(stopText(reason,kept.question),/mất lượt/);
  }
  assert.equal(limitText({per_day:30,left:4,next_at:null}),null);
  assert.match(limitText({per_day:30,left:0,next_at:"2026-12-31T05:00:00Z"})!,/vẫn giữ nguyên.*12:00/);
  assert.doesNotMatch(limitText({per_day:30,left:0,next_at:null})!,/lượt/);
  const busy=reworded(new RefusedError(429,"NO_TURNS_LEFT",{}),soldRefusals) as RefusedError;
  assert.equal(busy.status,429);
  assert.doesNotMatch(busy.message,/lượt/);
  // What has no other words keeps its own.
  const other=new RefusedError(403,"CONSENT_REQUIRED",{CONSENT_REQUIRED:"x"});
  assert.equal(reworded(other,soldRefusals),other);
  const lost=new TypeError("offline");
  assert.equal(reworded(lost,soldRefusals),lost);
});

test("FR-31 says what comes next for a palace: the article that is there before anything else",()=>{
  const item=(state:string,created_at:string,palace="tat_ach")=>({...desk.items[0]!,id:profile,palace,state,created_at,
    reason:state==="needs_review"?"failed_check":null}) as ReadingBoard["items"][number];
  const about=(items:ReadingBoard["items"],shop:ReadingBoard["shop"]=null,enough=true)=>stepFor({items,shop,topics:desk.topics,
    palaces:desk.palaces.map(one=>({...one,enough:one.id==="tat_ach"?enough:one.enough}))},"tat_ach");
  const old=item("ready","2027-01-01T00:00:00Z"),next=item("running","2027-01-02T00:00:00Z"),bad=item("needs_review","2027-01-02T00:00:00Z");
  assert.deepEqual(about([next,old]),{kind:"read",item:old});
  assert.deepEqual(about([next]),{kind:"wait",item:next});
  assert.deepEqual(about([bad]),{kind:"failed",item:bad});
  assert.deepEqual(about([bad,old]),{kind:"read",item:old});
  // Another palace's article is no answer.
  assert.deepEqual(about([item("ready","2027-01-01T00:00:00Z","menh")]),{kind:"write",item:null});
  assert.deepEqual(about([],null,false),{kind:"missing",item:null});
  // Where parts are sold, a closed one is closed whatever was written before.
  const shop={mode:"open" as const,open:[] as string[],balance:0} as unknown as NonNullable<ReadingBoard["shop"]>;
  assert.deepEqual(about([old],shop),{kind:"locked",item:null});
  assert.deepEqual(about([],shop,false),{kind:"missing",item:null});
  assert.deepEqual(about([old],{...shop,open:["tat_ach"]}),{kind:"read",item:old});
});

test("FR-31 goes round the twelve palaces both ways",()=>{
  assert.deepEqual(besides("menh"),{before:"huynh_de",after:"phu_mau"});
  assert.deepEqual(besides("tat_ach"),{before:"thien_di",after:"tai_bach"});
  assert.equal(besides("cong_viec"),null);
});
