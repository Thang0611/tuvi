import { PublicLink, PublicShell } from "../public-shell";
import { Search } from "./search";
import "../tools.css";
import "./que.css";

export const metadata = {title: "Tra 64 quẻ · Tử Vi AI", description: "Tìm quẻ Dịch theo tên, số hoặc hình quẻ."};

export default function Hexagrams() {
  return <PublicShell><article className="tool">
    <h1>Tra 64 quẻ</h1>
    <p>Gõ tên hoặc số quẻ, không cần dấu. Bạn cũng có thể chọn hình ba vạch ở trên và ở dưới.</p>
    <p><PublicLink href="/gieo-que">Gieo một quẻ</PublicLink></p>
    <Search />
  </article></PublicShell>;
}
