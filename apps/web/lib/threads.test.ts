import assert from "node:assert/strict";
import test from "node:test";
import board from "../../../contracts/examples/thread.json" with {type:"json"};
import sample from "../../../contracts/examples/question.json" with {type:"json"};
import essay from "../../../contracts/examples/essay.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {RefusedError,type Article,type Essay} from "./readings.ts";
import {aboutText,boughtText,closedText,emptied,hasOwnWords,isUsedUp,isWaiting,questionTurns,suggestions,threadClient,unheard,
  waitingText,withQuestion,type Question,type ThreadBoard} from "./threads.ts";

const desk=board as unknown as ThreadBoard;
const answer=sample as unknown as Question;
const [turn]=desk.messages as [Question];
const profile="65318b4c-9354-43ab-9b32-93c196c39a25";
const thread=desk.thread!;
const client=(body:unknown,status=200)=>threadClient(async()=>Response.json(body,{status}));
const refused=(status:number)=>(error:AccountRequestError)=>error.status===status;

test("FR-29 reads, opens, asks and deletes on paths of its own",async()=>{
  const sent:[string,string|undefined,unknown,string|null][]=[];
  const replies:unknown[]=[desk,thread,answer,{id:thread.id,status:"completed"}];
  const api=threadClient(async(input,options)=>{
    const {method,body,headers}=options!;
    sent.push([String(input),method,body && JSON.parse(String(body)),new Headers(headers).get("Idempotency-Key")]);
    return Response.json(replies.shift());
  });
  assert.deepEqual(await api.board(profile),desk);
  assert.deepEqual(await api.open(profile),thread);
  assert.equal((await api.ask(thread.id,"Tôi hợp việc gì?",null,"key-1")).id,answer.id);
  await api.delete(thread.id);
  assert.deepEqual(sent,[
    [`/v1/profiles/${profile}/thread`,"GET",undefined,null],
    ["/v1/threads","POST",{profile_id:profile},null],
    [`/v1/threads/${thread.id}/messages`,"POST",{text:"Tôi hợp việc gì?",about:null},"key-1"],
    [`/v1/threads/${thread.id}`,"DELETE",{},null],
  ]);
  for (const call of [()=>api.board("../me"),()=>api.ask("x","Tôi hợp việc gì?",null,"key-1"),()=>api.delete("x")])
    await assert.rejects(call,refused(422));
  assert.equal(sent.length,4);
});

test("FR-29 takes no answer without a question, nor one that is half there",async()=>{
  for (const wrong of [null,{...desk,state:"open"},{...desk,consent:null},{...desk,total:-1},{...desk,thread:{id:"x"}},
    {...desk,subjects:[{id:"menh",name:"Mệnh",questions:[]}]},{...desk,subjects:[{id:"than",name:"Thân",questions:["?"]}]},
    {...desk,messages:[{...turn,question:null}]},{...desk,messages:[{...turn,article:null}]},
    {...desk,messages:[{...turn,state:"running"}]},{...desk,messages:[{...turn,reason:"other"}]},
    {...desk,shop:undefined},{...desk,shop:{mode:"open"}},{...desk,shop:{mode:"open",questions_left:-1,card:null}},
    {...desk,shop:{mode:"open",questions_left:1}}])
    await assert.rejects(client(wrong).board(profile),refused(502),JSON.stringify(wrong)?.slice(0,100));
  await assert.rejects(client({...answer,question:null}).ask(thread.id,"Câu nào?",null,"key-1"),refused(502));
  const waiting={...turn,state:"queued",article:null};
  assert.equal(isWaiting(await client({...desk,messages:[turn,waiting]}).board(profile)),true);
  assert.equal(isWaiting(desk),false);
});

test("FR-29 takes a question nobody has read yet, but no answer about nothing",async()=>{
  const unread={palace:null,palace_name:null};
  const waiting={...answer,...unread,state:"queued",article:null,finished_at:null};
  assert.equal((await client(waiting,202).ask(thread.id,"Câu nào?",null,"key-1")).palace,null);
  const stopped={...turn,...unread,state:"canceled",reason:"need_help",article:null};
  assert.equal((await client({...desk,messages:[stopped]}).board(profile)).messages[0]!.reason,"need_help");
  for (const wrong of [{...answer,...unread},{...waiting,palace:"menh"},{...waiting,palace_name:"Mệnh"}])
    await assert.rejects(client(wrong).ask(thread.id,"Câu nào?",null,"key-1"),refused(502));
});

