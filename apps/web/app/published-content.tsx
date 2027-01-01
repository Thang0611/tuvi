"use client";

import { useEffect, useRef, useState } from "react";
import { blocks, endpoint, parseContent, topics, type Palace, type Topic } from "../lib/content";
import { Icon } from "./symbols";

function Chart({palaces}:{palaces:Palace[]}) {
  const [grid,setGrid] = useState(() => window.matchMedia("(min-width: 48rem)").matches);
  return <>
    <div className="modes" role="group" aria-label="Cách xem lá số">
      <button aria-pressed={grid} onClick={() => setGrid(true)}>Lưới</button>
      <button aria-pressed={!grid} onClick={() => setGrid(false)}>Danh sách</button>
    </div>
    <div className={grid ? "palaces grid" : "palaces"}>
      {grid && <div className="middle" aria-hidden="true">12 cung</div>}
      {palaces.map(({name,stars},index) =>
        <section data-palace={index+1} key={name} style={grid ? {gridArea:"p"+index} : undefined}>
          <h2>{name}</h2>
          {stars.length > 0 && <ul>{stars.map((star,i) => <li key={i}>{star}</li>)}</ul>}
        </section>)}
    </div>
  </>;
}

type Result = NonNullable<ReturnType<typeof parseContent>> | "loading" | "missing" | "error";

async function load(slug:Topic|null, signal:AbortSignal):Promise<Result> {
  try {
    const response = await fetch(endpoint(slug), {
      credentials:"omit", cache:"no-store", redirect:"error", signal
    });
    if (response.status === 404) return "missing";
    if (response.status === 200) return parseContent(slug,await response.json()) ?? "error";
  } catch {
    return "error";
  }
  return "error";
}

export function PublishedContent({slug}:{slug:Topic|null}) {
  const [result,setResult] = useState<Result>("loading");
  const [attempt,setAttempt] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(),5000);
    let active = true;
    void load(slug,controller.signal).then(data => {
      clearTimeout(timer);
      if (active) setResult(data);
    });
    return () => {
      active = false;
      clearTimeout(timer);
      controller.abort();
    };
  },[slug,attempt]);
  const title = typeof result === "object" && "title" in result ? result.title
    : slug ? topics[slug] : "Lá số minh họa";
  return <article className={slug ? "reading" : "sample"}>
    <h1 tabIndex={-1} ref={heading}>{title}</h1>
    {!slug && <p>Mẫu miễn phí, không lưu vào lịch sử và không dùng lượt AI.</p>}
    {result === "loading" && <p role="status">Đang tải nội dung…</p>}
    {(result === "error" || result === "missing") && <>
      <p role="alert">{result === "missing" ? "Nội dung này chưa được công bố." : "Chưa tải được nội dung. Vui lòng thử lại."}</p>
      <button className="primary" onClick={() => {
        heading.current?.focus();
        setResult("loading");
        setAttempt(n => n+1);
      }}><Icon name="refresh" />Thử lại</button>
    </>}
    {typeof result === "object" && <>
      <p className="version">Phiên bản {result.version}</p>
      {"palaces" in result ? <Chart palaces={result.palaces} /> : <div className="copy">
        {blocks(result.body).map((block,i) => block.kind === "heading" ? <h2 key={i}>{block.text}</h2>
          : block.kind === "list" ? <ul key={i}>{block.items.map((item,j) => <li key={j}>{item}</li>)}</ul>
          : <p key={i}>{block.text}</p>)}
      </div>}
    </>}
  </article>;
}
