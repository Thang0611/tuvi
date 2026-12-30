# Tử Vi AI · Kế hoạch viết code và prompt thực hành

Dùng ở thư mục gốc dự án. Mỗi phiên chỉ giao một mốc hoặc một phần của mốc. Với việc nhỏ, một phiên xử lý tuần tự theo vai trò. Khi hợp đồng đã ổn định, có thể giao song song các tệp độc lập. Phiên chính giữ quyền tích hợp. Xem [sổ bàn giao](handoff.md), [quyết định](decisions.md) và [cách nghiệm thu](../../README.md).

## Bắt đầu từ kho chưa có commit

1. Kiểm kê bằng `git status --short`, kiểm tra tệp bị bỏ qua, khóa, dữ liệu cá nhân và quyền lưu tài liệu. Chọn tệp rõ ràng trước khi tạo commit nền. Không đẩy kho ra ngoài. Bảo đảm Git có danh tính đúng của người thực hiện.
2. Chạy `python3 tools/ci.py` và `python3 tools/tuvi_gate.py status`. Bộ tiền kiểm chỉ đánh giá công cụ. Dùng Python, Git và thư mục tạm ghi được.
3. Tạo nhánh riêng cho S00 sau khi có commit nền. Đọc [D01 local](../../ops/local.md). Chốt phiên bản qua thử tương thích, chi phí dịch vụ ngoài bằng 0. Ghi chủ tệp và các điểm cần duyệt trước khi sửa mã.
4. Khi bắt đầu mốc, tạo `tests/stages/Sxx` cho bộ thử tích hợp của mốc. Dùng dữ liệu giả. Từ 30/12/2026 không còn hồ sơ `review.json` hay chữ ký; quyết định do chủ dự án đưa ra và ghi tại decisions.md.

## S00 chia thành sáu phiên

Dán từng đoạn sau vào Codex theo thứ tự. Đọc kết quả và xử lý lỗi trước phiên kế tiếp. Nếu phiên mới mất ngữ cảnh, dùng prompt tiếp tục ở cuối tài liệu.

### S00.1 · Kiểm kê và hợp đồng

```text
Chỉ lập kế hoạch S00, chưa sửa tệp. Đọc AGENTS.md, README.md, ops/local.md, docs/tuvi/flows/S00.md và mục 02–06 của architecture.md. Kiểm tra Git, công cụ, cổng local và quyền chạy Docker. Đề xuất danh sách tệp cho từng vai trò, hợp đồng HTTP live/ready gồm cả 503, cách giám sát worker nội bộ, xác thực trang trạng thái, ma trận lỗi và tiêu chí D01. Tách việc làm được ngay khỏi việc cần người duyệt.
```

### S00.2 · Dựng nền

```text
Thực hiện phần nền S00 theo kế hoạch đã chốt. Đọc lại sổ bàn giao. Kiểm tra commit nền và nêu cách xử lý nếu chưa có. Ghi chủ tệp, hợp đồng và cấu trúc theo mục 06. Tạo cấu hình local, .env.example không chứa bí mật, khóa phiên bản, Compose với PostgreSQL và Redis, tài khoản dịch vụ riêng và migration đầu. Kiểm tra khởi động, nâng schema, khởi động lại giữ dữ liệu giả. Ghi lệnh dựng sạch, dừng và khôi phục. Chưa làm S01.
```

### S00.3 · API và dữ liệu

```text
Chỉ làm API S00. Viết test tích hợp trước cho live, ready, mất DB, sai phiên bản schema và Redis ngừng. Triển khai FastAPI, request_id và lọc log theo hợp đồng. Live chỉ phụ thuộc tiến trình, ready trả 503 khi DB hoặc schema chưa sẵn sàng. Kiểm qua proxy, xác nhận không lộ DSN. Ghi trạng thái HTTP và tên test.
```

### S00.4 · Worker

```text
Chỉ làm worker S00. Dùng Celery và Redis local, tạo phép thử tác vụ vô hại, kiểm trạng thái qua kênh nội bộ. Thử dừng và khởi động lại Redis trong môi trường thử riêng. Chứng minh API cốt lõi vẫn phục vụ và worker xử lý lại được việc. Báo giới hạn thực tế về thử lại, thời gian phục hồi và log.
```

### S00.5 · Giao diện

```text
Chỉ làm giao diện S00. Đọc tuvi-ui-system. Tạo trang Next.js nội bộ có xác thực, cùng tên miền với API, hiển thị build, API, DB, worker, trạng thái đang tải, suy giảm và thử lại. Thử truy cập ẩn danh, bàn phím, tiếng Việt và bốn chiều rộng 360, 390, 768, 1440. Chụp PNG từ trình duyệt thực. Không tạo ảnh giả để vượt kiểm tra.
```

### S00.6 · Tích hợp và bàn giao

```text
Chỉ tích hợp S00. Tạo tests/stages/S00/test_*.py để unittest chạy được luồng thật. Dựng lại từ checkout sạch trong môi trường thử. Kiểm tra proxy, quyền, DB, schema, worker, lỗi Redis, khôi phục và rollback. Chạy tiền kiểm và test tích hợp. Chuẩn bị hồ sơ theo README, nêu phần NF-04 chưa thể đo đủ tháng, chuyển diff cho review độc lập. Không tự duyệt D01, tự ký hoặc sang S01.
```

## Cách tổ chức mỗi mốc

- **Lập kế hoạch.** Chốt đầu vào, đầu ra, quyền truy cập, lỗi, schema, phiên bản và chiến lược phục hồi. Ghi tệp và chủ sở hữu vào handoff.md.
- **Viết code.** Viết test cho ca bình thường và ca lỗi trước. Chạy từng lớp rồi nối giao diện đến dữ liệu. Kiểm tra kết quả người dùng thực sự nhìn thấy.
- **Kiểm tra.** Chạy test hồi quy mốc trước, test mốc hiện tại, thu bằng chứng và đọc diff. Sửa phát hiện rồi chạy lại trên commit cuối. Phân biệt code đã viết, test đã chạy và mốc đã duyệt.
- **Đóng mốc.** Chốt sổ bàn giao trước khi tạo commit cần xét. Chạy `tools/ci.py all` trên commit cần xét và chờ CI xanh, lưu bằng chứng ngoài Git theo README. Chỉ kết luận khi mọi ca đạt. Nếu bị chặn, ghi lý do và dừng ở mốc đó.

## Lộ trình và prompt theo mốc

Với S00, có thể dùng prompt tổng dưới đây thay cho sáu phiên nếu môi trường đã sẵn sàng. Từ S01, thay đổi lớn có thể tách theo sáu bước trong từng mục. Kế hoạch phản ánh plan.json và flows tại thời điểm soạn. Nếu có thay đổi, kiểm tra lại hai nguồn trước khi thực hiện.

## P0 · Lập và xem lá số

### S00 · Nền tảng chạy được

[Phiếu gốc](flows/S00.md) · Nền tảng chung  
tuvi-api, tuvi-web, tuvi-reports  
NF-04, NF-06 · D01

