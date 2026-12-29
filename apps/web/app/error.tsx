"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return <main className="center"><section className="message" role="alert">
    <h1>Không thể hiển thị trang</h1>
    <p>Đã xảy ra lỗi khi tải giao diện. Vui lòng thử lại.</p>
    <button className="primary" onClick={reset}>Thử lại</button>
  </section></main>;
}
