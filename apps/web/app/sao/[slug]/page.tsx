import { notFound } from "next/navigation";
import { BRANCHES, BRIGHTNESS_NAMES, GROUPS, placement, placementTable, starAt } from "../../../lib/stars";
import { PublicLink, PublicShell } from "../../public-shell";
import "../../tools.css";

type Props = {params: Promise<{slug: string}>};

export async function generateMetadata({params}: Props) {
  const star = starAt((await params).slug);
  return {title: (star ? "Sao " + star.name : "Không tìm thấy trang") + " · Tử Vi AI"};
}

export default async function StarPage({params}: Props) {
  const star = starAt((await params).slug);
  if (!star) notFound();
  const table = placementTable(star.place);
  return <PublicShell><article className="tool">
    <h1>Sao {star.name}</h1>
    <p><span className="tool-tag">{GROUPS[star.group]}</span></p>
    <p>Ý nghĩa của sao tùy vào cung và các sao đi cùng, nên phải đọc trong lá số của bạn.</p>
    <p><PublicLink href="/">Lập lá số</PublicLink></p>
    <h2>Cách an (cách đặt sao vào cung)</h2>
    {placement(star).map(line => <p key={line}>{line}</p>)}
    {table && <div className="tool-scroll"><table>
      <thead><tr><th scope="col">{table.key}</th><th scope="col">
        {star.place.t === "hoalinh" ? "Cung khởi giờ Tý" : "Sao ở cung"}</th></tr></thead>
      <tbody>{table.rows.map(([from, to]) => <tr key={from}><th scope="row">{from}</th><td>{to}</td></tr>)}</tbody>
    </table></div>}
    <h2>Độ sáng theo cung</h2>
    {star.brightness ? <>
      <p>Từ sáng nhất: Miếu, Vượng, Đắc, Bình, Hãm.</p>
      <div className="tool-scroll"><table>
        <thead><tr><th scope="col">Cung</th><th scope="col">Độ sáng</th></tr></thead>
        <tbody>{BRANCHES.map((name, index) => <tr key={name}><th scope="row">{name}</th>
          <td>{BRIGHTNESS_NAMES[star.brightness?.[index] ?? ""]}</td></tr>)}</tbody>
      </table></div>
    </> : <p>Bộ lập chưa có bảng độ sáng cho sao này.</p>}
    <p className="tool-note">Các quy tắc và bảng này chưa được đối chiếu với sách in hay được chuyên gia duyệt.</p>
    <p><PublicLink href="/sao">Tất cả các sao</PublicLink></p>
  </article></PublicShell>;
}
