# Đánh giá tiếp quản dự án Tử Vi AI

Ngày 30/12/2026 · nhánh `feature/S04-periods-export` tại `51c4578` cùng thay đổi chưa commit · người đánh giá: Claude Code (phiên tiếp quản từ Codex).

Tài liệu này ghi hiện trạng đã kiểm chứng, các vấn đề tìm thấy và kiến trúc đề xuất. Mọi nhận định đều kèm tệp nguồn hoặc kết quả chạy. Đường dẫn tính từ gốc kho.

> **Cập nhật cùng ngày, sau đánh giá.** Phần dưới đây mô tả kho tại thời điểm đánh giá và được giữ nguyên. Từ đó đã có ba thay đổi. S04 được commit tại `df59997` và S05 tại `6bfe28c`, sau khi sửa các lỗi ở mục 5.1 và quyền sao lưu. CI chạy kiểm thử thật được thêm ở `.github/workflows/ci.yml`, xử lý mục 5.6. Chủ dự án chọn trường phái cho D04: an sao đầy đủ theo Tam Hợp truyền thống Việt Nam, thêm lớp Tứ Hóa – Phi Tinh và Khâm Thiên Tứ Hóa để luận giải, ghi tại [decisions.md](decisions.md). Các mục 4, 5.2 đến 5.5 và 5.7 chưa đổi. Kết quả chạy lại nằm trong [handoff.md](handoff.md).

## 1. Kết luận

1. **Dự án mới có phần khung, chưa có phần lõi.** Hạ tầng, bảo mật và giao diện cho S00–S05 được làm cẩn thận. Hai thứ quyết định giá trị sản phẩm thì chưa tồn tại: bộ lập lá số thật và luận giải AI.
2. **Mọi lá số đang hiển thị là một mẫu viết cứng**, và mẫu đó không phải lá số hợp lệ theo phép an sao thông thường. Lịch âm chỉ có hai năm (2000 và 2023), giờ Tý bị từ chối.
3. **Chưa có đường ra production.** API từ chối chạy ngoài môi trường `local`/`test`, cổng vào bắt buộc chứng thư phía khách, đăng ký chỉ nhận email `@example.test`.
4. **S05 đang dở và làm hỏng bộ kiểm thử**: 5 ca lỗi, 1 tệp test không chạy được, sao lưu DB thất bại.
5. **Không cần viết lại.** Phân lớp mã, mô hình bản chụp có phiên bản và các cơ chế bảo mật đáng giữ. Cần thay năm chỗ: bộ tính, kiểm tra khớp mẫu, mô hình mã hóa lá số khách, cổng vào và quy trình nghiệm thu.

Tiến độ theo yêu cầu: bản thương mại đầu (P0) gồm 46 yêu cầu. 22 yêu cầu đã có giao diện hoặc API ở dạng khung (FR-01 đến FR-17, FR-19, FR-20, FR-22, FR-23, FR-77). 24 yêu cầu chưa bắt đầu (quản trị, AI, thanh toán, PDF). Công cụ nghiệm thu báo 0/21 mốc đạt.

## 2. Đã kiểm chứng những gì

Chạy trên VPS với Python 3.14.11, Node 24.24.0, PostgreSQL 16 và Redis cục bộ.

| Kiểm tra | Kết quả |
|---|---|
| `uv run --frozen pytest -q tests/unit` | Dừng khi nạp test: `tests/unit/test_profiles_db.py:14` import `httpx`, gói không có trong môi trường |
| Như trên, bỏ qua tệp lỗi | 309 đạt, 5 lỗi, 43 ca con đạt, 48,8 giây |
| `ruff check apps db src tests/unit` | Đạt |
| `mypy` | 1 lỗi, cùng dòng import `httpx` |
| `npm run lint` | 1 lỗi tại `apps/web/app/account-profiles.tsx:156` |
| `npm run typecheck`, `npm test` | Đạt, 60/60 ca |
| `npm run build` | Đạt, 10 tuyến |
| `docker compose config -q` | Hợp lệ |
| `tools/tuvi_gate.py status` | 0/21 mốc, S00 "Thiếu reviewer" |

Chưa chạy: 13 ca tích hợp Docker, các bài E2E Chromium theo mốc, đo tải và phục hồi. Số liệu của các bài này trong sổ bàn giao là của Codex, tôi chưa tái lập.