1. **Hợp đồng và xử lý** — Cùng tên miền, proxy tách /v1 khỏi web. GET /health/live chỉ kiểm tra tiến trình. GET /health/ready kiểm tra kết nối DB và phiên bản schema. Kiểm tra worker ở kênh nội bộ.
2. **Dữ liệu** — Khởi tạo migration, tài khoản dịch vụ riêng, log có request_id và kho lưu bằng chứng tách môi trường. Chưa lưu dữ liệu sinh.
3. **Giao diện** — Trang trạng thái nội bộ hiển thị phiên bản build, API, DB và khả năng xử lý nền. Từ đầu đã dùng phông tiếng Việt, bố cục và trang lỗi thật.
4. **Xử lý lỗi** — Dừng Redis chỉ làm gián đoạn việc nền. Dừng PostgreSQL làm readiness trả 503. Không để màn hình trắng hay lộ chuỗi kết nối.
5. **Kiểm thử** — Khởi chạy từ kho sạch. Mở trang nội bộ, gây lỗi rồi khôi phục. Ghi mã build, thời gian, trạng thái HTTP và chứng minh log được che.
6. **Điều kiện mở tính năng** — Giữ trang nội bộ sau xác thực. Quay về ảnh triển khai trước nếu kiểm tra sẵn sàng thất bại.

```text
Chỉ triển khai S00 — Nền tảng chạy được. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S00.md trong docs/tuvi. Đối chiếu Nền tảng chung và NF-04, NF-06. Kiểm tra quyết định đến hạn (D01). Phân công tuvi-api, tuvi-web, tuvi-reports theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Khởi chạy từ kho sạch. Mở trang nội bộ, gây lỗi rồi khôi phục. Ghi mã build, thời gian, trạng thái HTTP và chứng minh log được che. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S00, không tự duyệt hay phát hành.
```

### S01 · Trang chủ và lá số mẫu

[Phiếu gốc](flows/S01.md) · FR-01, FR-02, FR-77  
tuvi-web, tuvi-api  
NF-06, QA-02, QA-08 · D02

1. **Hợp đồng và xử lý** — GET /v1/examples/default trả bản mẫu đã duyệt với schema dùng chung. GET /v1/pages/{slug} trả nội dung công khai đã phát hành và phiên bản.
2. **Dữ liệu** — Lưu bản mẫu phi cá nhân, chính sách và lịch sử duyệt. Cờ is_example nằm phía máy chủ. Mã mẫu không hợp lệ cho thao tác mua, lưu thật hoặc tạo bài tính phí.
3. **Giao diện** — Trang chủ có một hành động lập lá số, một đường xem mẫu và liên kết tới hướng dẫn, chính sách, hỗ trợ. Khi biểu mẫu chưa mở, chỉ công bố xem mẫu. Giữ nhãn “Lá số minh họa” khi chuyển chế độ.
4. **Xử lý lỗi** — Mẫu lỗi vẫn đọc được hướng dẫn. Hiển thị nút thử lại. Khi tích hợp S02, kiểm tra quay về biểu mẫu còn nháp.
5. **Kiểm thử** — Kiểm tra 4 độ rộng, bàn phím, 404, đường dẫn và nhãn. Theo dõi một lượt mở mẫu không tạo đơn, hồ sơ hay phát sinh lượt AI.
6. **Điều kiện mở tính năng** — Quay lại bản nội dung trước. Chỉ công bố chính sách được chủ sản phẩm duyệt. Dùng lại trình vẽ ở S03.

```text
Chỉ triển khai S01 — Trang chủ và lá số mẫu. Xác nhận S00 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S01.md trong docs/tuvi. Đối chiếu FR-01, FR-02, FR-77 và NF-06, QA-02, QA-08. Kiểm tra quyết định đến hạn (D02). Phân công tuvi-web, tuvi-api theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Kiểm tra 4 độ rộng, bàn phím, 404, đường dẫn và nhãn. Theo dõi một lượt mở mẫu không tạo đơn, hồ sơ hay phát sinh lượt AI. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S01, không tự duyệt hay phát hành.
```

### S02 · Nhập ngày giờ và xác nhận

[Phiếu gốc](flows/S02.md) · FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09  
tuvi-engine, tuvi-api, tuvi-web  
NF-06, QA-01 · D03

1. **Hợp đồng và xử lý** — POST /v1/charts/preview nhận dữ liệu sinh. API kiểm tra miền năm và quy ước, gọi bộ đổi lịch, trả preview_id, hai ngày, khung giờ, cảnh báo và thời điểm hết hạn.
2. **Dữ liệu** — Bản nháp mã hóa thuộc phiên khách, tối đa 24 giờ theo đề xuất. Giữ chuỗi giờ ban đầu. Bối cảnh cá nhân tách riêng. Đổi trường liên quan làm mất hiệu lực kết quả xác nhận cũ.
3. **Giao diện** — Chọn âm hoặc dương, giờ phút hoặc khung giờ, năm xem. Chỉ bật tháng nhuận khi hợp lệ. Trang xác nhận hiển thị cả hai lịch và nút sửa. Chưa biết giờ thì mở hướng dẫn hoặc xem mẫu.
4. **Xử lý lỗi** — 31/04 trả 422 theo trường. Bản nháp hết hạn trả 410. Yêu cầu cũ về sau không ghi đè dữ liệu mới. Chưa có quy tắc giờ Tý thì chặn trường hợp đó.
5. **Kiểm thử** — Kiểm tra hai chiều với nguồn độc lập, tháng nhuận không tồn tại, 22:59–01:00, đổi lịch liên tiếp, lỗi mạng rồi sửa đúng. Soát log và lịch sử trình duyệt.
6. **Điều kiện mở tính năng** — Phát hành riêng chức năng đối chiếu lịch khi đã kiểm chứng. Giữ nút tạo lá số sau cờ tính năng tới S03.

```text
Chỉ triển khai S02 — Nhập ngày giờ và xác nhận. Xác nhận S01 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S02.md trong docs/tuvi. Đối chiếu FR-03, FR-04, FR-05, FR-06, FR-07, FR-08, FR-09 và NF-06, QA-01. Kiểm tra quyết định đến hạn (D03). Phân công tuvi-engine, tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Kiểm tra hai chiều với nguồn độc lập, tháng nhuận không tồn tại, 22:59–01:00, đổi lịch liên tiếp, lỗi mạng rồi sửa đúng. Soát log và lịch sử trình duyệt. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S02, không tự duyệt hay phát hành.
```

### S03 · Lập và đọc 12 cung

[Phiếu gốc](flows/S03.md) · FR-10, FR-11, FR-12, FR-13, FR-14  
tuvi-engine, tuvi-api, tuvi-web  
NF-06, QA-01, QA-02 · D04

