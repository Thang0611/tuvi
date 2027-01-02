import { PublicLink, PublicShell } from "../public-shell";
import { PageHead } from "../page-head";
import { Search } from "./search";
import "../tools.css";

export const metadata = {title: "Tra các sao · Tử Vi AI", description: "Nhóm, cách an và độ sáng của từng sao trong Tử Vi."};

export default function Stars() {
  return <PublicShell><article className="tool">
    <PageHead icon="star" title="Các sao" gives={["Sao nói gì ở từng cung","Đứng đâu thì sáng","Đặt vào lá số bằng cách nào"]}>
      Sao là các tên được đặt vào 12 cung của lá số. Mười bốn chính tinh cho nét chính, các sao còn lại thêm vào. Muốn biết sao nào ở cung
      nào của bạn thì <PublicLink href="/#birth">lập lá số</PublicLink>.</PageHead>
    <Search />
  </article></PublicShell>;
}
