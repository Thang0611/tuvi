"use client";

import {useState} from "react";
import {articles,searchArticles} from "../../lib/articles";
import {PageHead} from "../page-head";
import {PublicLink} from "../public-shell";
import "../tools.css";

const groups=[...new Set(articles.map(item=>item.group))];
export function Library() {
  const [words,setWords]=useState("");
  const [group,setGroup]=useState("");
  const found=searchArticles(words).filter(item=>!group || item.group===group);
  return <article className="tool">
    <PageHead icon="book" title="Bài đọc ngắn">Viết cho người mới, mỗi bài vài phút: cung là gì, sao là gì, hạn tính ra sao. Nội dung nói đúng
      cách trang đang tính, chưa được chuyên gia đối chứng.</PageHead>
    <form className="tool-form" role="search" onSubmit={event=>event.preventDefault()}>
      <label>Tìm bài<input type="search" maxLength={60} value={words} onChange={event=>setWords(event.currentTarget.value)}/></label>
      <label>Chủ đề<select value={group} onChange={event=>setGroup(event.currentTarget.value)}><option value="">Tất cả</option>
        {groups.map(name=><option key={name}>{name}</option>)}</select></label>
    </form>
    <p role="status">{found.length?`${found.length} bài`:"Không có bài nào khớp. Bạn thử từ khác."}</p>
    <ul className="tool-cards">{found.map(item=><li key={item.slug}><span className="tool-tag">{item.group}</span>
      <div><PublicLink href={`/kien-thuc/${item.slug}`}>{item.title}</PublicLink></div><p>{item.about}</p></li>)}</ul>
  </article>;
}
