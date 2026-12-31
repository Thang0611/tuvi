import {PublicShell} from "../public-shell";
import {GeneralTicket,TicketLookup} from "../ticket-form";

export const metadata={title:"Hỗ trợ · Tử Vi AI"};

export default function SupportPage() {
  return <PublicShell>
    <section className="reading">
      <h1>Hỗ trợ</h1>
      <p>Bạn gửi được phản ánh mà không cần tài khoản. Mỗi phiếu có một mã riêng để xem trạng thái và câu trả lời.</p>
      <GeneralTicket/>
      <TicketLookup/>
    </section>
  </PublicShell>;
}
