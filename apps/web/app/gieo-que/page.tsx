import { PublicLink, PublicShell } from "../public-shell";
import { Caster } from "./caster";
import "../tools.css";
import "../que/que.css";

export const metadata = {title: "Gieo quẻ · Tử Vi AI", description: "Gieo quẻ ba đồng xu, xem quẻ chủ và quẻ biến."};

export default function Casting() {
  return <PublicShell><article className="tool">
    <h1>Gieo quẻ</h1>
    <p>Mỗi lần gieo ba đồng xu cho ra một vạch (gọi là hào). Gieo sáu lần, xếp từ dưới lên, được một quẻ.</p>
    <p>Gieo quẻ để tham khảo và giải trí. Mọi việc diễn ra trên máy của bạn, không gửi đi đâu.</p>
    <p className="no-print"><PublicLink href="/que">Tra 64 quẻ</PublicLink></p>
    <Caster />
  </article></PublicShell>;
}