Thử trực tiếp bộ lịch với ngày sinh thật:

```
1990-05-15 -> UNSUPPORTED_DATE | Lịch thử nghiệm chỉ hỗ trợ năm âm 2000 và 2023.
1985-11-02 -> UNSUPPORTED_DATE
2023-06-01 -> âm lịch 14/4/2023, can_create=False, rules=pending-d03
23:30      -> RULE_PENDING | Quy tắc giờ Tý muộn đang chờ duyệt D03.
```

## 3. Hiện trạng theo mốc

| Mốc | Trạng thái Git | Thực chất |
|---|---|---|
| S00 Nền tảng | Đã commit, đã đẩy | Chạy được. Health, trạng thái nội bộ, worker probe, mTLS cục bộ |
| S01 Trang chủ, mẫu | Đã commit, đã đẩy | Khung trang có. DB chưa nạp nội dung. `/mau` dùng trình vẽ tạm "Cung 1…12 / Sao thử", trái FR-02 |
| S02 Nhập ngày giờ | Đã commit, đã đẩy | Biểu mẫu và bản nháp mã hóa chạy được. Lịch chỉ hai năm âm, chặn giờ Tý |
| S03 Lập 12 cung | Đã commit, **chưa đẩy** (7 commit) | Lưu và đọc bản chụp chạy được. Dữ kiện là một mẫu cố định |
| S04 Đổi năm, xuất ảnh | **Chưa commit** | Chạy được với ba năm cố định 2026–2028. Xuất PNG và văn bản hoạt động |
| S05 Tài khoản, hồ sơ | **Chưa commit**, tắt mặc định | Mã có đủ nhưng tích hợp dở, làm hỏng 5 ca test. Chưa có ảnh hay bằng chứng giao diện |
| S06–S20 | Chưa bắt đầu | Không có dòng mã nào về AI, thanh toán, PDF, thư điện tử, quản trị |

Cây làm việc có 36 tệp sửa và 40 tệp mới chưa commit. Nhánh S03 chưa có trên GitHub, nên 7 commit S03 cùng toàn bộ S04 và S05 chỉ tồn tại trên máy cá nhân và VPS này.

## 4. Vấn đề chặn mục tiêu sản phẩm

### 4.1 Chưa có bộ lập lá số

- `src/domain/calendar.py:11-26` chứa bảng ngày sóc của đúng hai năm âm. Dòng 134 từ chối cả Tý sớm và Tý muộn.
- `src/domain/chart.py:61-143` là 12 cung viết tay. Chú thích dòng 59-60 ghi rõ vị trí sao không được tính từ ngày giờ sinh.
- `src/domain/chart.py:213-216`: `validate_chart` chỉ chấp nhận đúng bản mẫu đó, từng ký tự.
- `src/domain/periods.py:11-15` là bảng ba năm cố định.

Mẫu này cũng không dùng làm chuẩn được. Đầu vào của nó là 22/01/2023 lúc 01:00, tức mùng 1 tháng Giêng năm Quý Mão giờ Sửu. Theo phép an Mệnh thông thường, Mệnh rơi vào cung Sửu, còn mẫu đặt ở Tý. Mẫu đặt Vũ Khúc cùng Thiên Phủ tại Thìn trong khi Tử Vi ở Tý, điều không thể xảy ra trong bộ 14 chính tinh.

### 4.2 Mẫu cố định bị gắn chặt vào cả ba lớp

Thay bộ tính sẽ phải sửa đồng thời:

- API: `src/application/charts.py:34-37`, `src/adapters/profiles.py:91-100`, `apps/api/charts.py:17`.
- Web: `apps/web/lib/chart.ts:1,78` so khớp phản hồi với tệp mẫu đóng gói sẵn. `apps/web/lib/preview.ts:98-110` chỉ mở lá số cho đúng ngày 22/01/2023, 01:00, nữ, năm xem 2027. `apps/web/lib/periods.ts:28-30` chỉ nhận ba năm và chuỗi phiên bản mẫu.
- Test: khoảng một phần ba số ca unit (`test_chart.py`, `test_periods.py`, phần lớn `test_calendar.py`) khẳng định lại bảng viết cứng. Các ca đột biến trong `test_chart.py:201-259` đạt theo định nghĩa vì hàm được thử chỉ là phép so sánh bằng.

### 4.3 Chưa có gì về AI

