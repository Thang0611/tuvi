# Các quyết định cần có trước khi mở tính năng

Trạng thái khởi tạo của các quyết định bên dưới là CHỜ DUYỆT. Chủ quyết định là vai trò đề xuất. Có thể phát triển phần độc lập khi chờ kết quả.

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
