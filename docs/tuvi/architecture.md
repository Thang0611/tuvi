# Tử Vi AI · Kiến trúc chi tiết và quy trình triển khai

Phiên bản 1.1 · 28/12/2026 · Thị trường Việt Nam

## 01 · Tử Vi AI · Kiến trúc và triển khai

Kiến trúc chi tiết và quy trình giao từng chức năng cho một website tiếng Việt ưu tiên điện thoại. Dùng cùng đặc tả HLD 1.0 và bộ tám agent phát triển.

### Một mốc phải tạo ra một kết quả kiểm chứng được

Chẳng hạn, ở mốc nhập ngày sinh, người dùng nhập 31/04 phải thấy lỗi đúng trường, sửa được mà vẫn giữ các dữ liệu còn lại. Máy chủ cũng phải từ chối ngày sai khi gọi API trực tiếp. Không ghi bản nháp sai, không phát sinh phí và không đưa ngày sinh vào log. Tất cả đều thuộc cùng một mốc.

### Cách dùng tài liệu

| Trang | Quyết định cần đưa ra | Đầu ra |
|---|---|---|
| 02–04 | Chọn đội phụ trách và thứ tự hoàn tất từng luồng. | Kế hoạch, trạng thái công việc, điều kiện bàn giao. |
| 05–10 | Chốt kiến trúc, giao diện, hợp đồng và dữ liệu. | Ranh giới mô-đun, màn hình, API và mẫu kiểm thử. |
| 11–16 | Thiết kế bộ tính, AI, quyền, tiền và xử lý nền. | Quy tắc bất biến, đường lỗi và khả năng phục hồi. |
| 17–20 | Kiểm thử, phát hành, giám sát và khôi phục. | Hồ sơ nghiệm thu, phương án dừng và quay lui. |
| 21–41 | Thực hiện lần lượt từ S00 đến S20. | Một phiếu cho từng mốc, liên kết đến toàn bộ 80 FR. |
| 42–43 | Đối chiếu tài liệu và duyệt mẫu giao diện. | Nguồn kỹ thuật và hai tình huống trên điện thoại. |

> Phạm vi là tài liệu thiết kế và bộ hướng dẫn triển khai. Các ngưỡng hiệu năng, giao diện và API là đề xuất để kiểm thử. Chưa có mã ứng dụng hoặc số đo sản xuất để xác nhận chúng.

## 02 · Thế nào là hoàn thành?

Một luồng chỉ được đóng khi người dùng thao tác được trên bản tích hợp có dữ liệu thật của môi trường thử, người khác kiểm tra lại được kết quả và đội vận hành biết cách xử lý khi lỗi.

```mermaid
flowchart TD
    A["Chọn một luồng · Chốt điều kiện bắt đầu"]
    B["Duyệt màn hình, dữ liệu · và hợp đồng API"]
    C["Giao diện đủ trạng thái · và kiểm tra trực quan"]
    D["Nghiệp vụ, dữ liệu · và kiểm thử API"]
    E["Nối trên staging · Thử luồng thật và lỗi"]
    F{"Đủ bằng chứng?"}
    G["Sửa đúng lớp gây lỗi · Chạy lại ca bị ảnh hưởng"]
    H["Duyệt độc lập · Bàn giao và theo dõi"]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> E
    E --> F
    F -->|Thiếu| G
    F -->|Đủ| H
    G --> E
```

### Ba điều kiện chuyển trạng thái

Sẵn sàng làm. Đã biết người dùng, tình huống chính, lỗi quan trọng, người quyết định, phụ thuộc, dữ liệu thử và kết quả mong đợi. Chỗ thiếu quy tắc phải có mã chặn cụ thể.

Đã tích hợp. Giao diện gọi API của bản build cần duyệt. Dữ liệu đi qua đúng bộ tính, DB và worker trong phạm vi. Mô phỏng chỉ đặt ở biên dịch vụ ngoài và phải ghi rõ giới hạn.

Đã nghiệm thu. Người kiểm tra độc lập xem bằng chứng cùng phiên bản. Không còn lỗi bắt buộc, chỉ số và cách quay lui đã được thử. Khi sửa mã, mở lại các kiểm tra có liên quan.

> Mỗi thời điểm ưu tiên một mốc đang hoàn thiện. Khi có lỗi, quay về bước tích hợp sau khi sửa. Bản staging đạt chưa đồng nghĩa được phép mở thanh toán hoặc công bố rộng rãi.

## 03 · Thứ tự triển khai và phạm vi

S00 chuẩn bị nền tảng. S01–S10 khép kín 46 yêu cầu thương mại đầu tiên. S11–S15 mở rộng 21 yêu cầu và S16–S20 hoàn tất 13 yêu cầu còn lại. Mỗi FR có một mốc chịu trách nhiệm chính.

| Mốc | Kết quả bàn giao | Phạm vi | Trang |
|---|---|---|---|
| S00 · P0 | Nền tảng chạy được | Nền tảng | 21 |
| S01 · P0 | Trang chủ và lá số mẫu | FR 01–02, 77 | 22 |
| S02 · P0 | Nhập ngày giờ và xác nhận | FR 03–09 | 23 |
| S03 · P0 | Lập và đọc 12 cung | FR 10–14 | 24 |
| S04 · P0 | Đổi năm và xuất ảnh riêng tư | FR 15–16 | 25 |
| S05 · P0 | Đăng nhập, lưu và xóa hồ sơ | FR 17, 19–20, 22–23 | 26 |
| S06 · P0 | Quản trị, quy tắc và phục hồi | FR 73–74, 79–80 | 27 |
| S07 · P0 | Tổng quan miễn phí và kho tri thức | FR 25, 30–31, 75 | 28 |
| S08 · P0 | Đọc sâu, chat và báo lỗi | FR 26, 28–29, 32, 72 | 29 |
| S09 · P0 | Mua trực tiếp và đối soát | FR 57–60, 64, 76 | 30 |
| S10 · P0 | Giao báo cáo PDF và thông báo | FR 65–69 | 31 |
| S11 · P1 | Đăng nhập Google, chia sẻ và kiến thức | FR 18, 21, 24, 78 | 32 |
| S12 · P1 | Tra sao và diễn tiến theo kỳ | FR 27, 33–36 | 33 |
| S13 · P1 | Sổ xu, thẻ và giỏ sản phẩm | FR 61–63, 70 | 34 |
| S14 · P1 | Lịch chung và Nhật hạn cá nhân | FR 37–38 | 35 |
| S15 · P1 | So sánh hai hồ sơ và hỏi đáp | FR 41–46 | 36 |
| S16 · P2 | Tìm và so sánh ngày theo công việc | FR 39–40 | 37 |
| S17 · P2 | Đối chiếu nhóm có quyền chia sẻ | FR 47–48 | 38 |
| S18 · P2 | Bát Tự và báo cáo kết hợp | FR 49–52 | 39 |
| S19 · P2 | Gieo quẻ và tra 64 quẻ | FR 53–56 | 40 |
| S20 · P2 | Thư viện mẫu báo cáo nâng cao | FR 71 | 41 |

> Các chức năng dùng lại yêu cầu cũ phải chạy hồi quy cả hai phía. Ví dụ S09 nối thanh toán thì phải chạy lại ca mở bài ở S08 và xác minh quyền ở S05. Bảo mật, sao lưu và đo lỗi được thực hiện từ S00, S06 là mốc diễn tập và quản trị tập trung.

## 04 · Phân việc cho Codex hoặc Claude Code

Một người hoặc phiên chính giữ trách nhiệm tích hợp. Agent phụ nhận một phần được khoanh rõ, có đầu vào, đầu ra và tệp được sửa. Không cần khởi chạy đồng thời cả tám vai trò.

| Vai trò | Đầu việc và giới hạn | Bàn giao cho người kế tiếp |
|---|---|---|
| tuvi-planner | Đọc phiếu Sxx và các FR, rà phụ thuộc, tách thay đổi nhỏ, đánh dấu quy tắc còn thiếu. Chỉ đọc. | Bảng phạm vi, thứ tự, chủ từng tệp và điều kiện đạt. |
| tuvi-engine | Lịch, an sao, kỳ và điểm. Chỉ dùng quy tắc có phiên bản do chuyên gia duyệt. | Hàm thuần, dữ kiện mẫu, ca biên và báo cáo sai lệch. |
| tuvi-api | Chủ OpenAPI, quyền và migration dùng chung. Điều phối giao dịch liên mô-đun. | Hợp đồng, client sinh lại, test DB và phân quyền. |
| tuvi-web | Dựng màn hình và kết nối kiểu dữ liệu đã chốt. Kiểm tra trên bốn độ rộng. | Ảnh từng trạng thái, hành trình thật, lỗi console và bàn phím. |
| tuvi-rag | Kiểm soát nguồn, phiên bản và đánh giá. Không có quyền cấp nội dung đã mua. | Dữ kiện, câu trả lời kiểm chứng được và số liệu chất lượng. |
| tuvi-billing | Đơn, webhook, quyền, đối soát và hoàn. Chỉ dùng môi trường thử khi phát triển. | Sổ giao dịch thử trước và sau, chứng minh không ghi trùng. |
| tuvi-reports | Worker, tệp, thông báo, thử gián đoạn và phục hồi. | Mã việc, kiểm tra từng chương, PDF mẫu đã che thông tin. |
| tuvi-review | Đọc thay đổi và kết quả test độc lập. Chỉ rõ lỗi theo FR, mức ảnh hưởng và cách tái hiện. | Đạt, cần sửa hoặc thiếu bằng chứng. Không ký thay chuyên gia. |

### Khi hợp đồng thay đổi giữa chừng

Tạm dừng phần phụ thuộc, cập nhật OpenAPI và ví dụ lỗi trước. Sinh lại client, cho web và backend kiểm tra cùng phiên bản. Dùng một nhánh tích hợp cho mốc, ghi mã commit vào hồ sơ nghiệm thu. Tách thay đổi schema phá vỡ tương thích sang đợt riêng.

> Quyết định sản phẩm thuộc chủ dự án. Quy tắc mệnh lý do chuyên gia duyệt. Phát hành thu phí có người phụ trách nghiệp vụ và vận hành. Agent là công cụ hỗ trợ từng công việc.

## 05 · Đường đi của một yêu cầu

Chọn ứng dụng nguyên khối chia mô-đun. Web, API và worker triển khai riêng nhưng dùng chung hợp đồng và nghiệp vụ Python. Việc lập lá số phải tiếp tục khi AI hoặc hàng đợi bị gián đoạn.

```mermaid
flowchart TD
    U["Điện thoại và desktop"]
    N["Reverse proxy · HTTPS · Một tên miền"]
    W["Next.js · Trang và tương tác"]
    A["FastAPI · /v1 · Phiên và nghiệp vụ"]
    P["PostgreSQL · Giao dịch và outbox"]
    E["Bộ tính Python · Lịch, cung, sao"]
    Q["Relay và Redis · Các hàng đợi riêng"]
    R["Celery worker · Việc có thể chạy lại"]
    K["Nguồn đã duyệt · và cổng LLM"]
    F["Kho tệp riêng · và dịch vụ thư"]
    U --> N
    N --> W
    N --> A
    A --> E
    A --> P
    P --> Q
    Q --> R
    R --> K
    R --> F
```

### Ba đường xử lý

Đồng bộ. Trình duyệt gọi /v1 qua proxy. API kiểm tra phiên, tính lá số trong bộ nhớ, ghi bản chụp và trả JSON. Web không tự an lại sao. Proxy chỉ lưu đệm trang công khai và tài nguyên tĩnh.