Tìm trong `src`, `apps/api`, `apps/worker`, `db` các từ outbox, llm, embedding, prompt, reading, webhook, pdf, smtp: 0 kết quả. `pyproject.toml` không có thư viện AI nào. `tests/ai/inputs.json` chỉ có 160 câu hỏi, không có đáp án hay thang chấm.

### 4.4 Chưa có đường ra production

- `apps/api/settings.py:14`: môi trường chỉ nhận `local`, `test`, `staging`.
- `apps/api/preview.py:61`: mọi thao tác nháp và lá số trả 403 ngoài `local`/`test`.
- `apps/api/main.py:68-71`: tài khoản chỉ bật được trên `local`/`test`.
- `src/application/accounts.py:33`: email phải thuộc `example.test`. Mã xác minh ghi vào bảng `account_test_mail`, không có bộ gửi thư.
- `ops/nginx.conf:16`: `ssl_verify_client on`. Khách truy cập thật không có chứng thư nên không vào được.
- `apps/web/next.config.mjs:18`: toàn trang gắn `noindex`.

### 4.5 Trường phái và quy tắc chưa được chốt

Quyết định D03 (lịch, giờ Tý, tháng nhuận) và D04 (trường phái, bảng luật) đang chờ. Tài liệu thiết kế không chứa quy tắc nào: không trường phái, không bảng sao, không miền năm.

Có một lệch hướng cần chủ dự án quyết. FR-12 mô tả kiểu an sao phổ biến ở Việt Nam (Tràng Sinh, Thái Tuế, Lộc Tồn, Tuần/Triệt, độ sáng miếu vượng). Sáu cuốn sách trong `tuvi_docs/` lại thuộc phái Khâm Thiên Tứ Hóa (phi tinh), vốn dùng ít phụ tinh và đặt trọng tâm vào Can cung, tứ hóa năm sinh và phi hóa. Hợp đồng dữ liệu hiện tại không có trường Can cung nên chưa biểu diễn được lá số Khâm Thiên.

Hai điểm D03 phải nêu rõ: lịch Việt Nam khác lịch Trung Quốc ở một số năm do lệch múi giờ (ví dụ Tết 1985), và múi giờ pháp định ở Việt Nam thay đổi nhiều lần trước 1975.

## 5. Vấn đề nghiêm trọng

### 5.1 S05 dở dang

| Triệu chứng | Nguyên nhân |
|---|---|
| `test_profiles_db.py` không nạp được | Import `httpx`, môi trường chỉ có `httpx2`. Ba ca về quyền sở hữu và xóa hồ sơ chưa từng chạy |
| `test_content_db.py::test_adapter_and_backup` lỗi | `pg_dump` báo `permission denied for table accounts`. Migration `0005` và `0006` không cấp quyền đọc cho `tuvi_backup`. **Sao lưu hỏng ngay khi áp dụng S05** |
| `test_api.py::test_status_contract` lỗi | OpenAPI liệt kê các tuyến S05, ứng dụng mặc định không đăng ký chúng |
| `test_db_foundation.py::test_rollback_and_reapply` lỗi | Danh sách bảng kỳ vọng thiếu 9 bảng S05 |
| `test_edge.py` lỗi 2 ca | Test đếm số lần xuất hiện của chuỗi trong cấu hình Nginx, S05 thêm khối mới |
| Bài E2E S05 không thể trượt | `tests/integration/accounts.py:170` gửi pha `account-ui`, `tests/integration/web-browser.cjs:66-72` không có nhánh xử lý, chỉ in lại tên pha |
| ESLint lỗi | `account-profiles.tsx:156` dùng `<a>` thay cho `PublicLink` của dự án |

### 5.2 Mô hình mã hóa lá số khách xung đột với AI và báo cáo trả phí

Bản nháp và lá số của khách được mã hóa bằng chính bí mật trong cookie (`db/migrations/versions/0003_previews.py:60-75`, `0004_charts.py:32-39`). Hệ quả:

- Máy chủ không đọc được dữ kiện lá số nếu không có cookie. Tác vụ nền (luận giải AI, tạo PDF, giao hàng sau thanh toán) vì vậy không truy cập được lá số.
- Lá số khách gắn khóa ngoại `ON DELETE CASCADE` vào bản nháp có hạn 24 giờ. Khách chưa đăng ký mất lá số sau một ngày, kể cả khi đã mua bài đọc.

