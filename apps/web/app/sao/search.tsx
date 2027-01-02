"use client";
import { useState } from "react";
import natures from "../../lib/samples/natures.json";
import { GROUPS, isMajor, searchStars, type Star } from "../../lib/stars";
import { Icon } from "../symbols";
import { PublicLink } from "../public-shell";
import "./sao.css";

const words: Record<string, string> = natures;
const groups = Object.keys(GROUPS) as Star["group"][];

export function Search() {
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState("");
  const found = searchStars(query, group);
  const majors = found.filter(isMajor), minors = found.filter(star => !isMajor(star));
  return <>
    <form className="tool-form" role="search" onSubmit={event => event.preventDefault()}>
      <label>Tên sao<input type="search" value={query} placeholder="Gõ không cần dấu" onChange={event => setQuery(event.target.value)} /></label>
      <label>Nhóm<select value={group} onChange={event => setGroup(event.target.value)}>
        <option value="">Tất cả</option>
        {Object.entries(GROUPS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
    </form>
    <p role="status" className="sao-count">{found.length ? `Có ${found.length} sao.` : "Không có sao nào khớp. Bạn thử gõ ít chữ hơn."}</p>
    {majors.length > 0 && <section aria-labelledby="chinh-tinh">
      <h2 id="chinh-tinh">Mười bốn chính tinh</h2>
      <ul className="sao-major">{majors.map(star => <li key={star.slug}>
        <PublicLink href={`/sao/${star.slug}`}><Icon name="star" /><span><b>{star.name}</b><small>{words[star.slug]}</small></span></PublicLink></li>)}</ul>
    </section>}
    {groups.map(key => [key, minors.filter(star => star.group === key)] as const).filter(([, list]) => list.length > 0).map(([key, list]) =>
      <section key={key} aria-label={GROUPS[key]}>
        <h3>{GROUPS[key]}</h3>
        <ul className="sao-minor">{list.map(star => <li key={star.slug}><PublicLink href={`/sao/${star.slug}`}>{star.name}</PublicLink></li>)}</ul>
      </section>)}
  </>;
}