Bất đồng bộ. API ghi bản ghi công việc và sự kiện cùng giao dịch. Relay chuyển sự kiện tới hàng đợi. Worker đọc lại trạng thái từ PostgreSQL, xử lý và cập nhật tiến độ. Web đọc qua API.

Thanh toán. Cổng gửi sự kiện vào endpoint độc lập. Chỉ cấp quyền sau khi máy chủ xác minh và ghi nhận. Kết quả chuyển hướng của trình duyệt chỉ dùng để tìm lại đơn.

> Gợi ý tự vận hành web và API dựa trên [K1–K2]. Chỉ tách dịch vụ mới khi có số liệu tải, nhu cầu cô lập hoặc đội chịu trách nhiệm độc lập.

## 06 · Ranh giới mã nguồn và phụ thuộc

Đây là cấu trúc dự kiến khi bắt đầu kho mã. Nếu kho đã có quy ước, giữ nguyên tên hiện hữu và ánh xạ các trách nhiệm dưới đây vào đúng nơi.

| Thư mục đề xuất | Nội dung | Quy tắc phụ thuộc |
|---|---|---|
| apps/web | Routes, UI dùng chung, form, client sinh từ hợp đồng, trạng thái màn hình. | Không kết nối DB, giữ bí mật cổng hoặc tính toán lại quy tắc. |
| apps/api | Router HTTP, xác thực, kiểm schema, giới hạn tốc độ, dịch lỗi. | Chuyển yêu cầu vào use case. Không viết logic an sao ở router. |
| src/domain | calendar, charts, periods, scoring, relations. Kiểu giá trị, phép tính, quy tắc và ngoại lệ. | Không phụ thuộc FastAPI, DB, mạng, đồng hồ hệ thống hay LLM. Thời gian truyền vào rõ ràng. |
| src/application | Luồng preview, tạo lá số, nhận nháp, cấp quyền, đặt việc, hoàn và xóa. | Quyết định ranh giới giao dịch. Gọi domain và giao diện kho dữ liệu, không tự gửi email trong giao dịch. |
| src/adapters | PostgreSQL, nhà cung cấp AI, thanh toán, lưu tệp và thư. | Xác minh đầu vào ngoài hệ thống. Thay được bằng dịch vụ thử ở biên. |
| apps/worker | Relay outbox, consumer, bộ quét việc kẹt và tác vụ khôi phục. | Thông điệp mang ID, đọc lại nguồn chuẩn và dùng lại use case. |
| contracts và db | OpenAPI, mẫu JSON, hàng đợi có phiên bản, migration và dữ liệu khởi tạo công khai. | Một nơi quản lý định dạng. Báo lỗi khi client sinh ra khác nội dung đã commit. |
| tests và ops | Mẫu chuyên gia, test tích hợp, E2E, phục hồi, Docker, cấu hình và hướng dẫn sự cố. | Không đưa khóa, hồ sơ thật hoặc bản sao dữ liệu sản xuất vào Git. |

### Ví dụ ranh giới

CreateChart nhận danh tính phiên và preview_id, đọc bản nháp, kiểm tra hiệu lực, gọi engine.compute, kiểm tra bất biến rồi lưu trong giao dịch ngắn. Cùng use case phục vụ cả web lẫn kiểm thử. Thay cổng AI không ảnh hưởng đến kết quả này.

## 07 · Một ngôn ngữ giao diện xuyên suốt

Định hướng đề xuất là trang đọc tiếng Việt có nền giấy sáng, chữ đậm nét và đường phân cách mảnh. Dành sắc nhấn cho hành động và cung đang xem. Chưa có bộ nhận diện thương hiệu được chốt.

| Thành phần | Quy ước ban đầu | Kiểm tra trước khi duyệt |
|---|---|---|
| Màu và chữ | Nền #FAF8F3, chữ #172F37, hành động #075C57, cảnh báo #934119. Heading có chân hỗ trợ tiếng Việt, nội dung sans 16–18 px, dòng 1,5–1,7. | Đo từng cặp màu thực tế. Chữ thường tối thiểu 4,5:1, chữ lớn 3:1. Có biểu tượng hoặc chữ thay màu. [K3] |
| Khoảng cách | Đơn vị 4 px. Lề điện thoại 16 px, tablet 24 px. Khung desktop tối đa 1.200 px. Dòng đọc dài khoảng 60–75 ký tự. | Ở 360 px không cuộn ngang toàn trang. Phóng chữ 200% vẫn đọc nhãn và thực hiện thao tác. |
| Điều hướng | Trang chính ưu tiên một nút hành động. Chỉ hiện tiện ích đã mở. Vùng bấm mục tiêu 44 × 44 px. Thanh cố định phải chừa khoảng cuối trang. | Mở bàn phím ảo không che lỗi hoặc nút tiếp tục. Tab có thứ tự rõ, focus luôn nhìn thấy. |
| Biểu mẫu | Nhãn cố định, ví dụ định dạng, ghi rõ tùy chọn. Sau lỗi đưa focus đến trường sai đầu tiên, đọc lỗi cho công cụ trợ năng. | Thử tên dài có dấu, dán ngày, nhấn Enter, đổi lịch qua lại, mạng chậm và quay lại từ xác nhận. |
| Lá số | Desktop chia vùng lá số và nội dung. Mobile chuyển danh sách và lưới. Chạm một cung mở bảng chi tiết có nút đóng và chỉ báo cung đang chọn. | Đối chiếu từng mã cung, sao và chú giải trên cả hai chế độ. Không thu nhỏ toàn bộ chữ để ép vừa lưới. |
| Bài đọc | Tiêu đề, năm, nguồn tạo, tóm tắt, căn cứ, nội dung và câu hỏi tiếp theo. Trình bày giá và phạm vi trước khi mua. | Căn cứ dẫn đúng cung và quay lại đúng đoạn. Không có nội dung giả, nút cụt hoặc mời mua khi đã có quyền. |

> Tạo bộ mẫu component cho nút, trường, hộp thoại, trạng thái rỗng, thẻ bài, bảng giá và thông báo. Duyệt bằng ảnh trang thật ở 360, 390, 768 và 1440 px. Không tự động cập nhật ảnh chuẩn khi test thất bại. [K4]

## 08 · Từ thao tác đến phản hồi người dùng

Mỗi trạng thái phải có tín hiệu từ backend, cách thoát và hành động tiếp theo. Nội dung dưới đây là mẫu câu có thể dùng ngay trong giao diện.

| Trạng thái | Phản hồi hiển thị | Xử lý hệ thống và đường thoát |
|---|---|---|
| Chưa có dữ liệu | “Bạn chưa lưu lá số nào.” Hiện “Lập lá số” và “Xem mẫu”. | Chỉ hiển thị khi GET thành công với danh sách rỗng. Không nhầm lỗi tải với không có dữ liệu. |
| Sai ngày | “Tháng 4 có 30 ngày. Hãy kiểm tra lại ngày sinh.” | 422, mã INVALID_DATE. Gắn lỗi vào trường ngày, giữ các giá trị khác, không ghi nháp sai. |
| Giờ chưa rõ | “Bạn có thể xem mẫu trong lúc kiểm tra lại giờ sinh.” | Cờ unknown không tạo bản chính thức. Khung giờ hợp lệ được lưu với độ chính xác tương ứng. |
| Đang gửi | “Đang kiểm tra ngày sinh…” Có trạng thái bận và chỉ báo được đọc. | Khóa gửi lặp cùng yêu cầu. Gắn số thứ tự yêu cầu. Bỏ kết quả muộn của phiên bản cũ. |
| Hết phiên | “Phiên đã hết hạn. Đăng nhập để tiếp tục.” | 401. Không đưa dữ liệu sinh vào URL quay về. Bản nháp 410 phải được nhập lại hoặc xác nhận lại đúng quy định. |
| Chưa rõ giao dịch | “Đang chờ ngân hàng xác nhận. Bạn chưa cần chuyển lại.” | Truy vấn đơn cũ, hiển thị mã hỗ trợ. Không tạo QR thứ hai tự động, không đánh dấu thất bại chỉ vì timeout. |
| AI đang xử lý | “Đang kiểm tra nội dung. Bạn có thể quay lại trong Lịch sử.” | 202 kèm job_id. Hiện số chương đã chốt nếu có. Dừng truy vấn khi kết thúc hoặc chuyển trang. |
| Không có quyền | “Nội dung không còn khả dụng.” Hiện đường về thư viện. | 404 khi cần giấu sự tồn tại. Xóa dữ liệu màn hình và cache riêng khi đổi người. Phân biệt với nội dung có thể mua. |
| Lỗi có thể thử lại | “Không tải được kết quả. Thử lại” và mã tham chiếu. | Thử đọc lại. Với lệnh ghi, tra trạng thái rồi gửi lại cùng khóa nếu cần. Không trừ lượt mới. |

> Giả lập độ trễ, ngoại tuyến, hủy, lỗi 429 và 503. Khi dịch vụ hồi phục, khôi phục đúng hồ sơ và kỳ đang xem. Thử chuyển tài khoản trên cùng trình duyệt để phát hiện dữ liệu cũ còn sót.

## 09 · Một ví dụ triển khai trọn luồng

S02 và S03 dùng hai lệnh riêng. Lệnh đầu xác nhận ngày giờ, lệnh sau mới tạo bản chụp. Các giá trị dưới đây là dữ liệu minh họa cho hợp đồng, chưa phải kết quả lịch được chuyên gia phê duyệt.

### 1   Người dùng chọn ngày dương và giờ địa phương

```
POST /v1/charts/preview
{"calendar":"solar","date":"2000-04-30","is_leap_month":false,
 "time":{"kind":"exact","local":"23:10"},"zone":"Asia/Ho_Chi_Minh",
 "sex":"female","target_year":2027,"system":"tuvi"}
```

Lịch âm dùng trường lunar gồm year, month, day và is_leap_month thay cho ngày ISO. Dùng kiểu phân biệt theo calendar, từ chối gửi đồng thời hai biểu diễn. Kiểu branch giữ mã giờ chi và biến thể Tý. Không phát minh phút sinh khi người dùng chỉ biết khung giờ.

### 2   Đầu vào sai, sửa rồi xác nhận

```
422
{"code":"INVALID_DATE","field":"date","request_id":"r_demo_01",
 "message":"Tháng 4 có 30 ngày. Hãy kiểm tra lại ngày sinh."}
```

Khi thành công, trả 200 gồm preview_id, solar, lunar, hour_branch, time_precision, calendar_version, rules_version, warnings, expires_at và can_create. UI phải hiển thị ngày chuẩn thực sự trả về. Khách bấm sửa thì hủy trạng thái xác nhận của bản cũ.

### 3   Chốt bản đã xem

```
POST /v1/charts
Idempotency-Key: demo-create-001
{"preview_id":"pr_demo_1","expected_rules_version":"tv-v1","confirmed":true}

201
{"chart_version_id":"cv_demo_1","status":"ready","links":{"self":"/v1/charts/cv_demo_1"}}
```

GET đường dẫn self lấy thiên bàn, 12 cung, sao, quan hệ và năm đang xem. Chỉ trả trường cần cho chủ phiên. Nếu không còn quyền thì 404, bản nháp hết hạn trả 410, phiên bản quy tắc thay đổi trả 409. Hệ thống không giữ giao dịch DB mở trong lúc chờ người dùng xác nhận.

> Hoàn tất khi cùng một lần tạo có thể truy từ thao tác giao diện đến request_id, bản ghi và test, với dữ liệu nhạy cảm đã được loại khỏi bằng chứng.

## 10 · Quyền sở hữu và tính nhất quán

Mỗi bảng có khóa chính, thời gian tạo và chủ sở hữu hoặc quan hệ đến chủ. Dùng thời điểm UTC cho sự kiện, giữ ngày địa phương, múi giờ và quy ước lịch riêng cho tính toán.

