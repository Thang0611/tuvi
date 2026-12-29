import { PublicLink, PublicShell } from "./public-shell";
import { Icon, Sky } from "./symbols";

export const metadata = {title:"Khám phá lá số · Tử Vi AI"};

export default function Home() {
  return <PublicShell>
    <div className="intro">
      <div>
        <p className="eyebrow">Nhập môn tử vi</p>
        <h1>Khám phá 12 cung<br /> trên lá số</h1>
        <p>Xem miễn phí một lá số minh họa để làm quen với tên từng cung và các sao trong cung. Bạn không cần nhập ngày sinh.</p>
        <PublicLink className="primary" href="/mau">Xem lá số mẫu <Icon name="arrow" /></PublicLink>
        <p className="caveat">Nội dung chỉ để tham khảo. Lá số mẫu không dự đoán tương lai của bạn.</p>
      </div>
      <div className="arch"><Sky /></div>
    </div>
  </PublicShell>;
}
