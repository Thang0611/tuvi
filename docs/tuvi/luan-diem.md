# Lớp luận điểm, bản đồ lá số và bài luận bản 2

Lập ngày 02/01/2027, trước khi sửa mã, trên nhánh `work/doc-la-so` từ `7c9dd96`. Đây cũng là commit production đang chạy. Việc theo hai đợt A và B của kế hoạch trải nghiệm do chủ dự án giao.

## Vì sao phải thêm một lớp

Đo trên 40 lá số giả với gói sách đang phục vụ: số câu sách đủ điều kiện gửi cho mô hình, tính trung vị mỗi cung, là 2 ở Quan Lộc, 1 ở Phu Thê, Thiên Di và Nô Bộc, 0 ở Tật Ách (cả 40 lá). Mô hình chỉ được viết từ những câu đó nên bài ngắn và chung chung. Đổi lời nhắc không sửa được việc này.

Lớp luận điểm là kiến thức viết sẵn bằng lời của dự án, mỗi ý gắn với điều kiện trên lá số: sao nào, sáng hay tối, hóa nào, Tuần hay Triệt, cặp sao nào, kiểu người nào ở Mệnh. Ba nơi dùng chung: bản đồ miễn phí, bài AI, PDF.

- Dữ liệu: `src/domain/points/*.toml`. Mã ghép: `src/domain/points/__init__.py`. Phiên bản: `POINTS_VERSION`.
- Không chép câu sách, không nêu tên sách, tác giả hay số trang trong phần người đọc thấy. Chủ dự án yêu cầu ngày 02/01/2027.
- Mỗi ý sâu có `can_cu`: `sach` là hợp với ít nhất một sách trong thư viện, `kinh_nghiem` là hiểu biết chung chưa có sách đỡ. Cột này chỉ dùng nội bộ và để tính trạng thái căn cứ.
- Nhãn nguồn tạo nói đúng sự thật: bản đồ là "ghép từ lá số của bạn theo bộ luận điểm của Tử Vi AI", bài luận là "AI viết từ dữ kiện lá số". Không nói có chuyên gia đọc riêng.

## Chỗ đổi hợp đồng

| Mã | Đợt | Đổi gì | Tệp |
|---|---|---|---|
| C1 | A | Thêm `GET /v1/charts/{id}/map` và `GET /v1/profiles/{id}/map`, lỗi mới `MAP_UNAVAILABLE`. Chạy thuần bằng mã, không cần kho sách, không gọi AI | `contracts/openapi.yaml`, `apps/api/chart_map.py`, `apps/api/main.py`, `apps/api/profiles.py`, `ops/nginx-http.conf`, `ops/nginx-routes.conf`, `.dockerignore` |
| C2 | B | Gói đã lưu có thêm `plan` bản 2. `statements` giữ nguyên để việc rút câu sách vẫn chạy | `src/application/essay.py`, `src/adapters/readings.py` |
| C3 | B | `article` của API có thêm dạng `version: 2`: tóm tắt, các phần có tiêu đề, đoạn văn, lý do, dữ kiện. Bài bản 1 vẫn mở được | `contracts/openapi.yaml`, `apps/web/lib/readings.ts` |
| C4 | B | Lời nhắc viết `luan-1` và lời nhắc đọc lại `soat-6`. Chọn ở trang cài đặt AI như các bản trước. Từ `luan-diem-3` cả 12 cung theo lối mới; `cung-2` còn lại làm đường quay về | `src/application/reading.py`, `src/application/rereading.py` |
| C5 | B | Bảng bài luận có thêm `coverage` cho từng cung | `apps/api/readings.py` |
| C6 | B | Bài bản 2 gửi tên sao và độ sáng của cung cho AI. Lời xin đồng ý phải nói rõ, nên `ai_processing` có phiên bản mới và khách được hỏi lại | `src/application/profiles.py`, `apps/web/lib/accounts.ts` |
| C7 | B | PDF có hai mẫu mới `bao-cao-2` và `song-he-2`: đủ mười hai cung, cung chưa có bài thì in phần giải nghĩa của bản đồ kèm trạng thái. Hai mẫu cũ chỉ còn để mở báo cáo đã làm | `src/application/report.py`, `report_templates.py`, `report_book.py`, `apps/worker/bao-cao-2.typ` |
| C8 | B, C | Chat vẫn từ chối câu hỏi về bệnh và Tật Ách. Từ đợt C, khi bật `luan-1`, lời đáp viết từ luận điểm theo `hoi-3` và `article` của câu hỏi có thể là bản 2 | `src/application/answering.py`, `src/application/chat.py`, `contracts/openapi.yaml`, `apps/web/lib/threads.ts` |
| C9 | B | Bảng giá: Tật Ách không bán riêng và không tính vào giá. Ai mở Trọn lá số thì được viết bài này kèm theo, trường `gifts` của danh sách sản phẩm nói rõ điều đó | `src/application/shop.py`, `src/adapters/shop.py`, `apps/api/shop.py`, `apps/web/app/shop-prices.tsx`, `shop-shelf.tsx` |

