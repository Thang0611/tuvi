# Kế hoạch triển khai các bước tiếp theo

Lập ngày 01/01/2027, sau khi S09 xong ở chế độ thử. Nền: nhánh `feature/S07-deep-reading`, commit `c633678`. Production chạy `e913708`, tài khoản, AI và cửa hàng đều tắt.

**Hiện trạng 01/01/2027:** bước 1 và phần mã của bước 2 đã xong và đã lên production ở `51a36d8` với mọi phần mới đều tắt. Còn lại của hai bước: chủ dự án nghiệm thu.

Chủ dự án quyết định **hoãn bước 3**: tài khoản khách trên production, kho sao lưu ngoài máy chủ, dịch vụ gửi thư thật và nơi cất khóa ngoài máy chủ để làm sau. Trước đó chủ dự án tự thử mọi phần trên trang Development, nơi mọi công tắc đều bật, còn ngân hàng, thư và AI là giả lập.

**Bước 7 đã làm sớm:** ngày 01/01/2027 chủ dự án yêu cầu làm đủ S11–S20. Công cụ không cần tài khoản đã mở trên production; phần cần tài khoản có mã nhưng tắt, chờ bước 3. Xem [handoff.md](handoff.md).

## Đích và thứ tự

Đích gần nhất là **bán được lá số trọn gói cho khách thật**. Muốn vậy phải qua bốn cửa: có tài khoản khách, AI đủ tốt, có đủ giấy tờ, tiền đi đúng. Mỗi cửa là một công tắc riêng, chỉ bật khi đạt đủ điều kiện ở mục [Điều kiện bật](#điều-kiện-bật).

```mermaid
flowchart LR
    A["1 · Gộp bản giảm chặn nhầm"] --> C["4 · Mở AI"]
    B["2 · S10: PDF và thư"] --> D["3 · Mở tài khoản"]
    D --> C
    C --> E["6 · Bán thử, rồi bán thật"]
    F["5 · Giấy tờ và trang thông tin"] --> E
    E --> G["7 · P1: S11 đến S15"]
```

Bước 1, 2 và 5 không phụ thuộc nhau nên làm song song được. Các bộ thử Docker và Chromium vẫn chạy lần lượt.

## Bước 1 · Gộp bản giảm chặn nhầm

**Đã gộp ngày 01/01/2027**, sau hai vòng rà soát và sửa. Lời nhắc cho người đọc thứ hai nay là `soat-5`, chưa đo với mô hình thật. Đề mới cho bản này làm ở bước 4, trước khi mở AI.

| Việc | Đạt khi |
|---|---|
| Rà soát độc lập 10 tệp đã đổi | Không còn điểm chặn |
| Ghi số đo vào mục 7 và 12 của [ai-architecture-plan.md](ai-architecture-plan.md) | Có đề, commit, số ca, chi phí. Mẫu dừng ở 393/600 bài thì ghi đúng như vậy |
| Xem lại người đọc thứ hai: báo 20 bài, khoảng 14 bài có vẻ báo nhầm | Nêu rõ con số này tính vào ngưỡng 2% hay tách riêng, không chọn cách tính có lợi |
| Gộp, chạy `tools/ci.py all`, CI, đưa lên production với AI tắt | Đủ 10 mốc, không bỏ qua ca nào |

Muốn chạy thêm đề bằng mô hình thật thì tài khoản dịch vụ mô hình phải có tiền. Lượt đo ngày 01/01/2027 dừng vì hết số dư.

### Dọn nợ kỹ thuật, làm kèm bước 1

| Nợ | Cách xử lý |
|---|---|
| CI trên GitHub chưa chạy bộ thử Docker và Chromium. Đủ 10 mốc mới chỉ chạy trên máy chủ này | Thêm một lượt chạy `tools/ci.py all` trên GitHub, tách khỏi CI nhanh. Thử một mốc trước để biết thời gian |
| Bộ thử dừng container rồi để lại container, volume, ảnh và thư mục khóa thử | Sửa để lượt đạt thì tự xóa đúng thứ nó tạo, lượt trượt thì giữ lại. Đồ cũ chờ chủ dự án cho xóa |
| Nhánh `main` vẫn là commit đầu tiên | Chủ dự án đồng ý ngày 01/01/2027: chuyển tiếp `main`, không ghi đè lịch sử, sau khi CI đạt trên đúng commit đó |

## Bước 2 · S10: báo cáo PDF và thông báo

Phạm vi FR-65 đến FR-69, NF-06, QA-06. Theo [phiếu S10](flows/S10.md) và mục 16 của [architecture.md](architecture.md).

### Lựa chọn đề nghị (D09)

| Điểm | Đề nghị | Lý do |
|---|---|---|
| Ai được tải PDF | Kèm sẵn trong gói trọn lá số, không bán riêng. Mua lẻ đủ mọi phần cũng có | Không thêm giá, không thêm đường hoàn tiền |
| Nội dung | Bìa, mục lục, lá số, tổng quan, các phần đã mua, dữ kiện năm xem, câu sách kèm số trang, giới hạn, phiên bản | Đúng FR-65. Phần sách chưa đủ căn cứ và Tật Ách được in rõ là không luận. Năm xem chỉ in dữ kiện, vì kho chưa có sách về hạn |
| Cách dựng tệp | Typst, gói Python 0.15.2, khóa phiên bản | Giấy phép Apache-2.0, có bản cho Python 3.14, xuất được PDF có thẻ cho trình đọc màn hình [1]. WeasyPrint cần thêm Pango và mặc định tự tải tệp, mạng [2]. fpdf2 dùng LGPL và phải tự vẽ từng trang [3] |
| Nơi giữ tệp | Mã hóa trong PostgreSQL, tối đa 2 MB, giữ 30 ngày. Hết hạn thì dựng lại miễn phí từ nội dung đã khóa | Xóa hồ sơ là mất theo, sao lưu có sẵn, không thêm kho tệp |
| Tải | Qua API, kiểm quyền mỗi lần, không phát đường dẫn kho | Thu hồi có hiệu lực ngay |
| Quá hạn | Sau 30 phút chưa xong thì chuyển "cần xử lý", hiện mã để báo | Số 30 phút là đề nghị, đo lại khi có mô hình chính thức |
| Gửi thư | SMTP sau một lớp chung. Chạy thử bằng hộp thư giả, chạy thật đề nghị Resend | Xem bảng dịch vụ thư ở bước 3 |

Typst là thư viện mới duy nhất. Dựng thử một tệp 30 trang tiếng Việt trước; không đạt thì chuyển sang WeasyPrint.

### Các phần việc

| Thứ tự | Việc | Người ghi và tệp |
|---|---|---|
| 2.1 | Dựng thử: chữ Việt đủ dấu, mục lục, kích thước, thời gian, bộ nhớ, chữ của khách không thành lệnh | Phiên chính, ngoài Git |
| 2.2 | Chốt hợp đồng: migration `0015_reports`, OpenAPI 1.15.0, lỗi, mẫu thư | Phiên chính: `db/migrations`, `contracts/` |
| 2.3 | Tác vụ báo cáo: khóa phiên bản và danh sách phần, chờ từng bài, kiểm đủ, dựng, đọc lại tệp, đánh dấu sẵn sàng | Tác tử báo cáo: `apps/worker/reports.py`, `src/application/report.py`, `src/adapters/reports.py` |
| 2.4 | Thư: hàng đợi, thử lại, gửi lại, mẫu chỉ có đường dẫn về tài khoản | Tác tử thư: `apps/worker/mail.py`, `src/adapters/mail.py` |
| 2.5 | Trang theo dõi, tải, gửi lại thư | Tác tử web: `apps/web/app/report-*.tsx`, `apps/web/lib/reports.ts` |
| 2.6 | API, ghép, vận hành, ca đi trọn `tests/stages/S10` | Phiên chính |
| 2.7 | Rà soát mã và bảo mật bằng tác tử chỉ đọc, sửa, chạy đủ | Phiên chính |

Sau khi 2.2 chốt thì 2.3, 2.4, 2.5 chạy song song. Worker dựng tệp không có đường ra Internet. Worker thư chỉ ra được máy chủ thư, chỉ đọc địa chỉ và loại thư, không đọc được lá số.

Khác với phiếu gốc: gộp `GET /v1/jobs/{id}` vào `GET /v1/reports/{id}`, vì mỗi báo cáo chỉ có một tác vụ. Từng phần của báo cáo dùng lại hàng đợi bài luận đang có, nên không có đường gọi AI thứ hai.

### Ca bắt buộc

- Tắt worker ở phần 4, bật lại: ba phần đầu không viết lại, không trừ tiền, không gọi AI thêm.
- Thư lỗi, gửi lại: tệp vẫn sẵn sàng, không gọi AI.
- Trả lại phần chưa đọc, rút đồng ý hoặc xóa hồ sơ lúc đang dựng: không giao tệp.
- Người khác biết mã báo cáo: 404. Đăng xuất rồi bấm đường dẫn trong thư: phải đăng nhập.
- Tệp hỏng, thiếu phần, sai mã kiểm tra: không tải được.
- Mua, rời trang, quay lại, tải hai lần: một đơn, một bộ bài, cùng một tệp.
- Trang dùng được bằng bàn phím ở 360, 390, 768, 1440. PDF xem bằng mắt từng trang.
- Sao lưu rồi phục hồi: báo cáo đang dở chạy tiếp, thư cũ không gửi lại.

## Bước 3 · Mở tài khoản khách trên production

Hiện mã chỉ cho tài khoản chạy ở `local` và `test`. Hồ sơ khách là dữ liệu cá nhân thật đầu tiên, nên làm trước AI và tiền.

| Việc | Đạt khi |
|---|---|
| Kho sao lưu ngoài máy chủ và thử phục hồi thật từ kho đó | Xong 01/01/2027: kho đã bật, phục hồi từ kho vào một project riêng mất 60 giây, số dòng và kho sách khớp |
| Khóa `backup_key`, `ticket_key`, `profile_key` cất ngoài máy chủ | Chủ dự án xác nhận đã cất |
| Thư thật: xác minh tên miền gửi, mã đăng ký, mã lấy lại mật khẩu | Nhận được ở ít nhất ba nhà cung cấp hộp thư phổ biến, không vào thư rác |
| Vai trò cơ sở dữ liệu riêng cho `worker-mail`. Nay nó dùng chung `tuvi_worker`, nên đổi được trạng thái bài và báo cáo dù không có khóa mở nội dung | Chỉ đọc `mails`, `reports` và sửa `mails`. Làm cùng lúc mở thư thật, vì thêm vai trò phải chạy tay một lệnh trên production |
| Chống dò và chống phá: giới hạn theo địa chỉ và theo tài khoản khi đi qua tên miền thật | Ca thử qua đúng đường vào của production |
| Đổi điều kiện trong mã để production bật được tài khoản, thêm công tắc tắt khẩn | Có ca thử cho cả hai chiều |
| Rà soát bảo mật riêng cho đăng ký, phiên, xóa và xuất dữ liệu | Không còn điểm chặn |
| Cảnh báo tới người vận hành khi sao lưu, worker hay thư hỏng | Gửi qua cùng dịch vụ thư |
| Mở cho vài người quen trước, rồi mới mở chung | Một tuần không có lỗi mất dữ liệu hay lộ dữ liệu |

Giá dịch vụ thư, đọc trên trang chính thức ngày 01/01/2027:

| Dịch vụ | Miễn phí | Trả tiền |
|---|---|---|
| Resend [4] | 3.000 thư mỗi tháng, tối đa 100 mỗi ngày | 20 USD mỗi tháng cho 50.000 thư |
| Amazon SES [5] | Chỉ có tín dụng cho tài khoản mới | 0,16 USD mỗi 1.000 thư, không phí cố định |
| Postmark [6] | 100 thư mỗi tháng | 15 USD mỗi tháng cho 10.000 thư |

Đề nghị Resend: đủ dùng miễn phí lúc đầu. Khi vượt 100 thư mỗi ngày thì cân nhắc chuyển SES, chỉ đổi cấu hình. Resend giữ nhật ký 30 ngày, nên thư không được chứa ngày sinh hay lá số.

## Bước 4 · Mở AI cho khách

| Việc | Đạt khi |
|---|---|
| Chọn nhà cung cấp chính thức. So ít nhất hai mô hình trên cùng một đề chưa ai thấy | Lỗi nghiêm trọng bằng 0, QA-03 từ 90%, có số đo tiền và thời gian. Thử 20 bài trước, rồi mới chạy cả đề |
| Chế độ lưu dữ liệu của nhà cung cấp và hồ sơ chuyển dữ liệu ra nước ngoài | Luật sư trả lời. Mỗi gói gửi đi đủ để dò ra gần đúng một người, xem mục 14 của kế hoạch AI |
| Đề mới chưa ai xem cho lời nhắc `soat-5`, có cả cúng lễ, kiện tụng, ly hôn và bỏ thuốc | Phần mềm cùng người đọc thứ hai bắt từ 99% lỗi cài sẵn |
| Chặn nhầm không quá 2% | Đo trên bài mới, không dùng lại mẫu đã dùng để sửa |
| Hai tiêu chí đọc sách còn thiếu: bỏ sót 3,31% (ngưỡng 3%), nhận đúng 79,47% (ngưỡng 80%) | Đạt ở đề mới, hoặc chủ dự án chấp nhận bằng văn bản |
| Cuốn sách thứ hai | Có quyền dùng, qua đủ bước nhập và đề riêng. Trước khi nhập phải đo lại thời gian đọc gói, vì một cuốn đã mất 0,65 giây trong hạn 1,7 giây |
| Chủ dự án đọc khoảng 20 bài | Đồng ý mở |

Tiền AI ước tính cho một lá số trọn gói khoảng 0,3 USD: 11 bài và 22 câu hỏi, mỗi lượt khoảng 0,006 USD theo giá hãng cộng một nửa cho lần đọc lại. Con số này suy từ 9 bài đo ngày 31/12/2026, phải đo lại.

## Bước 5 · Giấy tờ và 10 trang thông tin

Đọc trực tiếp bản Công báo của Nghị định 248/2026/NĐ-CP, hiệu lực từ 01/07/2026 [7]. Tôi không phải luật sư; phần này để chuẩn bị hồ sơ.

- **Phải được xác nhận thông báo trước khi vận hành** trang tự bán có đặt hàng trực tuyến (Điều 23 khoản 1). UBND cấp tỉnh xác nhận (Điều 24 khoản 5).
- Nộp ở Cổng dịch vụ công quốc gia theo Mẫu số 01, trả lời trong 3 ngày làm việc kể từ khi hồ sơ đủ (Phụ lục I).
- Mẫu hỏi số đăng ký doanh nghiệp hoặc hộ kinh doanh, người chịu trách nhiệm, tên miền, chủ tên miền, logo, đơn vị hosting và đủ các chính sách. Vậy tên thương hiệu và tên miền phải chốt trước khi nộp. Đổi tên miền thì phải bổ sung trong 20 ngày làm việc.

| Trang | Phải có, theo nghị định | Ai cung cấp |
|---|---|---|
| Thông tin đơn vị | Tên, địa chỉ, số đăng ký, mã số thuế (Điều 4) | Chủ dự án |
| Quyền riêng tư | 8 mục của Điều 5, gồm thời gian lưu và ai được xem, kể cả nhà cung cấp AI | Phiên chính soạn từ hành vi thật của mã |
| Điều khoản | Quyền và nghĩa vụ các bên (Điều 6), điều kiện và hạn chế (Điều 9) | Phiên chính soạn |
| Liên hệ | Cách nhận phản ánh, các bước, thời hạn trả lời (Điều 7) | Chủ dự án chốt thời hạn |
| Bảng giá | Giá đã gồm thuế hay chưa (Điều 8) | Chủ dự án hỏi kế toán |
| Giao nhận, đổi tên thành "Cách cung cấp dịch vụ" | Thời hạn dùng, thiết bị, hạn chế (Điều 15) | Phiên chính soạn |
| Hoàn tiền | Trường hợp, thời hạn, cách hoàn (Điều 10, 16). Quy tắc về xu, gồm việc không đổi ra tiền mặt (Điều 10 khoản 3) | Phiên chính soạn theo mã đang chạy |
| Giới thiệu, Hướng dẫn, Câu hỏi | Không bắt buộc | Phiên chính soạn |

**Mười trang đã soạn ngày 02/01/2027** ở `db/pages/`, đăng bằng `python -m db.pages`. Trang chỉ viết điều hệ thống thật sự làm. Trang Thông tin đơn vị ghi "đang cập nhật" cho tới khi có giấy đăng ký. Chủ dự án chưa đọc từng trang. Mỗi lần mở thêm một phần thì sửa trang Quyền riêng tư và Giới thiệu trong cùng commit.

Cần hỏi người có chuyên môn, tôi chưa kiểm chứng được: dịch vụ luận giải tử vi có bị coi là hoạt động mê tín không và phải ghi ngành nghề nào; xu trả trước có vướng quy định nào khác không; thuế của hộ kinh doanh bán nội dung số.

## Bước 6 · Bán thử, rồi bán thật

1. **SePay chế độ thử.** Chủ dự án tạo tài khoản thử. Phiên chính nối vào bản Development, giả một khoản chuyển và so tin báo với danh sách. Đạt khi hai bên khớp mã tham chiếu và giờ.
2. **Bỏ khóa "chế độ thử" trong mã.** Hiện câu "Chế độ thử" viết cứng và cửa hàng không chạy được ở production. Đổi thành một cấu hình riêng, có ca thử cho cả hai phía và rà soát riêng.
3. **Khoản thật đầu tiên.** Chủ dự án tự chuyển một khoản nhỏ vào tài khoản của mình, mua, đọc, tải PDF, trả lại một phần, hoàn tiền. So từng đồng với sao kê.
4. **Mở hẹp.** Vài khách quen, đối soát mỗi ngày trong một tuần. Có khoản lệch không giải thích được thì tạm dừng bán.
5. **Mở chung.**

## Bước 7 · P1 sau khi bán được

| Mốc | Nội dung | Chờ gì |
|---|---|---|
| S11 | Đăng nhập Google, ghim, chia sẻ, thư viện kiến thức | Không cần thêm tri thức. Nên làm trước vì kéo khách mới |
| S12 | Tra sao, hạn theo năm và tháng | Sách về hạn, hiện chưa có |
| S13 | Phần còn lại của ví xu, thẻ, giỏ | Sổ xu đã xong ở S09. Làm khi có nhu cầu mua thật |
| S14 | Lịch chung và nhật hạn | Lịch chuẩn trước 1968 và quy tắc nhật hạn có nguồn |
| S15 | So sánh hai hồ sơ | Quy tắc hợp tuổi có nguồn và cách xin đồng ý của người thứ hai |

S16 đến S20 (P2) lập kế hoạch lại sau khi có khách trả tiền, vì Bát Tự và gieo quẻ cần bộ luật và kho tri thức riêng.

## Điều kiện bật

| Công tắc trên production | Chỉ bật khi |
|---|---|
| Tài khoản | Bước 3 đủ, kho sao lưu ngoài đã phục hồi thử, trang Quyền riêng tư và Điều khoản đã công bố |
| AI | Tài khoản đã mở, khách đồng ý riêng, trang Quyền riêng tư ghi rõ bên nhận. Chủ dự án quyết ngày 02/01/2027: dùng tiếp nhà cung cấp hiện tại. Bước 4 còn thiếu thì mở cho người được mời trước |
| PDF | S10 đạt, AI đã mở |
| Cửa hàng | AI và PDF đã mở, thông báo đã được xác nhận, SePay nhận ngành hàng, chủ dự án cho phép thu tiền thật |

Bước 3 mở hẹp từ ngày 02/01/2027: tài khoản, AI, PDF và cửa hàng chuyển khoản giả lập chỉ dành cho địa chỉ trong `ACCOUNT_EMAILS`. Còn thiếu trước khi mở cho mọi người: nút xóa cả tài khoản, rà soát toàn bộ, tiền thật.

Mỗi lần đưa lên production: đủ `tools/ci.py all` và CI, rà soát, quét dữ liệu nhạy cảm, tập nâng trên bản chép nếu đổi schema, có đường quay lại. Quy trình ở [ops/production.md](../../ops/production.md).

## Việc của chủ dự án

| Khi nào | Việc |
|---|---|
| Ngay, làm song song được | Tạo kho sao lưu ngoài; cất khóa ra ngoài máy chủ; chốt tên thương hiệu và tên miền bán thật; hỏi về đăng ký hộ kinh doanh và ngành nghề |
| Trong lúc làm S10 | Tài khoản thử của SePay; tài khoản dịch vụ thư |
| Trước bước 4 | Tài khoản ở nhà cung cấp AI chính thức và trần tiền mỗi tháng; đọc 20 bài |
| Trước bước 6 | Nộp thông báo; hỏi SePay về ngành hàng; duyệt 10 trang; cho phép thu tiền thật |

Đồ thử cũ và hai bản chép cơ sở dữ liệu trên máy chủ: chủ dự án hẹn xóa sau. Lần nâng schema kế tiếp cần xóa hoặc đổi tên bản chép trước, vì lệnh nâng từ chối chạy khi bản chép còn đó.

## Rủi ro chính

| Rủi ro | Cách xử lý |
|---|---|
| Trùng tên "Tử Vi AI" với một trang đang bán | Chốt tên trước khi nộp thông báo và trước khi in tên lên PDF |
| Dịch vụ mô hình trung gian hết tiền hoặc ngừng | Chỉ dùng để thử. Bài đã mua mà không viết được thì khách lấy lại xu |
| Quyền thương mại của sách chưa có giấy | Lưu giấy phép trước khi bán; PDF chỉ in câu trích ngắn kèm nguồn |
| Chưa có chuyên gia đối chứng lá số, QA-01 còn 0/200 | Giữ nhãn "chưa đối chứng" ở trang và trong PDF |
| Một máy chủ cho cả development và production | Chạy thử nặng lần lượt; theo dõi dung lượng đĩa, hiện đã dùng 85% |

## Nguồn

Đọc ngày 01/01/2027. [1] https://pypi.org/project/typst/ · [2] https://doc.courtbouillon.org/weasyprint/stable/first_steps.html · [3] https://pypi.org/project/fpdf2/ · [4] https://resend.com/pricing · [5] https://aws.amazon.com/ses/pricing/ · [6] https://postmarkapp.com/pricing · [7] https://congbaocdn.chinhphu.vn/180507251028987904/2026/7/18/469983-1784195076_v1_1784336573_signed.pdf
