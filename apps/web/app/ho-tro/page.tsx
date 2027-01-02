import {PageHead} from "../page-head";
import {PublicLink,PublicShell} from "../public-shell";
import "../shop.css";
import {GeneralTicket,TicketLookup} from "../ticket-form";

export const metadata={title:"Hỗ trợ · Tử Vi AI"};

export default function SupportPage() {
  return <PublicShell>
    <section className="shop">
      <PageHead icon="chat" title="Hỗ trợ" gives={["Không cần tài khoản","Mỗi phiếu có mã riêng để theo dõi","Lời nhắn được mã hóa"]}>
        Gặp lỗi, có điều khó hiểu, hay cần giúp về một khoản tiền? Viết cho chúng tôi ở đây. Muốn tự tìm trước thì
        xem <PublicLink href="/huong-dan">Cách dùng</PublicLink>.</PageHead>
      <div className="help-pair"><GeneralTicket/><TicketLookup/></div>
    </section>
  </PublicShell>;
}