| Thực thể | Khóa, quan hệ hoặc chỉ mục | Quy tắc ghi |
|---|---|---|
| sessions, previews | session_id, expires_at, encrypted_input, payload_version. Chỉ mục theo thời điểm hết hạn. | Người dùng phải biết bằng chứng phiên khách. Nhận bản nháp trong giao dịch, không tin owner_id từ form. |
| profiles, chart_versions | profile_id, revision, owner_id, system, rules_version, calendar_version, facts_json. Duy nhất theo profile, system và revision. | Sửa dữ liệu tính sinh bản mới. Bản cũ chỉ đọc cho chủ khi còn quyền. Tách tên và bối cảnh. |
| periods, facts | chart_version_id, period_key, fact_id, rule_id, value. Khóa kỳ có cả loại lịch và cờ nhuận. | Không dùng khóa rỗng cho kỳ gốc. Mã dữ kiện xác định đúng người, cung và thời điểm. |
| consents, members | subject, purpose, scope, notice_version, granted_at, revoked_at. Một bản ghi cho mỗi thành viên và phiên so sánh. | Giữ dấu vết thay đổi. Kiểm lại khi tạo, đọc và xuất tệp. Vô hiệu hóa dữ liệu dẫn xuất khi thu hồi. |
| readings, messages | scope_key, topic, context_version, source_release, model, prompt, references. Mã tin duy nhất trong thread. | Bài cũ có ID bất biến. Phân biệt đọc lại và chủ động tạo bản mới. Không chia sẻ cache riêng giữa chủ thể. |
| orders, payments, grants | Giá nguyên VND, gateway, provider_tx_id, order_line_id, scope_key. Unique theo cổng và giao dịch. Quyền có hạn hiệu lực. | Lưu tiền thật kể cả trường hợp cần đối soát. Ngăn hai quyền hiệu lực cho cùng mục qua khóa phạm vi trong giao dịch. |
| jobs, chapters, outbox | job_id, attempt, lease_until, lease_token, next_run_at, event_id. Unique theo báo cáo, mẫu và chương. | Worker hết quyền giữ việc không thể ghi đè kết quả mới. Ghi trạng thái cùng sự kiện kế tiếp. |
| files, tickets, audit | object_key, digest, owner_ref, case_id, actor, reason, request_id. Tìm theo mã và thời gian. | Giới hạn log ở dữ liệu vận hành. Hỗ trợ không cần đọc toàn bộ bài hoặc ngày sinh. |

> Dùng khóa ngoại, UNIQUE và CHECK cho điều kiện cục bộ [K5]. Những quy tắc liên quan nhiều dòng cần giao dịch thích hợp và kiểm thử tranh chấp. Không dựa vào duy nhất một lần kiểm tra ở giao diện.

## 11 · Cùng đầu vào phải cho cùng lá số

Bộ tính chỉ nhận dữ liệu chuẩn hóa, quy ước và phiên bản. Khả năng tái lập được đo trên bộ đối chứng độc lập. Việc làm đúng phép tính truyền thống không xác nhận khả năng dự báo sự kiện thực tế.

```mermaid
flowchart TD
    A["Ngày giờ gốc · và độ chính xác"]
    B["Chuẩn hóa lịch Việt · và quy ước trường phái"]
    C["Tử Vi · Can Chi, Cục · Mệnh, Thân và an sao"]
    D["Bát Tự ở S18 · Tiết khí và bốn trụ"]
    E["Kiểm bất biến từng hệ · và mã nguồn quy tắc"]
    F["Bản chụp có phiên bản"]
    G["Lớp vận theo kỳ"]
    H["Web, bài đọc và PDF"]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> E
    E --> F
    F --> G
    F --> H
```

### Hồ sơ của một quy tắc

Mỗi quy tắc ghi mã, trường phái, ấn bản và vị trí nguồn, phạm vi áp dụng, điều kiện, thứ tự ưu tiên, ngoại lệ, đầu ra, ca đúng/sai và người duyệt độc lập. Đầu ra tính toán giữ danh sách rule_id để truy nguyên.

### Bộ đối chứng và điều kiện dừng

Chọn 30 ca đầu để phát triển. Đạt tối thiểu 200 ca đã duyệt trước công bố S03. Phân tầng theo tháng nhuận, trước và sau Tết, hai đầu giờ Tý, năm xem, giới tính theo quy tắc, các Cục và cung không chính tinh. Mỗi ca lưu đáp án và nguồn riêng.

> Nếu hai nguồn khác nhau, lập bảng sai lệch, chờ chốt trường phái cho trường đó. Không tự lấy trung bình, không dùng mã đang thử để sinh đáp án và không đánh dấu ca chưa duyệt là đạt.

## 12 · Luận giải có thể kiểm tra từng căn cứ

Dùng một bộ điều phối cố định cho P0. Việc lưu, truy xuất và diễn giải nằm ở ba bước khác nhau để một thay đổi mô hình không âm thầm thay đổi dữ kiện lá số.

| Bước | Hành động | Tình huống phải chặn |
|---|---|---|
| 1 · Nhập liệu | Ghi tác giả, ấn bản, quyền khai thác, vị trí, phạm vi, trường phái và kết quả kiểm kỹ thuật. Máy kiểm trước khi phát hành, theo quyết định 31/12/2026 không có người duyệt. Nhãn xác minh chuyên môn tách riêng. | Tệp chưa rõ quyền, bản OCR lỗi ký hiệu, thiếu nguồn hoặc văn bản chưa duyệt. |
| 2 · Chọn ngữ cảnh | Kiểm tra quyền, chủ, kỳ, mục và phiên bản. Chỉ gửi mã và dữ kiện cần thiết. Lọc cả câu hỏi tự do để giảm thông tin định danh. | Chọn sai A/B, sai năm hoặc dùng lại hội thoại của hồ sơ khác. |
| 3 · Truy xuất | Lọc bắt buộc theo hệ và bản nguồn, tìm bằng mã quy tắc, từ khóa. So sánh tập đánh giá trước khi thêm pgvector. | Nguồn mâu thuẫn phải ghi nhận, giới hạn kết luận hoặc dừng. Không tự thu gom từ web. |
| 4 · Tạo bài | Yêu cầu JSON gồm claims, fact_ids, source_ids, interpretation, limitations và next_question. Dùng dữ liệu ngoài như văn bản cần đọc [K6]. | Không cho mô hình tự cấp quyền, gọi lệnh thanh toán hay thay đổi vị trí sao. |
| 5 · Kiểm chứng | Kiểm kiểu dữ liệu, phạm vi ID, mối quan hệ có thực, nội dung nhạy cảm và câu kết luận tuyệt đối. Cho sửa tối đa một lần. | Mã có thật nhưng dẫn sai nghĩa vẫn trượt. Không phát dần văn bản chưa qua kiểm tra. |
| 6 · Giao bài | Ghi phiên bản, token, thời gian, bài đã kiểm tra và chốt lượt. Chỉ truyền tiến độ trong khi xử lý. | Hết ngân sách hoặc thiếu nguồn thì giữ tổng quan có nhãn, nhả lượt hay đưa đơn đã trả vào hỗ trợ. |

### Ca hồi quy bắt buộc

Giả sử dữ kiện F01 ghi cung Quan Lộc vô chính diệu. Nếu câu AI nói có Thiên Tướng tọa thủ tại Quan Lộc, hệ thống phải chặn dù câu đó đính kèm F01. Nếu chỉ có dữ kiện xung chiếu, mô hình không được đổi quan hệ thành tọa thủ.

> Đo tỷ lệ bám căn cứ trên bài thực sự phát hành, đồng thời báo tỷ lệ từ chối và thiếu nguồn trên toàn bộ yêu cầu. Tách lỗi truy xuất, lỗi sinh và lỗi bộ kiểm tra để biết cần sửa ở đâu.

## 13 · Quyền mua và quyền dữ liệu tách biệt

Máy chủ quyết định dựa trên danh tính, quan hệ sở hữu, sự đồng ý còn hiệu lực, phạm vi sản phẩm và trạng thái tài nguyên. Mỗi lần đọc, tải hoặc sinh lại đều phải kiểm tra. [K7–K8]

| Người dùng | Được làm gì | Giới hạn và phép thử |
|---|---|---|
| Khách | Dùng mẫu và bản nháp trong phiên. Đọc tổng quan miễn phí đủ điều kiện. | Không mua cho mã mẫu. Đổi trình duyệt không được chiếm bản nháp bằng ID. |
| Chủ hồ sơ | Tạo phiên bản, mở quyền đã mua, tải, xuất và yêu cầu xóa. | Đổi ID hồ sơ, job hoặc báo cáo của tài khoản khác phải bị chặn dù biết URL. |
| Thành viên cặp | Xem phần chung đã đồng ý. Có thể rút quyền cho bản dùng chung. | Không suy ra tin nhắn, lịch sử hoặc hồ sơ đầy đủ của người kia qua bản chung. |
| Hỗ trợ và tài chính | Hỗ trợ tra trạng thái theo mã. Tài chính duyệt giao dịch và đối soát theo quyền. | Không mặc định đọc nội dung riêng. Người lập yêu cầu hoàn không tự duyệt khoản vượt chính sách. |
| Biên tập và duyệt | Tạo nguồn hoặc quy tắc mới, chạy đối chứng và xuất bản sau phê duyệt độc lập. | Không tự duyệt thay đổi của mình. Không truy cập chứng từ hoặc thông tin cá nhân ngoài mục đích. |

### Phiên đăng nhập và thu hồi

Dùng cookie phiên Secure, HttpOnly và SameSite phù hợp. Đổi mã phiên khi đăng nhập, thu hồi khi đăng xuất. Với lệnh thay đổi dùng cookie, kiểm tra CSRF và nguồn yêu cầu. Webhook có cơ chế xác thực riêng của nhà cung cấp. Hạn chế thử lại, bật xác thực nhiều yếu tố cho quản trị.

Khi rút quyền, ghi mốc thu hồi, tăng phiên bản quyền và khóa đọc ngay. Dọn cache, chỉ mục, tệp và tác vụ còn lại bằng danh sách theo dõi. Trước khôi phục bản sao lưu, áp dụng lại các yêu cầu xóa sau mốc sao lưu. Kiểm tra cả lịch sử trình duyệt và tệp tải.

> Mặc định P0 đề xuất người trưởng thành và dữ liệu giờ sinh Việt Nam trong phạm vi đã duyệt. Chốt thời hạn lưu, nhu cầu xử lý ngoài nước, điều khoản dịch vụ và quyền sử dụng tài liệu trước công bố.

## 14 · Thu tiền một lần, giao đúng quyền

Tách trạng thái đơn, dòng tiền, quyền và giao hàng. Ví dụ tiền đã xác nhận nhưng AI lỗi phải hiển thị “Đã thanh toán · đang xử lý bài” kèm đường hỗ trợ, tránh dẫn người dùng sang mua lại.

```mermaid
flowchart TD
    A["Chốt báo giá và phạm vi · Tạo đơn chờ"]
    B["Nhận sự kiện cổng · Xác minh chữ ký"]
    X["Không hợp lệ · Từ chối, ghi chỉ số"]
    C{"Giao dịch đã ghi?"}
    Y["Trả xác nhận cũ · Không cộng lại"]
    D{"Tiền, đơn và bên nhận · khớp chính sách?"}
    Z["Lưu khoản chờ đối soát · Không tự giao"]
    E["Một giao dịch DB · Tiền, quyền, outbox"]
    F["Xác nhận với cổng · Giao hàng qua worker"]
    A --> B
    B -->|Sai| X
    B -->|Đúng| C
    C -->|Rồi| Y
    C -->|Mới| D
    D -->|Lệch| Z
    D -->|Khớp| E
    E --> F
```