API tổng quan cũ (`/overview`) giữ nguyên. Trang quản trị và PDF còn dùng nó.

### `GET /map`

```text
chart_version_id, rules_version, points_version, origin: "template"
highlights: tới 3 mục {palace, name, title, text}
palaces: đủ 12 mục, theo thứ tự cung trên lá số kể từ Mệnh
  id, name, question, about
  coverage: ready | partial | insufficient
  limits: câu nói rõ phần nào chưa đọc được, hoặc null
  facts: [{id, text}]
  points: [{id, title, tone: sang | toi, text, example, why, tip, facts: [{id, text}]}]
```

`ready` khi ý chính của cung có sách đỡ. `partial` khi có ý đọc được nhưng ý chính mới dựa vào hiểu biết chung. `insufficient` khi chưa có ý nào; trang vẫn hiện dữ kiện.

### `plan` trong gói bản 2

```text
version: 2, points_version, palace, coverage
points: 3–7 mục {id: "P1", key, title, tone, lead, judgment, why, when, scene, tip, fact_ids}
around: ba cung liên quan nhất, mỗi cung một ý chính, để bài nối cung này với cả lá số
seats, seat_ids: sao và độ sáng của các cung được phép nhắc
facts: {id: câu dữ kiện}
```

`statements` là tối đa 8 câu trong kho sách nói về chính cung này hoặc ba cung liên quan. Mô hình đọc chúng như ghi chép nghề, không được nói là lấy từ sách. Câu hai phía trái nhau, câu nói chung cho mọi người và câu đã cắt chữ nặng bị bỏ.

Mô hình trả `{summary, sections: [{title, paragraphs, point_ids, note_ids}], follow_ups}`. Mã kiểm ở `src/domain/knowledge/essay.py`: đủ các ý chính, không ý lạ, tên sao và độ sáng có trong gói, không nhắc sách, không bệnh, không tuổi thọ, không thời điểm, không hứa chắc. Sau đó mô hình thứ hai đọc lại theo `soat-6`.

API trả `{version: 2, summary, sections: [{title, paragraphs, why: [{title, text}], facts: [{id, text}]}], follow_ups, coverage, limits, points_version, withdrawn}`.

### Công tắc

`luan-1` ở trang cài đặt AI là công tắc duy nhất. Khi chọn bản này, cả 12 cung theo lối mới và ba chuyên đề viết theo `chu-de-2`, hỏi đáp theo `hoi-3`. Khi chọn `cung-2`, hai phần này về lại `chu-de-1` và `hoi-1`. Production bật `luan-1` từ ngày 02/01/2027. Chọn lại `cung-2` là về như cũ, bài đã viết vẫn đọc được.

## Đợt C

`luan-diem-2` thêm Mệnh, Phu Thê và Tài Bạch. `luan-diem-3` thêm bảy cung còn lại, nên `DEEP` là cả 12 cung và lớp ý chung `lien.toml` không còn. Mệnh có thêm hai loại ý: Thân cư ở cung nào, và bốn cung Mệnh, Tài Bạch, Quan Lộc, Thiên Di cùng hợp thành thế gì. Không đổi hợp đồng API, không có migration.

Đo trên 40 lá số giả, trung vị mỗi cung:

| Cung | Số ý | Số ký tự |
|---|---|---|
| Mệnh | 8 | 4.268 |
| Phu Thê | 7 | 3.620 |
| Tài Bạch | 7 | 3.403 |
| Phụ Mẫu | 7 | 2.975 |
| Phúc Đức | 7 | 2.819 |
| Điền Trạch | 6 | 2.440 |
| Nô Bộc | 7 | 2.865 |
| Thiên Di | 6 | 2.643 |
| Tử Tức | 7 | 2.613 |
| Huynh Đệ | 7 | 2.702 |
| Quan Lộc, để so | 6 | 3.130 |
| Tật Ách, để so | 7 | 3.019 |

Trước đợt này bảy cung sau có 281 đến 413 ký tự. Nô Bộc và Tử Tức ở mức `partial`: sách chỉ nói Nô Bộc theo nhóm sao và nói Tử Tức theo số con, nên ý của từng chính tinh ở hai cung này dựa vào hiểu biết chung và trang ghi rõ như vậy.

Mệnh, Phu Thê, Tài Bạch, Thiên Di và Tử Tức mỗi cung đã có một bài do AI thật viết trên lá số giả, giá 0,0044 đến 0,0070 USD. Năm cung Phụ Mẫu, Phúc Đức, Điền Trạch, Nô Bộc, Huynh Đệ mới qua máy viết giả lập, mỗi cung 40 lá số. Cung ngồi vào `DEEP` chỉ khi đã có đủ tệp riêng, 24 cặp sao và 16 đường nối.

### Ba chuyên đề

Mỗi chuyên đề lấy luận điểm từ ba cung, cung đầu là cung chính, và nhìn sang ba cung khác. Cách ghép nằm ở `src/application/topics.py` (`also`, `around`) và là lựa chọn của dự án, xem A04.

