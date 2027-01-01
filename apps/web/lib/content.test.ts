import assert from "node:assert/strict";
import test from "node:test";
import { blocks, parseContent, relayContent, topics } from "./content.ts";

const palaces = Array.from({length:12}, (_,i) => ({name: "Cung " + i, stars: ["Sao thử"]}));
const example = {is_example:true, version:2, palaces};
const page = {slug:"huong-dan", version:1, title:"Đọc mẫu", body:"Nội dung thử"};

test("Only a complete, explicitly marked example may reach the chart", () => {
  assert.deepEqual(parseContent(null, example),example);
  for (const patch of [{is_example:false}, {is_example:1}, {version:0}, {version:2**31}, {author:"private"},
    {palaces:palaces.slice(1)}, {palaces:[...palaces.slice(1),palaces[2]]}]) {
    assert.equal(parseContent(null, {...example, ...patch}),null);
  }
  for (const patch of [{stars:[true]}, {stars:[" "]}, {stars:Array(101).fill("x")},
    {name:"x".repeat(81)}, {name:"  "}, {note:"draft"}]) {
    assert.equal(parseContent(null, {...example,palaces:[{...palaces[0],...patch},...palaces.slice(1)]}),null);
  }
});

test("Content matches the requested slug and a single published version", () => {
  assert.equal(Object.keys(topics).length,10);
  assert.deepEqual(parseContent("huong-dan",page),page);
  for (const patch of [{slug:"lien-he"}, {version:1.2}, {title:""}, {body:" "}, {body:"x".repeat(20001)}, {draft:true}]) {
    assert.equal(parseContent("huong-dan",{...page,...patch}), null);
  }
});

test("Next forwards only fixed, anonymous GETs", async () => {
  for (const [slug, path, body] of [
    [null,"/v1/examples/default",example], ["huong-dan","/v1/pages/huong-dan",page]
  ] as const) {
    const id = crypto.randomUUID();
    const response = await relayContent(slug, async (url, init) => {
      assert.equal(String(url),"http://api:8000"+path);
      assert.equal(init?.cache,"no-store");
      assert.equal(init?.redirect,"error");
      assert.ok(init?.signal);
      assert.equal(new Headers(init?.headers).has("authorization"),false);
      return Response.json(body,{headers:{"X-Request-ID":id,"Set-Cookie":"private"}});
    });
    assert.equal(response.status,200);
    assert.deepEqual(await response.json(),body);
    assert.equal(response.headers.get("Cache-Control"),"no-store");
    assert.equal(response.headers.get("X-Request-ID"),id);
    assert.equal(response.headers.get("Set-Cookie"),null);
  }
});

test("Missing content and upstream failures expose only safe codes", async () => {
  for (const upstream of [200,404,503,500]) {
    const response = await relayContent(null,async () => Response.json({error:"private"},{status:upstream}));
    assert.equal(response.status,upstream===404 ? 404 : 503);
    assert.equal(response.headers.get("Retry-After"),upstream===404 ? null : "5");
    assert.deepEqual(await response.json(),{code:upstream===404 ? "NOT_FOUND" : "CONTENT_UNAVAILABLE",request_id:response.headers.get("X-Request-ID")});
  }
  for (const slug of ["constructor","../internal/status","default","other"]) {
    const response = await relayContent(slug,async () => { throw new Error("unexpected call"); });
    assert.equal(response.status,404);
  }
});

for (const alias of [" Mệnh ", "Mệnh".normalize("NFD"), "Tài   Bạch", "Mệnh\ufeff", "Mệnh\u0085"]) {
  test("Reject duplicate palace display name " + JSON.stringify(alias), () => {
    const names = ["Mệnh", "Tài Bạch", alias, ...palaces.slice(3).map(p => p.name)];
    const sample = {...example, palaces:names.map(name => ({name,stars:[]}))};
    assert.equal(parseContent(null, sample), null);
  });
}

test("A page has headings, lists and text, and nothing of it is markup", () => {
  assert.deepEqual(blocks("Mở đầu\n\n## Mục\n\n- Một\n- Hai\n\n\n<b>chữ</b>\n- không phải danh sách\n"),[
    {kind:"text",text:"Mở đầu"},{kind:"heading",text:"Mục"},{kind:"list",items:["Một","Hai"]},
    {kind:"text",text:"<b>chữ</b>\n- không phải danh sách"},
  ]);
});
