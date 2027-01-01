import assert from "node:assert/strict";
import {test} from "node:test";
import {articles,findArticle,searchArticles} from "./articles.ts";

test("every article has its own address, and what it points to is there",()=>{
  assert.equal(new Set(articles.map(item=>item.slug)).size,articles.length);
  for (const item of articles) {
    assert.match(item.slug,/^[a-z0-9-]{1,80}$/);
    assert(item.near.length>0 && item.near.every(slug=>slug!==item.slug && findArticle(slug)),item.slug);
  }
});
test("search needs no accents and every word",()=>{
  assert(searchArticles("thang nhuan").some(item=>item.slug==="thang-nhuan"));
  assert(searchArticles("Đại vận").some(item=>item.slug==="dai-van-tieu-han"));
  assert.equal(searchArticles("khongcotunay").length,0);
  assert.equal(searchArticles("").length,articles.length);
});
