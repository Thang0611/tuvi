import Link from "next/link";
import { Brand } from "./symbols";

export default function NotFound() {
  return <main className="center"><section className="message">
    <Brand /><p className="eyebrow">Lỗi 404</p>
    <h1>Không tìm thấy trang</h1>
    <p>Hãy kiểm tra đường dẫn hoặc quay lại trang trạng thái.</p>
    <Link className="primary" href="/internal/status">Về trang trạng thái</Link>
  </section></main>;
}