### Xử lý tranh chấp và hoàn

Khóa theo đơn và phạm vi quyền, đặt ràng buộc duy nhất theo cổng cùng mã giao dịch thật. Hai callback cùng lúc có thể cùng thấy “mới”, vì vậy xử lý xung đột ngay khi ghi. Sự kiện khác mã cho cùng khoản tiền không tạo quyền thứ hai. Khoản tiền thứ hai thực sự phải được ghi nhận để đối soát.

Đơn trễ hoặc sai tiền có hồ sơ riêng. Với hoàn tiền, ghi yêu cầu và mã duyệt, quản lý trạng thái pending, confirmed hoặc failed. Chỉ thu hồi quyền tương ứng theo chính sách. Nếu kết quả gửi hoàn chưa rõ, tra cổng trước khi thử lại.

> Ví dụ tích hợp payOS [K9]. Phải kiểm tra hợp đồng cổng và khả năng phục vụ loại dịch vụ thực tế. Chỉ đánh dấu đã nhận sự kiện sau khi có bản ghi bền vững.

## 15 · Một tác vụ có thể được nhận nhiều lần

PostgreSQL giữ sự thật nghiệp vụ. Redis chuyển việc. Khi API ghi thành công nhưng hàng đợi tạm dừng, bản ghi outbox cho phép chuyển lại mà không mất yêu cầu. [K10–K11]

| Trạng thái | Thao tác có điều kiện | Phục hồi |
|---|---|---|
| queued | Ghi job và outbox cùng giao dịch nghiệp vụ. Relay lấy theo lô và đánh dấu đã gửi sau xác nhận. | Nếu chết sau gửi, sự kiện có thể lặp. Consumer kiểm khóa nghiệp vụ trước khi làm. |
| running | Worker nhận bằng cập nhật có điều kiện. Tăng attempt, cấp lease_token và thời hạn giữ việc. Gia hạn khi còn làm. | Khi hết hạn, worker khác có thể nhận lại. Worker cũ không được ghi nếu token đã đổi. |
| validating | Đối chiếu quyền, phiên bản nguồn và dữ kiện. Ghi kết quả từng chương theo khóa duy nhất. | Nội dung sai chỉ cho sửa trong giới hạn. Thiếu quyền thì hủy giao và xử lý lượt. |
| retry_wait | Chỉ thử lại lỗi tạm như timeout hoặc quá tải, có khoảng chờ tăng dần và nhiễu ngẫu nhiên. | Đề xuất tối đa 3 lần thực thi cho lỗi hạ tầng. Lỗi nghiệp vụ cần quyết định riêng. |
| ready | Chốt kết quả và khoản giữ trong giao dịch. Tạo sự kiện giao tiếp theo nếu cần. | Mở lại trả kết quả cũ. Thông báo lỗi không chuyển bài đã đạt về trạng thái chưa tạo. |
| needs_review / canceled | Quá ngân sách thử, kết quả nhà cung cấp chưa rõ, sai dữ liệu hoặc quyền bị rút. | Gắn phiếu có chủ xử lý. Nhả đúng một khoản giữ hoặc xử lý đơn VND theo chính sách. Không mất dấu giao dịch. |

### Khi Redis mất việc hoặc mô hình đã xử lý nhưng phản hồi bị mất

S07 dùng thẳng bảng `readings` trong PostgreSQL làm hàng việc, nên không có bước chuyển qua Redis và không cần outbox.

Đặt tác vụ định kỳ rà soát queued quá hạn và running mất lease. Đưa lại vào hàng đợi với cùng khóa. Khi mô hình hỗ trợ mã yêu cầu, đối chiếu trước khi sinh lại. Nếu nhà cung cấp không hỗ trợ, ghi nhận nguy cơ tốn thêm token và chặn theo ngân sách. Cam kết nội bộ là không tính tiền khách hai lần.

> Tách hàng đợi chat, chương báo cáo và thư. Theo dõi tuổi công việc cũ nhất, tỷ lệ thử lại, số việc bị kẹt và chi phí theo loại. Không đặt dữ liệu sinh hoặc văn bản riêng trong thông điệp.

## 16 · PDF chỉ sẵn sàng khi tải và đọc được

Một báo cáo phải thể hiện đúng bản lá số, đúng năm, đủ chương và đọc được tiếng Việt. Giao diện chờ thể hiện số chương thật, thời điểm cập nhật cuối và mã để quay lại.

```mermaid
flowchart TD
    A["Khóa bản chụp, mẫu · và phạm vi quyền"]
    B["Lấy các chương thiếu · Kiểm tra từng chương"]
    C{"Đủ chương hợp lệ?"}
    D["Chờ thử lại phần lỗi · hoặc chuyển hỗ trợ"]
    E["Dựng PDF tạm · Kiểm trang và phông"]
    F["Lưu tệp, kiểm tra quyền · rồi đánh dấu ready"]
    G["Thông báo về tài khoản · Thử lại thư độc lập"]
    H["Tải qua API · Kiểm quyền mỗi lần"]
    A --> B
    B --> C
    C -->|Thiếu| D
    C -->|Đủ| E
    E --> F
    F --> G
    F --> H
```

### Quyết định về liên kết tải

Ưu tiên endpoint ứng dụng kiểm phiên rồi truyền tệp từ kho riêng. Nếu dùng URL ký sẵn để giảm tải, URL còn hiệu lực có thể tiếp tục hoạt động sau khi người dùng rút quyền trong ứng dụng [K12]. Với yêu cầu thu hồi tức thời, giữ kiểm tra ở API và không phát URL kho trực tiếp.

Trước khi đánh dấu ready phải đọc thử tệp, so mã kiểm tra, xác minh đúng chủ, số chương, dấu tiếng Việt và trang cuối. Tệp lưu thành công nhưng DB chưa cập nhật sẽ được tác vụ dọn tệp mồ côi đối chiếu trước khi xóa.

> Bài diễn tập S10. Ngắt ở chương 4, đổi phiên bản mẫu, chạy lại, làm lỗi email và đăng nhập lại. Ba chương đầu không sinh lại. Tệp tiếp tục dùng mẫu đã chốt. Khách tải được dù chưa nhận thư.

## 17 · Bằng chứng bắt buộc trước khi đóng mốc

Giữ bộ kiểm thử theo FR và gắn kết quả vào đúng mã build. Khi chưa chạy, ghi “Chưa kiểm tra”. Nếu không áp dụng, nêu lý do và người duyệt. Ca bị bỏ qua không được tính là đã đạt.

| Lớp kiểm tra | Thực hiện | Điều kiện đạt |
|---|---|---|
| Giao diện | Chụp 360, 390, 768, 1440 px với dữ liệu có dấu và tên dài, thử bàn phím, mạng chậm và lỗi. Cố định phông, múi giờ, bản trình duyệt khi so ảnh. | Không tràn, mất nhãn, che nút, focus sai hoặc nút không phản hồi. Duyệt bằng mắt mọi khác biệt ảnh có ý nghĩa. |
| Đơn vị và dữ liệu | Chạy pytest cho hàm thuần. Dùng PostgreSQL thử nghiệm cho unique, transaction, migration và cạnh tranh. | 100% trường bắt buộc trên bộ mẫu đã duyệt khớp. Không sửa đáp án để theo lỗi của mã. |
| API và quyền | So schema đã chốt, gửi trực tiếp yêu cầu sai, hai tài khoản, hai tab. Kiểm quyền cấp bài, tệp và trạng thái tác vụ. | Mỗi mã lỗi có giao diện xử lý. Không ghi dữ liệu sai, không đọc chéo, không rò thông tin trong log. |
| E2E và sự cố | Dùng Playwright trên web nối API. Thử refresh, mất mạng, nhấn liên tiếp, dừng worker, phát lại webhook và thử tải lại. | Một tác dụng nghiệp vụ cho một thao tác. Có đường tiếp tục khi bị ngắt. Lưu trace đã lọc và kết quả truy vấn. |
| AI và chuyên môn | 100 câu có nguồn, 30 thiếu nguồn, 30 gây nhiễu. Hai người đánh giá dữ kiện, phạm vi, dễ hiểu, hữu ích, an toàn. | Mỗi tiêu chí 0–1. Ít nhất 90% bài đạt từ 4/5 theo cả hai người. Lỗi nghiêm trọng chặn bất kể tổng điểm. |
| Tải và khả năng vận hành | Đo 20 lần lập số/giây trong 15 phút, đồng thời 20 lượt AI. Tách thời gian API, đợi hàng, xử lý và dựng tệp. | Mục tiêu P95 lập số ≤ 500 ms, giao diện ≤ 2 giây dưới mạng 4G mô phỏng, bài ngắn ≤ 30 giây, PDF ≤ 10 phút, lỗi hệ thống dưới 1%. |

> Hồ sơ mỗi mốc gồm ảnh, kết quả API và DB, kiểm tra lỗi, quyền, E2E, chỉ số, cách quay lui và quyết định của người duyệt. Lỗi sai lá số, sai tiền, mất dữ liệu hoặc lộ hồ sơ luôn chặn phát hành.

## 18 · Từ nhánh tính năng đến máy chủ

Đề xuất Ubuntu, Docker Compose, reverse proxy, PostgreSQL, Redis, web, API, relay và worker. Tách staging khỏi production bằng dữ liệu, khóa và tên miền. Dựng một lần và phát hành cùng mã ảnh đã thử. [K13]

```mermaid
flowchart TD
    A["Nhánh Sxx · Mã và kiểm thử"]
    B["Kiểm kiểu, test, build · và kiểm thay đổi schema"]
    C["Staging · nâng schema · và chạy hồi quy"]
    D{"Đủ điều kiện mở?"}
    E["Giữ tính năng tắt · Sửa và kiểm lại"]
    F["Mở nội bộ rồi giới hạn · theo dõi lỗi"]
    G{"Ổn định?"}
    H["Tắt tính năng · hoặc trở về bản trước"]
    I["Mở rộng và ghi nhận · bản đã phát hành"]
    A --> B
    B --> C
    C --> D
    D -->|Chưa| E
    D -->|Đủ| F
    F --> G
    G -->|Lỗi| H
    G -->|Đạt| I
```

### Thứ tự phát hành an toàn

1. Sao lưu và xác nhận có thể khôi phục. Thêm bảng hoặc cột mới tương thích bản cũ. Chỉ một tiến trình thực hiện migration. Chạy thử nâng cấp cả DB trắng và bản sao thử của phiên bản trước.

2. Triển khai consumer đọc được sự kiện hai phiên bản, rồi API và web. Chạy kiểm tra sẵn sàng, tạo lá số thử và mở lại. Chuyển dữ liệu theo lô rồi kiểm đếm. Chỉ loại trường cũ ở lần phát hành khác khi không còn tác vụ cũ.

> Khi lỗi, dừng ghi mới ở luồng bị ảnh hưởng. Không tự động chạy migration ngược có thể làm mất dữ liệu. Giữ xác nhận thanh toán và đối soát trong quá trình quay lui.

## 19 · Khi nào dừng mở rộng và cách khôi phục

Bảng vận hành theo dõi cả chỉ số kỹ thuật và kết quả khách thực nhận. Gắn người trực, mã phiên bản và mã yêu cầu. Mục tiêu ban đầu từ HLD cần được xác nhận bằng đo tải thực.

