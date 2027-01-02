import { PublicLink, PublicShell } from "../public-shell";
import { PageHead } from "../page-head";
import { Search } from "./search";
import "../tools.css";
import "./que.css";

export const metadata = {title: "Tra 64 quẻ · Tử Vi AI", description: "Tìm quẻ Dịch theo tên, số hoặc hình quẻ."};

export default function Hexagrams() {
  return <PublicShell><article className="tool">
    <PageHead icon="hexagram" title="64 quẻ">Mỗi quẻ là sáu vạch xếp từ dưới lên: ba vạch dưới là nội quái, ba vạch trên là ngoại quái. Gõ tên
      hoặc số, hay chọn hình. Chưa có quẻ thì <PublicLink href="/gieo-que">gieo một quẻ</PublicLink>.</PageHead>
    <Search />
  </article></PublicShell>;
}
