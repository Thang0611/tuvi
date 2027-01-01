import { notFound } from "next/navigation";
import { DISCLAIMER, hexagramAt, hexagramText } from "../../../lib/que";
import { QUE_TEXT } from "../../../lib/que-text";
import { PublicLink, PublicShell } from "../../public-shell";
import { Figure } from "../figure";
import { Share } from "../share";
import "../../tools.css";
import "../que.css";

type Props = {params: Promise<{so: string}>};

export async function generateMetadata({params}: Props) {
  const item = hexagramAt((await params).so);
  return {title: (item ? `Quẻ ${item.number}: ${item.name}` : "Không tìm thấy trang") + " · Tử Vi AI"};
}

export default async function HexagramPage({params}: Props) {
  const item = hexagramAt((await params).so);
  const text = item && QUE_TEXT[item.number - 1];
  if (!item || !text) notFound();
  return <PublicShell><article className="tool">
    <h1>Quẻ {item.number}: {item.name}</h1>
    <p>Chữ Hán: <span lang="zh-Hant">{text.han}</span></p>
    <Figure lines={item.lines} label={"Quẻ " + item.name} />
    <p>Ngoại quái (ba vạch trên): {item.upper.name}, là {item.upper.thing}.<br />
      Nội quái (ba vạch dưới): {item.lower.name}, là {item.lower.thing}.</p>
    <h2>Ý chính</h2>
    <p>{text.idea}</p>
    <h2>Lời Thoán (nguyên văn chữ Hán)</h2>
    <p className="que-han" lang="zh-Hant">{text.judgment}</p>
    <p className="tool-note">{DISCLAIMER} Nội dung chưa được người am hiểu Kinh Dịch duyệt.</p>
    <Share text={hexagramText(item, text)} />
    <nav className="que-actions no-print" aria-label="Quẻ khác">
      {item.number > 1 && <PublicLink href={`/que/${item.number - 1}`}>Quẻ trước</PublicLink>}
      <PublicLink href="/que">Tất cả 64 quẻ</PublicLink>
      {item.number < 64 && <PublicLink href={`/que/${item.number + 1}`}>Quẻ sau</PublicLink>}
    </nav>
  </article></PublicShell>;
}