| Tín hiệu | Hành động ngay | Điều kiện mở lại |
|---|---|---|
| Sai vị trí sao hoặc lịch | Tạm dừng tính mới theo bản luật bị ảnh hưởng. Lưu mã ca và khoanh vùng bản chụp. Báo chủ chuyên môn. | Quy tắc được duyệt lại, ca lỗi thành test hồi quy, chạy lại bộ chuẩn và có phương án xử lý bản cũ. |
| Chậm AI hoặc chi phí tăng | Cảnh báo khi dùng 80% ngân sách. Giảm số việc đồng thời, giữ bài đã lưu và tổng quan biên tập. Dừng nhận việc vượt trần. | Hàng chờ giảm, P95 trở về ngưỡng, chi phí theo SKU được xác minh, quyền đã trả được giao hoặc có chủ xử lý. |
| Tiền lệch quyền | Dừng tạo đơn bị ảnh hưởng, giữ sự kiện đến. Đối chiếu mã giao dịch, khoản nhận, quyền và trạng thái giao hàng. | Mọi sai lệch có kết quả hoặc phiếu theo dõi. Thử lại cùng sự kiện không ghi thêm quyền. |
| Rò dữ liệu hoặc sai chủ | Thu hồi quyền liên quan, tắt chia sẻ, cô lập phạm vi và bảo quản nhật ký tối thiểu. Báo đầu mối phụ trách sự cố. | Sửa kiểm quyền tại máy chủ, kiểm lại tài khoản chéo và tệp cũ. Hoàn tất quy trình thông báo áp dụng. |
| Worker hoặc Redis mất kết nối | Giữ web đọc được, kiểm outbox chưa chuyển và lease quá hạn. Ưu tiên công việc đã trả tiền. | Phát lại bằng mã cũ, đối chiếu số việc và sổ, không có tác vụ kẹt vô chủ. |
| Mất máy chủ hoặc DB | Khôi phục DB và kho tệp vào môi trường biệt lập. Áp dụng danh sách xóa, đối soát với cổng và dừng mọi thư ngoài ý muốn. | Mục tiêu RPO 15 phút, RTO 4 giờ. Thử đăng nhập, lập số, quyền và tệp trước chuyển lưu lượng. [K14] |

Mục tiêu API cốt lõi hoạt động 99,5% mỗi tháng. Kiểm tra từ bên ngoài và theo dõi lỗi theo phiên bản. Một VPS là điểm lỗi đơn. Thử phục hồi định kỳ và sau thay đổi lớn, ghi thời gian thực tế thay vì suy từ lịch sao lưu.

> Theo dõi tỷ lệ đơn đã trả nhưng chưa giao, tỷ lệ tạo thành công, mở lại không tốn thêm phí và tần suất khiếu nại. Nhật ký sự kiện không chứa ngày sinh hoặc văn bản hội thoại.

## 20 · Mốc S02 hoàn chỉnh từ đầu đến cuối

Kịch bản diễn tập dành cho người triển khai và người nghiệm thu. Các bước dưới đây là kết quả cần đạt, chưa phải biên bản chạy thử website.

| Thứ tự | Việc cần làm | Bằng chứng cần giữ |
|---|---|---|
| 01 · Chốt phạm vi | Người dùng chọn âm hoặc dương, biết giờ hoặc chỉ biết khung. Chuyên gia duyệt quy ước Tý và nhuận trong miền hỗ trợ. | Mã quyết định, bộ ca đối chứng độc lập và danh sách trường hợp chưa hỗ trợ. |
| 02 · Duyệt UI | Dựng trạng thái nhập, sai ngày, không biết giờ, chờ, xác nhận và sửa. Duyệt vị trí nút, tiếng Việt, focus và giữ nháp. | Ảnh 360, 390, 768, 1440 px. Ghi lý do nếu thiết kế khác bản được duyệt. |
| 03 · Khóa API | Định nghĩa schema theo loại lịch, enum giờ, lỗi, phiên bản và TTL. Thống nhất ai duy trì từng tệp. | OpenAPI, ví dụ thành công và 422. Kiểm thử hợp đồng giữa client và server. |
| 04 · Làm backend | Viết test biên trước, chuẩn hóa và đổi lịch. Mã hóa bản nháp theo phiên. Gửi 31/04 trực tiếp qua API. | Nhật ký test cho thấy 422, không có nháp mới cho dữ liệu sai và không lộ ngày sinh. |
| 05 · Nối giao diện | Gửi thông tin hợp lệ, hiển thị cả hai lịch. Thử đổi khi còn chờ và quay lại từ mẫu. Không có số liệu tính ở client. | Trace cho biết phản hồi cũ bị bỏ, nháp vẫn đúng và không gọi AI. |
| 06 · Thử hỏng | Ngắt mạng, hết hạn phiên, hai tab, bật bàn phím ảo. Đo thời gian đường thành công trên staging. | Ảnh lỗi và sửa được, mã yêu cầu, kết quả quyền và số đo. Không bỏ qua ca chưa đạt. |
| 07 · Đóng mốc | Người khác kiểm tra lại từ bản sạch. Khi đạt, lưu hồ sơ duyệt, ghi cách tắt tính năng và mở S03. | Mã build, người duyệt, bằng chứng tương ứng và quyết định. Không còn lỗi chặn. |

> Mẫu giao việc. “Đọc phiếu S02, ma trận FR và quy ước đã duyệt. Hoàn thiện đúng luồng nhập và xác nhận trên staging. Kiểm cả màn hình và dữ liệu ghi. Báo phần chưa chạy. Không tự suy giờ sinh hoặc đánh dấu hoàn thành khi đang dùng dữ liệu giả.”

## 21 · S00  Nền tảng chạy được

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-web, tuvi-reports. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · Khởi tạo.

Nền tảng   /   Điều kiện chung cho toàn bộ ứng dụng

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Trang trạng thái nội bộ hiển thị phiên bản build, API, DB và khả năng xử lý nền. Từ đầu đã dùng phông tiếng Việt, bố cục và trang lỗi thật. |
| 02   API và xử lý | Cùng tên miền, proxy tách /v1 khỏi web. GET /health/live chỉ kiểm tra tiến trình. GET /health/ready kiểm tra kết nối DB và phiên bản schema. Kiểm tra worker ở kênh nội bộ. |
| 03   Dữ liệu | Khởi tạo migration, tài khoản dịch vụ riêng, log có request_id và kho lưu bằng chứng tách môi trường. Chưa lưu dữ liệu sinh. |
| 04   Lỗi và phục hồi | Dừng Redis chỉ làm gián đoạn việc nền. Dừng PostgreSQL làm readiness trả 503. Không để màn hình trắng hay lộ chuỗi kết nối. |
| 05   Kiểm tra thực tế | Khởi chạy từ kho sạch. Mở trang nội bộ, gây lỗi rồi khôi phục. Ghi mã build, thời gian, trạng thái HTTP và chứng minh log được che. |
| 06   Phát hành | Giữ trang nội bộ sau xác thực. Quay về ảnh triển khai trước nếu kiểm tra sẵn sàng thất bại. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S00. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu không thể dựng lại môi trường hoặc không biết phiên bản nào đang chạy.

## 22 · S01  Trang chủ và lá số mẫu

Phụ trách theo thứ tự phối hợp · tuvi-web, tuvi-api. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S00.

FR 01–02, 77   /   Trang lập lá số • Chế độ minh họa • Hướng dẫn và chính sách

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Trang chủ có một hành động lập lá số, một đường xem mẫu và liên kết tới hướng dẫn, chính sách, hỗ trợ. Khi biểu mẫu chưa mở, chỉ công bố xem mẫu. Giữ nhãn “Lá số minh họa” khi chuyển chế độ. |
| 02   API và xử lý | GET /v1/examples/default trả bản mẫu đã duyệt với schema dùng chung. GET /v1/pages/{slug} trả nội dung công khai đã phát hành và phiên bản. |
| 03   Dữ liệu | Lưu bản mẫu phi cá nhân, chính sách và lịch sử duyệt. Cờ is_example nằm phía máy chủ. Mã mẫu không hợp lệ cho thao tác mua, lưu thật hoặc tạo bài tính phí. |
| 04   Lỗi và phục hồi | Mẫu lỗi vẫn đọc được hướng dẫn. Hiển thị nút thử lại. Khi tích hợp S02, kiểm tra quay về biểu mẫu còn nháp. |
| 05   Kiểm tra thực tế | Kiểm tra 4 độ rộng, bàn phím, 404, đường dẫn và nhãn. Theo dõi một lượt mở mẫu không tạo đơn, hồ sơ hay phát sinh lượt AI. |
| 06   Phát hành | Quay lại bản nội dung trước. Chỉ công bố chính sách được chủ sản phẩm duyệt. Dùng lại trình vẽ ở S03. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S01. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu trang có liên kết cụt, mẫu ghi vào lịch sử cá nhân hoặc còn chính sách nháp hiển thị công khai.

## 23 · S02  Nhập ngày giờ và xác nhận

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S01.

FR 03–09   /   Dữ liệu sinh • Kiểm tra lịch • Giờ và nơi sinh • Giờ chưa chắc • Bối cảnh tự chọn • Xác nhận và sửa • Đổi lịch hai chiều

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn âm hoặc dương, giờ phút hoặc khung giờ, năm xem. Chỉ bật tháng nhuận khi hợp lệ. Trang xác nhận hiển thị cả hai lịch và nút sửa. Chưa biết giờ thì mở hướng dẫn hoặc xem mẫu. |
| 02   API và xử lý | POST /v1/charts/preview nhận dữ liệu sinh. API kiểm tra miền năm và quy ước, gọi bộ đổi lịch, trả preview_id, hai ngày, khung giờ, cảnh báo và thời điểm hết hạn. |
| 03   Dữ liệu | Bản nháp mã hóa thuộc phiên khách, tối đa 24 giờ theo đề xuất. Giữ chuỗi giờ ban đầu. Bối cảnh cá nhân tách riêng. Đổi trường liên quan làm mất hiệu lực kết quả xác nhận cũ. |
| 04   Lỗi và phục hồi | 31/04 trả 422 theo trường. Bản nháp hết hạn trả 410. Yêu cầu cũ về sau không ghi đè dữ liệu mới. Chưa có quy tắc giờ Tý thì chặn trường hợp đó. |
| 05   Kiểm tra thực tế | Kiểm tra hai chiều với nguồn độc lập, tháng nhuận không tồn tại, 22:59–01:00, đổi lịch liên tiếp, lỗi mạng rồi sửa đúng. Soát log và lịch sử trình duyệt. |
| 06   Phát hành | Phát hành riêng chức năng đối chiếu lịch khi đã kiểm chứng. Giữ nút tạo lá số sau cờ tính năng tới S03. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S02. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu ngày không hợp lệ vẫn được chấp nhận từ API hoặc lỗi khiến khách nhập lại toàn bộ biểu mẫu.

## 24 · S03  Lập và đọc 12 cung

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S02.

FR 10–14   /   Thiên bàn • Địa bàn 12 cung • An sao và vòng • Trình vẽ tương tác • Liên hệ cung

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Vẽ thiên bàn và lưới 12 cung. Người dùng chọn cung để xem sao, quan hệ và chú giải. Trên màn hình hẹp có danh sách đọc, phóng to và trở về đúng vị trí. |
| 02   API và xử lý | POST /v1/charts nhận preview_id và bản quy tắc đã xác nhận. Trả 201 với chart_version_id. GET /v1/charts/{id} đọc đúng bản gốc đã cấp cho phiên hiện tại. |
| 03   Dữ liệu | Chạy hàm thuần, kiểm 12 địa chi, 12 cung, vị trí Thân, 14 chính tinh và dấu hiệu bắt buộc. Ghi bản chụp cùng rule_version và calendar_version trong một giao dịch. |
| 04   Lỗi và phục hồi | Bấm hai lần chỉ có một kết quả. Bản quy tắc thay đổi trả 409 yêu cầu xem lại. Không hiển thị hoặc cho mua lá số thiếu dữ kiện. |
| 05   Kiểm tra thực tế | So đủ 200 mẫu duyệt độc lập trước công bố. Kiểm tra 12 lần đổi cung, từng vị trí sao trên UI khớp JSON và vận hành khi LLM tắt. |
| 06   Phát hành | Ngừng tạo mới nếu sai quy tắc. Khoanh vùng bản đã tạo theo phiên bản, giữ lịch sử có cảnh báo và lập kế hoạch sửa. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S03. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu còn một sai lệch bắt buộc trên bộ mẫu hoặc hiển thị đúng bằng cách sửa riêng dữ kiện trên trình duyệt.

