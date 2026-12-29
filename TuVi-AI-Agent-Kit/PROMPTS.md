# Prompt theo từng nhiệm vụ

Mỗi đoạn dùng riêng ở phiên chính. Đổi mã FR hoặc đường dẫn theo nhánh đang làm.

## Chia sprint

Dùng tuvi-planner đối chiếu docs/tuvi/requirements.md với mã nguồn hiện tại. Tìm các P0 chưa có kiểm thử. Trả 3 việc có thể làm trước, phụ thuộc, tên agent và cách nghiệm thu. Không sửa tệp.

## Bộ tính

Dùng tuvi-engine cho FR-04, FR-05 và FR-09. Đọc quy tắc đã duyệt và viết test đổi lịch hai chiều, giờ Tý, tháng nhuận. Khi thiếu đáp án, đánh dấu chờ chuyên gia, ghi dữ liệu cần bổ sung. Không để test bỏ qua được tính là đạt.

## API

Dùng tuvi-api cho POST /v1/charts/preview. Chốt schema, quy ước giờ, lỗi 422, thử ngày 31/04 và múi giờ chưa hỗ trợ. Giữ thông tin cá nhân ngoài URL và log. Kiểm tra khi dịch vụ AI đang tắt.

## Màn hình

Dùng tuvi-web cho FR-13 đến FR-16. Dùng bản chụp giả lập có nhãn. Vẽ lưới, chuyển cung, chú giải, danh sách di động và xuất ảnh có thể che tên. Kiểm tra 360 px, ghi trường hợp chưa thử.

## RAG

Dùng tuvi-rag cho FR-25 đến FR-32. Tạo mô hình giả và ba trường hợp có đủ nguồn, thiếu nguồn và nguồn mâu thuẫn. Nếu cung Quan Lộc không có chính tinh, bài gắn một chính tinh tọa thủ tại đó phải bị chặn. Không gọi API thật.

## Thanh toán

Dùng tuvi-billing cho FR-58 đến FR-60. Dùng cổng giả lập để thử gửi cùng giao dịch 10 lần, sai số tiền, giao dịch thứ hai và quay lại từ trang trả tiền trước webhook. Chứng minh không cấp trùng quyền.

## PDF

Dùng tuvi-reports cho FR-65 đến FR-69. Ngắt worker ở chương 4, chạy lại và cho email giả lập thất bại. Kiểm tra không tạo lại chương cũ, không phát sinh giao dịch mới và tệp tiếng Việt tải lại được với đúng chủ.

## Nghiệm thu

Dùng tuvi-review đối chiếu diff, báo cáo chạy test và tiêu chí FR được giao. Xếp lỗi theo mức tác động, trích tệp, vị trí và bằng chứng. Nêu những phần chưa kiểm tra. Không sửa tệp, không chỉ dựa vào câu trả lời của agent triển khai.