1. **Hợp đồng và xử lý** — POST /v1/charts nhận preview_id và bản quy tắc đã xác nhận. Trả 201 với chart_version_id. GET /v1/charts/{id} đọc đúng bản gốc đã cấp cho phiên hiện tại.
2. **Dữ liệu** — Chạy hàm thuần, kiểm 12 địa chi, 12 cung, vị trí Thân, 14 chính tinh và dấu hiệu bắt buộc. Ghi bản chụp cùng rule_version và calendar_version trong một giao dịch.
3. **Giao diện** — Vẽ thiên bàn và lưới 12 cung. Người dùng chọn cung để xem sao, quan hệ và chú giải. Trên màn hình hẹp có danh sách đọc, phóng to và trở về đúng vị trí.
4. **Xử lý lỗi** — Bấm hai lần chỉ có một kết quả. Bản quy tắc thay đổi trả 409 yêu cầu xem lại. Không hiển thị hoặc cho mua lá số thiếu dữ kiện.
5. **Kiểm thử** — So đủ 200 mẫu duyệt độc lập trước công bố. Kiểm tra 12 lần đổi cung, từng vị trí sao trên UI khớp JSON và vận hành khi LLM tắt.
6. **Điều kiện mở tính năng** — Ngừng tạo mới nếu sai quy tắc. Khoanh vùng bản đã tạo theo phiên bản, giữ lịch sử có cảnh báo và lập kế hoạch sửa.

```text
Chỉ triển khai S03 — Lập và đọc 12 cung. Xác nhận S02 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S03.md trong docs/tuvi. Đối chiếu FR-10, FR-11, FR-12, FR-13, FR-14 và NF-06, QA-01, QA-02. Kiểm tra quyết định đến hạn (D04). Phân công tuvi-engine, tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. So đủ 200 mẫu duyệt độc lập trước công bố. Kiểm tra 12 lần đổi cung, từng vị trí sao trên UI khớp JSON và vận hành khi LLM tắt. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S03, không tự duyệt hay phát hành.
```

### S04 · Đổi năm và xuất ảnh riêng tư

[Phiếu gốc](flows/S04.md) · FR-15, FR-16  
tuvi-engine, tuvi-web, tuvi-api  
NF-06, QA-02 · Kế thừa quyết định đã duyệt

1. **Hợp đồng và xử lý** — GET /v1/charts/{id}/periods?year=2027 trả lớp thời gian có mã kỳ. Tạo ảnh từ mô hình hiển thị đã lọc, dùng cùng bản vẽ với web.
2. **Dữ liệu** — Lớp vận tham chiếu bản gốc và phiên bản phép tính. Không ghi lại ngày sinh vào tiêu đề tệp, metadata ảnh, URL hoặc bộ nhớ đệm dùng chung.
3. **Giao diện** — Chọn năm, bật tắt lưu tinh, chuyển giữa ảnh màu và đơn sắc. Xem trước bản đã ẩn thông tin trước khi tải hoặc sao chép. Cảnh báo khả năng suy ngược thông tin.
4. **Xử lý lỗi** — Nếu chưa tải xong năm mới thì khóa xuất, giữ nhãn năm cũ. Nếu clipboard bị từ chối, cho chọn và sao chép thủ công.
5. **Kiểm thử** — Đổi năm mười lần, đổi nhanh khi mạng chậm, so ảnh với JSON, kiểm tra chữ Việt, trường đã che và mã bản gốc không đổi.
6. **Điều kiện mở tính năng** — Có thể tắt riêng tác vụ xuất ảnh hoặc lớp lưu. Người dùng còn đọc được lá số gốc.

```text
Chỉ triển khai S04 — Đổi năm và xuất ảnh riêng tư. Xác nhận S03 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S04.md trong docs/tuvi. Đối chiếu FR-15, FR-16 và NF-06, QA-02. Kiểm tra quyết định đến hạn (Kế thừa quyết định đã duyệt). Phân công tuvi-engine, tuvi-web, tuvi-api theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Đổi năm mười lần, đổi nhanh khi mạng chậm, so ảnh với JSON, kiểm tra chữ Việt, trường đã che và mã bản gốc không đổi. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S04, không tự duyệt hay phát hành.
```

## P0 · Hồ sơ và luận giải

### S05 · Đăng nhập, lưu và xóa hồ sơ

[Phiếu gốc](flows/S05.md) · FR-17, FR-19, FR-20, FR-22, FR-23  
tuvi-api, tuvi-web, tuvi-reports  
NF-06, QA-04 · D05

1. **Hợp đồng và xử lý** — POST /v1/sessions tạo phiên mới. POST /v1/profiles/claim xác minh bằng chứng phiên khách trước khi chuyển chủ. GET /v1/me/history phân trang. DELETE /v1/profiles/{id} yêu cầu xác thực lại.
2. **Dữ liệu** — Khóa nháp để nhận đúng một lần. Ghi phiên bản đồng ý. Xóa logic chặn đọc ngay, hàng đợi dọn tệp và dữ liệu liên quan. Tách chứng từ có thời hạn lưu riêng.
3. **Giao diện** — Đăng ký, xác minh, khôi phục, nhận nháp sau đăng nhập, chọn đồng ý theo mục đích, tìm hồ sơ, xuất và xóa. Có màn hình báo trước những bài và tệp bị ảnh hưởng.
4. **Xử lý lỗi** — Mã khôi phục dùng lại bị chặn. Không nhận nháp của phiên khác. Đăng xuất rồi dùng nút quay lại không được thấy hồ sơ cũ.
5. **Kiểm thử** — Hai tài khoản và hai tab, thử nhận trùng, tìm tên có dấu, ngắt mạng khi xóa, kiểm tra liên kết và bản xuất. Thử dọn lại sau khi worker chết.
6. **Điều kiện mở tính năng** — Đóng nhận hồ sơ mới khi dịch vụ lỗi. Duy trì đăng xuất, thu hồi quyền và tiếp nhận yêu cầu xóa.

```text
Chỉ triển khai S05 — Đăng nhập, lưu và xóa hồ sơ. Xác nhận S04 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S05.md trong docs/tuvi. Đối chiếu FR-17, FR-19, FR-20, FR-22, FR-23 và NF-06, QA-04. Kiểm tra quyết định đến hạn (D05). Phân công tuvi-api, tuvi-web, tuvi-reports theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Hai tài khoản và hai tab, thử nhận trùng, tìm tên có dấu, ngắt mạng khi xóa, kiểm tra liên kết và bản xuất. Thử dọn lại sau khi worker chết. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S05, không tự duyệt hay phát hành.
```

### S06 · Quản trị, quy tắc và phục hồi

[Phiếu gốc](flows/S06.md) · FR-73, FR-74, FR-79, FR-80  
tuvi-api, tuvi-reports, tuvi-web  
NF-01, NF-02, NF-03, NF-04, NF-05, NF-06, NF-07, QA-08 · Kế thừa quyết định đã duyệt

