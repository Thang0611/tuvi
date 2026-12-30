# Đối chứng chuyên môn

golden/inputs.json và ai/inputs.json chỉ là đầu vào tổng hợp để biên tập. Chưa có đáp án, quyền sử dụng nguồn hoặc điểm thật. Không dùng làm kết quả nghiệm thu.

Tệp benchmark là mảng JSON. Mỗi dòng dữ liệu gồm id, input, version và source trỏ tới nguồn độc lập có quyền sử dụng. Không đưa dữ liệu người thật vào Git. Ghi phiên bản luật và mô hình trong biên bản. Tệp benchmark ghi tên chuyên gia hoặc nguồn chuẩn do chủ dự án chỉ định, theo D04 ở S03 hoặc D06 ở S07. Từ 30/12/2026 không cần chữ ký điện tử.

- S03 cần ít nhất 200 đầu vào khác nhau, expert, tags, expected và actual. Hai đối tượng kết quả có calendar và palaces chứa 12 cung, cùng toàn bộ trường bắt buộc đã chốt theo D04. Chuyên gia ghi expected trước khi chạy engine, kiểm đủ tổ hợp, Cục và ranh vận. Gắn nhãn hour, sex, cuc, midnight, tet, leap, period theo ca đã xác nhận. So khớp toàn bộ cấu trúc. S02 lưu kiểm lịch độc lập tại QA-01.
- S07 cần group thuộc grounded, missing, noise, answer, rubric, critical kiểu boolean và grades là đối tượng có hai định danh giám khảo khác nhau với điểm nguyên 1–5. Giữ cả điểm thành phần trong rubric. Đối chiếu căn cứ và quyền thủ công. Tối thiểu 100/30/30, không lỗi nghiêm trọng và ít nhất 90% cùng đạt 4 trở lên.

Kiểm tự động chỉ xét cấu trúc, độ phủ khai báo và kết quả so sánh. Người ghi tên trong tệp chịu trách nhiệm cho nguồn và tính đúng của nhãn.