## 25 · S04  Đổi năm và xuất ảnh riêng tư

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-web, tuvi-api. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S03.

FR 15–16   /   Lớp vận cơ bản • Lưu ảnh và sao chép

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn năm, bật tắt lưu tinh, chuyển giữa ảnh màu và đơn sắc. Xem trước bản đã ẩn thông tin trước khi tải hoặc sao chép. Cảnh báo khả năng suy ngược thông tin. |
| 02   API và xử lý | GET /v1/charts/{id}/periods?year=2027 trả lớp thời gian có mã kỳ. Tạo ảnh từ mô hình hiển thị đã lọc, dùng cùng bản vẽ với web. |
| 03   Dữ liệu | Lớp vận tham chiếu bản gốc và phiên bản phép tính. Không ghi lại ngày sinh vào tiêu đề tệp, metadata ảnh, URL hoặc bộ nhớ đệm dùng chung. |
| 04   Lỗi và phục hồi | Nếu chưa tải xong năm mới thì khóa xuất, giữ nhãn năm cũ. Nếu clipboard bị từ chối, cho chọn và sao chép thủ công. |
| 05   Kiểm tra thực tế | Đổi năm mười lần, đổi nhanh khi mạng chậm, so ảnh với JSON, kiểm tra chữ Việt, trường đã che và mã bản gốc không đổi. |
| 06   Phát hành | Có thể tắt riêng tác vụ xuất ảnh hoặc lớp lưu. Người dùng còn đọc được lá số gốc. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S04. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu ảnh, bản chữ hoặc tên tệp làm lộ thông tin đã chọn ẩn.

## 26 · S05  Đăng nhập, lưu và xóa hồ sơ

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-web, tuvi-reports. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S04.

FR 17, 19–20, 22–23   /   Đăng ký và truy cập • Nhận hồ sơ khách • Thư viện cá nhân • Đồng ý và mục đích • Xuất và xóa dữ liệu

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Đăng ký, xác minh, khôi phục, nhận nháp sau đăng nhập, chọn đồng ý theo mục đích, tìm hồ sơ, xuất và xóa. Có màn hình báo trước những bài và tệp bị ảnh hưởng. |
| 02   API và xử lý | POST /v1/sessions tạo phiên mới. POST /v1/profiles/claim xác minh bằng chứng phiên khách trước khi chuyển chủ. GET /v1/me/history phân trang. DELETE /v1/profiles/{id} yêu cầu xác thực lại. |
| 03   Dữ liệu | Khóa nháp để nhận đúng một lần. Ghi phiên bản đồng ý. Xóa logic chặn đọc ngay, hàng đợi dọn tệp và dữ liệu liên quan. Tách chứng từ có thời hạn lưu riêng. |
| 04   Lỗi và phục hồi | Mã khôi phục dùng lại bị chặn. Không nhận nháp của phiên khác. Đăng xuất rồi dùng nút quay lại không được thấy hồ sơ cũ. |
| 05   Kiểm tra thực tế | Hai tài khoản và hai tab, thử nhận trùng, tìm tên có dấu, ngắt mạng khi xóa, kiểm tra liên kết và bản xuất. Thử dọn lại sau khi worker chết. |
| 06   Phát hành | Đóng nhận hồ sơ mới khi dịch vụ lỗi. Duy trì đăng xuất, thu hồi quyền và tiếp nhận yêu cầu xóa. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S05. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu lấy được hồ sơ cũ sau khi phiên hoặc quyền đã bị thu hồi.

## 27 · S06  Quản trị, quy tắc và phục hồi

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-reports, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S05.

FR 73–74, 79–80   /   Phân vai • Xuất bản quy tắc • Chỉ số vận hành • Dữ liệu và khôi phục

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Bảng nội bộ theo vai trò, danh sách thay đổi luật, so sánh khác biệt, tiến độ chạy bộ mẫu và biểu đồ lỗi. Chỉ có hành động đúng thẩm quyền. |
| 02   API và xử lý | POST /v1/admin/releases tạo nháp. POST /v1/admin/releases/{id}/approve cần người duyệt khác. GET /v1/admin/metrics trả chỉ số tổng hợp. |
| 03   Dữ liệu | Gắn bản phát hành với mã nguồn, dữ liệu mẫu và kết quả test. Nhật ký gồm người thao tác, thời điểm, đối tượng, lý do. Sao lưu ra vị trí độc lập. |
| 04   Lỗi và phục hồi | Chặn tự duyệt, bản mẫu sai hoặc người duyệt mất quyền. Cảnh báo khi mất kết nối sao lưu hay hàng đợi chậm. |
| 05   Kiểm tra thực tế | Thử ma trận vai, quay lui phiên bản, diễn tập khôi phục DB và tệp. Kiểm tra lệnh xóa được áp dụng lại trước cho truy cập. |
| 06   Phát hành | Quay con trỏ về bộ quy tắc trước, vẫn giữ bản đã phát hành. Không dùng khôi phục DB để đảo một thay đổi luật. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S06. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu chỉ có bản sao lưu nhưng chưa chứng minh phục hồi và tái áp dụng xóa dữ liệu.

## 28 · S07  Tổng quan miễn phí và kho tri thức

Phụ trách theo thứ tự phối hợp · tuvi-rag, tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S06.

FR 25, 30–31, 75   /   Tổng quan miễn phí • Kho tri thức • Kiểm chứng đầu ra • Cấu hình AI

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Lá số hiện trước. Tóm tắt Mệnh–Thân có liên kết tới căn cứ. Quản trị cho duyệt tài liệu, thử mô hình, đặt ngân sách và tắt AI. |
| 02   API và xử lý | GET /v1/charts/{id}/overview trả mẫu biên tập. Nếu được phép, POST /v1/readings tạo tác vụ làm giàu. Tra theo hệ, mã quy tắc và kỳ trước khi tìm tương đồng. |
| 03   Dữ liệu | Phiên bản nguồn, quyền khai thác, prompt, mô hình, số token và mã dữ kiện đi cùng kết quả. Không lưu thông tin nhận dạng trong chỉ mục tri thức. |
| 04   Lỗi và phục hồi | Thiếu nguồn, sai cung hoặc quá ngân sách thì giữ mẫu có nhãn rõ ràng. Không xuất bản văn bản AI chưa kiểm chứng. |
| 05   Kiểm tra thực tế | Tắt kết nối AI, kiểm tra vẫn đọc được. Dùng mẫu sai sao, sai năm và nguồn bị thu hồi. Đo riêng tỷ lệ đúng căn cứ và thời gian trả lời. |
| 06   Phát hành | Tắt sinh mới hoặc quay lại bộ nguồn trước. Giữ lá số miễn phí và bài cũ còn hợp lệ. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S07. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu một bài dẫn sai căn cứ vẫn xuất hiện hoặc tắt AI làm mất lá số.

## 29 · S08  Đọc sâu, chat và báo lỗi

Phụ trách theo thứ tự phối hợp · tuvi-rag, tuvi-web, tuvi-api. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S07.

FR 26, 28–29, 32, 72   /   Luận từng cung • Chuyên đề trả lẻ • Chat theo lá số • Chất lượng và báo lỗi • Tiếp nhận phản ánh

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn 12 cung hoặc ba chuyên đề. Hiển thị nội dung được mở, giới hạn, câu hỏi gợi ý và báo lỗi có mã. Chạy bằng quyền thử trên staging trước S09. |
| 02   API và xử lý | POST /v1/readings và /v1/threads/{id}/messages. GET /v1/jobs/{id} trả tiến độ. POST /v1/tickets ghi phản ánh tối thiểu và trạng thái theo dõi. |
| 03   Dữ liệu | Phiên chat khóa theo chủ, bản lá số và bối cảnh. Giữ lượt trước khi xếp việc. Ghi bài đã kiểm tra và chốt lượt cùng giao dịch. Trả lượt khi thất bại cuối. |
| 04   Lỗi và phục hồi | Mất mạng tra lại bằng mã tin cũ. Đổi hồ sơ mở phiên riêng. Hết lượt báo trước, không tự trừ tiền. Không để quyền thử hiện ở production. |
| 05   Kiểm tra thực tế | Đủ bộ 100 câu chuẩn, 30 câu thiếu nguồn, 30 câu gây nhiễu. Kiểm tra một lần sửa, một lần ghi phí, phiếu hỗ trợ và quyền đọc lại. |
| 06   Phát hành | Tắt chat độc lập với đọc bài đã mua. Phiếu hỗ trợ phải còn truy cập nếu hệ AI ngừng. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S08. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu đổi người nhưng ngữ cảnh cũ vẫn đi vào cuộc trò chuyện mới.

## 30 · S09  Mua trực tiếp và đối soát

Phụ trách theo thứ tự phối hợp · tuvi-billing, tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S08.

FR 57–60, 64, 76   /   Danh mục và báo giá • Mua trực tiếp • Xác nhận giao dịch • Cấp quyền nội dung • Đối soát và hoàn • Quản trị thương mại

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Bảng giá, xác nhận đúng hồ sơ và kỳ, QR có thông tin sao chép, chờ tiền, quá hạn, đã trả, cần đối soát. Nhân viên tra đơn và duyệt hoàn theo vai. |
| 02   API và xử lý | POST /v1/quotes, POST /v1/orders, GET /v1/orders/{id}, POST /v1/payments/webhook. Xác thực sự kiện và dữ liệu khoản tiền theo hợp đồng cổng. |
| 03   Dữ liệu | Chốt giá VND nguyên. Khóa đơn và phạm vi quyền. Ghi giao dịch, quyền và outbox cùng giao dịch DB. Khoản tiền khác cho đơn đã trả vào đối soát. |
| 04   Lỗi và phục hồi | Không cấp quyền từ màn hình chuyển hướng. Khi mất webhook, dùng thông tin từ cổng để đối soát. Hoàn chỉ kết thúc khi có xác nhận, không chỉnh trực tiếp sổ. |
| 05   Kiểm tra thực tế | Phát lại cùng sự kiện 10 lần, hai tab với hai khóa, trả thừa, thiếu và muộn. Kiểm tra số khoản tiền, quyền, tác vụ và log hoàn. |
| 06   Phát hành | Tắt tạo đơn mới khi lỗi. Giữ tiếp nhận webhook, đối soát và truy cập đơn cũ. Chỉ mở sản phẩm thực sự giao được. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S09. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu có khoản tiền thử chưa được giải trình hoặc phát lại sự kiện làm tăng số quyền.

## 31 · S10  Giao báo cáo PDF và thông báo

Phụ trách theo thứ tự phối hợp · tuvi-reports, tuvi-web, tuvi-api. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S09.

