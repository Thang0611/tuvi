# Biên bản nghiệm thu một mốc

Mốc / FR / nhánh / build / môi trường / ngày / tác giả / người duyệt độc lập

## Mục tiêu của người dùng

Viết một câu mô tả công việc có thể làm được sau thay đổi. Ghi rõ phụ thuộc ngoài, tài khoản thử, dữ liệu tổng hợp và phần chưa mở.

## Đối chiếu

| Ca và FR | Thao tác hoặc sự cố | Mong đợi trên UI | API và dữ liệu trước → sau | Thực tế và tệp bằng chứng | Kết luận |
|---|---|---|---|---|---|
| Luồng chính | | | | | Chưa chạy |
| Dữ liệu sai | | | | | Chưa chạy |
| Gửi lặp hoặc phản hồi chậm | | | | | Chưa chạy |
| Người khác truy cập | | | | | Chưa chạy |
| Dừng phụ thuộc rồi phục hồi | | | | | Chưa chạy |
| Hồi quy mốc trước | | | | | Chưa chạy |

## Kiểm tra trực quan

- [ ] 360, 390, 768 và 1440 px, tiếng Việt có dấu và nội dung dài
- [ ] Bàn phím, phóng chữ, focus, thứ tự đọc, màu và vùng bấm
- [ ] Đang chờ, chưa có dữ liệu, lỗi và đường quay lại không mất dữ liệu đúng
- [ ] Ảnh khác biệt đã được xem và giải thích

## Vận hành

- Lệnh dựng và lệnh kiểm thử đã chạy, điều kiện đo, P95, tỷ lệ lỗi, chi phí nếu có
- Thay đổi DB, quyền, tương thích bản cũ, công việc đang chạy hoặc tiền đã nhận
- Cách phát hiện lỗi, tắt tính năng, khôi phục, kiểm tra sau khôi phục
- Danh sách thiếu sót, mức độ, người xử lý, thời hạn và điều kiện thử lại

## Quyết định

Chờ duyệt. Người duyệt ghi kết luận, số lỗi chặn, phạm vi cho phép, liên kết phê duyệt và cập nhật review.json. Tách quyết định đóng mốc khỏi quyết định phát hành.