1. **Hợp đồng và xử lý** — POST /v1/admin/releases tạo nháp. POST /v1/admin/releases/{id}/approve cần người duyệt khác. GET /v1/admin/metrics trả chỉ số tổng hợp.
2. **Dữ liệu** — Gắn bản phát hành với mã nguồn, dữ liệu mẫu và kết quả test. Nhật ký gồm người thao tác, thời điểm, đối tượng, lý do. Sao lưu ra vị trí độc lập.
3. **Giao diện** — Bảng nội bộ theo vai trò, danh sách thay đổi luật, so sánh khác biệt, tiến độ chạy bộ mẫu và biểu đồ lỗi. Chỉ có hành động đúng thẩm quyền.
4. **Xử lý lỗi** — Chặn tự duyệt, bản mẫu sai hoặc người duyệt mất quyền. Cảnh báo khi mất kết nối sao lưu hay hàng đợi chậm.
5. **Kiểm thử** — Thử ma trận vai, quay lui phiên bản, diễn tập khôi phục DB và tệp. Kiểm tra lệnh xóa được áp dụng lại trước cho truy cập.
6. **Điều kiện mở tính năng** — Quay con trỏ về bộ quy tắc trước, vẫn giữ bản đã phát hành. Không dùng khôi phục DB để đảo một thay đổi luật.

```text
Chỉ triển khai S06 — Quản trị, quy tắc và phục hồi. Xác nhận S05 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S06.md trong docs/tuvi. Đối chiếu FR-73, FR-74, FR-79, FR-80 và NF-01, NF-02, NF-03, NF-04, NF-05, NF-06, NF-07, QA-08. Kiểm tra quyết định đến hạn (Kế thừa quyết định đã duyệt). Phân công tuvi-api, tuvi-reports, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Thử ma trận vai, quay lui phiên bản, diễn tập khôi phục DB và tệp. Kiểm tra lệnh xóa được áp dụng lại trước cho truy cập. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S06, không tự duyệt hay phát hành.
```

### S07 · Tổng quan miễn phí và kho tri thức

[Phiếu gốc](flows/S07.md) · FR-25, FR-30, FR-31, FR-75  
tuvi-rag, tuvi-api, tuvi-web  
NF-06, QA-03, QA-08 · D06

1. **Hợp đồng và xử lý** — GET /v1/charts/{id}/overview trả mẫu biên tập. Nếu được phép, POST /v1/readings tạo tác vụ làm giàu. Tra theo hệ, mã quy tắc và kỳ trước khi tìm tương đồng.
2. **Dữ liệu** — Phiên bản nguồn, quyền khai thác, prompt, mô hình, số token và mã dữ kiện đi cùng kết quả. Không lưu thông tin nhận dạng trong chỉ mục tri thức.
3. **Giao diện** — Lá số hiện trước. Tóm tắt Mệnh–Thân có liên kết tới căn cứ. Quản trị cho duyệt tài liệu, thử mô hình, đặt ngân sách và tắt AI.
4. **Xử lý lỗi** — Thiếu nguồn, sai cung hoặc quá ngân sách thì giữ mẫu có nhãn rõ ràng. Không xuất bản văn bản AI chưa kiểm chứng.
5. **Kiểm thử** — Tắt kết nối AI, kiểm tra vẫn đọc được. Dùng mẫu sai sao, sai năm và nguồn bị thu hồi. Đo riêng tỷ lệ đúng căn cứ và thời gian trả lời.
6. **Điều kiện mở tính năng** — Tắt sinh mới hoặc quay lại bộ nguồn trước. Giữ lá số miễn phí và bài cũ còn hợp lệ.

```text
Chỉ triển khai S07 — Tổng quan miễn phí và kho tri thức. Xác nhận S06 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S07.md trong docs/tuvi. Đối chiếu FR-25, FR-30, FR-31, FR-75 và NF-06, QA-03, QA-08. Kiểm tra quyết định đến hạn (D06). Phân công tuvi-rag, tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Tắt kết nối AI, kiểm tra vẫn đọc được. Dùng mẫu sai sao, sai năm và nguồn bị thu hồi. Đo riêng tỷ lệ đúng căn cứ và thời gian trả lời. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S07, không tự duyệt hay phát hành.
```

### S08 · Đọc sâu, chat và báo lỗi

[Phiếu gốc](flows/S08.md) · FR-26, FR-28, FR-29, FR-32, FR-72  
tuvi-rag, tuvi-web, tuvi-api  
NF-06, QA-03, QA-04, QA-06 · D07

1. **Hợp đồng và xử lý** — POST /v1/readings và /v1/threads/{id}/messages. GET /v1/jobs/{id} trả tiến độ. POST /v1/tickets ghi phản ánh tối thiểu và trạng thái theo dõi.
2. **Dữ liệu** — Phiên chat khóa theo chủ, bản lá số và bối cảnh. Giữ lượt trước khi xếp việc. Ghi bài đã kiểm tra và chốt lượt cùng giao dịch. Trả lượt khi thất bại cuối.
3. **Giao diện** — Chọn 12 cung hoặc ba chuyên đề. Hiển thị nội dung được mở, giới hạn, câu hỏi gợi ý và báo lỗi có mã. Chạy bằng quyền thử trên staging trước S09.
4. **Xử lý lỗi** — Mất mạng tra lại bằng mã tin cũ. Đổi hồ sơ mở phiên riêng. Hết lượt báo trước, không tự trừ tiền. Không để quyền thử hiện ở production.
5. **Kiểm thử** — Đủ bộ 100 câu chuẩn, 30 câu thiếu nguồn, 30 câu gây nhiễu. Kiểm tra một lần sửa, một lần ghi phí, phiếu hỗ trợ và quyền đọc lại.
6. **Điều kiện mở tính năng** — Tắt chat độc lập với đọc bài đã mua. Phiếu hỗ trợ phải còn truy cập nếu hệ AI ngừng.

```text
Chỉ triển khai S08 — Đọc sâu, chat và báo lỗi. Xác nhận S07 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S08.md trong docs/tuvi. Đối chiếu FR-26, FR-28, FR-29, FR-32, FR-72 và NF-06, QA-03, QA-04, QA-06. Kiểm tra quyết định đến hạn (D07). Phân công tuvi-rag, tuvi-web, tuvi-api theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Đủ bộ 100 câu chuẩn, 30 câu thiếu nguồn, 30 câu gây nhiễu. Kiểm tra một lần sửa, một lần ghi phí, phiếu hỗ trợ và quyền đọc lại. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S08, không tự duyệt hay phát hành.
```

## P0 · Mua và giao báo cáo

### S09 · Mua trực tiếp và đối soát

[Phiếu gốc](flows/S09.md) · FR-57, FR-58, FR-59, FR-60, FR-64, FR-76  
tuvi-billing, tuvi-api, tuvi-web  
NF-06, QA-05, QA-08 · D08