test("FR-29 takes an answer whose summary the second reader turned down",async()=>{
  const bare={...turn,article:{...turn.article!,summary:null}};
  assert.equal((await client({...desk,messages:[bare]}).board(profile)).messages[0]!.article!.summary,null);
});

test("FR-29 names a refusal, so the page can offer a way on",async()=>{
  const failure=async(status:number,code:string)=>{
    try {
      await client({code},status).ask(thread.id,"Câu nào?",null,"key-1");
    } catch (error) {
      assert.ok(error instanceof RefusedError);
      assert.equal(error.code,code);
      return error.message;
    }
    return assert.fail("must refuse");
  };
  for (const [status,code,told] of [[503,"AI_OFF",/tạm tắt.*không mất lượt/],[503,"AI_BUDGET_REACHED",/mức chi.*không mất lượt/],
    [429,"NO_TURNS_LEFT",/hết lượt.*hoặc/],[403,"CONSENT_REQUIRED",/đồng ý/],[409,"NOT_ENOUGH_EVIDENCE",/căn cứ.*chuyện khác/],
    [409,"QUESTION_RUNNING",/chờ xong/],[422,"NOT_TOLD",/bác sĩ.*không mất lượt/],
    [422,"INVALID_QUESTION",/3 đến 500/],[404,"NOT_FOUND",/mở cuộc mới/]] as const)
    assert.match(await failure(status,code),told);
  assert.equal(await failure(503,"<b>x</b>"),new AccountRequestError(503).message);
});

test("FR-29 offers a new conversation only where one was lost",async()=>{
  // Without its profile there is nothing to open again, so nobody is told to send once more.
  for (const call of [client({code:"NOT_FOUND"},404).board(profile),client({code:"NOT_FOUND"},404).open(profile)])
    await assert.rejects(call,(error:AccountRequestError)=>error.message===new AccountRequestError(404).message);
  // The next question then opens one, instead of going to the lost one for ever.
  assert.deepEqual(emptied(desk),{...desk,thread:null,total:0,messages:[]});
});

test("FR-29 takes a conversation that is gone already as deleted",async()=>{
  await client({code:"NOT_FOUND"},404).delete(thread.id);
  await assert.rejects(client({code:"FORBIDDEN"},403).delete(thread.id),refused(403));
});

test("FR-29 shows a question at once, and once",()=>{
  const waiting:Question={...turn,id:profile,state:"queued",article:null};
  const more=withQuestion({...desk,thread:null},thread,waiting);
  assert.deepEqual([more.total,more.thread,more.messages.length,isWaiting(more)],[2,thread,2,true]);
  const done={...waiting,state:"ready" as const,article:turn.article};
  const again=withQuestion(more,thread,done);
  assert.deepEqual([again.total,again.messages.length,isWaiting(again)],[2,2,false]);
});

test("FR-29 offers what follows from the last answer, then questions nobody asked yet",()=>{
  const [subject]=desk.subjects;
  const next=(turn.article as Article).next_question;
  // The answer was about a palace the chart has too little on, so the machine chooses again.
  assert.deepEqual(suggestions(desk,null),[{text:next,about:null},{text:subject!.questions[0],about:"menh"}]);
  assert.deepEqual(suggestions({...desk,messages:[{...turn,palace:"menh"}]},null)[0],{text:next,about:"menh"});
  // The second one has been answered.
  assert.deepEqual(suggestions(desk,"menh").map(item=>item.text),[next,subject!.questions[0]]);
  assert.deepEqual(suggestions({...desk,messages:[]},"menh").map(item=>item.text),subject!.questions);
  assert.deepEqual(suggestions({...desk,subjects:[],messages:[]},null),[]);
});

test("FR-29 takes an answer written like an essay, and offers each question it ends with",async()=>{
  const article=essay.article as Essay;
  const told={...desk,messages:[{...turn,palace:"menh" as const,article}]};
  assert.deepEqual(await client(told).board(profile),told);
  assert.deepEqual(suggestions(told,null).slice(0,article.follow_ups.length),article.follow_ups.map(text=>({text,about:"menh"})));
});

test("FR-29 fills the box only where nothing typed would be lost",()=>{
  const [subject]=desk.subjects;
  for (const text of [""," \n",subject!.questions[0]!,(turn.article as Article).next_question]) assert.equal(hasOwnWords(desk,text),false,text);
  for (const text of ["Tôi",subject!.questions[0]+" Vì sao?"]) assert.equal(hasOwnWords(desk,text),true,text);
});

