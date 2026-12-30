"use client";

import {useLayoutEffect, useRef, useState} from "react";
import type {Chart} from "../lib/chart";
import {buildExport, exportFilename, exportPng, exportText, type ExportIdentity} from "../lib/chart-export";
import {palaceSlots} from "../lib/chart-layout";
import "./chart-export.css";

type Props = {
  chart: Chart;
  locked: boolean;
  identity?: ExportIdentity;
  annotations?: Record<string,string[]>;
};

export function ChartExport({chart, locked, identity, annotations}: Props) {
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
  }, [chart, locked, identity, annotations, mono, open, showName, showBirth]);

  if (process.env.NEXT_PUBLIC_CHART_EXPORT_ENABLED === "0") return null;
  const model = buildExport(chart, {showName, showBirth}, identity, annotations);
  const plain = exportText(model);
  const ink = mono ? "#111111" : "#172f37";
  const accent = mono ? "#222222" : "#075c57";
  const paper = mono ? "#ffffff" : "#faf8f3";
  const cellWidth = 280;
  const cellHeight = 50 + 20 * Math.max(0, ...model.palaces.map(p => p.entries.length));
  const title = `Lá số mẫu tổng hợp · Năm ${model.year}`;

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
        {identity?.birth && <label><input type="checkbox" checked={showBirth}
          onChange={e => setShowBirth(e.target.checked)}/> Hiện ngày giờ sinh và tuổi</label>}
      </fieldset>
      {open && <div className="chart-export-scroll" tabIndex={0} role="region" aria-label="Bản xem trước">
        <svg ref={svg} xmlns="http://www.w3.org/2000/svg" role="img" aria-label={title}
          viewBox={`0 0 ${cellWidth * 4} ${cellHeight * 4}`} data-export-image=""
          fontFamily="sans-serif" fontSize="15" fill={ink}>
          <rect width="100%" height="100%" fill={paper}/>
          <rect x={cellWidth} y={cellHeight} width={cellWidth * 2} height={cellHeight * 2} fill={paper} stroke={accent}/>
          <text x={cellWidth + 14} y={cellHeight + 30} fontSize="21" fontWeight="bold" fill={accent}>{title}</text>
          {model.heaven.map(({label,text}, i) => {
            const row = `${label}: ${text}`;
            return <text key={label} x={cellWidth + 14} y={cellHeight + 58 + 22 * i}
              textLength={row.length > 60 ? cellWidth * 2 - 28 : undefined}
              lengthAdjust="spacingAndGlyphs">{row}</text>;
          })}
          {model.palaces.map((palace, i) => {
            const [col, row] = palaceSlots[i]!;
            return <g key={palace.id} data-export-palace={palace.id}
              transform={`translate(${(col - 1) * cellWidth} ${(row - 1) * cellHeight})`}>
              <rect x=".5" y=".5" width={cellWidth - 1} height={cellHeight - 1} fill={paper} stroke={accent}/>
              <text x="12" y="26" fontWeight="bold" fill={accent}>{palace.name}</text>
              {palace.entries.map((entry, index) => <text key={index} x="12" y={48 + 20 * index}
                textLength={entry.length > 28 ? cellWidth - 24 : undefined}
                lengthAdjust="spacingAndGlyphs">{entry}</text>)}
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