1. **Hợp đồng và xử lý** — POST /v1/quotes, POST /v1/orders, GET /v1/orders/{id}, POST /v1/payments/webhook. Xác thực sự kiện và dữ liệu khoản tiền theo hợp đồng cổng.
2. **Dữ liệu** — Chốt giá VND nguyên. Khóa đơn và phạm vi quyền. Ghi giao dịch, quyền và outbox cùng giao dịch DB. Khoản tiền khác cho đơn đã trả vào đối soát.
3. **Giao diện** — Bảng giá, xác nhận đúng hồ sơ và kỳ, QR có thông tin sao chép, chờ tiền, quá hạn, đã trả, cần đối soát. Nhân viên tra đơn và duyệt hoàn theo vai.
4. **Xử lý lỗi** — Không cấp quyền từ màn hình chuyển hướng. Khi mất webhook, dùng thông tin từ cổng để đối soát. Hoàn chỉ kết thúc khi có xác nhận, không chỉnh trực tiếp sổ.
5. **Kiểm thử** — Phát lại cùng sự kiện 10 lần, hai tab với hai khóa, trả thừa, thiếu và muộn. Kiểm tra số khoản tiền, quyền, tác vụ và log hoàn.
6. **Điều kiện mở tính năng** — Tắt tạo đơn mới khi lỗi. Giữ tiếp nhận webhook, đối soát và truy cập đơn cũ. Chỉ mở sản phẩm thực sự giao được.

```text
Chỉ triển khai S09 — Mua trực tiếp và đối soát. Xác nhận S08 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S09.md trong docs/tuvi. Đối chiếu FR-57, FR-58, FR-59, FR-60, FR-64, FR-76 và NF-06, QA-05, QA-08. Kiểm tra quyết định đến hạn (D08). Phân công tuvi-billing, tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Phát lại cùng sự kiện 10 lần, hai tab với hai khóa, trả thừa, thiếu và muộn. Kiểm tra số khoản tiền, quyền, tác vụ và log hoàn. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S09, không tự duyệt hay phát hành.
```

### S10 · Giao báo cáo PDF và thông báo

[Phiếu gốc](flows/S10.md) · FR-65, FR-66, FR-67, FR-68, FR-69  
tuvi-reports, tuvi-web, tuvi-api  
NF-06, QA-06 · D09

1. **Hợp đồng và xử lý** — POST /v1/reports theo quyền. GET /v1/jobs/{id} lấy trạng thái. GET /v1/reports/{id}/download kiểm chủ, quyền còn hiệu lực, tệp sẵn sàng và trả luồng tệp.
2. **Dữ liệu** — Đóng băng mã bản mẫu và danh sách chương. Khóa từng chương, lưu kiểm tra toàn vẹn, xuất tệp riêng tư, cập nhật ready rồi mới phát sự kiện thông báo.
3. **Giao diện** — Trang theo dõi có mục lục dự kiến, chương đã xong, trạng thái hiện tại, mở lại và tải. Thư chỉ dẫn về tài khoản, không chứa lá số.
4. **Xử lý lỗi** — Ngắt ở chương 4 tiếp tục từ phần hỏng. Lỗi email không làm mất PDF. Thu hồi quyền khi đang dựng phải chặn giao. Tệp lỗi chặn tải.
5. **Kiểm thử** — Kiểm phông, mục lục, trang cuối, năm và căn cứ. Mua bằng giao dịch thử rồi rời trang, tải lại hai lần. Xác nhận không phát sinh bài hoặc khoản tiền mới.
6. **Điều kiện mở tính năng** — Đóng SKU PDF khi không giao được. Cấp lại tệp đúng phiên bản hoặc xử lý hoàn theo chính sách đã duyệt.

```text
Chỉ triển khai S10 — Giao báo cáo PDF và thông báo. Xác nhận S09 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S10.md trong docs/tuvi. Đối chiếu FR-65, FR-66, FR-67, FR-68, FR-69 và NF-06, QA-06. Kiểm tra quyết định đến hạn (D09). Phân công tuvi-reports, tuvi-web, tuvi-api theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Kiểm phông, mục lục, trang cuối, năm và căn cứ. Mua bằng giao dịch thử rồi rời trang, tải lại hai lần. Xác nhận không phát sinh bài hoặc khoản tiền mới. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S10, không tự duyệt hay phát hành.
```

## P1 · Mở rộng

### S11 · Đăng nhập Google, chia sẻ và kiến thức

[Phiếu gốc](flows/S11.md) · FR-18, FR-21, FR-24, FR-78  
tuvi-api, tuvi-web  
NF-06, QA-04, QA-08 · D10-S11

1. **Hợp đồng và xử lý** — Bổ sung OIDC với kiểm tra state, nonce, PKCE theo thư viện. POST /v1/shares chốt trường và hạn. DELETE /v1/shares/{id} thu hồi. GET /v1/articles trả bài công khai.
2. **Dữ liệu** — Khóa nhà cung cấp và mã chủ thể duy nhất. Một ghim mỗi chủ. Chia sẻ bằng mã ngẫu nhiên, giới hạn trường, kiểm quyền từng lần. Bài CMS không tự vào RAG.
3. **Giao diện** — Đăng nhập Google, chọn đúng tài khoản, ghim hồ sơ, lọc lịch sử, tạo bản xem trước chia sẻ và thu hồi. Công khai bài kiến thức đã duyệt.
4. **Xử lý lỗi** — Không tự gộp theo email. Xóa ghim không tự chọn người khác. Link hết hạn trả trang trung tính. Không nạp mã theo dõi bên thứ ba trên trang chia sẻ.
5. **Kiểm thử** — Hủy xác thực, ghim hai tab, chia sẻ rồi thu hồi khi đang xem, kiểm sitemap và đường dẫn công khai không chứa thông tin hồ sơ.
6. **Điều kiện mở tính năng** — Tắt riêng đăng nhập bổ sung hoặc chia sẻ. Giữ đăng nhập email và công cụ thu hồi.

```text
Chỉ triển khai S11 — Đăng nhập Google, chia sẻ và kiến thức. Xác nhận S10 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S11.md trong docs/tuvi. Đối chiếu FR-18, FR-21, FR-24, FR-78 và NF-06, QA-04, QA-08. Kiểm tra quyết định đến hạn (D10-S11). Phân công tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Hủy xác thực, ghim hai tab, chia sẻ rồi thu hồi khi đang xem, kiểm sitemap và đường dẫn công khai không chứa thông tin hồ sơ. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S11, không tự duyệt hay phát hành.
```

### S12 · Tra sao và diễn tiến theo kỳ

[Phiếu gốc](flows/S12.md) · FR-27, FR-33, FR-34, FR-35, FR-36  
tuvi-engine, tuvi-web, tuvi-rag  
NF-06, QA-01, QA-03, QA-07 · D10-S12

1. **Hợp đồng và xử lý** — GET /v1/charts/{id}/periods với kind, year, month, leap. GET /v1/stars/{code} cho từ điển. Luận riêng yêu cầu quyền gắn kỳ.
2. **Dữ liệu** — Khóa kỳ không nhập nhằng. Điểm lấy từ phiên bản trọng số đã duyệt. Thiếu yếu tố bắt buộc hoặc tổng trọng số bằng 0 trả chưa đủ căn cứ.
3. **Giao diện** — Chọn sao, xem vai trò theo cung, chặng vận, năm, tháng âm và cờ nhuận. Biểu đồ có bảng chữ thay thế, năm đang chọn và phần giải thích điểm.
4. **Xử lý lỗi** — Khi đổi năm thì bỏ chọn tháng nhuận không còn tồn tại. Không thể hiện điểm là xác suất. Đạt giới hạn tạo mới vẫn cho xem bài cũ.
5. **Kiểm thử** — Thử hai tuổi ranh đại vận, năm giao lịch và hai tháng cùng số. Đổi kỳ nhanh không hiển thị lẫn. Đối chiếu từng điểm với thành phần.
6. **Điều kiện mở tính năng** — Tắt phần điểm nếu quy tắc chưa ổn định. Giữ từ điển và dữ liệu đã được kiểm chứng.

