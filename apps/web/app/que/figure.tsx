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

/** The same six lines, small, beside a name that says which they are. */
export function Glyph({lines}: {lines: string}) {
  return <svg className="que-glyph" viewBox="0 0 48 52" aria-hidden="true">{[...lines].map((bit, index) => {
    const y = 46 - index * 8.4;
    return bit === "1" ? <rect key={index} x="4" y={y} width="40" height="4.4" /> :
      <g key={index}><rect x="4" y={y} width="17" height="4.4" /><rect x="27" y={y} width="17" height="4.4" /></g>;
  })}</svg>;
}
