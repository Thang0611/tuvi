"use client";
import { useState } from "react";
import { TRIGRAMS, searchHexagrams } from "../../lib/que";
import { PublicLink } from "../public-shell";

const options = TRIGRAMS.map(item => <option key={item.lines} value={item.lines}>{item.name} ({item.thing})</option>);

export function Search() {
  const [query, setQuery] = useState("");
  const [upper, setUpper] = useState("");
  const [lower, setLower] = useState("");
  const found = searchHexagrams(query, lower, upper);
  return <>
    <form className="tool-form" role="search" onSubmit={event => event.preventDefault()}>
      <label>Tên hoặc số quẻ<input type="search" value={query} onChange={event => setQuery(event.target.value)} /></label>
      <label>Hình trên (ngoại quái)<select value={upper} onChange={event => setUpper(event.target.value)}>
        <option value="">Tất cả</option>{options}</select></label>
      <label>Hình dưới (nội quái)<select value={lower} onChange={event => setLower(event.target.value)}>
        <option value="">Tất cả</option>{options}</select></label>
    </form>
    <p role="status">{found.length ? `Có ${found.length} quẻ.` : "Không có quẻ nào khớp. Bạn thử gõ ít chữ hơn."}</p>
    <ul className="tool-cards">{found.map(item => <li key={item.number}>
      <PublicLink href={`/que/${item.number}`}>{item.number}. {item.name}</PublicLink>
      <p>Trên {item.upper.name}, dưới {item.lower.name}</p>
    </li>)}</ul>
  </>;
}
