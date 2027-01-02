"use client";

import {useLayoutEffect, useRef, useState} from "react";
import type {Chart} from "../lib/chart";
import {buildExport, exportFilename, exportPng, exportText, type ExportIdentity, type ExportLayers} from "../lib/chart-export";
import {palaceSlots} from "../lib/chart-layout";
import "./chart-export.css";

type Props = {
  chart: Chart;
  locked: boolean;
  identity?: ExportIdentity;
  layers?: ExportLayers & {rings?: boolean; flights?: boolean};
};

const cellWidth = 280;
const line = 20;
// SVG text does not wrap. Squeeze a long entry into its column instead of clipping it.
const fit = (entry: string, width: number, size: number) =>
  entry.length * size * .52 > width ? {textLength:width, lengthAdjust:"spacingAndGlyphs" as const} : {};
// The centre holds free text such as calendar notes. Break those rows at spaces.
function wrap(row: string, limit: number) {
  const lines: string[] = [];
  for (const word of row.split(" ")) {
    const last = lines.at(-1);
    if (last !== undefined && last.length + word.length < limit) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines.map((text, index) => ({text, indent:index > 0}));
}

export function ChartExport({chart, locked, identity, layers}: Props) {
  const [open, setOpen] = useState(false);
  const [mono, setMono] = useState(false);
  const [showName, setShowName] = useState(false);
  const [showBirth, setShowBirth] = useState(false);
  const [status, setStatus] = useState("");
  const [manual, setManual] = useState(false);
  const [saving, setSaving] = useState(false);
  const svg = useRef<SVGSVGElement>(null);
  const revision = useRef(0);

  useLayoutEffect(() => {
    revision.current++;
    return () => { revision.current++; };
  }, [chart, locked, identity, layers, mono, open, showName, showBirth]);

  if (process.env.NEXT_PUBLIC_CHART_EXPORT_ENABLED === "0") return null;
  const model = buildExport(chart, {showName, showBirth, rings:layers?.rings, flights:layers?.flights}, identity, layers);
  const plain = exportText(model);
  const ink = mono ? "#111111" : "#172f37";
  const accent = mono ? "#222222" : "#075c57";
  const paper = mono ? "#ffffff" : "#faf8f3";
  const notes = model.notice?.match(/[^.]+\./g)?.map(part => part.trim()) ?? [];
  const rows = (palace: typeof model.palaces[number]) =>
    palace.head.length + palace.major.length + Math.max(palace.good.length, palace.bad.length) + palace.rest.length;
  // The centre spans two cells and sets its rows in two columns.
  const facts = model.heaven.flatMap(({label,text}) => wrap(`${label}: ${text}`, 36));
  const half = Math.ceil(facts.length / 2);
  const factsTop = 64 + 18 * notes.length;
  // Tall enough for the fullest palace and for every row of the centre.
  const cellHeight = Math.max(44 + line * Math.max(0, ...model.palaces.map(rows)), Math.ceil((factsTop + line * half + 8) / 2));
  const title = model.title;

  async function download() {
    if (locked || saving || !svg.current) return;
    const current = revision.current;
    setSaving(true);
    setStatus("");
    try {
      const png = await exportPng(svg.current);
      if (current !== revision.current) return;
      const url = URL.createObjectURL(png);
      const link = document.createElement("a");
      link.href = url;
      link.download = exportFilename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setStatus("Đã tạo ảnh PNG.");
    } catch {
      if (current === revision.current) setStatus("Chưa tạo được ảnh. Hãy thử lại.");
    } finally {
      setSaving(false);
    }
  }

  async function copy() {
    if (locked) return;
    const current = revision.current;
    setManual(false);
    setStatus("");
    try {
      await navigator.clipboard.writeText(plain);
      if (current === revision.current) setStatus("Đã sao chép bản chữ.");
    } catch {
      if (current !== revision.current) return;
      setManual(true);
      setStatus("Hãy chọn và sao chép bản chữ bên dưới.");
    }
  }

  return <section className="chart-export" aria-label="Xuất lá số">
    <h2>Giữ lá số bằng ảnh hoặc chữ</h2>
    <p>Bạn xem trước, chọn phần muốn giữ rồi tải ảnh hoặc sao chép bản chữ.</p>
    <button type="button" className="plain" aria-expanded={open} aria-controls="chart-export-preview"
      onClick={() => { setOpen(!open); setManual(false); setStatus(""); }}>Xem trước bản xuất</button>
    <div id="chart-export-preview" hidden={!open}>
      <p>Người xem có thể suy ra thông tin sinh từ các dữ kiện trên lá số.</p>
      <fieldset className="chart-export-options">
        <legend>Tùy chọn bản xuất</legend>
        <label>Kiểu ảnh <select value={mono ? "mono" : "color"} onChange={e => setMono(e.target.value === "mono")}>
          <option value="color">Màu</option><option value="mono">Đơn sắc</option>
        </select></label>
        {identity?.nickname && <label><input type="checkbox" checked={showName}
          onChange={e => setShowName(e.target.checked)}/> Hiện biệt danh</label>}
        <label><input type="checkbox" checked={showBirth}
          onChange={e => setShowBirth(e.target.checked)}/> Hiện ngày giờ sinh, tứ trụ và tuổi</label>
      </fieldset>
      {open && <div className="chart-export-scroll" tabIndex={0} role="region" aria-label="Bản xem trước">
        <svg ref={svg} xmlns="http://www.w3.org/2000/svg" role="img" aria-label={title}
          viewBox={`0 0 ${cellWidth * 4} ${cellHeight * 4}`} data-export-image=""
          fontFamily="sans-serif" fontSize="15" fill={ink}>
          <rect width="100%" height="100%" fill={paper}/>
          <rect x={cellWidth} y={cellHeight} width={cellWidth * 2} height={cellHeight * 2} fill={paper} stroke={accent}/>
          <text x={cellWidth + 14} y={cellHeight + 30} fontSize="21" fontWeight="bold" fill={accent}>{title}</text>
          {notes.map((note, i) => <text key={i} x={cellWidth + 14} y={cellHeight + 52 + 18 * i}
            fontSize="13" data-export-notice="">{note}</text>)}
          {facts.map(({text,indent}, i) => <text key={i} fontSize="14"
            x={cellWidth + 14 + (i < half ? 0 : cellWidth - 6) + (indent ? 12 : 0)}
            y={cellHeight + factsTop + line * (i < half ? i : i - half)}
            {...fit(text, cellWidth - 22 - (indent ? 12 : 0), 14)}>{text}</text>)}
          {model.palaces.map((palace, i) => {
            const [col, row] = palaceSlots[i]!;
            const top = 46;
            const minor = top + line * (palace.head.length + palace.major.length);
            const rest = minor + line * Math.max(palace.good.length, palace.bad.length);
            const minorWidth = cellWidth / 2 - 16;
            return <g key={palace.id} data-export-palace={palace.id}
              transform={`translate(${(col - 1) * cellWidth} ${(row - 1) * cellHeight})`}>
              <rect x=".5" y=".5" width={cellWidth - 1} height={cellHeight - 1} fill={paper} stroke={accent}/>
              <text x="12" y="24" fontWeight="bold" fill={accent}>{palace.name}</text>
              {[...palace.head, ...palace.major].map((entry, index) => <text key={index} x="12" y={top + line * index}
                fontWeight={index < palace.head.length ? undefined : "bold"}
                fontSize={index < palace.head.length ? "13" : undefined}
                {...fit(entry, cellWidth - 24, 15)}>{entry}</text>)}
              {[palace.good, palace.bad].map((column, side) => column.map((entry, index) =>
                <text key={`${side}-${index}`} x={side ? cellWidth / 2 + 4 : 12} y={minor + line * index}
                  fontSize="13" {...fit(entry, minorWidth, 13)}>{entry}</text>))}
              {palace.rest.map((entry, index) => <text key={index} x="12" y={rest + line * index}
                fontSize="13" {...fit(entry, cellWidth - 24, 13)}>{entry}</text>)}
            </g>;
          })}
        </svg>
      </div>}
      <div className="chart-actions">
        <button type="button" className="plain" disabled={locked || saving} onClick={download}>Tải PNG</button>
        <button type="button" className="plain" disabled={locked} onClick={copy}>Sao chép bản chữ</button>
      </div>
      {locked && <p>Chờ tải xong năm đã chọn để xuất lá số.</p>}
      <p role="status">{status}</p>
      {manual && !locked && <label>Bản chữ để sao chép
        <textarea readOnly value={plain} rows={8} onFocus={event => event.currentTarget.select()}/>
      </label>}
    </div>
  </section>;
}
