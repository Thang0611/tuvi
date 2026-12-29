# D01 · Phương án local chờ duyệt

Dùng monorepo theo mục 06 của architecture.md. Chọn Python 3.14.7 và Node 24.19.0 theo máy phát triển, Docker Compose cho PostgreSQL 17 và Redis 7.4. Dự kiến Next.js 16, FastAPI và Celery 5. Kiểm tương thích trong S00, khóa phụ thuộc chuyển tiếp, digest ảnh và lưu kết quả dựng sạch trước khi duyệt D01. CI tiền kiểm cần Python 3.11 trở lên, Pillow theo requirements.txt và OpenSSH có hỗ trợ ký.

Ngân sách local cho dịch vụ bên ngoài bằng 0. Chỉ dữ liệu tổng hợp. Mở proxy trên loopback, chỉ tài khoản nội bộ xem trạng thái. Tách DB và khóa giữa local, test và staging. Bí mật ở kho khóa của môi trường, không ghi vào ảnh build, nhật ký, CI của pull request hoặc Git. Mỗi dịch vụ có tài khoản riêng. Chưa bật gọi AI, gửi thư, thu tiền hay deploy.

Diễn tập S00 từ kho sạch. Kiểm tra live, ready và schema. Dừng Redis, xác nhận API chính vẫn phục vụ. Dừng PostgreSQL, xác nhận ready trả 503 và live không phụ thuộc DB. Khôi phục từng dịch vụ, thử lại việc nền, kiểm log đã lọc. Lưu thời điểm, build, trạng thái và ảnh. Đo phục hồi bản sao trong DB cách ly, kiểm số bản ghi, quay lại build trước tương thích schema. Dừng nếu thất bại. NF-04 đo theo tháng, ghi rõ thời gian quan sát thực và phần chưa đo. HLD trang 24 đặt mục tiêu RPO 15 phút và RTO 4 giờ.

D01 còn cần người chịu trách nhiệm xác nhận phiên bản thực đo, môi trường staging, chi phí, bằng chứng phục hồi và ký lựa chọn. Chưa phê duyệt cấu hình production.
