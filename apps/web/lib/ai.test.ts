import assert from "node:assert/strict";
import test from "node:test";
import sample from "../../../contracts/examples/ai.json" with {type:"json"};
import {aiClient,budgetState,cents,dollars,fitsReader,gateText,isDoubt,problemNames,reasonNames,type AiBoard,type AiSettings} from "./ai.ts";
import {AdminRequestError} from "./admin.ts";

const board=sample as unknown as AiBoard;
const {enabled,chat_enabled,model,reader,prompt,max_tokens,timeout_seconds,monthly_budget_cents,daily_turns,daily_questions,
  revision}=board.settings;
const values={enabled,chat_enabled,model,reader,prompt,max_tokens,timeout_seconds,monthly_budget_cents,daily_turns,daily_questions};
const answer=(body:unknown,status=200)=>aiClient(async()=>Response.json(body,{status}));

test("FR-75 sends whole settings with the revision they were read at",async()=>{
  const sent:[string,RequestInit|undefined][]=[];
  const api=aiClient(async(input,options)=>{
    sent.push([String(input),options]);
    return Response.json(board,{status:options?.method==="POST"?202:200});
  });
  assert.deepEqual(await api.board(),board);
  await api.change({...values,enabled:false},revision,"Tắt để kiểm");
  const asked={sample:55,palace:"cong_viec",model:"gia-lap",reader:"gia-lap-soat",prompt:"cung-2"} as const;
  await api.trial(asked);
  assert.deepEqual(sent.map(([path,options])=>`${options?.method} ${path}`),
    ["GET /v1/admin/ai","PUT /v1/admin/ai","POST /v1/admin/ai/trial"]);
  const change=JSON.parse(String(sent[1]![1]!.body));
  assert.deepEqual(change,{...values,enabled:false,revision,reason:"Tắt để kiểm"});
  // Without these two the server refuses the whole form.
  assert.equal(change.chat_enabled,false);
  assert.equal(change.daily_questions,10);
  assert.deepEqual(JSON.parse(String(sent[2]![1]!.body)),asked);
});

test("FR-75 refuses a board with a missing number",async()=>{
  const trial=board.trials[0]!;
  for (const wrong of [null,{...board,state:undefined},{...board,state:"open"},{...board,settings:{...board.settings,revision:"1"}},
    {...board,settings:{...board.settings,reader:undefined}},{...board,month:{spent_micro:1}},
    {...board,chat_state:undefined},{...board,week_questions:undefined},
    {...board,settings:{...board.settings,chat_enabled:undefined}},{...board,settings:{...board.settings,daily_questions:null}},
    {...board,queue:undefined},{...board,week:{...board.week,ready:-1}},{...board,trials:[{...trial,cost_micro:null}]},
    {...board,trials:[{...trial,state:"approved"}]},{...board,trials:[{...trial,reader:undefined}]},{...board,models:[{id:"x"}]}])
    await assert.rejects(answer(wrong).board(),JSON.stringify(wrong)?.slice(0,80));
});

test("FR-75 names what staff have to do next",async()=>{
  const failure=async(status:number,code:string)=>{
    try {
      await answer({code},status).change(values,revision,"x");
    } catch (error) {
      assert.ok(error instanceof AdminRequestError);
      return error.message;
    }
    return assert.fail("must refuse");
  };
  assert.match(await failure(409,"SETTINGS_CHANGED"),/Người khác/);
  assert.match(await failure(409,"TRIAL_RUNNING"),/đang chạy/);
  assert.match(await failure(409,"NOT_ENOUGH_EVIDENCE"),/câu sách/);
  assert.match(await failure(503,"AI_BUDGET_REACHED"),/ngân sách/);
});

test("FR-75 warns before the budget is gone and counts promised money",()=>{
  const at=(spent_micro:number,reserved_micro=0,monthly_budget_cents=1000)=>budgetState({...board,
    settings:{...board.settings,monthly_budget_cents},month:{calls:1,spent_micro,reserved_micro}});
  assert.deepEqual(at(0),{share:0,level:"ok"});
  assert.deepEqual(at(7_900_000),{share:79,level:"ok"});
  assert.deepEqual(at(7_900_000,100_000),{share:80,level:"near"});
  assert.deepEqual(at(10_000_000),{share:100,level:"full"});
  assert.deepEqual(at(12_000_000),{share:120,level:"full"});
  // No budget means nothing may be spent.
  assert.deepEqual(at(0,0,0),{share:100,level:"full"});
});

