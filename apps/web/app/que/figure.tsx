/** Sáu hào, hào 1 ở dưới cùng. `moving` là số các hào động. */
export function Figure({lines, moving = [], label}: {lines: string; moving?: number[]; label: string}) {
  return <div className="que-figure" role="img" aria-label={label + ". Từ dưới lên: " +
    [...lines].map(bit => bit === "1" ? "dương" : "âm").join(", ")}>
    {[...lines].map((bit, index) => <span className="que-line" key={index}>
      <span className="que-bar"><i />{bit === "0" && <i />}</span>
      <span className="que-mark">{moving.includes(index + 1) ? "●" : ""}</span>
    </span>)}
  </div>;
}
