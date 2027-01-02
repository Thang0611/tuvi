"use client";
import { useEffect, useRef, useState } from "react";
import {
  DRAFT_KEY, QUESTION_LIMIT, SAVE_DAYS, castOne, castRest, castText, emptyCast, lineName, loadSaved, parseDraft,
  pressAllowed, readCast, saveCast, storeSaved, type Cast, type Hexagram, type SavedCast,
} from "../../lib/que";
import { QUE_TEXT } from "../../lib/que-text";
import { Figure } from "../que/figure";
import { Share } from "../que/share";
import { PublicLink } from "../public-shell";

const blocked = "Trình duyệt đang chặn việc lưu trên máy này.";
const date = (time: number) => new Date(time).toLocaleDateString("vi-VN");
const newId = () => Array.from(crypto.getRandomValues(new Uint32Array(2)), n => n.toString(36)).join("");

function Side({title, item, moving, fresh}: {title: string; item: Hexagram; moving?: number[]; fresh?: boolean}) {
  return <section>
    <h3>{title}: {item.number}. {item.name}</h3>
    <div className={fresh ? "que-fresh" : undefined}><Figure lines={item.lines} moving={moving} label={title} /></div>
    <p>{QUE_TEXT[item.number - 1]?.idea}</p>
    <PublicLink href={`/que/${item.number}`}>Đọc thêm về quẻ {item.name}</PublicLink>
  </section>;
}

function Result({cast, motion, children}: {cast: Cast; motion: boolean; children?: React.ReactNode}) {
  const [withQuestion, setWithQuestion] = useState(false);
  const {primary, moving, changed} = readCast(cast.lines);
  return <>
    {cast.question && <p className={withQuestion ? undefined : "no-print"}>Câu hỏi: {cast.question}</p>}
    <div className="que-pair">
      <Side title="Quẻ chủ" item={primary} moving={moving} fresh={motion} />
      {changed && <Side title="Quẻ biến" item={changed} fresh={motion} />}
    </div>
    <p className="tool-note">{changed
      ? `Hào động: ${moving.join(", ")} (đếm từ dưới lên, đánh dấu chấm tròn). Các hào này đổi âm thành dương hoặc ngược lại, cho ra quẻ biến.`
      : "Đây là quẻ tĩnh: không có hào động nên không có quẻ biến."}</p>
    <ol>{cast.lines.map((value, index) => <li key={index}>Hào {index + 1}: {lineName(value)} ({value})</li>)}</ol>
    <Share text={castText(cast, withQuestion)}>
      {cast.question && <label><input type="checkbox" checked={withQuestion}
        onChange={event => setWithQuestion(event.target.checked)} />Chép và in kèm câu hỏi</label>}
      {children}
    </Share>
  </>;
}

/** The six places, filled from the bottom. The coins show the last throw: the sum says how many lie face up. */
function Growing({lines, motion}: {lines: number[]; motion: boolean}) {
  const last = lines.at(-1);
  return <div className="cast-figure">
    <div className="cast-coins" aria-hidden="true">{[0, 1, 2].map(index => {
      const up = last !== undefined && index < last - 6;
      return <i key={`${lines.length}-${index}`} data-face={last === undefined || up ? undefined : "am"}
        className={motion && last !== undefined ? "que-fresh" : undefined}>{last === undefined ? "?" : up ? "Ngửa" : "Sấp"}</i>;
    })}</div>
    <div className="cast-lines">{Array.from({length: 6}, (_, index) => {
      const value = lines[index];
      return <div key={index} data-empty={value === undefined || undefined}
        className={motion && index === lines.length - 1 ? "que-fresh" : undefined}>
        <span>Hào {index + 1}</span>
        <span className="que-bar">{value !== undefined && <><i />{value % 2 === 0 && <i />}</>}</span>
        <span>{value === 6 || value === 9 ? "●" : ""}</span>
      </div>;
    })}</div>
    <p>{lines.length ? "Chấm tròn là hào động, sẽ đổi để ra quẻ biến." : "Nghĩ về một câu hỏi, rồi bấm gieo hào đầu tiên."}</p>
  </div>;
}