test("FR-75 shows small amounts without rounding them away and reads what is typed",()=>{
  assert.equal(dollars(0),"0 USD");
  assert.equal(dollars(12_345),"0,0123 USD");
  assert.equal(dollars(10_000_000),"10 USD");
  assert.equal(cents("10"),1000);
  assert.equal(cents("0.29"),29);
  assert.equal(cents("19,99"),1999);
  for (const wrong of ["","-1","1.234","x","1e3"]) assert.equal(cents(wrong),null,wrong);
});

test("FR-75 has a name for every code the board can carry",()=>{
  for (const trial of board.trials) for (const problem of trial.problems) assert.ok(problemNames[problem.code]);
  for (const {code} of [...board.week.problems]) assert.ok(problemNames[code]);
  for (const code of ["thin","reread_opposite","reread_added"]) assert.ok(problemNames[code]);
  assert.equal(Object.keys(reasonNames).length,12);
  const settings:AiSettings=board.settings;
  assert.ok(board.models.some(model=>model.id===settings.model));
});

test("FR-75 lets a simulated reader check a simulated writer only",()=>{
  const models=[["that",false],["that-2",false],["thu",true]].map(([id,simulated])=>({...board.models[0]!,id,simulated})) as
    AiBoard["models"];
  assert.equal(fitsReader(models,"that","that-2"),true);
  assert.equal(fitsReader(models,"thu","thu"),true);
  // One model does not judge itself.
  assert.equal(fitsReader(models,"that","that"),false);
  assert.equal(fitsReader(models,"that","thu"),false);
  assert.equal(fitsReader(models,"thu","that"),false);
  for (const [model,reader] of [["that","mat"],["mat","that"],["mat","mat"]])
    assert.equal(fitsReader(models,model!,reader!),false);
});

test("FR-75 tells staff what customers meet, also when the switch says otherwise",()=>{
  const at=(state:AiBoard["state"],on=true,known=true)=>gateText({...board,state,
    settings:{...board.settings,enabled:on,...(!known && {model:"mo-hinh-cu"})}});
  assert.match(at("on"),/Đang nhận bài mới/);
  assert.match(at("off",false),/Đang tắt/);
  // The switch is on, and customers are refused all the same.
  assert.match(at("budget"),/không nhận bài mới.*tiền/);
  assert.match(at("off",true,false),/không nhận bài mới.*mo-hinh-cu/);
  for (const text of [at("budget"),at("off",true,false),at("off",false)]) assert.doesNotMatch(text,/Đang nhận/);
});

test("FR-29 tells staff what somebody with a question meets, apart from articles",()=>{
  const at=(chat_state:AiBoard["state"],on=true)=>gateText({...board,state:"on",chat_state,
    settings:{...board.settings,enabled:true,chat_enabled:on}},true);
  assert.match(at("on"),/^Đang nhận câu hỏi từ khách\.$/);
  assert.match(at("off",false),/^Đang tắt\. Khách vẫn đọc được các câu đã hỏi\.$/);
  assert.match(at("budget"),/không nhận câu hỏi, vì tiền còn lại/);
  assert.match(at("off"),/không nhận câu hỏi, vì mô hình viết gia-lap/);
});

test("FR-75 keeps what code only doubted apart from faults",()=>{
  for (const code of ["time","absolute","health","money","heavy","opposite"]) {
    assert.equal(problemNames[`doubt_${code}`],`Máy nghi: ${problemNames[code]}`);
    assert.equal(problemNames[`cleared_${code}`],`Người đọc lại cho qua: ${problemNames[code]}`);
    assert.deepEqual([code,`doubt_${code}`,`cleared_${code}`].map(isDoubt),[false,true,true]);
  }
  assert.equal(isDoubt("reread_opposite"),false);
});
