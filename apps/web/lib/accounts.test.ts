import assert from "node:assert/strict";
import test from "node:test";
import {accountClient, AccountRequestError, aiNotice} from "./accounts.ts";

test("S05 sends a birth date search only in bounded JSON, without cache or redirects", async () => {
  const client=accountClient(async(input,options)=>{
    assert.equal(input,"/v1/me/history/search");
    assert.equal(options?.method,"POST");
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.cache,"no-store");
    assert.equal(options.redirect,"error");
    assert.equal(options.referrerPolicy,"no-referrer");
    assert.equal(new Headers(options.headers).get("X-Tuvi-Account"),"1");
    assert.deepEqual(JSON.parse(String(options.body)),{search:"2023-01-22",sort:"name",page:2});
    return Response.json({items:[],page:2,has_more:false,groups:[]});
  });
  assert.deepEqual(await client.history("2023-01-22","name",2),{items:[],page:2,has_more:false,groups:[]});
});

test("S05 sends guest claim identifiers in the body only and refuses resource path injection", async () => {
  let calls=0;
  const id="65318b4c-9354-43ab-9b32-93c196c39a25";
  const client=accountClient(async(input,options)=>{
    calls++;
    assert.equal(input,"/v1/profiles/claim");
    assert.deepEqual(JSON.parse(String(options?.body)),{preview_id:id,name:"Hồ sơ thử"});
    return Response.json({id,name:"Hồ sơ thử",birth_date:"2023-01-22",created_at:"2026-12-30T01:00:00Z",pinned:false,group:""});
  });
  assert.equal((await client.claim(id,"Hồ sơ thử")).name,"Hồ sơ thử");
  await assert.rejects(client.profile("../sessions"), AccountRequestError);
  assert.equal(calls,1);
});

test("S05 distinguishes expired session and never reflects untrusted error text", async () => {
  const client=accountClient(async()=>Response.json({code:"Dữ liệu thử không lưu",message:"hidden password"}, {status:401}));
  assert.equal(await client.me(),null);
  await assert.rejects(client.history("","newest",1),(error:unknown)=>{
    assert.ok(error instanceof AccountRequestError);
    assert.equal(error.status,401);
    assert.doesNotMatch(error.message,/hidden password|Dữ liệu thử/);
    return true;
  });
});

test("S07 reads which notice each purpose was asked with, and refuses the single notice of old", async () => {
  const choices={profile_storage:true,ai_processing:false,marketing:false};
  const now={notice_versions:{profile_storage:"a",ai_processing:"b",marketing:"a"},choices};
  const read=(body:unknown)=>accountClient(async()=>Response.json(body)).consents();
  assert.deepEqual(await read(now),now);
  for (const wrong of [{notice_version:"a",choices},{...now,notice_versions:{profile_storage:"a"}},{...now,choices:{}}])
    await assert.rejects(read(wrong),AccountRequestError);
});

test("S07 names every personal fact a model receives before anyone agrees", () => {
  // docs/tuvi/ai-architecture-plan.md lists the facts of a birth that a statement can rest on.
  for (const sent of [/tên cung/,/câu sách/,/can hoặc chi của năm sinh/,/bản mệnh/,/Cục/,/giới tính/,/an Thân/,
    /cung mà sách dặn phải xem cùng/,/mô hình AI thứ hai đọc lại/,/câu hỏi và nhiều nhất ba câu bạn hỏi trước đó cùng lời đáp/,
    /không nhận ra tên người/])
    assert.match(aiNotice,sent);
  // Rules find dates and numbers in most shapes, not in all.
  assert.match(aiNotice,/phần lớn ngày tháng.*có thể sót/);
  // Measured on 31/12/2026: one palace leaves a few dozen possible births in sixty years.
  assert.match(aiNotice,/có thể dò ngược ra gần đúng ngày giờ sinh của bạn/);
  assert.doesNotMatch(aiNotice,/một phần/);
  assert.match(aiNotice,/Tên, email, ngày giờ sinh, mã hồ sơ và các dòng dữ kiện của lá số không được gửi/);
  // On 31/12/2026 the owner chose a service that is not the maker of the model.
  assert.match(aiNotice,/dịch vụ trung gian/);
  assert.match(aiNotice,/có thể giữ lại nội dung/);
  assert.match(aiNotice,/chỉ nhập ngày sinh giả/);
  assert.match(aiNotice,/Tắt/);
});