FR 65–69   /   Cấu hình báo cáo • Xử lý nền • Theo dõi tiến độ • Tạo và tải tệp • Thông báo

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Trang theo dõi có mục lục dự kiến, chương đã xong, trạng thái hiện tại, mở lại và tải. Thư chỉ dẫn về tài khoản, không chứa lá số. |
| 02   API và xử lý | POST /v1/reports theo quyền. GET /v1/jobs/{id} lấy trạng thái. GET /v1/reports/{id}/download kiểm chủ, quyền còn hiệu lực, tệp sẵn sàng và trả luồng tệp. |
| 03   Dữ liệu | Đóng băng mã bản mẫu và danh sách chương. Khóa từng chương, lưu kiểm tra toàn vẹn, xuất tệp riêng tư, cập nhật ready rồi mới phát sự kiện thông báo. |
| 04   Lỗi và phục hồi | Ngắt ở chương 4 tiếp tục từ phần hỏng. Lỗi email không làm mất PDF. Thu hồi quyền khi đang dựng phải chặn giao. Tệp lỗi chặn tải. |
| 05   Kiểm tra thực tế | Kiểm phông, mục lục, trang cuối, năm và căn cứ. Mua bằng giao dịch thử rồi rời trang, tải lại hai lần. Xác nhận không phát sinh bài hoặc khoản tiền mới. |
| 06   Phát hành | Đóng SKU PDF khi không giao được. Cấp lại tệp đúng phiên bản hoặc xử lý hoàn theo chính sách đã duyệt. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S10. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu đơn đã trả có thể mất trong lúc xử lý hoặc thư lỗi làm sinh lại toàn bộ tệp.

## 32 · S11  Đăng nhập Google, chia sẻ và kiến thức

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S10.

FR 18, 21, 24, 78   /   Đăng nhập Google • Ghim và phân nhóm • Chia sẻ có kiểm soát • Thư viện kiến thức

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Đăng nhập Google, chọn đúng tài khoản, ghim hồ sơ, lọc lịch sử, tạo bản xem trước chia sẻ và thu hồi. Công khai bài kiến thức đã duyệt. |
| 02   API và xử lý | Bổ sung OIDC với kiểm tra state, nonce, PKCE theo thư viện. POST /v1/shares chốt trường và hạn. DELETE /v1/shares/{id} thu hồi. GET /v1/articles trả bài công khai. |
| 03   Dữ liệu | Khóa nhà cung cấp và mã chủ thể duy nhất. Một ghim mỗi chủ. Chia sẻ bằng mã ngẫu nhiên, giới hạn trường, kiểm quyền từng lần. Bài CMS không tự vào RAG. |
| 04   Lỗi và phục hồi | Không tự gộp theo email. Xóa ghim không tự chọn người khác. Link hết hạn trả trang trung tính. Không nạp mã theo dõi bên thứ ba trên trang chia sẻ. |
| 05   Kiểm tra thực tế | Hủy xác thực, ghim hai tab, chia sẻ rồi thu hồi khi đang xem, kiểm sitemap và đường dẫn công khai không chứa thông tin hồ sơ. |
| 06   Phát hành | Tắt riêng đăng nhập bổ sung hoặc chia sẻ. Giữ đăng nhập email và công cụ thu hồi. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S11. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu một quyền chia sẻ hết hạn vẫn đọc được hoặc hồ sơ riêng bị đưa vào sitemap.

## 33 · S12  Tra sao và diễn tiến theo kỳ

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-web, tuvi-rag. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S11.

FR 27, 33–36   /   Tra cứu từng sao • Đại vận • Tiểu vận và lưu niên • Nguyệt vận • Điểm và báo cáo năm

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn sao, xem vai trò theo cung, chặng vận, năm, tháng âm và cờ nhuận. Biểu đồ có bảng chữ thay thế, năm đang chọn và phần giải thích điểm. |
| 02   API và xử lý | GET /v1/charts/{id}/periods với kind, year, month, leap. GET /v1/stars/{code} cho từ điển. Luận riêng yêu cầu quyền gắn kỳ. |
| 03   Dữ liệu | Khóa kỳ không nhập nhằng. Điểm lấy từ phiên bản trọng số đã duyệt. Thiếu yếu tố bắt buộc hoặc tổng trọng số bằng 0 trả chưa đủ căn cứ. |
| 04   Lỗi và phục hồi | Khi đổi năm thì bỏ chọn tháng nhuận không còn tồn tại. Không thể hiện điểm là xác suất. Đạt giới hạn tạo mới vẫn cho xem bài cũ. |
| 05   Kiểm tra thực tế | Thử hai tuổi ranh đại vận, năm giao lịch và hai tháng cùng số. Đổi kỳ nhanh không hiển thị lẫn. Đối chiếu từng điểm với thành phần. |
| 06   Phát hành | Tắt phần điểm nếu quy tắc chưa ổn định. Giữ từ điển và dữ liệu đã được kiểm chứng. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S12. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu tháng thường và nhuận bị trộn hoặc điểm không giải thích được.

## 34 · S13  Sổ xu, thẻ và giỏ sản phẩm

Phụ trách theo thứ tự phối hợp · tuvi-billing, tuvi-api, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S12.

FR 61–63, 70   /   Xu và sổ giao dịch • Mã ưu đãi • Thẻ và lượt tặng • Giỏ và bộ sản phẩm

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Tách nạp xu, dùng mã, mua quyền, số dư có thể chi, lượt tặng, thẻ 30 ngày và đơn nhiều sản phẩm. Mỗi dòng chỉ rõ hồ sơ và thời hạn. |
| 02   API và xử lý | POST /v1/wallet/topups, /v1/vouchers/redeem, /v1/orders và GET /v1/wallet. Chốt tổng tiền và đơn vị theo báo giá phía máy chủ. |
| 03   Dữ liệu | Sổ chỉ ghi nối tiếp với mã nguồn giao dịch. Giữ và nhả tách biệt. Đặt duy nhất mã và người nhận. Khóa số dư khi chi. Phân bổ giảm giá trên từng dòng. |
| 04   Lỗi và phục hồi | Gửi lại không cộng trùng. Một dòng không giao được không chặn dòng khác. Phân biệt hoàn tiền VND, nhả xu và hoàn lượt. Không tự gia hạn. |
| 05   Kiểm tra thực tế | Hai lệnh đồng thời tiêu số dư cuối, dùng mã hai lần, thời điểm đúng lúc thẻ hết hạn, hoàn một dòng. Kiểm sổ trước và sau. |
| 06   Phát hành | Dừng nạp và chi riêng khi lệch sổ. Chạy đối soát, ghi điều chỉnh có duyệt, bảo toàn quyền hợp lệ. Rà soát điều kiện kinh doanh trước bật. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S13. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu có thể tiêu vượt số dư hoặc nhập lại mã dùng một lần.

## 35 · S14  Lịch chung và Nhật hạn cá nhân

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-web, tuvi-rag. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S13.

FR 37–38   /   Lịch tháng • Nhật hạn cá nhân

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Trang tháng công khai có hôm nay, âm dương, chú giải. Chuyển sang hồ sơ ghim cho cung động, bài cá nhân, chọn mua ngày lẻ hoặc dùng thẻ. |
| 02   API và xử lý | GET /v1/calendar/month phục vụ lịch chung. GET /v1/charts/{id}/days/{date} cho lớp cá nhân. POST /v1/readings kiểm quyền theo ngày. |
| 03   Dữ liệu | Tách khóa đệm công khai theo tháng, bản lịch và quy ước. Bản cá nhân gắn chủ, hồ sơ, ngày địa phương và quyền. Thẻ kiểm theo khoảng gồm đầu, loại cuối. |
| 04   Lỗi và phục hồi | Khi sang ngày trong phiên, yêu cầu xác nhận ngày mới. Mất quyền vẫn xem lịch chung. Chặn thanh toán lẻ nếu quyền thẻ đã bao phủ. |
| 05   Kiểm tra thực tế | Đổi ngày qua giao thừa, chuyển hai hồ sơ, thử thẻ lúc hết hạn và mở lại bài đã mua. Không lẫn dữ liệu trong nội dung công khai. |
| 06   Phát hành | Tắt chiếu cá nhân độc lập với lịch. Không nhận đơn mới cho ngày không phục vụ được. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S14. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu thẻ đang bao phủ nhưng thao tác xem ngày vẫn yêu cầu mua thêm.

## 36 · S15  So sánh hai hồ sơ và hỏi đáp

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-engine, tuvi-web, tuvi-rag. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S14.

FR 41–46   /   Hai hồ sơ • Bối cảnh và vai trò • Hai lá số song song • Radar tương hợp • Luận cặp • Chat cho cặp

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Mời người thứ hai, xác nhận phạm vi, đổi vai, chọn một trong sáu bối cảnh, so hai bảng, radar, tổng quan và 11 mục sâu. Chat chỉ trong phạm vi chung. |
| 02   API và xử lý | POST /v1/comparisons tạo lời mời. POST /v1/comparisons/{id}/accept xác nhận. GET /v1/comparisons/{id} kiểm lại quyền từng bên. Thu hồi có hiệu lực ở lần đọc sau. |
| 03   Dữ liệu | Khóa điểm theo cặp chuẩn hóa. Khóa diễn giải thêm thứ tự vai và bối cảnh. Dữ kiện có nhãn A hoặc B. Không đưa lịch sử cá nhân vào hội thoại chung. |
| 04   Lỗi và phục hồi | Mất quyền B làm dừng tác vụ, chặn chia sẻ, xử lý lượt hoặc giao hàng theo chính sách. Không dùng điểm để ra quyết định nhân sự. |
| 05   Kiểm tra thực tế | Thử đảo A/B, thay người, từ chối lời mời, rút quyền lúc đang tạo báo cáo và khi chat. Điểm đối xứng giữ nguyên, đại từ phải đổi. |
| 06   Phát hành | Hủy phát hành theo phạm vi ảnh hưởng. Đảm bảo hồ sơ cá nhân và công cụ thu hồi vẫn hoạt động. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S15. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu có căn cứ hoặc phát ngôn của A bị gán cho B.

## 37 · S16  Tìm và so sánh ngày theo công việc

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S15.

FR 39–40   /   Tìm ngày theo việc • So sánh và tra lịch

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn việc, khoảng ngày, giờ tùy chọn, điểm tối thiểu. Đặt 2–3 ngày cạnh nhau, xem lý do trái chiều và tra năm âm. |
| 02   API và xử lý | POST /v1/calendar/search nhận điều kiện, POST /v1/calendar/compare nhận các ngày khác nhau. Không yêu cầu hồ sơ riêng để tra lịch chung. |
| 03   Dữ liệu | Lưu phiên bản bảng tiêu chí theo việc. Lọc kiêng kỵ trực tiếp trước khi xếp hạng. Ghi nguồn từng yếu tố và giải thích khi thiếu dữ liệu. |
| 04   Lỗi và phục hồi | Quá 62 ngày tính cả hai đầu hoặc ngày trùng trả 422. Khi không có ngày phù hợp, cho sửa bộ lọc và giữ lựa chọn. |
| 05   Kiểm tra thực tế | Thử 62 và 63 ngày, trước Tết, tháng nhuận, tiêu chí xung đột và bảng trống. Không đánh đồng thiếu dữ kiện với điểm 0. |
| 06   Phát hành | Có thể tắt một loại công việc nếu sai nguồn. Giữ tra lịch cho các loại khác. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S16. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu ngày thiếu căn cứ bị xếp hạng như đã có đủ dữ liệu.

## 38 · S17  Đối chiếu nhóm có quyền chia sẻ

Phụ trách theo thứ tự phối hợp · tuvi-api, tuvi-engine, tuvi-rag. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S16.

