import assert from "node:assert/strict";
import test from "node:test";
import {batTuRequest,emptyDraft,formField,isBatTu,readDate} from "./bat-tu.ts";

const draft={...emptyDraft,day:"4",month:"2",year:"2024",local:"15:40",sex:"male"};

test("FR-49 sends the birth like a profile does, with the viewed year left out when empty",()=>{
  const body={calendar:"solar",date:"2024-02-04",is_leap_month:false,time:{kind:"exact",local:"15:40"},
    zone:"Asia/Ho_Chi_Minh",system:"bat_tu",sex:"male"};
  assert.deepEqual(batTuRequest(draft),{body});
  assert.deepEqual(batTuRequest({...draft,target_year:"2027"}),{body:{...body,target_year:2027}});
});

test("FR-49 names the field of a format error",()=>{
  for (const [patch,field] of [[{day:""},"day"],[{local:""},"local"],[{sex:""},"sex"],
    [{year:"1800"},"year"],[{target_year:"2022"},"target_year"]] as const)
    assert.equal(batTuRequest({...draft,...patch}).issue?.field,field);
});

test("places a server error on the field the visitor can change",()=>{
  assert.equal(formField("time",draft),"local");
  assert.equal(formField("time",{...draft,kind:"unknown"}),"kind");
  assert.equal(formField("time",{...draft,kind:"branch"}),"branch");
  assert.equal(formField("date",draft),"day");
  assert.equal(formField("lunar",{...draft,leap:true}),"leap");
  assert.equal(formField("other",draft),"body");
});

const parts={stem:"Giáp",branch:"Thìn",stem_element:"Mộc",branch_element:"Thổ",polarity:"Dương",nap_am:"Phú Đăng Hỏa",
  nap_am_element:"Hỏa",ten_god:"Tỷ Kiên",hidden:[{stem:"Mậu",element:"Thổ",ten_god:"Thiên Tài"}]};
const reply={system:"bat_tu",version:"v",status:"unverified",
  birth:{solar:"2024-02-04",lunar:{year:2023,month:12,day:25,is_leap_month:false},time_precision:"exact"},
  terms:{previous:{name:"Lập Xuân",at:"2024-02-04 15:27"},next:{name:"Kinh Trập",at:"2024-03-05 09:23"}},
  day_master:{stem:"Giáp",element:"Mộc",polarity:"Dương"},
  pillars:[{...parts,key:"year",label:"Trụ năm"}],
  elements:[{element:"Mộc",visible:1,hidden:0,sources:[{pillar:"year",source:"can",name:"Giáp"}]}],
  relations:[],
  luck:{reason:"r",years:1,months:2,days:3,start_date:"2025-04-07",term:{name:"Kinh Trập",at:"2024-03-05 09:23"},
    approximate:false,pillars:[{...parts,from_year:2025,to_year:2034,from_age:1,current:false}]},
  annual:null,strength:"s",warnings:["w"],
  reading:{version:"tu-tru-1",origin:"template",parts:[{id:"chu.giap",title:"t",text:"x",example:null,tip:"n",watch:null,why:"y"}],
    ties:[{mark:"m",text:"x"}],decade:null,year:null}};

test("accepts a reply of the agreed shape and no other",()=>{
  assert.equal(isBatTu(reply),true);
  assert.equal(isBatTu({...reply,annual:{...parts,year:2027,starts:"a",ends:"b",relations:[]}}),true);
  assert.equal(isBatTu({...reply,system:"tuvi"}),false);
  assert.equal(isBatTu({...reply,pillars:[{...parts,key:"week",label:"x"}]}),false);
  assert.equal(isBatTu({...reply,luck:null}),false);
  assert.equal(isBatTu({...reply,reading:{...reply.reading,parts:[{id:"chu.giap"}]}}),false);
});

test("writes a moment the Vietnamese way",()=>{
  assert.equal(readDate("2024-02-04 15:27"),"15:27 ngày 04/02/2024");
  assert.equal(readDate("2024-02-04"),"04/02/2024");
});