export function Caster() {
  const [ready, setReady] = useState(false);
  const [cast, setCast] = useState<Cast>(emptyCast);
  const [question, setQuestion] = useState("");
  const [motion, setMotion] = useState(false);
  const [saved, setSaved] = useState<SavedCast[]>([]);
  const [viewing, setViewing] = useState("");
  const [note, setNote] = useState("");
  const [id, setId] = useState("");
  const lastPress = useRef(-Infinity);
  const pressed = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const count = cast.lines.length;

  // Gieo xong thì hai nút gieo biến mất, nên đưa tiêu điểm đến kết quả.
  useEffect(() => {
    if (pressed.current && count === 6) heading.current?.focus();
    pressed.current = false;
  }, [count]);

  useEffect(() => {
    let draft = emptyCast();
    try { draft = parseDraft(sessionStorage.getItem(DRAFT_KEY)); } catch { /* bắt đầu lượt mới */ }
    try { setSaved(loadSaved(localStorage, Date.now())); } catch { setNote(blocked); }
    setCast(draft); setQuestion(draft.question); setId(newId());
    setMotion(!window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    setReady(true);
  }, []);

  function keep(next: Cast) {
    setCast(next);
    setNote("");
    try {
      if (next.lines.length) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(next));
      else sessionStorage.removeItem(DRAFT_KEY);
    } catch { /* lượt gieo vẫn còn trên trang */ }
  }

  function press(event: React.MouseEvent, all: boolean) {
    const now = performance.now();
    if (event.detail > 1 || !pressAllowed(now, lastPress.current)) return;
    lastPress.current = now;
    pressed.current = true;
    keep(all ? castRest(cast, question) : castOne(cast, cast.lines.length, question));
  }

  function change(update: (items: SavedCast[]) => SavedCast[], done: string) {
    try {
      const items = update(loadSaved(localStorage, Date.now()));
      storeSaved(localStorage, items);
      setSaved(items); setNote(done);
    } catch { setNote(blocked); }
  }

  const open = saved.find(item => item.id === viewing);
  // Cùng câu hỏi và cùng sáu hào thì coi như đã lưu, kể cả sau khi tải lại trang.
  const kept = saved.some(item => item.id === id ||
    (item.question === cast.question && item.lines.join() === cast.lines.join()));

  return <>
    <div className={count < 6 ? "cast" : undefined}><div>
    <form className="tool-form no-print" onSubmit={event => event.preventDefault()}>
      <label className="tool-wide">Câu hỏi của bạn (không bắt buộc)
        <input type="text" maxLength={QUESTION_LIMIT} value={question} readOnly={count > 0}
          onChange={event => setQuestion(event.target.value)} />
        <span className="que-hint">{count > 0 ? "Câu hỏi đã được giữ nguyên từ lần gieo đầu." : "Câu hỏi không ảnh hưởng đến kết quả gieo."}</span>
      </label>
      <label className="que-check"><input type="checkbox" checked={motion} onChange={event => setMotion(event.target.checked)} />Hiện chuyển động</label>
    </form>
    <div className="que-actions no-print">
      {count < 6 && <>
        <button type="button" className="primary" disabled={!ready} onClick={event => press(event, false)}>
          Gieo hào {count + 1}</button>
        <button type="button" disabled={!ready} onClick={event => press(event, true)}>
          {count ? "Gieo nốt các hào còn lại" : "Gieo nhanh cả sáu hào"}</button>
      </>}
      {count > 0 && <button type="button" onClick={() => { keep(emptyCast()); setQuestion(""); setId(newId()); }}>
        Bỏ lượt này, gieo lại</button>}
    </div>
    <p role="status">{count === 0 ? "" : count < 6
      ? `Đã gieo ${count} trên 6 hào. Hào ${count}: ${lineName(cast.lines[count - 1]!)}.` : "Đã đủ sáu hào."}</p>

    </div>{count < 6 && <Growing lines={cast.lines} motion={motion} />}</div>

    {count === 6 && <section className={open ? "no-print" : undefined} aria-labelledby="ket-qua">
      <h2 id="ket-qua" ref={heading} tabIndex={-1}>Kết quả</h2>
      <Result key={id} cast={cast} motion={motion}>
        <button type="button" disabled={kept}
          onClick={() => change(items => saveCast(items, cast, id, Date.now()), "Đã lưu trên máy này.")}>
          {kept ? "Đã lưu" : "Lưu trên máy này"}</button>
      </Result>
    </section>}
    <p role="status">{note}</p>

    {open && <section aria-labelledby="ban-luu">
      <h2 id="ban-luu">Quẻ đã lưu ngày {date(open.savedAt)}</h2>
      <Result key={open.id} cast={open} motion={false}>
        <button type="button" onClick={() => setViewing("")}>Đóng</button>
      </Result>
    </section>}

    <section className="no-print" aria-labelledby="da-luu">
      <h2 id="da-luu">Quẻ đã lưu trên máy này</h2>
      <p>Chỉ lưu khi bạn bấm nút Lưu. Bản lưu có hạn {SAVE_DAYS} ngày; quá hạn sẽ bị xóa cả câu hỏi khi bạn mở lại trang này.
        Người khác dùng chung máy có thể xem được.</p>
      {saved.length === 0 ? <p>Chưa có bản nào.</p> : <ul className="tool-cards">{saved.map(item => <li key={item.id}>
        <strong>{readCast(item.lines).primary.name}</strong>
        <p>{item.question || "Không ghi câu hỏi"}</p>
        <p>Lưu ngày {date(item.savedAt)}, hết hạn ngày {date(item.expiresAt)}.</p>
        <div className="que-actions">
          <button type="button" onClick={() => { change(items => items, ""); setViewing(item.id); }}>Xem</button>
          <button type="button" onClick={() => change(items => items.filter(other => other.id !== item.id), "Đã xóa bản lưu.")}>
            Xóa</button>
        </div>
      </li>)}</ul>}
    </section>
  </>;
}