Thiết kế này hợp cho bản nháp riêng tư. Nó cần đổi trước mốc S07.

### 5.3 Khóa hồ sơ

`tuvi.profile_encrypt` dùng một khóa chung, không có mã phiên bản khóa nên không xoay khóa được. Khóa đi kèm mỗi câu truy vấn dưới dạng tham số SQL. Tìm kiếm giải mã toàn bộ hồ sơ của tài khoản rồi lọc trong Python (`src/adapters/profiles.py:123-130`, `src/application/profiles.py:84-103`), chấp nhận được ở quy mô nhỏ.

### 5.4 Cổng vào Nginx

- Mỗi tuyến phải khai báo ở ba nơi (`ops/nginx-http.conf:24-39` và `:73-80`, `ops/nginx-routes.conf`). Thêm một trang là sửa Nginx và sửa test đếm chuỗi.
- `ops/nginx-routes.conf:10` bỏ toàn bộ header của trình duyệt, dòng 16-18 ép `no-store` cho cả tệp tĩnh và không nén. Hệ quả: khoảng 676 KB JS/CSS tải lại mỗi lượt, điều hướng phía khách của Next.js bị vô hiệu.
- Các route handler của Next (`apps/web/app/health`, `apps/web/app/v1`, `apps/web/lib/gateway.ts`) không bao giờ được gọi vì Nginx chuyển thẳng các đường dẫn đó về FastAPI.

### 5.5 Giới hạn thời gian 2 giây

`apps/api/settings.py:20` giới hạn `timeout` tối đa 2 giây cho mọi thao tác, Nginx đặt `proxy_read_timeout 2500ms`. Phù hợp cho CRUD. Lời gọi mô hình AI cần đường riêng: tác vụ nền kèm truyền tiến độ. Kho chưa có bảng outbox hay jobs.

### 5.6 CI không kiểm thử ứng dụng

`.github/workflows/preflight.yml:15-18` chỉ cài Pillow rồi chạy 7 ca kiểm tra công cụ và in trạng thái gate. Không có pytest, ruff, mypy, lint, typecheck hay build.

### 5.7 Giao diện

- Trang chủ dựng phía máy chủ hiện dòng "Hãy mở trang qua HTTPS…" thay cho biểu mẫu (`apps/web/app/birth-form.tsx:14,43`). Biểu mẫu chỉ hiện sau khi JavaScript chạy.
- Lá số chỉ nằm trong state của biểu mẫu, không có URL. Tải lại trang hoặc bấm Back là mất.
- Hai phông chữ theo quyết định D02 chỉ được gọi tên trong CSS, không có `@font-face` hay `next/font`, nên trình duyệt dùng phông hệ thống.
- Có ba trình vẽ lá số riêng: bảng chính, trang `/mau` và SVG xuất ảnh.
- Tiêu đề mặc định toàn trang là "Trạng thái hệ thống" (`apps/web/app/layout.tsx:5`).
- CSP không có `script-src` hay `default-src`.
- Trang chủ là công cụ đối chiếu ngày sinh với lời lẽ thử nghiệm, chưa phải trang giới thiệu sản phẩm.

## 6. Quy trình và tài liệu

- **Cổng nghiệm thu không khả thi.** `tools/tuvi_gate.py` đòi 437 mục kiểm và hơn 60 chữ ký SSH cho 21 mốc, người viết khác người duyệt, bằng chứng băm theo từng commit. Trạng thái 0/21. Chủ dự án đã phải duyệt tay D01, D02 và miễn chữ ký (`docs/tuvi/decisions.md:3`). Mỗi commit sửa lỗi làm mất hiệu lực bằng chứng của mốc, cây chưa commit không lấy được biên nhận.
- **Bộ đối chứng chỉ có đầu vào.** `tests/golden/inputs.json` gồm 200 dòng không đáp án, sai lược đồ so với API (`nam`/`nữ`, `timezone`). Bộ lịch hiện tại từ chối 104 dòng: 80 dòng ngoài miền năm và 24 dòng giờ Tý. `tests/test_preflight.py:18-24` còn khẳng định các tệp này phải trượt kiểm tra.
- **Rác từ test.** 122 thư mục `.secrets-tuviqa*` ở gốc kho và 144 MB trong `docs/tuvi/evidence` (2015 tệp), đều nằm ngoài Git. Test tạo thư mục bí mật trong kho và không dọn.
- **Tài liệu mâu thuẫn.** Phiếu mốc yêu cầu dữ liệu thật ở staging, D01 ghi bỏ qua staging. NF-01..07 và QA-01..08 chỉ được định nghĩa trong PDF. QA-01 (200 lá số chuyên gia) gắn vào S02, mốc chỉ làm lịch. S06 phải đo chỉ số AI trước khi có AI ở S07.
- **Trùng lặp.** `TuVi-AI-Kien-truc-Workflow.md` giống hệt `docs/tuvi/architecture.md`. Hai thư mục Kit phần lớn trùng `docs/tuvi`, `.claude`, `.codex`.

