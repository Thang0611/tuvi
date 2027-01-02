import {PageHead} from "../page-head";
import {PublicShell} from "../public-shell";
import {Prices} from "../shop-prices";

export const metadata={title:"Bảng giá · Tử Vi AI"};

export default function PricesPage() {
  return <PublicShell>
    <div className="shop">
      <PageHead icon="coin" title="Bảng giá" gives={["Lá số, bản đồ 12 cung: miễn phí","Năm xem, Bát Tự, mọi công cụ: miễn phí","Trả tiền khi cần bài luận và câu hỏi"]}>
        Đọc miễn phí trước, thấy đúng với mình rồi hãy mở thêm. Trước khi trả, bạn thấy đúng danh sách các phần sẽ mở.</PageHead>
      <Prices/>
    </div>
  </PublicShell>;
}