FR 47–48   /   So sánh nhóm • Hạn mức và lịch sử nhóm

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chọn 2–5 người để đối chiếu, 3–5 người để luận nhóm. Hiện ma trận, số lượt còn lại và cảnh báo về giới hạn diễn giải. |
| 02   API và xử lý | POST /v1/comparison-groups kiểm quyền từng người, số thành viên và hạn mức trước khi tạo việc. GET theo mã nhóm kiểm quyền lại. |
| 03   Dữ liệu | Tạo cặp không thứ tự một lần. Khóa kết quả theo tập phiên bản, vai, mục tiêu và bối cảnh. Không làm lộ dữ liệu gốc qua tổng hợp. |
| 04   Lỗi và phục hồi | Một thành viên rút quyền thì chặn bản chung cũ, cho tạo phiên mới nếu phù hợp. Vượt lượt trả mốc mở lại. Không tự tái sử dụng bài bị thu hồi. |
| 05   Kiểm tra thực tế | Năm người đúng mười cặp. Thử tên trùng, cùng hồ sơ hai lần, hai lệnh cùng hạn mức cuối và một người rút giữa lúc tính. |
| 06   Phát hành | Tắt tạo nhóm mới, ưu tiên thu hồi liên kết, bảo toàn các quyền cá nhân còn hợp lệ. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S17. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu bản tổng hợp mới còn suy luận từ dữ liệu của người rút quyền.

## 39 · S18  Bát Tự và báo cáo kết hợp

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-rag, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S17.

FR 49–52   /   Chuyển hệ • Bốn trụ • Phân tích Bát Tự • Vận và báo cáo song hệ

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Chuyển hệ trên một hồ sơ, xác nhận độ chính xác giờ gần ranh tiết khí. Hiện bốn trụ, Nhật Chủ, quan hệ, ngũ hành, vận và phần so sánh. |
| 02   API và xử lý | POST /v1/charts với system riêng. Dùng lại dữ liệu đã chuẩn hóa, chuyển sang bộ tính Tứ Trụ có phiên bản và phép xác định tiết khí riêng. |
| 03   Dữ liệu | Bản chụp Tử Vi và Bát Tự là hai đối tượng. Mỗi nhận định có nhãn hệ. Khởi vận, năm, tháng theo quy tắc đã ký, không dùng trực tiếp tháng âm. |
| 04   Lỗi và phục hồi | Thiếu độ chính xác để xác định trụ thì hỏi lại. Nếu chưa thống nhất quy tắc dụng thần, bỏ riêng phần đó. Hiện khác biệt giữa các hệ trung thực. |
| 05   Kiểm tra thực tế | Dùng bộ mẫu độc lập quanh Lập Xuân, đổi tiết, giờ và ngày. Kiểm chuyển hệ không sửa bản trước và không tính phí hai lần. |
| 06   Phát hành | Đóng Bát Tự hoặc mẫu kết hợp theo phiên bản. Tử Vi đơn hệ tiếp tục phục vụ. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S18. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu hệ Tứ Trụ tự lấy tháng âm thay cho quy ước tiết khí.

## 40 · S19  Gieo quẻ và tra 64 quẻ

Phụ trách theo thứ tự phối hợp · tuvi-engine, tuvi-web, tuvi-api. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S18.

FR 53–56   /   Gieo quẻ • Kết quả và hào động • Từ điển 64 quẻ • Lưu và hết hạn quẻ

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | Cho gieo nhanh hoặc từng lần, tắt chuyển động, đọc từ dưới lên, xem quẻ chủ và quẻ biến, tìm trong từ điển, in, sao chép và lưu chủ động. |
| 02   API và xử lý | Bộ gieo cục bộ ghi từng bước của một lượt. POST /v1/casts khi chọn lưu. GET /v1/hexagrams tra cứu. DELETE /v1/casts/{id} xóa sớm. |
| 03   Dữ liệu | Ghi sáu tổng 6–9 và bản quy tắc. Chỉ đổi hào 6, 9. Câu hỏi tùy chọn tách khỏi nguồn ngẫu nhiên. Bản lưu riêng có thời hạn đề xuất 30 ngày. |
| 04   Lỗi và phục hồi | Nhấn hai lần không sinh hai hào. Đổi chế độ giữ phần cũ. Hết hạn không khôi phục câu hỏi. Không tự đồng bộ bản tạm. |
| 05   Kiểm tra thực tế | Kiểm 64 tổ hợp tĩnh, toàn bộ 4.096 chuỗi giá trị hào và xác suất mô phỏng theo quy ước. Thử khóa mạng giữa lượt và xóa trước hạn. |
| 06   Phát hành | Giữ tra từ điển khi dừng gieo. Bản dịch phải có quyền khai thác, nội dung được duyệt và phạm vi dịch vụ được rà soát trước phát hành. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S19. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu thay chế độ làm thay hào cũ hoặc câu hỏi được lưu mà khách chưa chọn.

## 41 · S20  Thư viện mẫu báo cáo nâng cao

Phụ trách theo thứ tự phối hợp · tuvi-reports, tuvi-rag, tuvi-billing, tuvi-web. Duyệt độc lập bởi tuvi-review. Mốc trước theo kế hoạch · S19.

FR 71   /   Thư viện mẫu nâng cao

| Lớp công việc | Kết quả phải đạt |
|---|---|
| 01   Giao diện | So cấp độ, mục lục, số hồ sơ và hệ cần dùng. Xem mẫu giả lập, chọn đầu vào, xác nhận giá và tải từng báo cáo khi hoàn tất. |
| 02   API và xử lý | GET /v1/report-templates trả lược đồ đầu vào. POST /v1/quotes từ chối thiếu quyền hoặc thiếu hồ sơ trước khi tạo đơn. Dùng lại tác vụ của S10. |
| 03   Dữ liệu | Chốt phiên bản template, SKU, từng bản lá số và quyền chia sẻ. Mỗi chương chỉ dùng dữ kiện thích hợp. Phiên bản mới không đổi đơn đang chạy. |
| 04   Lỗi và phục hồi | Hồ sơ B bị rút quyền làm dừng chương liên quan. Một báo cáo thất bại không che các tệp đã giao của gói khác. |
| 05   Kiểm tra thực tế | Thử các mẫu một người, hai người, hai hệ, gói nhiều dòng, thay mẫu khi đang chạy. So đúng số chương, căn cứ và khả năng mở lại. |
| 06   Phát hành | Vô hiệu hóa mẫu mới hoặc tắt SKU, duy trì truy cập bản hợp lệ đã mua và xử lý các đơn chờ theo chính sách. |

### Bàn giao

Ghi mã build, bằng chứng đầu vào và đầu ra, thao tác thử lại, kiểm tra quyền và kết quả đo vào hồ sơ S20. Đối chiếu từng FR với ma trận trong gói dự án. Ghi riêng những bước cần dịch vụ ngoài hoặc người duyệt chuyên môn.

> Chưa được xem là hoàn tất nếu thay mẫu làm thay đổi đơn cũ hoặc cho đặt khi chưa đủ hồ sơ cần thiết.

## 42 · Tài liệu kỹ thuật và cách sử dụng

Các mục K là tài liệu kỹ thuật để đối chiếu khi triển khai. Mốc, ngưỡng, quy ước UX và tên API trong sổ tay là đề xuất cho dự án Tử Vi AI. Kiểm tra lại theo phiên bản thư viện mà dự án thực sự dùng.

**K1** [Next.js · Self-hosting](https://nextjs.org/docs/app/guides/self-hosting) — Proxy trước web và hành vi lưu đệm.

**K2** [FastAPI · Deployment](https://fastapi.tiangolo.com/deployment/concepts/) — Tiến trình, khởi động và triển khai.

**K3** [W3C · WCAG 2.2](https://www.w3.org/TR/WCAG22/) — Khả năng tiếp cận và độ tương phản.

**K4** [Playwright · Visual comparisons](https://playwright.dev/docs/test-snapshots) — Kiểm soát môi trường khi so ảnh.

**K5** [PostgreSQL · Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — Khóa và điều kiện toàn vẹn dữ liệu.

**K6** [OWASP · Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) — Cách ly nội dung ngoài và giới hạn quyền AI.

**K7** [OWASP · Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — Kiểm quyền trên từng yêu cầu.

**K8** [OWASP · CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — Bảo vệ thao tác ghi dùng cookie phiên.

**K9** [payOS · API](https://payos.vn/docs/api/) — Hợp đồng thanh toán và xác minh sự kiện.

**K10** [AWS · Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) — Ghi sự kiện cùng thay đổi nghiệp vụ.

**K11** [Celery · Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) — Tác vụ lặp, retry và lỗi worker.

**K12** [Amazon S3 · Presigned URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) — Thời hạn và giới hạn của URL ký sẵn.

**K13** [Docker · Compose in production](https://docs.docker.com/compose/how-tos/production/) — Cấu hình và cập nhật bản chạy.

**K14** [PostgreSQL · PITR](https://www.postgresql.org/docs/current/continuous-archiving.html) — Sao lưu và khôi phục theo thời điểm.

### Các tệp trong gói triển khai

Mỗi phiếu Sxx có đủ tiêu chí FR chi tiết cùng mẫu giao việc ở cuối. Dùng plan.json để kiểm tra thứ tự. Bộ kiểm tra chỉ xác minh cấu trúc hồ sơ và tệp bằng chứng, không thay người kiểm thử hoặc người duyệt.

Nguồn nội bộ gồm tài liệu TuVi-AI-Requirements-HLD bản 1.0, ma trận requirements.md của TuVi-AI-Agent-Kit và tám mô tả vai trò. Khi thay đổi yêu cầu, sửa nguồn và các phiếu bị ảnh hưởng trong cùng đợt duyệt.

> Mở đầu bằng S00 trên môi trường thử, tiếp đến S01 và S02. Trước S03 cần xác nhận trường phái, phạm vi lịch, quy tắc giờ Tý, tháng nhuận và nguồn bộ đối chứng. Không tự tạo đáp án để lấp khoảng trống này.

## 43 · Hai màn hình cần duyệt cả hai phía

Hai phác thảo chỉ thể hiện vùng tương tác chính. Dùng để duyệt nội dung, thao tác tiếp theo và trạng thái tương ứng trên máy chủ trước khi dựng giao diện thật.

**S02 · Thông tin sinh** — Dương lịch đang chọn. Nhóm ngày, tháng, năm hiển thị 31 / 04 / 2000. Trường ngày được đánh dấu và có lời nhắc “Tháng 4 có 30 ngày. Hãy kiểm tra lại ngày sinh.” Giờ 23:10 và múi giờ Việt Nam vẫn còn. Nút chính “Kiểm tra thông tin”.

**S09 · Luận giải chuyên sâu** — Mã đơn TV-0027. Thông báo “Đã thanh toán. Bạn không cần chuyển tiền lại.” Ba bước nhận đơn, xác nhận tiền và chuẩn bị bài. Nút chính “Về Lịch sử” và nút phụ “Liên hệ hỗ trợ”.

| Tình huống | API và dữ liệu | Điều phải nhìn thấy khi thử |
|---|---|---|
| S02 · Ngày sai | Kiểm tra ngay tại form. Khi gửi trực tiếp, API trả 422. Không tạo preview_id hay ghi hồ sơ lỗi. | Con trỏ về ngày, lỗi được đọc, giờ còn nguyên. Sửa thành 30/04 và gửi lại, phản hồi cũ không xóa dữ liệu vừa sửa. |
| S09 · Tiền đã xác nhận | Đọc lại đơn có quyền hợp lệ và bài đang xử lý. Worker tiếp tục với cùng mã việc. Cấm dùng URL chuyển hướng làm bằng chứng đã nhận tiền. | Tải lại vẫn cho thấy đã thanh toán. Mở Lịch sử thấy đúng đơn. Khi có bài, nút chính đổi thành “Đọc ngay”. Nếu lỗi kéo dài, giữ mã hỗ trợ. |

> Dữ liệu minh họa. Khi nghiệm thu, chụp giao diện thật ở cả bốn kích thước, đối chiếu với kết quả máy chủ cùng bản chạy và dùng hồ sơ thử không chứa thông tin cá nhân thật.
