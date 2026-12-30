# Các quyết định cần có trước khi mở tính năng

Ngày 29/12/2026, nguyenhuuthang duyệt thủ công D01 và D02 trong phiên làm việc và miễn chữ ký điện tử cho hai quyết định này. Ngày 30/12/2026, chủ dự án chọn trường phái cho D04 trong phiên làm việc. Các phần còn lại chờ duyệt. Hồ sơ thủ công lưu riêng ngoài Git. Công cụ nghiệm thu vẫn yêu cầu hồ sơ có chữ ký và người duyệt độc lập.

- **D01 · Đã duyệt cho local/test** tại db6bb62. Theo [hướng dẫn vận hành](../../ops/local.md), dùng Python 3.14, FastAPI, Celery, Node 24, Next.js 16, PostgreSQL 17, Redis 7.4 và Nginx mTLS với Docker Compose. Chỉ dùng dữ liệu tổng hợp, bí mật riêng từng project ngoài Git, chi phí dịch vụ ngoài bằng 0. Bỏ qua staging. Khi có lỗi, dừng nhận lưu lượng, quay về ảnh tương thích và kiểm tra phục hồi trong DB cách ly.
- **D02 · Đã duyệt cho bản thử** tại c183442. Thương hiệu Tử Vi AI, phong cách Á Đông tối giản, màu #075C57, #EBCD91, #FAF8F3, Be Vietnam Pro và Noto Serif có phông dự phòng cục bộ, SVG tự vẽ và mẫu tổng hợp. Giới hạn này bảo đảm có thể thử giao diện mà không dùng hồ sơ thật. Chưa công bố mẫu hoặc điều khoản chính thức. Khi cần, thu hồi mẫu và quay về phiên bản giao diện trước.
- **D04 · Đã chọn trường phái, chưa duyệt bảng luật** ngày 30/12/2026, sau đánh giá tiếp quản. Câu hỏi là dùng riêng Khâm Thiên Tứ Hóa, dùng riêng Tam Hợp phổ biến như FR-12 mô tả, hay kết hợp. Chủ dự án chọn phương án kết hợp. Lá số được an sao đầy đủ theo Tam Hợp truyền thống Việt Nam. Lớp Tứ Hóa – Phi Tinh và Khâm Thiên Tứ Hóa được tính thêm trên cùng lá số để luận giải chuyên sâu. Lớp này không thay thế, không sửa vị trí sao của lớp nền. Quyết định này mới chốt một trong bốn đầu ra của D04. Bảng luật, phiên bản luật và nguồn đối chứng độc lập còn thiếu, nên lá số thật vẫn bị chặn phát hành. Mỗi lớp phải có `rules_version` riêng và bộ lá số chuẩn riêng trước khi mở. Các điểm các phái khác nhau, như cách an Tứ Hóa theo từng Can, vòng Tràng Sinh và sao lưu, phải được ghi thành lựa chọn có tên trong bảng luật thay vì viết cứng. D03 về lịch vẫn chờ và là điều kiện trước của bộ lập lá số. Khi cần dừng, tắt lớp Tứ Hóa bằng công tắc riêng và giữ lớp nền.

| Mã | Muộn nhất | Chủ quyết định | Đầu ra cần lưu | Xử lý khi còn thiếu |
|---|---|---|---|---|
| D01 | S00 | Kỹ thuật | Phiên bản chạy, môi trường, cách quản lý khóa, ngân sách hạ tầng, phục hồi | Dùng local và dữ liệu tổng hợp |
| D02 | S01 | Sản phẩm và thiết kế | Thương hiệu, chữ, màu, nguồn ảnh, mẫu lá số được phép dùng | Chỉ hiển thị mẫu đã duyệt trong nội bộ |
| D03 | S02 | Chuyên gia lịch | Miền năm, lịch Việt Nam, giờ Tý, nhuận, giờ chưa rõ, thư viện và quyền sử dụng | Từ chối dữ liệu ngoài miền đã kiểm chứng |
| D04 | S03 | Chuyên gia Tử Vi | Trường phái, bảng luật, phiên bản, nguồn đối chứng độc lập | Chặn phát hành lá số thật |
| D05 | S05 | Phụ trách dữ liệu | Mục đích, đối tượng, thời hạn lưu, xóa, quyền hỗ trợ, bản sao lưu | Chưa mở lưu hồ sơ khách |
| D06 | S07 | Biên tập và kỹ thuật | Quyền khai thác sách, nguồn duyệt, nhà cung cấp AI, dữ liệu gửi ra, trần chi phí | Chỉ dùng nội dung mẫu có quyền |
| D07 | S08 | Chủ sản phẩm | Phạm vi từng gói, thời hạn, lượt chat, chính sách lỗi, cam kết hỗ trợ | Chỉ cấp quyền thử nội bộ |
| D08 | S09 | Vận hành và tài chính | Cổng, báo giá, xác minh, đối soát, hoàn, thử tích hợp, quy trình xử lý tiền lệch | Giữ thanh toán thật ở trạng thái tắt |
| D09 | S10 | Vận hành | Thời gian giao, thời hạn tệp, thu hồi, gửi lại và kênh báo lỗi | Không niêm yết PDF |
| D10 | S11–S20 | Chủ từng mô-đun | Quyền chia sẻ, xu, hệ lịch, luật theo từng môn và ca đối chứng riêng | Chỉ mở sản phẩm đủ điều kiện |

## Mẫu quyết định

- Mã, trạng thái, ngày, người đề xuất, người duyệt và mốc áp dụng
- Câu hỏi cần giải quyết, lựa chọn đã cân nhắc và căn cứ
- Phương án đã chọn, phần nằm ngoài phạm vi, lý do
- Tệp nguồn, bằng chứng, ca kiểm thử, phiên bản luật và dữ liệu cũ chịu ảnh hưởng
- Cách dừng, khôi phục, điều kiện đánh giá lại
