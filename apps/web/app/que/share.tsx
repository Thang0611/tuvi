"use client";
import { useState } from "react";

/** Chép văn bản và in. Nếu trình duyệt không cho chép thì hiện văn bản để tự chép. */
export function Share({text, children}: {text: string; children?: React.ReactNode}) {
  const [note, setNote] = useState("");
  const [manual, setManual] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setNote("Đã chép."); setManual("");
    } catch {
      setNote("Trình duyệt không cho chép tự động. Bạn chọn đoạn dưới đây để chép."); setManual(text);
    }
  }
  return <div className="no-print">
    <div className="que-actions">
      <button type="button" onClick={copy}>Chép nội dung</button>
      <button type="button" onClick={() => window.print()}>In</button>
      {children}
    </div>
    <p role="status">{note}</p>
    {manual && <textarea className="que-copy" readOnly aria-label="Nội dung để chép" value={manual} />}
  </div>;
}