```text
Chỉ triển khai S12 — Tra sao và diễn tiến theo kỳ. Xác nhận S11 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S12.md trong docs/tuvi. Đối chiếu FR-27, FR-33, FR-34, FR-35, FR-36 và NF-06, QA-01, QA-03, QA-07. Kiểm tra quyết định đến hạn (D10-S12). Phân công tuvi-engine, tuvi-web, tuvi-rag theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Thử hai tuổi ranh đại vận, năm giao lịch và hai tháng cùng số. Đổi kỳ nhanh không hiển thị lẫn. Đối chiếu từng điểm với thành phần. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S12, không tự duyệt hay phát hành.
```

### S13 · Sổ xu, thẻ và giỏ sản phẩm

[Phiếu gốc](flows/S13.md) · FR-61, FR-62, FR-63, FR-70  
tuvi-billing, tuvi-api, tuvi-web  
NF-06, QA-05, QA-06 · D10-S13

1. **Hợp đồng và xử lý** — POST /v1/wallet/topups, /v1/vouchers/redeem, /v1/orders và GET /v1/wallet. Chốt tổng tiền và đơn vị theo báo giá phía máy chủ.
2. **Dữ liệu** — Sổ chỉ ghi nối tiếp với mã nguồn giao dịch. Giữ và nhả tách biệt. Đặt duy nhất mã và người nhận. Khóa số dư khi chi. Phân bổ giảm giá trên từng dòng.
3. **Giao diện** — Tách nạp xu, dùng mã, mua quyền, số dư có thể chi, lượt tặng, thẻ 30 ngày và đơn nhiều sản phẩm. Mỗi dòng chỉ rõ hồ sơ và thời hạn.
4. **Xử lý lỗi** — Gửi lại không cộng trùng. Một dòng không giao được không chặn dòng khác. Phân biệt hoàn tiền VND, nhả xu và hoàn lượt. Không tự gia hạn.
5. **Kiểm thử** — Hai lệnh đồng thời tiêu số dư cuối, dùng mã hai lần, thời điểm đúng lúc thẻ hết hạn, hoàn một dòng. Kiểm sổ trước và sau.
6. **Điều kiện mở tính năng** — Dừng nạp và chi riêng khi lệch sổ. Chạy đối soát, ghi điều chỉnh có duyệt, bảo toàn quyền hợp lệ. Rà soát điều kiện kinh doanh trước bật.

```text
Chỉ triển khai S13 — Sổ xu, thẻ và giỏ sản phẩm. Xác nhận S12 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S13.md trong docs/tuvi. Đối chiếu FR-61, FR-62, FR-63, FR-70 và NF-06, QA-05, QA-06. Kiểm tra quyết định đến hạn (D10-S13). Phân công tuvi-billing, tuvi-api, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Hai lệnh đồng thời tiêu số dư cuối, dùng mã hai lần, thời điểm đúng lúc thẻ hết hạn, hoàn một dòng. Kiểm sổ trước và sau. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S13, không tự duyệt hay phát hành.
```

### S14 · Lịch chung và Nhật hạn cá nhân

[Phiếu gốc](flows/S14.md) · FR-37, FR-38  
tuvi-engine, tuvi-web, tuvi-rag  
NF-06, QA-07 · D10-S14

1. **Hợp đồng và xử lý** — GET /v1/calendar/month phục vụ lịch chung. GET /v1/charts/{id}/days/{date} cho lớp cá nhân. POST /v1/readings kiểm quyền theo ngày.
2. **Dữ liệu** — Tách khóa đệm công khai theo tháng, bản lịch và quy ước. Bản cá nhân gắn chủ, hồ sơ, ngày địa phương và quyền. Thẻ kiểm theo khoảng gồm đầu, loại cuối.
3. **Giao diện** — Trang tháng công khai có hôm nay, âm dương, chú giải. Chuyển sang hồ sơ ghim cho cung động, bài cá nhân, chọn mua ngày lẻ hoặc dùng thẻ.
4. **Xử lý lỗi** — Khi sang ngày trong phiên, yêu cầu xác nhận ngày mới. Mất quyền vẫn xem lịch chung. Chặn thanh toán lẻ nếu quyền thẻ đã bao phủ.
5. **Kiểm thử** — Đổi ngày qua giao thừa, chuyển hai hồ sơ, thử thẻ lúc hết hạn và mở lại bài đã mua. Không lẫn dữ liệu trong nội dung công khai.
6. **Điều kiện mở tính năng** — Tắt chiếu cá nhân độc lập với lịch. Không nhận đơn mới cho ngày không phục vụ được.

```text
Chỉ triển khai S14 — Lịch chung và Nhật hạn cá nhân. Xác nhận S13 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S14.md trong docs/tuvi. Đối chiếu FR-37, FR-38 và NF-06, QA-07. Kiểm tra quyết định đến hạn (D10-S14). Phân công tuvi-engine, tuvi-web, tuvi-rag theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Đổi ngày qua giao thừa, chuyển hai hồ sơ, thử thẻ lúc hết hạn và mở lại bài đã mua. Không lẫn dữ liệu trong nội dung công khai. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S14, không tự duyệt hay phát hành.
```

### S15 · So sánh hai hồ sơ và hỏi đáp

[Phiếu gốc](flows/S15.md) · FR-41, FR-42, FR-43, FR-44, FR-45, FR-46  
tuvi-api, tuvi-engine, tuvi-web, tuvi-rag  
NF-06, QA-04, QA-07 · D10-S15

1. **Hợp đồng và xử lý** — POST /v1/comparisons tạo lời mời. POST /v1/comparisons/{id}/accept xác nhận. GET /v1/comparisons/{id} kiểm lại quyền từng bên. Thu hồi có hiệu lực ở lần đọc sau.
2. **Dữ liệu** — Khóa điểm theo cặp chuẩn hóa. Khóa diễn giải thêm thứ tự vai và bối cảnh. Dữ kiện có nhãn A hoặc B. Không đưa lịch sử cá nhân vào hội thoại chung.
3. **Giao diện** — Mời người thứ hai, xác nhận phạm vi, đổi vai, chọn một trong sáu bối cảnh, so hai bảng, radar, tổng quan và 11 mục sâu. Chat chỉ trong phạm vi chung.
4. **Xử lý lỗi** — Mất quyền B làm dừng tác vụ, chặn chia sẻ, xử lý lượt hoặc giao hàng theo chính sách. Không dùng điểm để ra quyết định nhân sự.
5. **Kiểm thử** — Thử đảo A/B, thay người, từ chối lời mời, rút quyền lúc đang tạo báo cáo và khi chat. Điểm đối xứng giữ nguyên, đại từ phải đổi.
6. **Điều kiện mở tính năng** — Hủy phát hành theo phạm vi ảnh hưởng. Đảm bảo hồ sơ cá nhân và công cụ thu hồi vẫn hoạt động.

