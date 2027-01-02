import { sample } from "../lib/sample";

/** Two points of the map of a made-up chart, whole, before anybody is asked to choose or to pay. */
export function Sample() {
  return <section className="home-part home-sample" id="bai-mau" aria-labelledby="sample-title">
    <h2 id="sample-title">Một cung đọc ra như thế này</h2>
    <p>{sample.chart} Lá số của bạn sẽ cho những ý khác.</p>
    <div className="home-article">{sample.points.map(point=><article key={point.id}>
      <h3>{point.title}</h3>
      <p>{point.text}</p>
      <p><strong>Ví dụ:</strong> {point.example}</p>
      <p><strong>Bạn có thể làm:</strong> {point.tip}</p>
      <details><summary>Vì sao luận như vậy?</summary><p>{point.why}</p></details>
    </article>)}</div>
  </section>;
}