| Chuyên đề | Ba cung cùng trả lời | Nhìn sang |
|---|---|---|
| Công việc | Quan Lộc, Mệnh, Thiên Di | Tài Bạch, Nô Bộc, Phu Thê |
| Quan hệ | Phu Thê, Nô Bộc, Huynh Đệ | Mệnh, Phúc Đức, Thiên Di |
| Quản lý tiền | Tài Bạch, Quan Lộc, Điền Trạch | Mệnh, Phúc Đức, Phu Thê |

Gói có tối đa 4 ý của cung chính và 2 ý của mỗi cung kia, thêm `topic` và `plan.palaces` (`graded` là cung có sách đỡ). `limits` gọi tên cung nào mới dựa vào hiểu biết chung. Bảng bài luận có `coverage` cho cả chuyên đề, tính theo cung chính. Bài không cần kho sách và dùng chung bước đọc lại `soat-6`. Đã qua máy viết giả lập trên 40 lá số và ba bài do AI thật viết trên một lá số giả (02/01/2027): cả ba đạt ngay lượt đầu, không sai sao hay độ sáng. Ý trùng nhiều với bài của từng cung: 15 trên 20 luận điểm đã dùng cũng có trong sáu bài cung đã viết của cùng lá số.

### Hỏi đáp

Khi bật `luan-1`, câu hỏi được trả lời từ chính gói luận điểm của cung hay chuyên đề, theo lời nhắc `hoi-3` và lời nhắc đọc lại `soat-7`. Cung nào cũng hỏi được, trừ Tật Ách. Lời đáp là một bài ngắn cùng khuôn với bài luận: trả lời thẳng trong 2 đến 4 câu, rồi 2 hoặc 3 phần nêu lý do từ sao và một việc nên làm. Không nhắc sách.

`hoi-2` chỉ chạy trong ngày 02/01/2027. Hai lời đáp AI thật đầu tiên viết theo nó quá mỏng: một câu hỏi về chính mình không nhắc cung Mệnh, một câu hỏi có nên ra làm riêng bỏ cả hai nét cản trên lá số. `hoi-3` bắt đầu từ con người khi họ hỏi về mình, và nêu cả nét đỡ lẫn nét cản khi họ hỏi có nên không.

- Người viết chọn `outside` trước khi viết, cùng năm giá trị như `hoi-1`. Bước phân loại `chon-1` giữ nguyên và vẫn không nhận gì từ lá số.
- Lời đáp được bỏ bớt ý chính. Lời đáp có phần tóm tắt sai thì bỏ cả, vì câu trả lời nằm ở đó.
- `soat-7` là `soat-6` thêm câu người hỏi đã viết và lỗi "lac": tóm tắt nói sang chuyện khác.
- Câu chưa phân loại mang gói của 13 chuyện nên nặng 256 KB cho tới khi phân loại xong, sau đó chỉ còn một gói.

Mới qua máy viết giả lập, chưa có lời đáp do AI thật viết.

### Năm xem

`src/domain/points/year.py` và `nam.toml` (bản `nam-1`) ghép lời cho một năm của một lá số. Không gọi AI, không chấm điểm năm. Ba lớp:

- **Mười năm**: cung đại vận, chính tinh ở đó, và nét gốc của lá số ở cung ấy.
- **Năm nay**: cung tiểu hạn là chuyện chính, chính tinh ở đó sáng hay tối, và chỗ các lớp gặp nhau (15 kiểu, N27).
- **Mười hai cung trong năm**: mỗi cung ghi đúng những gì Lưu Tứ Hóa và chín lưu tinh mang tới, mỗi sao một câu riêng cho cung ấy. Cung không có gì thì để trống. Cuối cùng là một câu cho mỗi tháng âm.

Trả trong khóa `reading` của `GET /v1/charts/{id}/periods` (lá số khách) và của công cụ `van-han` (trang công khai và lá số đã lưu).

### Bát Tự

`src/domain/points/pillars.py` và `tu_tru.toml` (bản `tu-tru-1`): Nhật Chủ, khí tháng sinh, hành nhiều và hành thiếu, đại vận và năm theo Thập Thần, hợp xung giữa các trụ. Trả trong khóa `reading` của công cụ `bat-tu`. Chưa có cuốn Bát Tự nào đỡ (B15 đến B19), không nói mạnh yếu, dụng thần.

## Ranh giới của Tật Ách

Chỉ nói về sức chịu đựng, cửa vào của áp lực, cách hồi lại, ai đỡ và nếp sinh hoạt. Không tên bệnh, không đoán bộ phận cơ thể, không tuổi thọ, không lời khuyên chữa trị. Câu sách nói về bệnh không được dùng làm căn cứ cho một ý về nếp sống. Bài có dòng nhắc: cung này không thay cho khám chữa bệnh.

## Chưa có căn cứ đủ

Liệt kê trong [knowledge-register.md](knowledge-register.md), mục LD.