## 7. Phần nên giữ

| Thành phần | Lý do |
|---|---|
| Phân lớp `src/domain` → `src/application` → `src/adapters` → `apps/*` | Hàm miền thuần. Bộ tính thật thay vào sau các giao diện `preview_fields`, `build_chart`, `validate_chart`, `for_year` |
| Bản chụp lá số bất biến kèm `rules_version`, `calendar_version` | Đúng cho hệ thống dựa trên luật có phiên bản |
| Tạo lá số idempotent, khóa theo giao dịch | Đã có test đồng thời tốt (`test_chart_db.py:150-189`) |
| Bảo mật phiên và tài khoản | Token lưu dạng băm, scrypt, giới hạn thử sai, cookie HttpOnly/Secure/Strict, xác thực lại trước khi xuất hoặc xóa |
| Vai trò DB tách quyền, container không chạy root, ảnh ghim digest | Nền vận hành tốt |
| Log có cấu trúc, không ghi URL, thân hay header | Đúng yêu cầu riêng tư |
| Hợp đồng OpenAPI kèm test so khớp | Giữ API và tài liệu đồng bộ |
| Client web (`lib/chart.ts`, `lib/preview.ts`, `lib/accounts.ts`) | Xử lý hủy yêu cầu, phản hồi đến muộn và idempotency đúng, có test |
| Lưới lá số và khả năng tiếp cận | Vị trí 12 địa chi đúng truyền thống, ô giữa 2×2, bàn phím, nhãn và quản lý tiêu điểm đầy đủ |
| Mô hình xuất ảnh ẩn thông tin mặc định | Đúng FR-16 |

## 8. Kiến trúc đề xuất

Giữ kiến trúc nguyên khối chia mô-đun trên một VPS với Docker Compose. Thay đổi tập trung vào sáu điểm.

**1. Bộ tính thật, điều khiển bằng dữ liệu, có phiên bản.**

```
src/domain/
  calendar/     thuật toán sóc và trung khí theo UTC+7, miền 1900–2100,
                quy ước giờ Tý và tháng nhuận là tham số của bộ luật
  rules/<trường phái>/<phiên bản>/   bảng an sao dạng dữ liệu, mỗi luật có rule_id và nguồn
  chart.py      Can Chi, Cục, Mệnh, Thân, 12 cung, Can cung, chính tinh, phụ tinh, tứ hóa
  periods.py    đại vận, tiểu hạn, lưu niên tính từ lá số
  invariants.py kiểm cấu trúc thay cho so khớp mẫu
```

Kiểm chứng ba tầng: test thuộc tính (khứ hồi âm dương trên toàn miền, mỗi chính tinh xuất hiện đúng một lần, đúng một cung Thân), đối chiếu chéo với hai hiện thực độc lập, và bộ lá số chuẩn có nguồn lưu trong Git, chạy trong CI.

**2. Hợp đồng lá số phiên bản 2.** Thêm Can cung, tứ hóa năm sinh, đại vận theo từng cung, danh sách `rule_id`. Bỏ `is_example: true` cố định. API và web kiểm theo lược đồ và bất biến. Miền năm, năm xem và phiên bản luật do API cung cấp, web không viết cứng.

**3. Mã hóa phía máy chủ cho dữ liệu sống lâu.** Bản nháp tiếp tục gắn với phiên khách. Lá số đã xác nhận và hồ sơ chuyển sang khóa do máy chủ giữ, có mã phiên bản khóa để xoay. Tác vụ nền đọc được lá số qua vai trò DB riêng.

**4. Đường ống luận giải AI.** Theo đúng nguyên tắc ở mục 12 của `architecture.md`, cụ thể hóa thành:

