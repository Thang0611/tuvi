import { notFound } from "next/navigation";
import { BRANCHES, BRIGHTNESS_NAMES, GROUPS, placement, placementTable, starAt } from "../../../lib/stars";
import { palaceWords, type PalaceId } from "../../../lib/chart-map";
import told from "../../../lib/samples/stars.json";
import { PageHead } from "../../page-head";
import { PublicLink, PublicShell } from "../../public-shell";
import "../../tools.css";
import "../sao.css";

type Words = {title: string; text: string};
type Told = {nature: string | null; with: string[]; palaces: {id: string; name: string; sang?: Words; toi?: Words}[]};
const tones = [["sang", "Khi sáng"], ["toi", "Khi kém sáng"]] as const;
const plainTone = {sang: "Mặt thuận", toi: "Mặt vướng"} as const;

type Props = {params: Promise<{slug: string}>};

export async function generateMetadata({params}: Props) {
  const star = starAt((await params).slug);
  return {title: (star ? "Sao " + star.name : "Không tìm thấy trang") + " · Tử Vi AI"};
}

export default async function StarPage({params}: Props) {
  const star = starAt((await params).slug);
  if (!star) notFound();
  const table = placementTable(star.place);
  const says = (told as Record<string, Told>)[star.slug];
  return <PublicShell><article className="tool">
    <PageHead icon="star" title={"Sao " + star.name}>{says?.nature ? `Nét chính: ${says.nature}.` : `${GROUPS[star.group]}.`}
      {" "}Muốn biết sao này đứng ở cung nào của bạn thì <PublicLink href="/#birth">lập lá số</PublicLink>.</PageHead>
    {says && <section aria-labelledby="o-tung-cung">
      <h2 id="o-tung-cung">Sao {star.name} nói gì ở từng cung</h2>
      <p>{says.with.length > 0 && `${star.name} và ${says.with.join(", ")} nói cùng một ý khi đứng ở một cung. `}Cùng một sao mà sáng và kém sáng thì
        lời khác nhau. Bấm một dòng để đọc. Trong lá số thật, các sao đi cùng còn thêm bớt vào lời này.</p>
      <ul className="sao-palaces">{says.palaces.map(palace => <li key={palace.id}>
        <h3>{palace.name} <span>{palaceWords[palace.id as PalaceId].about}</span></h3>
        {tones.map(([tone, name]) => palace[tone] && <details key={tone}>
          <summary><span data-tone={tone}>{star.brightness && palace.sang && palace.toi ? name : plainTone[tone]}</span>{palace[tone].title}</summary>
          <p>{palace[tone].text}</p></details>)}
      </li>)}</ul>
    </section>}
    <h2>Cách an (cách đặt sao vào cung)</h2>
    {placement(star).map(line => <p key={line}>{line}</p>)}
    {table && <div className="tool-scroll"><table>
      <thead><tr><th scope="col">{table.key}</th><th scope="col">
        {star.place.t === "hoalinh" ? "Cung khởi giờ Tý" : "Sao ở cung"}</th></tr></thead>
      <tbody>{table.rows.map(([from, to]) => <tr key={from}><th scope="row">{from}</th><td>{to}</td></tr>)}</tbody>
    </table></div>}
    <h2>Độ sáng theo cung</h2>
    {star.brightness ? <>
      <p>Từ sáng nhất: Miếu, Vượng, Đắc, Bình, Hãm. Chữ trên là chi của cung trên lá số.</p>
      <ol className="sao-light">{BRANCHES.map((name, index) => <li key={name} data-light={star.brightness?.[index]}>
        <b>{name}</b><span>{BRIGHTNESS_NAMES[star.brightness?.[index] ?? ""]}</span></li>)}</ol>
    </> : <p>Bộ lập chưa có bảng độ sáng cho sao này.</p>}
    <p className="tool-note">Các quy tắc và bảng này chưa được đối chiếu với sách in hay được chuyên gia duyệt.</p>
    <p><PublicLink href="/sao">Tất cả các sao</PublicLink></p>
  </article></PublicShell>;
}
