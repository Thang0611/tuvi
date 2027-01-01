"use client";
import { useState } from "react";
import { GROUPS, searchStars } from "../../lib/stars";
import { PublicLink } from "../public-shell";

export function Search() {
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState("");
  const found = searchStars(query, group);
  return <>
    <form className="tool-form" role="search" onSubmit={event => event.preventDefault()}>
      <label>Tên sao<input type="search" value={query} onChange={event => setQuery(event.target.value)} /></label>
      <label>Nhóm<select value={group} onChange={event => setGroup(event.target.value)}>
        <option value="">Tất cả</option>
        {Object.entries(GROUPS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
    </form>
    <p role="status">{found.length ? `Có ${found.length} sao.` : "Không có sao nào khớp. Bạn thử gõ ít chữ hơn."}</p>
    <ul className="tool-cards">{found.map(star => <li key={star.slug}>
      <PublicLink href={`/sao/${star.slug}`}>{star.name}</PublicLink><p>{GROUPS[star.group]}</p>
    </li>)}</ul>
  </>;
}
