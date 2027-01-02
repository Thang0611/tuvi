import { PublicLink, PublicShell } from "../public-shell";
import { PageHead } from "../page-head";
import { Caster } from "./caster";
import "../tools.css";
import "../que/que.css";

export const metadata = {title: "Gieo quẻ · Tử Vi AI", description: "Gieo quẻ ba đồng xu, xem quẻ chủ và quẻ biến."};

export default function Casting() {
  return <PublicShell><article className="tool">
    <PageHead icon="coin" title="Gieo quẻ">Mỗi lần gieo ba đồng xu cho ra một vạch, gọi là hào. Sáu hào xếp từ dưới lên thành một quẻ. Mọi việc diễn ra
      trên máy của bạn, không gửi đi đâu. Đã có quẻ thì <PublicLink href="/que">tra 64 quẻ</PublicLink>.</PageHead>
    <Caster />
  </article></PublicShell>;
}