```
lá số (facts) → gói căn cứ do mã tính sẵn (cách cục, tứ hóa, quan hệ cung, vận)
              → truy xuất tri thức đã duyệt, lọc theo trường phái
              → mô hình trả JSON: nhận định, fact_ids, source_ids, giới hạn
              → bộ kiểm chứng: mọi sao, cung, quan hệ được nhắc phải có trong facts
              → lưu theo (chart_version, chủ đề, prompt_version, kb_version)
```

Mô hình không tự tính vị trí sao. Lời gọi chạy ở tác vụ nền qua outbox, web nhận tiến độ qua SSE. Nhà cung cấp nằm sau một adapter để đổi được. Có trần chi phí theo yêu cầu, tài khoản và ngày. Tri thức lưu trong PostgreSQL với tìm kiếm toàn văn trước, chỉ thêm pgvector khi tập đánh giá cho thấy cần.

**5. Cổng vào công khai.** TLS thông thường cho khách. Chỉ `/v1/internal` giữ kiểm soát chặt. Nginx chuyển tiếp header chuẩn, nén và cho lưu đệm `/_next/static`. Danh sách tuyến khai báo một nơi. Thêm môi trường `production` và các cờ năng lực thay cho kiểm tra tên môi trường. Thêm bộ gửi thư thật.

**6. Quy trình gọn.** CI chạy ruff, mypy, pytest unit, lint, typecheck, test và build của web trên mỗi lần đẩy. Mỗi mốc có một danh sách kiểm lưu trong Git và chủ dự án duyệt. Chữ ký chỉ dùng cho quyết định của chuyên gia bên ngoài nếu có.

## 9. Lộ trình đề xuất

| Giai đoạn | Nội dung | Kết quả kiểm chứng được |
|---|---|---|
| 0 · Ổn định | Đẩy S03. Commit S04. Sửa 7 lỗi S05 ở mục 5.1 và quyền sao lưu. CI thật. Test không ghi bí mật vào kho | Toàn bộ unit và web test xanh trên CI |
| 1 · Lịch và lá số | Lịch 1900–2100. Bộ an sao theo trường phái đã chốt. Hợp đồng v2. Gỡ so khớp mẫu ở API và web. Lá số có URL | Bộ lá số chuẩn đạt 100%, nhập ngày sinh bất kỳ ra lá số |
| 2 · Vận hạn và trình bày | Đại vận, tiểu hạn, lưu niên tính thật. Một trình vẽ dùng chung cho bảng, mẫu và ảnh xuất. Phông chữ, trang chủ | Đổi năm bất kỳ trong miền, ảnh xuất khớp JSON |
| 3 · Luận giải AI | Gói căn cứ, kho tri thức, cổng mô hình, bộ kiểm chứng, tác vụ nền, tập đánh giá | Tổng quan miễn phí và bài đọc theo cung, tỷ lệ bám căn cứ đo được |
| 4 · Đường production | Cổng công khai, môi trường production, thư thật, sao lưu và phục hồi, triển khai VPS | Người ngoài đăng ký, lập và lưu lá số qua tên miền thật |
| 5 · Thương mại | Thanh toán, PDF, quản trị, số liệu | Mua và nhận bài trọn luồng |

Giai đoạn 1 đi trước AI vì luận giải trên dữ kiện sai thì không có giá trị, và mọi test AI đều cần lá số thật làm đầu vào.

## 10. Quyết định cần chủ dự án

1. **Trường phái** (D04): Khâm Thiên Tứ Hóa theo sách trong `tuvi_docs/`, kiểu Tam hợp phổ biến như FR-12 mô tả, hay nền an sao đầy đủ cộng lớp tứ hóa phi tinh để luận.
2. **Quy ước lịch** (D03): miền năm, cách tính giờ Tý sớm và muộn, tháng nhuận khi an Mệnh, múi giờ lịch sử trước 1975.
3. **Quy trình**: giữ cổng chữ ký hay chuyển sang CI cộng danh sách kiểm.
4. **Tri thức và AI** (D06): quyền khai thác các sách tham khảo cho sản phẩm thu phí, nhà cung cấp mô hình, trần chi phí.
5. **Người đối chứng**: có chuyên gia duyệt bộ lá số chuẩn không, hay dùng đối chiếu chéo cộng các ví dụ trong sách.
