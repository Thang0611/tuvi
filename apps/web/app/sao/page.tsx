import { PublicLink, PublicShell } from "../public-shell";
import { Search } from "./search";
import "../tools.css";

export const metadata = {title: "Tra các sao · Tử Vi AI", description: "Nhóm, cách an và độ sáng của từng sao trong Tử Vi."};

export default function Stars() {
  return <PublicShell><article className="tool">
    <h1>Tra các sao</h1>
    <p>Sao là các tên được đặt vào 12 ô (cung) của lá số. Chọn một sao để xem nó thuộc nhóm nào và được đặt vào cung ra sao.
      Gõ tên không cần dấu.</p>
    <p><PublicLink href="/">Lập lá số để xem sao nằm ở cung nào</PublicLink></p>
    <Search />
  </article></PublicShell>;
}