test("FR-29 offers a question again when the machine failed, not when the answer was no",()=>{
  const stopped=(reason:Question["reason"])=>suggestions({...desk,messages:[{...turn,question:"Vì sao?",article:null,
    state:"canceled",reason}]},null).some(item=>item.text==="Vì sao?");
  for (const reason of ["unavailable","off","overdue","budget","failed_check"] as const) assert.equal(stopped(reason),true);
  for (const reason of ["not_in_books","not_told","not_about_chart","need_help"] as const) assert.equal(stopped(reason),false);
});

test("FR-29 speaks of questions in everyday words",()=>{
  assert.equal(aboutText("cong_viec","Công việc"),"Công việc");
  assert.equal(aboutText("no_boc","Nô Bộc"),"Bạn bè, người làm cùng (cung Nô Bộc)");
  // Until the subject is known there is nothing more to say than this.
  for (const state of ["queued","running"] as const) assert.equal(waitingText({state,palace:null}),"Đang đọc câu hỏi…");
  assert.match(waitingText({state:"queued",palace:"menh"}),/chờ tới lượt/);
  assert.match(waitingText({state:"running",palace:"menh"}),/AI thứ hai đọc lại/);
  assert.match(questionTurns({per_day:10,left:9,next_at:null}),/^Còn 9 trong 10 lượt hỏi/);
  assert.match(questionTurns({per_day:10,left:0,next_at:"2026-12-31T05:00:00Z"}),/hết 10 lượt.*12:00/);
  assert.match(questionTurns({per_day:0,left:0,next_at:null}),/chưa mở/);
});

test("FR-29 blames no turns that were not used, since the server also limits how often somebody sends",()=>{
  assert.match(questionTurns({per_day:10,left:0,next_at:null}),/hoặc đã gửi rất nhiều lần/);
});

test("FR-29 names people who listen wherever nobody hears a question",()=>{
  const stopped=(reason:Question["reason"])=>({...desk,messages:[turn,{...turn,article:null,state:"canceled" as const,reason}]});
  assert.equal(unheard(desk,true,false),false);
  assert.equal(unheard(desk,true,true),true);
  assert.equal(unheard(desk,false,false),true);
  for (const shut of [{...desk,state:"off" as const},{...desk,state:"budget" as const},{...desk,subjects:[]},
    {...desk,turns:{...desk.turns,left:0}}]) assert.equal(unheard(shut,true,false),true);
  // A machine that failed has not read it either. These say their own piece, or have nothing to do with need.
  for (const reason of ["unavailable","off","overdue","budget","failed_check"] as const)
    assert.equal(unheard(stopped(reason),true,false),true,reason);
  for (const reason of ["not_told","need_help","not_in_books","not_about_chart"] as const)
    assert.equal(unheard(stopped(reason),true,false),false,reason);
});

test("FR-29 says why nothing can be asked, and speaks of old questions only where there are some",()=>{
  assert.equal(closedText(desk),null);
  assert.match(closedText({...desk,state:"off"})!,/tạm tắt\. Các câu đã hỏi vẫn đọc được/);
  assert.equal(closedText({...desk,state:"off",total:0}),"Phần hỏi đáp đang tạm tắt.");
  assert.match(closedText({...desk,state:"budget"})!,/mức chi/);
  assert.match(closedText({...desk,subjects:[]})!,/căn cứ/);
});

test("FR-60 counts the questions that were bought and says when there are none",async()=>{
  const sold=(questions_left:number):ThreadBoard=>({...desk,shop:{mode:"open",questions_left,card:null}});
  assert.deepEqual((await client(sold(3)).board(profile)).shop,{mode:"open",questions_left:3,card:null});
  assert.deepEqual([desk,sold(1),sold(0)].map(isUsedUp),[false,false,true]);
  assert.match(boughtText(3),/^Còn 3 câu hỏi/);
  assert.match(boughtText(0),/không có câu hỏi nào/);
  // Whoever cannot send a question any more still finds people who listen.
  assert.equal(unheard(sold(0),true,false),true);
  assert.equal(unheard(sold(1),true,false),false);
  await assert.rejects(client({code:"QUESTIONS_USED_UP"},402).ask(thread.id,"Câu nào?",null,"key-1"),
    (error:RefusedError)=>error.code==="QUESTIONS_USED_UP" && /hết câu hỏi.*chưa được gửi/.test(error.message));
});