```text
Chỉ triển khai S15 — So sánh hai hồ sơ và hỏi đáp. Xác nhận S14 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S15.md trong docs/tuvi. Đối chiếu FR-41, FR-42, FR-43, FR-44, FR-45, FR-46 và NF-06, QA-04, QA-07. Kiểm tra quyết định đến hạn (D10-S15). Phân công tuvi-api, tuvi-engine, tuvi-web, tuvi-rag theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Thử đảo A/B, thay người, từ chối lời mời, rút quyền lúc đang tạo báo cáo và khi chat. Điểm đối xứng giữ nguyên, đại từ phải đổi. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S15, không tự duyệt hay phát hành.
```

## P2 · Nghiệp vụ nâng cao

### S16 · Tìm và so sánh ngày theo công việc

[Phiếu gốc](flows/S16.md) · FR-39, FR-40  
tuvi-engine, tuvi-web  
NF-06, QA-07 · D10-S16

1. **Hợp đồng và xử lý** — POST /v1/calendar/search nhận điều kiện, POST /v1/calendar/compare nhận các ngày khác nhau. Không yêu cầu hồ sơ riêng để tra lịch chung.
2. **Dữ liệu** — Lưu phiên bản bảng tiêu chí theo việc. Lọc kiêng kỵ trực tiếp trước khi xếp hạng. Ghi nguồn từng yếu tố và giải thích khi thiếu dữ liệu.
3. **Giao diện** — Chọn việc, khoảng ngày, giờ tùy chọn, điểm tối thiểu. Đặt 2–3 ngày cạnh nhau, xem lý do trái chiều và tra năm âm.
4. **Xử lý lỗi** — Quá 62 ngày tính cả hai đầu hoặc ngày trùng trả 422. Khi không có ngày phù hợp, cho sửa bộ lọc và giữ lựa chọn.
5. **Kiểm thử** — Thử 62 và 63 ngày, trước Tết, tháng nhuận, tiêu chí xung đột và bảng trống. Không đánh đồng thiếu dữ kiện với điểm 0.
6. **Điều kiện mở tính năng** — Có thể tắt một loại công việc nếu sai nguồn. Giữ tra lịch cho các loại khác.

```text
Chỉ triển khai S16 — Tìm và so sánh ngày theo công việc. Xác nhận S15 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S16.md trong docs/tuvi. Đối chiếu FR-39, FR-40 và NF-06, QA-07. Kiểm tra quyết định đến hạn (D10-S16). Phân công tuvi-engine, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Thử 62 và 63 ngày, trước Tết, tháng nhuận, tiêu chí xung đột và bảng trống. Không đánh đồng thiếu dữ kiện với điểm 0. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S16, không tự duyệt hay phát hành.
```

### S17 · Đối chiếu nhóm có quyền chia sẻ

[Phiếu gốc](flows/S17.md) · FR-47, FR-48  
tuvi-api, tuvi-engine, tuvi-rag  
NF-06, QA-04, QA-07 · D10-S17

1. **Hợp đồng và xử lý** — POST /v1/comparison-groups kiểm quyền từng người, số thành viên và hạn mức trước khi tạo việc. GET theo mã nhóm kiểm quyền lại.
2. **Dữ liệu** — Tạo cặp không thứ tự một lần. Khóa kết quả theo tập phiên bản, vai, mục tiêu và bối cảnh. Không làm lộ dữ liệu gốc qua tổng hợp.
3. **Giao diện** — Chọn 2–5 người để đối chiếu, 3–5 người để luận nhóm. Hiện ma trận, số lượt còn lại và cảnh báo về giới hạn diễn giải.
4. **Xử lý lỗi** — Một thành viên rút quyền thì chặn bản chung cũ, cho tạo phiên mới nếu phù hợp. Vượt lượt trả mốc mở lại. Không tự tái sử dụng bài bị thu hồi.
5. **Kiểm thử** — Năm người đúng mười cặp. Thử tên trùng, cùng hồ sơ hai lần, hai lệnh cùng hạn mức cuối và một người rút giữa lúc tính.
6. **Điều kiện mở tính năng** — Tắt tạo nhóm mới, ưu tiên thu hồi liên kết, bảo toàn các quyền cá nhân còn hợp lệ.

```text
Chỉ triển khai S17 — Đối chiếu nhóm có quyền chia sẻ. Xác nhận S16 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S17.md trong docs/tuvi. Đối chiếu FR-47, FR-48 và NF-06, QA-04, QA-07. Kiểm tra quyết định đến hạn (D10-S17). Phân công tuvi-api, tuvi-engine, tuvi-rag theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Năm người đúng mười cặp. Thử tên trùng, cùng hồ sơ hai lần, hai lệnh cùng hạn mức cuối và một người rút giữa lúc tính. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S17, không tự duyệt hay phát hành.
```

### S18 · Bát Tự và báo cáo kết hợp

[Phiếu gốc](flows/S18.md) · FR-49, FR-50, FR-51, FR-52  
tuvi-engine, tuvi-rag, tuvi-web  
NF-06, QA-01, QA-07 · D10-S18

1. **Hợp đồng và xử lý** — POST /v1/charts với system riêng. Dùng lại dữ liệu đã chuẩn hóa, chuyển sang bộ tính Tứ Trụ có phiên bản và phép xác định tiết khí riêng.
2. **Dữ liệu** — Bản chụp Tử Vi và Bát Tự là hai đối tượng. Mỗi nhận định có nhãn hệ. Khởi vận, năm, tháng theo quy tắc đã ký, không dùng trực tiếp tháng âm.
3. **Giao diện** — Chuyển hệ trên một hồ sơ, xác nhận độ chính xác giờ gần ranh tiết khí. Hiện bốn trụ, Nhật Chủ, quan hệ, ngũ hành, vận và phần so sánh.
4. **Xử lý lỗi** — Thiếu độ chính xác để xác định trụ thì hỏi lại. Nếu chưa thống nhất quy tắc dụng thần, bỏ riêng phần đó. Hiện khác biệt giữa các hệ trung thực.
5. **Kiểm thử** — Dùng bộ mẫu độc lập quanh Lập Xuân, đổi tiết, giờ và ngày. Kiểm chuyển hệ không sửa bản trước và không tính phí hai lần.
6. **Điều kiện mở tính năng** — Đóng Bát Tự hoặc mẫu kết hợp theo phiên bản. Tử Vi đơn hệ tiếp tục phục vụ.

