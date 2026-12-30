# Lịch Việt Nam thử nghiệm S02

> Đã được thay bằng [lịch 1900–2100](calendar.md) từ ngày 30/12/2026. Giữ lại làm hồ sơ đối chiếu của S02.

FR-04, FR-05, FR-06 và FR-09 dùng `src.domain.calendar.preview_fields` cho bản xem trước local/test. Phiên bản `vn-fixture-2000-2023-v1` chỉ gồm **hai năm âm rời nhau**. Quy tắc `pending-d03` luôn trả `can_create=false`. Chưa có ngày hiệu lực cho sử dụng chính thức.

| Năm âm | Ngày dương đầu và cuối, tính cả hai | Số ngày | Nhuận |
| --- | --- | ---: | --- |
| 2000 | 05/02/2000 đến 23/01/2001 | 354 | Không |
| 2023 | 22/01/2023 đến 09/02/2024 | 384 | Tháng 2 từ 22/03/2023 đến 19/04/2023 |

## Đối chiếu

1. Lấy [pha Mặt Trăng USNO](https://aa.usno.navy.mil/api/moon/phases/year?year=2000) phiên bản API 4.0.1 với tham số `year` lần lượt bằng 2000, 2001, 2023, 2024. Chọn `New Moon`, cộng 7 giờ vào thời điểm UT trước khi lấy ngày dân sự. Mỗi tháng bắt đầu vào ngày này và kết thúc ngay trước ngày sóc tiếp theo.
2. Đọc ngày Tết, tên tháng, cờ nhuận và độ dài tháng từ bảng lịch Việt Nam [năm 2000](https://hieuban.com/lich-am/2000) và [năm 2023](https://hieuban.com/lich-am/2023). USNO chỉ cho thời điểm sóc. Việc đánh số tháng và gắn nhãn nhuận dựa vào bảng Việt Nam.
3. Đã đối chiếu 25/25 ngày đầu tháng và độ dài tháng, không có chênh lệch. Trong `tests/unit/test_calendar.py`, từ ngày Tết và chuỗi tháng đủ/thiếu của bảng Việt Nam, duyệt từng ngày và so sánh năm, tháng, ngày, cờ nhuận và ngày dương cả hai chiều. Dữ liệu kiểm thử tách khỏi bảng ngày sóc trong mã. Không cần mạng lúc chạy.
4. Nếu có sai lệch, dừng sử dụng miền liên quan và trình duyệt lại trước khi tăng phiên bản. Không ngoại suy năm, tháng hoặc múi giờ. D03 vẫn cần xác nhận nguồn, quyền sử dụng, miền hỗ trợ và quy ước giờ. QA-01 có **0/200** mẫu lá số đối chiếu độc lập với chuyên gia.

## Giờ địa phương và dữ liệu

Chỉ nhận `Asia/Ho_Chi_Minh`. Các khung hai giờ bắt đầu từ Sửu lúc 01:00 đến Hợi lúc 21:00–22:59. Tý sớm 00:00–00:59 và Tý muộn 23:00–23:59 đều trả `RULE_PENDING`, kể cả khi chọn khung trực tiếp hoặc giờ ước lượng. Chưa áp dụng đổi ngày. Khi chưa biết giờ, giữ địa chi rỗng và cảnh báo. Giờ ước lượng giữ nhãn riêng.

API chịu trách nhiệm lưu đầu vào gốc cùng kết quả quy đổi và phiên bản. Biệt danh, bối cảnh và năm xem không chi phối ngày quy đổi. S02 chưa tính sao, cung, Thân hoặc vận.
