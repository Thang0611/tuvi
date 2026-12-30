# Lịch Việt Nam 1900–2100 · bản phát triển

`src/domain/lunar.py` quy đổi dương lịch và âm lịch Việt Nam cho mọi ngày từ 31/01/1900 đến 31/12/2100. Phiên bản lịch là `vn-utc7-1900-2100-v1`. `src/domain/calendar.py` đổi dữ liệu người dùng nhập thành ngày, giờ và cảnh báo. Tài liệu này thay cho [bản thử hai năm của S02](calendar-s02.md).

Trạng thái: **đang dùng trong bản phát triển, D03 chưa duyệt**. Ba quy ước ở mục dưới là quy ước làm việc, được ghi vào từng lá số để đổi được về sau.

## Cách tính

- Thuật toán thiên văn của Jean Meeus theo cách trình bày của Hồ Ngọc Đức: tính thời điểm sóc và kinh độ Mặt Trời, lấy ngày dân sự theo múi giờ +7. Tháng 11 là tháng chứa Đông chí. Năm có 13 tháng thì tháng đầu tiên không có trung khí là tháng nhuận.
- Mã viết lại bằng Python thuần, không dùng thư viện ngoài, không cần mạng.
- Số thứ tự tuần trăng được dò lại quanh giá trị ước lượng. Cách ước lượng một bước của thuật toán gốc lệch một tuần trăng ở vài ranh giới, ví dụ 07/05/2054.
- Can Chi năm, tháng, ngày, giờ tính bằng công thức số học từ năm âm, tháng âm, số ngày Julius và Can ngày.

## Quy ước làm việc, chờ D03

| Mục | Quy ước đang dùng | Ghi trong lá số | Lựa chọn khác cần chủ dự án cân nhắc |
|---|---|---|---|
| Múi giờ | +7 cho cả giai đoạn 1900–2100 | `birth.conventions.zone = "UTC+7"` | Trước 1968, lịch in ở miền Bắc và miền Nam từng dùng múi giờ khác, có thể lệch một ngày hoặc một tháng nhuận |
| Giờ Tý muộn, 23:00–23:59 | An sao theo ngày âm hôm sau, kể cả khi sang tháng hoặc năm mới | `late_ty = "next_day"`, kèm ghi chú trong `birth.notes` | Giữ ngày hiện tại |
| Sinh tháng nhuận | An theo số của tháng nhuận đó | `leap_month = "same_month"`, kèm ghi chú | Nửa đầu tính tháng trước, nửa sau tính tháng sau |
| Chưa biết giờ | Chỉ đổi ngày, không lập lá số | `can_create = false` | Lập theo từng giờ để đối chiếu |

Ngày người dùng nhập luôn được trả lại nguyên vẹn trong `birth.solar` và `birth.lunar`. Ngày dùng để an sao nằm ở `basis`.

## Đối chiếu

| Nguồn | Phạm vi | Kết quả | Nơi lưu |
|---|---|---|---|
| Bảng tháng đủ, thiếu của lịch Việt Nam năm 2000 và 2023, đã đối chiếu USNO ở S02 | 738 ngày, cả hai chiều | Khớp | `tests/unit/test_calendar.py::test_months` |
| Ngày Tết của 62 năm và tháng nhuận của 21 năm, gồm các điểm lịch Việt Nam khác lịch Trung Quốc: Tết 1968, 1985, 2007; năm 1984 không nhuận, 1985 nhuận tháng 2, 1987 nhuận tháng 7 | Theo năm | Khớp | `tests/unit/test_lunar.py` |
| Khứ hồi dương sang âm sang dương | 73.384 ngày | 0 lỗi | `tests/unit/test_lunar.py` |
| Thư viện lunar-vn 1.4.0 ở múi giờ +7, do phiên đánh giá thư viện chạy độc lập ngày 30/12/2026 | 73.384 ngày | 0 khác biệt | `docs/tuvi/evidence/lib-eval-2026-12-30/`, ngoài Git |
| Lịch dựng từ PyEphem, cùng phiên | 1900–2100 | Lệch 3 tháng có sóc cách nửa đêm dưới 90 giây: 06/1944, 12/2072, 11/2077 | `cal_referee.out` trong thư mục trên |

Ba tháng lệch với PyEphem nằm trong sai số của công thức Meeus. Chúng cần được chốt bằng lịch in chính thức trước khi phát hành.

## Giới hạn

- Âm lịch tháng 12 năm 2100 chỉ có ngày 1 nằm trong miền hỗ trợ. Các ngày sau rơi vào tháng 1/2101 và trả `UNSUPPORTED_DATE`.
- Chưa có chuyên gia lịch duyệt. QA-01 vẫn 0/200 mẫu do chuyên gia đối chiếu.
- Khi sửa thuật toán hoặc quy ước, tăng `CALENDAR_VERSION`. Lá số đã lưu giữ phiên bản lúc lập.