```text
Chỉ triển khai S18 — Bát Tự và báo cáo kết hợp. Xác nhận S17 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S18.md trong docs/tuvi. Đối chiếu FR-49, FR-50, FR-51, FR-52 và NF-06, QA-01, QA-07. Kiểm tra quyết định đến hạn (D10-S18). Phân công tuvi-engine, tuvi-rag, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Dùng bộ mẫu độc lập quanh Lập Xuân, đổi tiết, giờ và ngày. Kiểm chuyển hệ không sửa bản trước và không tính phí hai lần. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S18, không tự duyệt hay phát hành.
```

### S19 · Gieo quẻ và tra 64 quẻ

[Phiếu gốc](flows/S19.md) · FR-53, FR-54, FR-55, FR-56  
tuvi-engine, tuvi-web, tuvi-api  
NF-06, QA-07 · D10-S19

1. **Hợp đồng và xử lý** — Bộ gieo cục bộ ghi từng bước của một lượt. POST /v1/casts khi chọn lưu. GET /v1/hexagrams tra cứu. DELETE /v1/casts/{id} xóa sớm.
2. **Dữ liệu** — Ghi sáu tổng 6–9 và bản quy tắc. Chỉ đổi hào 6, 9. Câu hỏi tùy chọn tách khỏi nguồn ngẫu nhiên. Bản lưu riêng có thời hạn đề xuất 30 ngày.
3. **Giao diện** — Cho gieo nhanh hoặc từng lần, tắt chuyển động, đọc từ dưới lên, xem quẻ chủ và quẻ biến, tìm trong từ điển, in, sao chép và lưu chủ động.
4. **Xử lý lỗi** — Nhấn hai lần không sinh hai hào. Đổi chế độ giữ phần cũ. Hết hạn không khôi phục câu hỏi. Không tự đồng bộ bản tạm.
5. **Kiểm thử** — Kiểm 64 tổ hợp tĩnh, toàn bộ 4.096 chuỗi giá trị hào và xác suất mô phỏng theo quy ước. Thử khóa mạng giữa lượt và xóa trước hạn.
6. **Điều kiện mở tính năng** — Giữ tra từ điển khi dừng gieo. Bản dịch phải có quyền khai thác, nội dung được duyệt và phạm vi dịch vụ được rà soát trước phát hành.

```text
Chỉ triển khai S19 — Gieo quẻ và tra 64 quẻ. Xác nhận S18 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S19.md trong docs/tuvi. Đối chiếu FR-53, FR-54, FR-55, FR-56 và NF-06, QA-07. Kiểm tra quyết định đến hạn (D10-S19). Phân công tuvi-engine, tuvi-web, tuvi-api theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Kiểm 64 tổ hợp tĩnh, toàn bộ 4.096 chuỗi giá trị hào và xác suất mô phỏng theo quy ước. Thử khóa mạng giữa lượt và xóa trước hạn. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S19, không tự duyệt hay phát hành.
```

### S20 · Thư viện mẫu báo cáo nâng cao

[Phiếu gốc](flows/S20.md) · FR-71  
tuvi-reports, tuvi-rag, tuvi-billing, tuvi-web  
NF-06, QA-05, QA-06, QA-07 · D10-S20

1. **Hợp đồng và xử lý** — GET /v1/report-templates trả lược đồ đầu vào. POST /v1/quotes từ chối thiếu quyền hoặc thiếu hồ sơ trước khi tạo đơn. Dùng lại tác vụ của S10.
2. **Dữ liệu** — Chốt phiên bản template, SKU, từng bản lá số và quyền chia sẻ. Mỗi chương chỉ dùng dữ kiện thích hợp. Phiên bản mới không đổi đơn đang chạy.
3. **Giao diện** — So cấp độ, mục lục, số hồ sơ và hệ cần dùng. Xem mẫu giả lập, chọn đầu vào, xác nhận giá và tải từng báo cáo khi hoàn tất.
4. **Xử lý lỗi** — Hồ sơ B bị rút quyền làm dừng chương liên quan. Một báo cáo thất bại không che các tệp đã giao của gói khác.
5. **Kiểm thử** — Thử các mẫu một người, hai người, hai hệ, gói nhiều dòng, thay mẫu khi đang chạy. So đúng số chương, căn cứ và khả năng mở lại.
6. **Điều kiện mở tính năng** — Vô hiệu hóa mẫu mới hoặc tắt SKU, duy trì truy cập bản hợp lệ đã mua và xử lý các đơn chờ theo chính sách.

```text
Chỉ triển khai S20 — Thư viện mẫu báo cáo nâng cao. Xác nhận S19 đã được duyệt trước khi sửa. Đọc AGENTS.md, docs/tuvi/handoff.md, decisions.md, plan.json và flows/S20.md trong docs/tuvi. Đối chiếu FR-71 và NF-06, QA-05, QA-06, QA-07. Kiểm tra quyết định đến hạn (D10-S20). Phân công tuvi-reports, tuvi-rag, tuvi-billing, tuvi-web theo tệp. Chốt hợp đồng, viết test trước rồi triển khai trọn luồng trên môi trường thử. Thử các mẫu một người, hai người, hai hệ, gói nhiều dòng, thay mẫu khi đang chạy. So đúng số chương, căn cứ và khả năng mở lại. Chỉ dùng dữ liệu tổng hợp và dịch vụ thử. Báo tệp đã sửa, lệnh, kết quả, bằng chứng, cách quay lui và điểm chặn. Dừng sau S20, không tự duyệt hay phát hành.
```

## Prompt dùng lại · thay Sxx bằng mã mốc

### Tiếp tục phiên đang dở

```text
Tiếp tục đúng Sxx. Đọc AGENTS.md, docs/tuvi/handoff.md, flows/Sxx.md trong docs/tuvi, git status và diff. Xác định phần đã chạy có bằng chứng, phần đang dở, phần chưa thử. Giữ nguyên sửa đổi của người khác. Làm tiếp việc chưa xong đầu tiên trong phạm vi và báo kết quả.
```

### Sửa lỗi

```text
Chỉ sửa lỗi Sxx dưới đây. Tái hiện bằng dữ liệu giả, tạo test hồi quy thất bại, tìm nguyên nhân gốc, sửa tối thiểu, chạy lại test và các luồng liên quan. Không nới điều kiện nghiệm thu. Nếu thiếu bằng chứng hãy nêu rõ. Nhật ký đã lọc nằm ở cuối tin nhắn này.
```

### Review độc lập

```text
Đóng vai tuvi-review chỉ đọc cho Sxx. Đối chiếu diff, commit, từng FR, QA, NF, quyết định và bằng chứng với phiếu gốc. Với mỗi lỗi nêu độ nghiêm trọng, tệp và dòng, bước tái hiện, mong đợi, thực tế và test còn thiếu. Phân biệt log đã đọc với test tự chạy. Không sửa tệp hoặc ký thay người duyệt.
```

### Nghiệm thu

```text
Kiểm tra Sxx bằng python3 tools/ci.py Sxx và kết quả CI của commit. Đọc lỗi và phân nhóm việc cần sửa code, thiếu bằng chứng hoặc cần chuyên gia. Không bỏ qua ca kiểm, không sửa ca kiểm để đạt, không tự chuyển mốc. Tóm tắt kết quả theo từng điều kiện.
```
