import { PublicLink, PublicShell } from "./public-shell";

export const metadata = {title:"Không tìm thấy trang · Tử Vi AI"};

export default function NotFound() {
  return <PublicShell><div className="reading">
    <p className="eyebrow">Lỗi 404</p>
    <h1>Không tìm thấy trang</h1>
    <p>Hãy kiểm tra đường dẫn hoặc quay lại trang chủ.</p>
    <PublicLink className="primary" href="/">Về trang chủ</PublicLink>
  </div></PublicShell>;
}
