# Tử Vi AI · Quy trình hoàn thiện từng chức năng

Gói bổ sung cho kho mã. Bản 1.1 ngày 28/12/2026. Có thể đọc độc lập và dùng với Codex, Claude Code hoặc nhóm phát triển thông thường. Gói này chứa kế hoạch, phiếu giao việc và công cụ kiểm tra hồ sơ. Ứng dụng và cấu hình agent được quản lý riêng.

## Bắt đầu trong 10 phút

1. Giải nén, mở thư mục chứa tệp này. Nếu ghép với kho sẵn có, so sánh và hợp nhất `docs/tuvi/` và `tools/tuvi_gate.py` trên nhánh riêng. Giữ hướng dẫn hiện hữu và ma trận đã duyệt. Đừng ghi đè README của kho.
2. Đọc mục 02–06 trong `docs/tuvi/architecture.md`, phiếu `docs/tuvi/flows/S00.md` và nhật ký `docs/tuvi/decisions.md`. Mục 20 là ví dụ triển khai S02 từ đầu đến cuối, mục 43 mô tả hai màn hình mẫu.
3. Chạy các lệnh sau tại thư mục gốc với Python 3.10 trở lên. Trên Windows có thể dùng `py -3` thay cho `python3`. Chương trình dùng thư viện chuẩn, hoạt động ngoại tuyến.

```sh
python3 tools/tuvi_gate.py status
python3 tools/tuvi_gate.py init S00
python3 tools/tuvi_gate.py check S00
```

Kết quả đầu tiên phải là 0/21. Lệnh cuối trả về 1 khi hồ sơ mới tạo còn trống. Đây là trạng thái chờ nghiệm thu. Chỉ chạy init một lần cho mỗi mốc. Chạy lại sẽ từ chối ghi đè. Khi đủ hồ sơ, check trả về 0. Mã 2 báo lỗi tham số, dữ liệu hoặc tệp. Lệnh status dùng để xem tiến độ, dùng check khi cần chặn quy trình tích hợp.

## Lệnh mở đầu cho phiên phát triển

> Đọc hướng dẫn hiện có trong kho, docs/tuvi/architecture.md, decisions.md và flows/S00.md. Chỉ làm S00. Trước khi sửa hãy rà hiện trạng, nêu phạm vi và tiêu chí nghiệm thu, rồi triển khai trong môi trường thử. Dựng trang trạng thái nội bộ đủ bốn kích thước, phiên bản build, API sống và sẵn sàng, DB migration, hàng đợi, worker và kiểm thử sự cố. Cung cấp cách dựng lại từ kho sạch, log đã lọc, ảnh và kết quả từng lệnh. Không dùng khóa thật, không mở trang nội bộ công khai, không phát hành production. Không tự duyệt hoặc nhận đã thử phần chưa chạy. Khi có lỗi, sửa rồi thử lại trước khi bàn giao.

Mỗi phiếu sau có lệnh riêng ở cuối. Nếu không có agent chuyên trách, một phiên làm lần lượt theo vai trò và chuyển bản tích hợp cho một người khác kiểm tra. Không để nhiều phiên tự sửa cùng hợp đồng. Ghi mốc, tên nhánh, bản chạy và chủ tệp trong phiếu duyệt.

## Vòng làm việc

1. Chọn mốc đầu tiên chưa đạt. Xem `plan.json` để biết mốc trước và vai trò. Ghi rõ FR, đầu vào, lỗi, mức đo, giới hạn, quyết định còn thiếu.
2. Duyệt giao diện ở trạng thái có dữ liệu, rỗng, lỗi, chờ và sau khi sửa. Chốt API, ràng buộc dữ liệu, quyền, thời hạn và tình huống gửi lại.
3. Thêm kiểm thử làm lộ lỗi trước. Triển khai UI và backend theo hợp đồng. Nối qua proxy với DB và worker môi trường thử. Ghi rõ phần nào mô phỏng tại biên đối tác.
4. Chạy thử luồng thật từ màn hình. Kiểm chứng dữ liệu trước và sau, kể cả thao tác không hợp lệ. Thử mất mạng, tải lại, hai tài khoản, lặp sự kiện và dừng tác vụ khi phù hợp. Lưu bằng chứng cùng bản chạy.
5. Dùng `docs/tuvi/review-template.md` để người khác kiểm tra độc lập. Sửa lỗi, chạy lại phần liên quan. Khi đổi bản chạy, giữ lịch sử riêng và cập nhật bằng chứng. Không thay ảnh chuẩn chỉ để kiểm thử qua.
6. Chạy check cho mốc hiện tại. Công cụ kiểm tra tất cả các mốc trước theo thứ tự. Chỉ sau khi đóng mốc mới bắt đầu mốc kế. Mở cho khách hàng còn phụ thuộc phê duyệt phát hành, kiểm thử dịch vụ ngoài và phương án khôi phục.

## Ghi hồ sơ trong docs/tuvi/evidence/Sxx/

- Đặt các tệp bên trong thư mục của mốc. Dùng dữ liệu tổng hợp. Loại bỏ bí mật, ngày sinh thật, cookie, mã đăng nhập, URL truy cập riêng và dữ liệu thanh toán. Lưu hồ sơ trong kho hạn chế truy cập. Khi chạy CI, tải thư mục bằng chứng đã duyệt vào đúng vị trí trước khi chạy check.
- Trong `review.json`, điền build bằng mã commit hoặc mã ảnh triển khai bất biến, author và reviewer bằng định danh khác nhau. Để decision ở PENDING tới khi có duyệt độc lập. Khi đủ điều kiện, người duyệt ghi APPROVED và xác nhận blocking_issues bằng số 0.
- Mỗi mục checks cần status bằng PASS, build trùng cấp trên, note mô tả kết quả thực tế và evidence là đường dẫn tương đối như `ui/390.png` hoặc `tests/api.md`. Dùng ảnh PNG với chiều rộng đúng 360, 390, 768, 1440 pixel, đặt tỉ lệ chụp 1 pixel ảnh cho mỗi pixel CSS. Lưu ảnh các trạng thái còn lại cùng báo cáo.
- Các mục api, data, permissions, failure_recovery, e2e, performance, rollback, review và từng FR phải có bằng chứng. Nhiều mục có thể trỏ cùng một báo cáo, ghi rõ tên ca hoặc mục liên quan trong note. Mỗi nhóm đều bắt buộc. Nếu một ca con không áp dụng, ghi lý do và người xác nhận, vẫn kiểm tra các ca bắt buộc còn lại của nhóm.
- Khi thay đổi ảnh hưởng một mốc đã duyệt, mở lại mốc đó bằng quyết định PENDING. Duyệt lại các mốc bị ảnh hưởng. Mỗi mốc có thể thuộc một build khác nhau. Chạy hồi quy tổng thể trên ứng viên phát hành cuối cùng.

Công cụ xác minh ma trận, trình tự, khai báo, sự tồn tại của tệp và phần đầu ảnh. Công cụ không chạy test ứng dụng, xác thực chữ ký người duyệt hoặc đánh giá chất lượng hình ảnh. Dùng phê duyệt của kho mã và quyền truy cập thực tế để xác nhận người duyệt.