test("S07 tells a lost connection and a server in trouble apart", async () => {
  const failure=(send:typeof fetch)=>accountClient(send).consents().then(()=>assert.fail("must fail"),(error:unknown)=>{
    assert.ok(error instanceof AccountRequestError);
    return error;
  });
  const offline=await failure(async()=>{throw new TypeError("offline");});
  assert.equal(offline.status,0);
  assert.match(offline.message,/Chưa kết nối được/);
  for (const status of [500,502,503,504]) {
    const down=await failure(async()=>Response.json({},{status}));
    assert.equal(down.status,status);
    assert.match(down.message,/Máy chủ chưa trả lời được/);
  }
});

test("S08 asks once more when the connection changed under a question to read, and never when it writes", async () => {
  const account={id:"65318b4c-9354-43ab-9b32-93c196c39a25",email:"a@example.test"};
  let sent:string[]=[];
  const failing=(times:number)=>{
    sent=[];
    return accountClient(async(_,options)=>{
      sent.push(options?.method??"");
      if (sent.length<=times) throw new TypeError("network changed");
      return Response.json(account);
    });
  };
  const refused=(call:Promise<unknown>)=>assert.rejects(call,(error:AccountRequestError)=>error.status===0);
  assert.deepEqual(await failing(1).me(),account);
  assert.deepEqual(sent,["GET","GET"]);
  // The server may have done what it was told, so nothing that writes is sent twice.
  await refused(failing(1).login("a@example.test","x"));
  assert.deepEqual(sent,["POST"]);
  await refused(failing(9).me());
  assert.deepEqual(sent,["GET","GET"]);
  // An answer is an answer, also when it is a refusal.
  let answers=0;
  await assert.rejects(accountClient(async()=>{
    answers++;
    return Response.json({},{status:503});
  }).consents(),(error:AccountRequestError)=>error.status===503);
  assert.equal(answers,1);
});

test("S08 does not ask again for somebody who has left", async () => {
  for (const pause of [0,50]) {
    const leave=new AbortController();
    let sent=0;
    const client=accountClient(async()=>{
      sent++;
      if (pause) setTimeout(()=>leave.abort(),pause);
      else leave.abort();
      throw new TypeError("aborted");
    });
    await assert.rejects(client.me(leave.signal),AccountRequestError);
    assert.equal(sent,1);
  }
});

test("FR-60 tells how many paid sections go with a profile, and deletes nothing blindly without that number",async()=>{
  const id="65318b4c-9354-43ab-9b32-93c196c39a25";
  const impact={readings:2,paid:3,chat:1,pairs:0,pdfs:0};
  const read=(body:unknown)=>accountClient(async()=>Response.json(body)).impact(id);
  assert.deepEqual(await read(impact),impact);
  for (const wrong of [{...impact,paid:undefined},{...impact,paid:-1},{...impact,paid:"3"}])
    await assert.rejects(read(wrong),AccountRequestError);
});

test("a Google refusal says what to do next, and no Google means no button",async()=>{
  const seen:[string,RequestInit|undefined][]=[];
  const answering=(status:number,body:unknown)=>accountClient((async(url:string|URL|Request,init?:RequestInit)=>{
    seen.push([String(url),init]);
    return new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json"}});
  }) as typeof fetch);
  assert.equal(await answering(404,{code:"NOT_FOUND"}).googleReady(),false);
  assert.equal(await answering(200,{ready:true}).googleReady(),true);
  await assert.rejects(answering(409,{code:"GOOGLE_EMAIL_KNOWN"}).googleFinish("ma","dau",null),/đăng nhập bằng mật khẩu/);
  await assert.rejects(answering(200,{url:"javascript:alert(1)"}).google());
  assert.deepEqual(JSON.parse(String(seen.at(-2)?.[1]?.body)),{code:"ma",state:"dau"});
});
