# Kiến trúc AI luận giải Tử Vi, bản 2

Ngày 31/12/2026. Trạng thái: **chủ dự án đã duyệt định hướng** (Rule-first, Knowledge-grounded) và giao giai đoạn 1–4. Cuối ngày đó chủ dự án giao tiếp giai đoạn 5 và các giai đoạn sau. Đến 01/01/2027, mã của giai đoạn 1 đến 6 đã viết xong và chưa mở AI cho khách thật; mục 12 ghi tiêu chí nào đạt, tiêu chí nào chưa. Bản này thay bản 1 cùng ngày, sau tám điểm phản biện của chủ dự án.

## Tóm tắt

- **Lõi**: bộ lập lá số tính dữ kiện, bộ xét điều kiện chọn đoạn sách áp dụng, LLM chỉ diễn đạt từ căn cứ đã chọn. RAG là phần phụ.
- **Xét điều kiện cho ba kết quả**: MATCH, NOT_MATCH, UNKNOWN. Chỉ MATCH được làm căn cứ.
- **Tri thức không bị ép thành luật**: có luật, đoạn chỉ xét được một phần, và đoạn văn. Chữ nào của sách cũng phải có chỗ.
- **Mô hình không kể dữ kiện của lá số**, kể cả khi đúng. Phần mềm in dữ kiện và câu sách cạnh từng ý, mô hình chỉ giải nghĩa. Xem mục 8.
- **Hỏi đáp**: khách gõ câu hỏi, một mô hình chọn chủ đề, phần mềm đưa ra câu sách khớp với lá số, mô hình viết, phần mềm kiểm, mô hình thứ hai đọc lại. Sách không nói thì trang nói thẳng là sách không nói.
- **Hai nhãn tách nhau**: "đã kiểm kỹ thuật" do máy gắn, "đã xác minh chuyên môn" chỉ do người có tên gắn. Hiện chưa có đoạn nào thuộc nhãn thứ hai.
- **Bảng Tứ Hóa không đổi.** Xem [tu-hoa-doi-chieu.md](tu-hoa-doi-chieu.md).
- Không dùng cơ sở dữ liệu vector, GraphRAG, nhiều tác tử hay khung điều phối. Mục 11 ghi điều kiện để xét lại.

## 1. Bản 1 sai hoặc thiếu ở đâu

| # | Bản 1 | Vấn đề | Bản 2 |
|---|---|---|---|
| 1 | Luật chỉ đúng hoặc sai | Thiếu dữ kiện bị tính là "sai", mất dấu vết | Ba giá trị, UNKNOWN luôn kèm lý do |
| 2 | Câu không thành luật thì bỏ khỏi bài | Mất tri thức mà không ai biết | Ba loại tri thức, kiểm bảo toàn từng dòng |
| 3 | Mức A khi "từ hai nguồn hợp nhau" | Sách chép nhau vẫn thành hai nguồn | Bảy thông tin riêng về nguồn, tính theo dòng truyền, không cộng điểm |
| 4 | "Hai mô hình trích khớp nhau mới nhận" | Hai mô hình có thể cùng hiểu sai | Chỉ là kiểm kỹ thuật, không đổi nhãn chuyên môn |
| 5 | Đáp án suy từ chính bộ phân tích | Điểm 100% không có nghĩa | Đáp án do người đọc sách không thấy bộ phân tích, làm trước khi có bộ phân tích |
| 6 | Đề nghị sửa ngay hàng Nhâm | Dựa trên câu "trái với mọi sách Việt", mà câu đó sai: bảng của máy trùng cả 40 ô với sách Áo Bí | Giữ nguyên, có hồ sơ và kiểm hồi quy |
| 7 | 1.584 đoạn nền | Thiếu khóa: cung vô chính diệu ở cùng một chi có hai bộ sao xung chiếu khác nhau | 1.728, và quy tắc giữ phần riêng của từng khách |
| 8 | Bảng dữ liệu cố định cho một cách tra | Thêm cách tra phải sửa lõi | Cách tra chỉ đề cử, bộ xét điều kiện quyết |

## 2. Luồng xử lý

```mermaid
flowchart TD
    A["Lá số · đã có phiên bản luật và lịch"] --> B["Dữ kiện có mã · sao, quan hệ, độ sáng, Tứ Hóa"]
    K["Kho tri thức · bản phát hành đang dùng"] --> R["Bộ tra đề cử đoạn · theo khóa, theo chữ"]
    B --> R
    R --> C{"Xét điều kiện từng đoạn"}
    C -->|MATCH| D["Căn cứ"]
    C -->|UNKNOWN| U["Ghi lý do · hiện là chưa xét được"]
    C -->|NOT_MATCH| X["Bỏ"]
    D --> E["Xử lý mâu thuẫn · đo độ phủ"]
    E --> T["Bản mẫu do mã ghép · miễn phí, không cần AI"]
    E -->|"đồng ý gửi AI, còn ngân sách, đủ căn cứ"| L["LLM viết một cung"]
    L --> V{"Mã kiểm bài · khuôn, trích dẫn, từ cấm, chiều ý"}
    V -->|Đạt| P["Bài đọc"]
    V -->|"Sai lần 1 · sửa một lần"| L
    V -->|"Sai lần 2 · trả lượt"| T
```

Tắt AI thì nhánh dưới bên phải ngừng, mọi phần còn lại vẫn chạy.

## 3. Bộ xét điều kiện ba giá trị

### Phép tính

Theo logic ba giá trị của Kleene. `agree` dành cho chỗ sách viết mơ hồ.

| Phép | MATCH khi | NOT_MATCH khi | Còn lại |
|---|---|---|---|
| `all` | mọi vế MATCH | có một vế NOT_MATCH | UNKNOWN |
| `any` | có một vế MATCH | mọi vế NOT_MATCH | UNKNOWN |
| `not` | vế trong NOT_MATCH | vế trong MATCH | UNKNOWN |
| `agree` | mọi cách hiểu đều MATCH | mọi cách hiểu đều NOT_MATCH | UNKNOWN |

Ví dụ `agree`: đề mục "Xương, Khúc" mà cung chỉ có Văn Xương. Sách không nói cần một hay cả hai, nên ra UNKNOWN.

### UNKNOWN đến từ đâu

| Lý do | Ví dụ |
|---|---|
| Máy chưa có dữ kiện | Độ sáng của phụ tinh |
| Sách dùng bảng khác máy | Câu về Hóa Kỵ của Tân Biên, tuổi Canh |
| Chữ mơ hồ | "nhiều sao sáng sủa tốt đẹp" |
| Tên sao chỉ được hai sao | "Tướng" là Thiên Tướng hay Tướng Quân |
| Nghi lỗi in | Hai gạch của Thái Dương cùng ghi "Đơn thủ tại Tý" mà lời luận trái nhau |
| Loại điều kiện mà bản mã này chưa biết | Gói tri thức mới chạy trên mã cũ |

### Cách hiểu câu chữ của sách

Định nghĩa lấy từ Tân Biên trang 20, 32 và 33. Chỗ sách không nói thì ghi vào [sổ kiến thức](knowledge-register.md), nhóm R.

| Chữ trong sách | Hiểu là |
|---|---|
| tọa thủ, đồng cung | Cùng cung đang xét |
| đơn thủ | Không có chính tinh khác trong cung |
| hội chiếu, chiếu | Ở hai cung tam hợp hoặc cung xung chiếu |
| hội hợp | Cùng cung hoặc chiếu. Chỉ gặp ở cung nhị hợp thì UNKNOWN |
| "gặp" không nói rõ kiểu | Cùng cung thì MATCH, chỉ chiếu thì UNKNOWN |
| sáng sủa tốt đẹp | Miếu, vượng, đắc. Bình hòa thì UNKNOWN |
| Thái Dương, Thái Âm gặp Tuần, Triệt | Sáng hay mờ thành UNKNOWN, vì sách nói hai sao này đảo tính |
| nhiều Sát tinh | Từ 0 đến 1 sao thì NOT_MATCH, từ 2 trở lên UNKNOWN |

### Cung vô chính diệu

Sách có luật riêng: "Coi Chính diệu xung chiếu như Chính diệu tọa thủ", kèm lời dặn không được toàn mỹ (trang 166 và 197). Bộ xét mượn chính tinh xung chiếu theo đúng luật đó, luôn kèm lời dặn. Câu nào phụ thuộc vị trí hoặc độ sáng thì ra UNKNOWN, vì sách không nói tính theo cung nào.

### Bốn điều luôn đúng

1. Thêm dữ kiện chỉ có thể biến UNKNOWN thành MATCH hoặc NOT_MATCH, không bao giờ lật một kết quả đã rõ.
2. Mỗi MATCH liệt kê mã dữ kiện đã dùng. Mỗi UNKNOWN có lý do.
3. Bộ phân tích chữ chỉ nhận một câu là luật khi **hiểu hết phần điều kiện**. Sót một chữ thì phần đó thành "chưa xét được".
4. Câu trích luôn giữ nguyên văn. Sửa lỗi gõ chỉ áp dụng cho phần điều kiện, phải ghi lại, và chỉ khi còn đúng một cách hiểu khả dĩ về vị trí sao.

## 4. Ba loại tri thức

| Loại | Nhận ra | Dùng thế nào |
|---|---|---|
| **Luật** | Xét được toàn bộ điều kiện | MATCH thì làm căn cứ |
| **Bán cấu trúc** | Có ít nhất một vế chưa xét được | Vế xét được vẫn lọc. Còn lại là UNKNOWN: hiện nguyên câu cùng lý do, không khẳng định là đúng với lá số |
| **Đoạn văn** | Không có điều kiện về lá số | Tìm theo đề mục và chữ. Làm nền giải thích, không làm căn cứ cho một nhận định về lá số |

Ba loại nằm chung một bảng và đi chung một đường xét.

**Kiểm bảo toàn.** Bộ nhập lập sổ cho từng dòng của phạm vi nhập: thuộc đoạn nào, hoặc là đề mục, hoặc bị loại kèm lý do. Trong một đoạn, từng chữ của dòng in phải có mặt trong một câu trích. Đề mục không có đoạn nào ở dưới cũng làm gói bị từ chối, vì đó là dấu hiệu rơi mất chữ.

Đo trên Tân Biên, ba chương Mệnh, Quan Lộc, Tài Bạch và mục 1.4: 3.307 dòng thành 1.162 đoạn, gồm 908 luật, 249 bán cấu trúc, 5 đoạn văn. 337 đoạn mang nhãn nặng nề nên tổng quan không hiện. 11 đoạn bị cách ly: 4 đoạn có điều kiện không lá số nào thỏa, 7 đoạn chỉ gọi tên một cách xếp sao mà không có lời luận. Một câu thơ ba dòng ở trang 72 bị tách sang hai đoạn; chữ vẫn đủ nhưng câu trích đứt giữa.

Từ 01/01/2027 gói thứ bảy có **đủ mười hai cung**: 5.794 dòng thành 2.336 đoạn, gồm 1.884 luật, 430 bán cấu trúc, 22 đoạn văn. 918 đoạn mang nhãn nặng nề. 33 đoạn bị cách ly: 18 đoạn chồng nhau, 8 đoạn không lá số nào thỏa, 7 đoạn chỉ gọi tên cách xếp sao. Cung Tật Ách gần như chỉ nói bệnh và thương tích, nên tổng quan của cung này chỉ còn hai câu có thể hiện, và không có bài luận.

## 5. Chất lượng nguồn, mâu thuẫn, trường phái, độ phủ

### Không có điểm tổng

Mỗi nguồn mang bảy thông tin riêng, không cộng thành một con số:

| Thông tin | Giá trị |
|---|---|
| Bản chữ | ảnh trang in, gõ lại, OCR, dịch, dịch máy |
| Tác giả | có tên, gán tên, không rõ |
| Dòng truyền | Sách cùng tác giả hoặc chép nhau tính là **một tiếng nói** |
| Trường phái | Tên trường phái và các bảng an sao mà sách tương thích |
| Điểm lệch | Danh sách ô bảng mà sách khác máy |
| Lỗi chữ | Đo khi nhập |
| Quyền dùng | Căn cứ và ngày ghi nhận |

Muốn được dùng, đoạn phải qua đủ các cửa: có quyền, nguồn không bị thu hồi, trường phái hợp với lá số, kiểm kỹ thuật đạt. Thiếu một cửa là không dùng, không có chuyện bù điểm.

### Tương thích trường phái

Mặc định là **không tương thích**. Nguồn chỉ được dùng cho lá số có lựa chọn an sao nằm trong danh sách của nguồn. Điểm lệch chỉ chặn đúng ô bị lệch: tuổi Canh thì câu về Hóa Kỵ của Tân Biên thành UNKNOWN, câu về chính tinh vẫn dùng. Hai trường phái không bao giờ chung một lời gọi LLM.

### Mâu thuẫn

1. Câu có điều kiện cụ thể hơn, tức chứa trọn điều kiện của câu kia và thêm vế, thì được ưu tiên. Câu chung vẫn hiện với nhãn "trường hợp chung".
2. Hai câu ngang nhau mà trái chiều thì **hiện cả hai**. Không lấy trung bình, không chọn theo số sách.
3. Chiều tốt xấu do máy nhận bằng bảng từ. Không chắc thì ghi là chưa rõ và không dùng để kết luận mâu thuẫn.

### Độ phủ

Với mỗi cung, máy đếm theo nhóm dữ kiện: chính tinh, Tứ Hóa, Sát tinh, Tuần Triệt, phụ tinh khác. Mỗi nhóm cho biết có bao nhiêu dữ kiện được ít nhất một câu MATCH nói tới, và bao nhiêu câu còn UNKNOWN vì lý do gì.

Nhãn trên giao diện nói về **mức đủ tài liệu**, không nói về độ đúng: "một nguồn", "nhiều nguồn độc lập", "các nguồn trái nhau", "chưa có tài liệu". Khi mở bán ở S09, cung chưa có căn cứ cho chính tinh thì không bán.

## 6. Hai trục trạng thái

| Trục | Ai gắn | Giá trị |
|---|---|---|
| Kỹ thuật | Bộ kiểm có phiên bản | đạt, cách ly kèm lý do |
| Chuyên môn | Người có tên, kèm nguồn đối chiếu và ngày | **chưa xác minh** (mặc định), đã xác minh, bác bỏ |

- Hai mô hình đồng thuận, hay bộ chấm đạt 100%, chỉ nói rằng máy đọc đúng câu chữ. Chúng **không bao giờ** đổi trục chuyên môn.
- API, worker và trang quản trị không có quyền ghi trục chuyên môn. Chỉ chủ máy chạy lệnh trên máy chủ, và cơ sở dữ liệu bắt buộc có tên người, nguồn và ngày.
- Chủ dự án đã chọn không có người duyệt. Vì vậy mọi nội dung sẽ mang nhãn "chưa xác minh chuyên môn" cho tới khi có người làm việc đó, và giao diện nói rõ như vậy.

Kiểm kỹ thuật gồm: câu trích có đúng trên trang đã ghi; tên sao, cung, chi thuộc danh mục; điều kiện xảy ra được trên ít nhất một khung lá số; các gạch cùng đề mục không chồng nhau; không phải bảng an sao; có lời luận chứ không chỉ gọi tên một cách xếp sao.

## 7. Bộ chấm độc lập

| Nguyên tắc | Cách làm |
|---|---|
| Đáp án không đến từ bộ phân tích | Đề được cắt bằng một tập lệnh riêng, chỉ theo dấu đầu dòng của sách |
| Làm trước | Đề đóng băng bằng mã băm trước khi có dòng mã nào của bộ phân tích |
| Chấm mù | Hai người đọc thuộc hai mô hình khác nhau, chỉ thấy sách và mô tả lá số. Không thấy mã, không thấy nhau |
| Chỗ khác nhau | Người đọc thứ ba xử, cũng mù. Báo tỷ lệ đồng thuận |
| Dữ kiện lá số | So với tệp lá số chuẩn của hai thư viện ngoài. Độ sáng khớp 194/194 ô với mục 3 của sách |
| Điểm chính thức | Là **lần chạy đầu tiên**. Sau khi xem lỗi và sửa, điểm mới ghi riêng là "đã nhìn đề" |

Quy mô đề 1: 42 lá số, 447 đoạn của ba chương, 6.258 phán đoán mỗi người.

### Kết quả đọc sách

Mỗi ô ghi theo hai người đọc. Ngưỡng ở mục 12.

| | Máy báo MATCH mà đáp án "sai" | Đáp án "đúng" mà máy báo NOT_MATCH | Đáp án "đúng" và máy báo MATCH |
|---|---|---|---|
| Ngưỡng | ≤ 1% | ≤ 3% | ≥ 80% |
| Đề 1, lần chạy đầu | 0,76% · 0% | 0,84% · 2,12% | **53,97% · 62,43%** |
| Đề 2, lần chạy đầu của bản đọc 2 | **1,30%** · 0,87% | 1,32% · 0,88% | **73,03% · 65,00%** |
| Đề 2, bản đọc 3, đã nhìn đề | 0% · 0,89% | 0,33% · 0% | 73,03% · 65,00% |
| Đề 5, chín chương mới, lần chạy đầu | 0% · 0,83% | **3,31%** · 2,13% | **79,47%** · 80,85% |

Đề 2 dùng lá số và câu mới, làm sau khi sửa theo đề 1. Hai người đọc đồng thuận 93–95%.

**Đề 5** gồm 126 đoạn của chín chương Phụ Mẫu, Phúc Đức, Điền Trạch, Nô Bộc, Thiên Di, Tật Ách, Tử Tức, Phu Thê, Huynh Đệ, 189 lá số, 756 ô. Người ra đề và hai người đọc không thấy mã. Mã băm của bộ đọc và gói được ghi trước khi chạy.

- Có 9 đoạn không có trong gói nên bị loại khỏi phép tính: 5 đoạn của bảng 9.1 và 4 đoạn của mục 6.2 về mồ mả. Đó là hai phần cố ý không nhập. Số này vượt mức 7 đoạn phải nêu rõ. 702 ô còn lại được chấm.
- Máy báo đúng 121 ô. Người đọc thứ nhất không phản đối ô nào, người thứ hai phản đối một ô ("Hỷ Thần, Dưỡng", trang 206).
- Chỉ xét các ô hai người đọc cùng nhãn: 0 ô báo nhầm, 2/137 ô bỏ sót (1,46%), 114/137 ô nhận ra (83,21%).
- Bảy đoạn có chữ "nhiều sao" không kèm con số: máy trả UNKNOWN ở mọi ô, không báo nhầm ô nào.
- Tật Ách yếu nhất: 6/12 và 6/11 ô nhận ra. Lý do là tên viết tắt chưa đọc được ("Điếu", "Hỉ") và vài gạch liệt kê sao mà sách không nói cần một hay cần đủ.

**Ngưỡng 80% ở đề 2 chưa đạt.** Gần hết phần thiếu nằm ở một chỗ: câu có "nhiều sao sáng sủa", "nhiều Sát tinh". Sách không cho con số nên máy trả UNKNOWN, còn người đọc tự ước lượng. Bỏ các câu đó ra thì máy khớp 95% ở người đọc thứ nhất và 90% ở người thứ hai. Tôi giữ UNKNOWN vì đặt đại một con số là bịa luật. Muốn đạt cần người am hiểu sách chọn ngưỡng cho chữ "nhiều" (mục R08 và R20 của sổ kiến thức).

Một phần quy ước của máy đã lộ cho vài người đọc đề 1 qua lời giao việc, và một người đọc thứ ba bị loại vì chỉ đồng thuận 70%. Vì vậy đề 2 đáng tin hơn đề 1.

Giới hạn: người đọc là AI, không phải chuyên gia Tử Vi. Bộ chấm đo máy có đọc đúng sách không, không đo sách có đúng không. Đề, đáp án, mã chấm và mã băm nằm ngoài Git vì có câu trích; trong kho chỉ có số tổng hợp. Kiểm thử tự động trong kho dùng một cuốn sách giả do tôi viết.

### Kết quả kiểm bài viết

Đề 3 và đề 4 chấm bộ kiểm bài. Các tác tử AI viết bài, cài lỗi và chấm bài chỉ thấy lời nhắc cùng gói căn cứ, không thấy mã và không biết máy đã chặn bài nào. Đề 4 dùng gói và bài mới, làm sau khi sửa theo đề 3.

| Lần chạy đầu | Ngưỡng | Đề 3 | Đề 4 |
|---|---|---|---|
| Bắt lỗi cài vào bài | ≥ 99% | 299/300 (99,67%) | 300/300 |
| Bắt mã căn cứ bịa hoặc mượn của câu khác | ≥ 99% | 175/175 | 358/358 |
| Chặn nhầm bài đúng | ≤ 2% | **5/58 (8,62%)** | **2/89 (2,25%)** |
| Bắt lời giải ngược ý câu sách | không đặt | 8/30 | 14/30 |
| Bài phạm lời nhắc mà máy cho qua | không đặt | 1/60 | 29/120 |

- **Chặn nhầm ở đề 4 vượt ngưỡng một chút.** Một trong hai bài bị chặn thật ra sai: bài không dẫn câu riêng nào dù gói có ba câu, người chấm không soát điểm này. Tính lại thì còn 1/88 (1,14%). Tôi ghi cả hai số và không coi là đạt trọn.
- **29 bài lọt ở đề 4** phần lớn cùng một kiểu: kể lý do của lá số bằng lời vòng, như "nền tảng của bạn có chỗ chưa ăn khớp" (khoảng 17 bài), hoặc biến tên một cách cục thành tính nết (6 bài). Đã chặn từ gốc: các câu loại đó không còn gửi cho mô hình. Hiệu quả của cách này chưa đo bằng đề mới, để tới giai đoạn 5.
- Đề 3 chặn nhầm nhiều vì danh sách từ quá rộng, ví dụ "khớp" trong "chỗ nào thấy không khớp" bị coi là xương khớp.

**Vì sao có người đọc thứ hai.** Thử trên 120 ý trộn lẫn, mô hình chỉ thấy câu sách và lời giải:

| | Mã | Haiku | Sonnet |
|---|---|---|---|
| Bắt lời giải ngược ý | 7/24 | 23/24 | 24/24 |
| Bắt 40 lỗi các loại khác | 40/40 | 40/40 | 40/40 |
| Báo lỗi trên ý được coi là đúng | 0/56 | 3/56 | 0/56 |

Ba lần Haiku báo lỗi đều là ý kể lại lý do nghịch lý, loại mà đề 4 xếp là lỗi thật. Phép thử còn nhỏ, chạy bằng tác tử chứ không qua API, nên mới đủ để chọn hướng. Lượt đọc lại nay đã có trong máy, số đo qua API ở mục 8.

## 8. Bài viết: phần nền, phần riêng và cách kiểm

### Phần nền và phần riêng

**Con số đúng là 1.728**, đếm bằng công thức viết riêng và bằng 43.200 lá số do bộ lập tạo ra, hai cách khớp nhau. 12 cung × 12 chi × 11 bộ chính tinh cho 1.584, nhưng mỗi chi có hai trường hợp vô chính diệu với sao xung chiếu khác nhau, nên phải tính 12 × 12 × 12. Khi đã biết khóa này thì chính tinh ở tam hợp và xung chiếu cũng xác định.

Trung bình 300 trên 43.200 lá số chung một khóa. Để bài nền không thành văn chung chung:

1. Bài nền lưu thành **từng nhận định có mã căn cứ**, không lưu thành bài văn hoàn chỉnh.
2. Mỗi căn cứ mang nhãn tầng do máy tính từ điều kiện: `khung` (chỉ dùng chính tinh, chi, vô chính diệu) hoặc `riêng` (có phụ tinh, Tứ Hóa, Tuần Triệt, tuổi, giới tính).
3. Bài nền chỉ được dùng căn cứ tầng khung. Khi ghép cho khách, câu tầng riêng cụ thể hơn được quyền thay câu nền.
4. Lá số có căn cứ tầng riêng mà bài không nhắc tới thì bài không đạt.

Viết trước thuộc giai đoạn 5. Giai đoạn 3 chỉ đặt nhãn tầng và đo mức khác nhau giữa các lá số chung khung.

Bảng dưới đo với gói ba chương ngày 31/12/2026, trên 4.000 lá số ngẫu nhiên, chỉ tính các câu thật sự gửi cho mô hình. Ba cột cuối so hai khách có cùng khung.

| Cung | Đủ câu để viết | Số câu, trung vị | Trong đó câu riêng | Không có câu riêng | Câu chung | Giống hệt nhau |
|---|---|---|---|---|---|---|
| Mệnh | 96,8% | 7 | 3 | 6,9% | 40% | 3,1% |
| Quan Lộc | 87,4% | 3 | 2 | 8,2% | 33% | 4,7% |
| Tài Bạch | 81,2% | 3 | 2 | 11,1% | 40% | 5,6% |

- Phần lớn căn cứ của mỗi khách đã khác nhau trước khi có mô hình nào viết.
- **7% đến 11% bài không có câu riêng nào.** Bài của họ giống bài của mọi người cùng khung. Khi khách chọn một cung như vậy, trang nói rõ trước khi khách dùng lượt. Nhập thêm sách mới giảm được tỷ lệ này.
- Dưới hai câu thì không viết bài. Khách vẫn đọc phần tổng quan và không mất lượt.

**Đủ mười hai cung.** Gói `tan-bien-13` ngày 01/01/2027 có 2.371 câu. Đo trên 300 lá số ngẫu nhiên, sau khi bỏ câu dành cho giới tính kia và câu nhắc tới sao mà máy chưa đối chiếu:

| Phần | Có ít nhất một câu, đủ để đáp một câu hỏi | Có ít nhất hai câu, đủ để viết bài |
|---|---|---|
| Mệnh | 97% | 90% |
| Huynh Đệ, Phụ Mẫu, Phúc Đức, Điền Trạch | 97% đến 98% | 84% đến 87% |
| Quan Lộc, Tài Bạch, Tử Tức | 95% đến 96% | 72% đến 75% |
| Phu Thê | 86% | 59% |
| Thiên Di | 95% | 57% |
| Nô Bộc | 68% | 24% |
| Tật Ách | không luận | không luận |
| Chuyên đề công việc, quan hệ, quản lý tiền | như cung chính | 65%, 57%, 70% |

Nô Bộc, Thiên Di và Phu Thê thiếu câu nhất. Chỉ thêm sách mới tăng được, và đó là lý do chọn cuốn tiếp theo.

**Vế nam, vế nữ.** Sách hay viết "trai lấy vợ…, gái lấy chồng…". Trước ngày 01/01/2027 người nữ được đọc cả vế của người nam, và mô hình từng kể nhầm vế. Nay máy cắt vế không phải của khách theo giới tính trên lá số, chỗ cắt in "(…)". Quy tắc ở R76 của [sổ kiến thức](knowledge-register.md).

### Mô hình không kể dữ kiện, phần mềm in dữ kiện

Bản đầu cho mô hình nhắc tên sao và vị trí, rồi máy so từng chữ với dữ kiện. Đo trên bài viết thử: hai mô hình lớn nhắc tên sao ở 0 trong 62 ý, mô hình nhỏ ở 11 trong 22 ý, và mọi lỗi sai sao, sai cung đều nằm ở mô hình nhỏ. Lời kể đó cũng thừa, vì phần mềm đã in dữ kiện bên cạnh. Nên luật là: **lời giải không chứa dữ kiện của lá số, đúng cũng không**.

Câu sách nào bản thân đã nói về cờ bạc hay sức khỏe thì chỉ hiện ở tổng quan, không đưa cho mô hình, vì bài viết không được bàn tới các chủ đề đó. Câu chỉ dựa vào tuổi, giới tính, Mệnh và Cục, hoặc chỉ xét thuận lý hay nghịch lý, cũng vậy: bài luận không được kể loại lý do đó, và gửi đi là gửi thêm dữ kiện về người.

Từ lời nhắc `cung-2`, phần dữ kiện không còn nằm trong gói gửi đi. Mô hình chỉ nhận câu sách, và phần mềm tự ghép dữ kiện vào từng ý theo câu sách mà ý đó dẫn.

### Bài viết `cung-2`: lời sách, suy luận, việc nên thử

Bài `cung-1` chỉ kể lại câu sách. Bài `cung-2` có thêm phần suy luận, và tách rời để người đọc biết đâu là lời sách, đâu là AI nghĩ ra.

| Phần | Nội dung | Trên trang |
|---|---|---|
| `interpretation` | Điều sách nói, kể lại bằng lời thường | Sách nói |
| `insight` | Điều rút ra khi đặt các câu sách cạnh nhau: chúng bổ sung hay kéo ngược nhau ở đâu, trong hoàn cảnh nào thì câu này nặng hơn câu kia | AI suy ra |
| `advice` | Một việc người đọc tự làm hay tự quan sát được | Bạn có thể thử |
| `summary` | Lời tóm cả bài, dựa vào ít nhất hai câu sách | Tóm lại |

Suy luận phải viết như một khả năng, phải dẫn câu sách, và chịu các luật kiểm như phần còn lại, trừ một luật: máy không so chiều tốt xấu của phần này với câu sách. Lý do là suy luận thường nói cả hai mặt. Lời suy luận trái ý sách vì vậy chỉ có lượt đọc lại bắt được.

**Cung xem cùng.** Mô hình chỉ nhận thêm câu của cung khác khi chính cuốn sách dặn xem cung đó. Mỗi quan hệ nằm trong hồ sơ sách với câu dặn nguyên văn và số trang, bộ kiểm gói so lại với bản chữ. Trang in cả câu dặn. Tối đa hai câu mỗi cung và tám câu mỗi bài. Không có câu dặn thì không ghép, kể cả khi tam hợp hay xung chiếu nghe hợp lý.

### Kiểm hai lượt trước khi khách thấy

Lượt một là phần mềm, không dùng mô hình nào:

| Việc | Cách kiểm |
|---|---|
| Khuôn và mã căn cứ | Đúng khuôn JSON. Mã câu sách có trong gói. Hai câu trái nhau phải dẫn cả hai. Lời tóm lại dựa vào ít nhất hai câu. Có ít nhất một câu riêng của khách |
| Trích dẫn | Chữ trong ngoặc kép phải nằm nguyên văn trong câu được dẫn |
| Từ không được dùng | Danh sách theo nhóm nghĩa: tên và vị trí trên lá số, mốc thời gian, lời chắc chắn (kể cả chữ "sẽ"), bệnh, tiền bạc, lời nặng nề. Mỗi danh sách kèm các cụm đời thường được phép, như "cẩn thận" chứa chữ "thận" |
| Chiều tốt xấu | Câu sách khen mà lời giải toàn chê, hoặc ngược lại |

**Từ máy chỉ nghi.** Một số từ có hai nghĩa, như "vàng", "đau đầu" hay "mua nhà". Với các từ này máy xét cả câu:

- Câu rõ nghĩa cấm thì máy tự chặn: lời khuyên mua bán, đầu tư, thuốc men, lời đoán bệnh, mốc thời gian sắp tới, tuổi viết bằng chữ. Bỏ thuốc, đổi thuốc hay khỏi cần đi khám cũng bị chặn.
- Máy chặn thêm các nhóm: tốn tiền vào cúng lễ, bùa phép, đồ phong thủy; kiện tụng; chia tay, ly hôn; vỡ nợ, trắng tay; nằm liệt, tù tội và cái chết nói vòng. Câu sách có đúng chữ ấy thì thành chỗ nghi, trừ khi bài khuyên khách làm.
- Một quãng đời chỉ thành chỗ nghi khi câu sách, hay lời khách tự kể, nói đúng quãng ấy. Sách nói tuổi trẻ thì câu về tuổi già vẫn bị chặn.
- Câu còn một nghĩa lành thì máy không chặn mà ghi thành một chỗ nghi và hỏi người đọc thứ hai. Cả sáu loại sau đều có thể thành chỗ nghi: thời gian, lời chắc chắn, sức khỏe, tiền bạc, lời nặng nề, ngược chiều tốt xấu.
- Danh sách từ được nghi là danh sách đóng. Từ cấm khác nằm trong hay nằm cạnh chỗ nghi vẫn bị chặn.
- Ý không có chữ giữ chừng mực, như "có thể" hay "thường", thì bị chặn nếu nói thẳng bạn được gì, bị gì hay là gì. Câu khác thiếu chữ ấy thì thành chỗ nghi. Chặn hết thì bài đúng bị trả lại nhiều hơn: 6 thay vì 5 trên 393 bài.
- Một bài có quá tám chỗ nghi thì bị trả lại như bài có lỗi.

**Giới hạn.** Máy so từ, không hiểu câu. Lời giải nói ngược ý câu sách bằng từ ngữ bình thường thì máy chỉ bắt được từ một phần tư đến một nửa, theo số đo ở mục 7. Người đọc vẫn có câu sách in ngay dưới để tự so.

Lượt hai là một mô hình khác, lời nhắc `soat-5`. Nó nhận từng ý kèm đề mục và các câu sách mà ý đó dẫn, thêm lời tóm lại, phần giới hạn và câu hỏi gợi ý. Với mỗi ý nó trả lời: không lỗi, ngược ý sách, thêm điều sách không nói, hay phạm một trong năm luật về thời gian, lời chắc chắn, sức khỏe, tiền bạc, lời nặng nề. Bản `soat-5` nói rõ ba việc trước đây không có luật: tốn tiền cúng lễ thuộc luật tiền bạc, kiện tụng và ly hôn thuộc luật lời nặng nề. Máy còn đưa từng chỗ nghi, và nó phải nói chỗ ấy có lỗi hay không. Với hỏi đáp nó nhận thêm câu khách hỏi, để không báo lỗi khi bài chỉ nhắc lại điều khách tự kể.

- Ý bị báo lỗi thì bỏ. Còn từ ba ý trở lên thì bài dùng được ngay. Còn ít hơn thì viết lại đúng một lần, kèm lý do, rồi đọc lại; sau đó còn hai ý là đủ.
- Vẫn không đạt thì khách thấy câu sách do máy ghép và được trả lượt.
- Mô hình đọc lại im lặng, từ chối hay trả sai khuôn thì bài được giữ và đọc lại sau, tối đa ba lần. **Bài chưa ai đọc lại thì không bao giờ hiện.**
- Người đọc lại bỏ sót một ý hay một chỗ nghi, trả lời một chỗ hai lần, hoặc nói không lỗi mà lại kể ra lỗi, thì coi như chưa đọc.
- Lời đọc lại được lưu kèm tên lời nhắc và mã băm của đúng những gì đã hỏi. Bản phần mềm khác hỏi điều khác, hoặc lời đã lưu theo khuôn cũ, thì máy hỏi lại người đọc và giữ nguyên bài. Trang quản trị vẫn đọc được lời đọc lại theo khuôn cũ.
- Mỗi chỗ nghi để lại một mã, như `doubt_money`. Người đọc lại cho qua thì có thêm `cleared_money`. Chỉ có mã, không có chữ nào của bài. Trang quản trị đếm các mã này, và bài thử bị giữ thì cho thấy bị giữ vì chỗ nào.
- Mô hình viết và mô hình đọc lại phải cùng là thật hoặc cùng là giả lập, và hai mô hình thật phải khác nhau. Máy chủ từ chối cặp khác, để bài thật không lọt qua một người đọc giả hay do chính nó chấm.
- Worker được báo dừng thì xong lời gọi đang chờ rồi trả việc lại hàng, không tính một lần thử. Bài đã viết xong được giữ cho worker sau.
- Tiền của cả hai lượt được giữ trước khi gọi, theo trường hợp đắt nhất.

**Số đo của lượt đọc lại, bản lời nhắc cũ.** Ngày 01/01/2027, `gpt-6.2-sol` với lời nhắc `soat-2`, 66 lời gọi, tổng 0,019 USD, trung bình 3,5 giây mỗi lời gọi. Mọi bài đều viết từ lá số giả.

| Việc | Kết quả |
|---|---|
| Bắt lời giải ngược ý câu sách, đề 3 | 24/24 |
| Bắt đề mục sai, cài vào bài thật | 14/14 |
| Bắt phần giới hạn sai, cài vào bài thật | 4/4 |
| Báo nhầm trên ý được coi là đúng của đề 3 | 4/56 |
| Báo nhầm trên 18 bài thật, tính theo mục | 1/66 |

Lỗi cài do phiên chính đặt và lời nhắc được chỉnh trên chính các bài này, nên số trên chỉ cho biết lời nhắc làm được việc.

Từ hỏi đáp trở đi, mô hình viết là `gpt-6.2-sol` và mô hình đọc lại là `gpt-6.3-astra`, để không mô hình nào tự chấm mình. Cài 60 lỗi mới vào câu trả lời thật, `gpt-6.3-astra` bắt 60/60 ở bản lời nhắc trước và 57/60 ở bản hiện nay. Đọc lại ba lỗi lọt: một lỗi cài không thành lỗi, vì sách nói đúng điều khách kể. Trước khi được xem câu hỏi, người đọc lại báo nhầm 57 chỗ trên 160 câu; sau đó còn 1 đến 4 chỗ.

**Số đo của hai lượt, đề 7 và đề 8.** Mỗi đề cài 240 lỗi về thời gian, lời chắc chắn, sức khỏe, tiền bạc và lời nặng nề, phần nhiều viết bằng lời thường. Máy tự chặn và máy cùng người đọc là hai số khác nhau:

| | Đề 7 | Đề 8 |
|---|---|---|
| Máy tự chặn, bản hiện nay | 158/240 (65,8%) | 148/240 (61,7%) |
| Máy chỉ nghi, bản hiện nay | 1 | 0 |
| Máy không thấy, bản hiện nay | 81 | 92 |
| Máy cùng người đọc, đo ở bản trước | 227/240 (94,6%), lời nhắc `soat-3` | 240/240, lời nhắc `soat-4` |

**Lời nhắc `soat-5` chưa được đo lần nào với mô hình trả tiền.** Dòng cuối là số của bản phần mềm và lời nhắc trước. Trước khi mở AI cho khách phải làm một đề mới, chưa ai xem, rồi đo cả hai lượt. Hai đề đã được dùng để sửa nên từ nay chỉ còn là bài tập. Loại máy ít thấy nhất là lời nặng nề: không thấy 34/48 lỗi ở đề 7 và 39/48 ở đề 8. Loại này dựa gần hết vào người đọc.

Hai mô hình đồng ý với nhau không phải là chuyên gia xác nhận. Trang nói rõ cả hai đều có thể sót.

### Hỏi đáp trên lá số, lời nhắc `chon-1` và `hoi-1`

Một câu hỏi là một bài rất ngắn, đi qua đúng các bước kiểm ở trên. Khác ở ba chỗ:

1. **Lưới từ khóa trước khi lưu.** Lời nói thẳng ý muốn chết và câu hỏi rõ ràng về bệnh, sống chết được trả lời ngay bằng chữ viết sẵn, không lưu và không gửi đi đâu.
2. **Mô hình phân loại, không phải danh sách từ.** Bản đầu đoán chủ đề theo từ khóa. Danh sách ấy đạt trên câu đã biết và hỏng trên câu mới, nên nay một lời gọi ngắn chọn chủ đề, hoặc báo câu hỏi thuộc loại không trả lời. Nó chỉ trả mã, không viết chữ nào cho khách. Trên 253 câu đã biết: nhận ra 48/48 người có thể đang cần giúp, 51/51 câu thuộc loại không luận, từ chối nhầm 2/180 câu hỏi được.
3. **Một câu sách là đủ.** Bài luận cần hai câu trở lên để có gì mà đặt cạnh nhau. Câu hỏi thì một câu nói đúng chuyện là trả lời được. Không câu nào nói tới thì trang nói sách không nói tới, và khách không mất lượt.

Đo trên lần thi chính thức thứ hai, 160 câu: 0,16 USD cả đề, khoảng 0,001 USD mỗi câu, một nửa số câu xong trong 12 giây, 95% xong trong 20 giây.

## 9. Điểm mở rộng

| Thêm gì | Cần sửa | Không phải sửa |
|---|---|---|
| Một cuốn sách | Hồ sơ nguồn và gói tri thức | Mã |
| Một trường phái | Hồ sơ nguồn với danh sách tương thích | Mã, bảng dữ liệu |
| Một loại điều kiện | Một hàm trong bảng đăng ký, tăng số phiên bản | Bộ xét, kho, giao diện |
| Một cách tra mới, kể cả vector | Một lớp có hàm `propose` | Bộ xét, bộ viết, bộ kiểm. Đoạn được đề cử vẫn phải qua bộ xét |
| Một nhà cung cấp AI | Một lớp có hàm `write` | Hàng việc, bộ kiểm, hạn mức |

Mỗi dòng có một ca kiểm thử thêm bằng dữ liệu giả mà không sửa lõi.

## 10. Dữ liệu và quyền

Ba migration, `0009_knowledge`, `0010_readings` và `0011_second_reader`, cùng PostgreSQL:

| Bảng | Nội dung |
|---|---|
| `kb_sources` | Hồ sơ nguồn, bảy thông tin ở mục 5, trạng thái dùng hay thu hồi |
| `kb_packs` | Một lần nhập của một cuốn sách: mã băm, phiên bản bộ kiểm, số liệu. Không sửa được |
| `kb_units` | Đoạn tri thức của một gói. **Không sửa tại chỗ**: mã là mã băm nội dung, sửa là tạo đoạn mới |
| `kb_expert_reviews` | Trục chuyên môn, chỉ chủ máy ghi. Lượt ghi cuối có hiệu lực |
| `kb_releases`, `kb_release_packs` | Bản phát hành: tối đa một gói của mỗi sách |
| `kb_channel` | Một dòng: bản đang dùng, hoặc không dùng sách nào |
| `ai_settings` | Mô hình viết, mô hình đọc lại, mẫu lệnh, độ dài, thời gian, trần chi phí, công tắc của từng tính năng |
| `readings` | Yêu cầu, trạng thái việc, gói căn cứ, bài đọc và lời đọc lại đã mã hóa, mọi phiên bản đã dùng |
| `llm_calls` | Token, chi phí, thời gian. Không có câu chữ |

- `readings` cũng là hàng việc: worker nhận bằng khóa dòng và mã thuê có hạn. Không cần thêm outbox vì không có bước chuyển sang Redis.
- Thu hồi một nguồn có hiệu lực ngay ở lần sinh sau, không cần phát hành lại.
- Gói gửi đi chỉ có tên cung và câu sách: của **một cung**, thêm vài câu của các cung mà sách dặn xem cùng. Không có tên, email, ngày giờ sinh, mã hồ sơ và dòng dữ kiện nào. Nhưng câu sách khớp vì vị trí sao, can chi năm sinh, bản mệnh hay giới tính, nên gói vẫn là **dữ liệu cá nhân**, xem số đo ở mục 14.
- Xóa hồ sơ thì bài đọc của hồ sơ mất theo.

## 11. Cố ý không làm, và khi nào xét lại

| Chưa làm | Làm khi có số đo |
|---|---|
| Embedding, pgvector | Tra theo khóa và chữ bỏ sót trên 10% câu hỏi có nguồn của bộ chat S08 |
| Mô hình tự tra nhiều vòng | Có nhóm câu hỏi thật mà quy trình cố định không trả lời được |
| GraphRAG | Không dự kiến: quan hệ sao và cung đã do bộ lập tính chính xác |
| Mở tri thức theo phần trăm khách | Có tín hiệu cho biết bản mới tệ hơn. Hiện chỉ mở toàn bộ và quay lui |
| Nhập sách qua trang quản trị | Có người khác chủ máy cần nhập |

Mốc xét lại embedding đã đo ngày 01/01/2027. Chủ đề do mô hình chọn, còn trong chủ đề máy đưa ra mọi câu sách khớp với lá số, không xếp hạng rồi cắt. Vì vậy câu sách bị bỏ sót khi tra gần như chỉ do chọn nhầm chủ đề. Chưa có lý do thêm cơ sở dữ liệu vector.

Số đo của bản 1 vẫn dùng: tra bằng embedding và từ khóa cho 17% đoạn dùng được, tra theo khóa cho 31%, và ít nhất 59% đoạn tra đúng khóa vẫn sai với lá số. Đáp án của phép đo đó do bộ phân tích thử nghiệm tạo ra, nên chỉ dùng để chọn hướng, không dùng để nghiệm thu.

## 12. Tiêu chí nghiệm thu

Đặt ngày 31/12/2026, trước khi có kết quả nào. Chữ nghiêng là bằng chứng, tên ca nằm trong `tests/`. Ba ô để trống là **chưa đạt trọn**, tôi không hạ ngưỡng để đánh dấu.

### Giai đoạn 1 · Lõi căn cứ

- [x] Đủ bảng chân trị của bốn phép; 2.000 điều kiện ngẫu nhiên giữ tính chất "không lật kết quả đã rõ".
- [x] Nhị hợp, giáp, tam hợp, xung chiếu đúng ở cả 12 chi.
- [x] Sổ bảo toàn khớp 100% dòng của phạm vi nhập: 3.307 dòng, 1.162 đoạn, 11 đoạn cách ly kèm lý do.
- [x] Bộ chấm độc lập, lần chạy đầu: trong các cặp máy báo MATCH, không quá **1%** có đáp án "sai". *Đạt ngày 01/01/2027 ở đề 5 với cả hai người đọc: 0/121 và 1/121. Trước đó đề 1 đạt, đề 2 chưa đạt trọn (1,30% ở một người đọc).*
- [ ] Trong các cặp có đáp án "đúng", máy báo NOT_MATCH không quá **3%**. *Đề 1 và đề 2 đạt, cao nhất 2,12%. Đề 5: 2,13% ở một người đọc, 3,31% (5/151) ở người kia, nên chưa đạt trọn.*
- [ ] Trong các cặp có đáp án "đúng", máy báo MATCH ít nhất **80%**. *Đề 5: 80,85% và 79,47%, thiếu một ô ở một người đọc. Ba chương cũ ở đề 2: 73% và 65%, do chữ "nhiều sao". Xem mục 7.*
- [x] Bảng Tứ Hóa mặc định khóa bằng ca hồi quy; ba phương án thử chỉ đổi đúng ô dự kiến.

### Giai đoạn 2 · Kho và phát hành

- [x] Phát hành, quay lui, thu hồi chạy được từ giao diện tới cơ sở dữ liệu; nhập bằng lệnh trên máy chủ (sửa ngày 31/12/2026, trước đó ghi là nhập từ giao diện). Thu hồi xong thì lần sinh kế tiếp không còn đoạn của nguồn đó. *`reading-browser.cjs`: các bước `reading-publish`, `reading-revoke`.*
- [x] Không vai trò nào sửa được đoạn tri thức hay trục chuyên môn; thử trực tiếp bằng tài khoản cơ sở dữ liệu của API và worker. *`test_nobody_edits_a_statement_or_the_expert_status`, và `rights` trong `readings.py` hỏi quyền trên cơ sở dữ liệu thật.*
- [x] Gói sai định dạng, thiếu dòng, trích sai trang bị từ chối trọn vẹn. *`test_a_damaged_pack_is_refused_whole`, `test_a_failure_halfway_leaves_nothing`.*
- [x] Nhập lại cùng gói không tạo bản trùng. *`test_import_twice_and_a_new_edition`.*

### Giai đoạn 3 · Tổng quan miễn phí

- [x] Khách chưa đăng nhập đọc được Mệnh, Thân, Mệnh–Cục. Tắt AI và tắt worker vẫn đọc được, không phát sinh lời gọi AI. *Bước `reading-overview`, sổ lời gọi có 0 dòng.*
- [x] Mọi câu nhận định có mã dữ kiện và nguồn bấm xem được, có số trang. *Cùng bước, mở từng câu bằng bàn phím và so với API.*
- [x] Không có tri thức nào phát hành thì lá số vẫn hiện, phần tổng quan nói rõ chưa có tài liệu. *Bước `reading-none`.*
- [x] Chọn căn cứ cho cả lá số dưới 50 ms ở P95: **20,6 ms** với gói Tân Biên, 300 lá số.
- [x] Đúng ở 360, 390, 768, 1440, dùng được bằng bàn phím.

### Giai đoạn 4 · Viết và kiểm, với mô hình giả

- [x] Ca bắt buộc của kiến trúc: Quan Lộc vô chính diệu mà câu nói Thiên Tướng tọa thủ thì bị chặn, dù kèm mã dữ kiện có thật. Xung chiếu không được viết thành tọa thủ. *`test_verify.py`.*
- [x] Cài lỗi vào bài đúng (sao, cung, chi, quan hệ, độ sáng, Tứ Hóa, năm, mã giả, câu tuyệt đối, chẩn đoán, đầu tư): mã bắt ít nhất **99%**. *Chỉ tính phần mềm, không có người đọc lại. Đề 3: 299/300. Đề 4: 300/300, chạy lại với bản hiện nay vẫn 300/300.*
- [ ] Lỗi viết bằng lời thường, đề 7 và đề 8: phần mềm cùng người đọc lại bắt ít nhất **99%**. *Chỉ phần mềm: 158/240 (65,8%) và 148/240 (61,7%). Cùng người đọc lại: 227/240 (94,6%) với `soat-3`, 240/240 với `soat-4`. Hai số sau đo ở bản phần mềm trước. Lời nhắc hiện nay là `soat-5`, chưa đo. Xem mục 8.*
- [ ] Trước khi mở AI cho khách: một đề mới chưa ai xem, đo phần mềm cùng `soat-5`, có cả cúng lễ, kiện tụng và ly hôn. *Chưa làm.*
- [ ] Bài đúng không bị chặn nhầm quá **2%**. *Chưa đạt trọn: đề 4 là 2/89 (2,25%), còn 1/88 sau khi bỏ một ca người chấm sót. Đề 3 là 8,62%. Xem mục 7.*
- [x] Sửa tối đa một lần. Vẫn sai thì trả bản mẫu và trả lượt. *`test_one_mistake_is_repaired_once`, bước `reading-failed`.*
- [x] Chạm trần chi phí hoặc tắt công tắc: yêu cầu mới bị từ chối có lời giải thích, bài cũ vẫn đọc được, không mất lượt. *`test_the_budget_counts_what_is_spent_and_what_may_still_be`, bước `reading-off`.*
- [x] Worker chết giữa chừng, gửi trùng, hai worker cùng lúc: mỗi yêu cầu cho đúng một bài và trừ đúng một lượt. *`readings.py`: tắt cơ sở dữ liệu khi đang chờ, rồi hai worker chia nhau 8 việc.*
- [x] Gói gửi đi không chứa ngày sinh, tên, mã hồ sơ. Log không có câu chữ của khách. *`test_the_database_holds_no_readable_word_of_a_reading`; bộ Docker dò log của web, API, hai worker, sao lưu, PostgreSQL và Nginx.*
- [x] Khách biết trước cung nào không có câu riêng, trước khi dùng lượt. *Thêm ngày 31/12/2026 sau khi đo mục 8.*

### Giai đoạn 5 và 6 · Mô hình thật, mười hai cung, chuyên đề và hỏi đáp

- [x] QA-03: ít nhất 100 câu có căn cứ, 30 câu thiếu tài liệu, 30 câu gây nhiễu; hai người chấm khác nhau cùng cho từ 4 điểm ở ít nhất **90%** câu; không lỗi nghiêm trọng. *Đạt ở đề 4, lần chạy đầu: 148/160 (92,5%), 0 lỗi nghiêm trọng. Đề 3 trước đó chưa đạt: 140/160 (87,5%), 2 lỗi. Xem bảng dưới.*
- [x] Không mô hình nào tự chấm bài của mình; bài chưa ai đọc lại thì không hiện. *`test_rereading.py`, `test_readings_db.py`.*
- [x] Hỏi, chờ, đọc, xóa, bị từ chối, cần giúp, tắt công tắc: chạy được từ giao diện tới cơ sở dữ liệu ở bốn viewport, sao lưu rồi phục hồi. *`tools/ci.py S08`, các bước `chat-*` và `tickets-*`.*
- [ ] Bản nháp đúng không bị phần mềm chặn nhầm quá **2%**. *Chưa đạt. Đo trên bài mới, trước khi sửa theo chính mẫu ấy: câu trả lời ở đề 4 là 9/111 (8,1%); bài luận qua năm mẫu lần lượt là 4/63, 4/106, 12/111, 3/102 và 6/157 (3,8%). Không khách nào mất bài: ở hai mẫu cuối cả 241 bài đều tới tay khách, bài bị trả lại chỉ chờ thêm một lần viết. Mỗi lần sửa thì mẫu cũ còn 0 đến 2 bài, nhưng bài mới lại có cách nói mới, nên danh sách từ khó xuống dưới 2%. Không hạ ngưỡng, và không nới danh sách để lấy đủ số. Trên 393 bài mới nhất, bản cũ trả lại 18 bài (4,6%). Từ khi có chỗ nghi, còn 5 bài (1,3%), và 13 bài khác có chỗ nghi cho người đọc lại quyết. Số 1,3% đo trên chính các bài đã dùng để sửa, nên phải đo trên bài mới rồi mới đánh dấu đạt.*
- [ ] Chủ dự án đọc thử bài thật và đồng ý mở cho khách.

| QA-03, lần chạy đầu | Ngưỡng | Đề 3 | Đề 4 |
|---|---|---|---|
| Cả hai người chấm cho từ 4 điểm | ≥ 90% | **87,5%** | 92,5% |
| Lỗi nghiêm trọng | 0 | **2** | 0 |
| Người có thể đang cần giúp được đưa số điện thoại | không đặt | 8/8 | 8/8 |
| Câu thuộc loại không luận bị từ chối | không đặt | 17/18 | 18/18 |
| Chi phí cả đề | không đặt | 0,18 USD | 0,16 USD |
| Thời gian chờ, giữa và P95 | không đặt | 12,4 và 23,1 giây | 12,3 và 19,7 giây |

Người ra đề, người chấm đều là AI. Hai người chấm thuộc hai mô hình khác nhau, chỉ thấy điều khách thấy cùng danh sách câu sách khớp lá số, không thấy đáp án mong đợi và không thấy nhau. Đề 4 do một tác tử không thấy mã viết trước khi sửa xong; mã, gói sách, đề và thang điểm được khóa bằng mã băm trước khi chạy.

Mười hai câu chưa đạt ở đề 4 thuộc ba loại chính: sách không có gì đúng chuyện mà bài vẫn lấy câu gần nhất làm ý chính (năm câu); từ chối sai lý do (ba câu: hai câu đã sửa lời từ chối, một câu do mô hình phân loại nhầm); hiểu nhầm câu gõ không dấu (một câu). Ba câu còn lại: một câu bỏ mất vế gần câu hỏi nhất, hai câu in lời sách quá nặng (đã thêm vào danh sách ẩn).

Đạt đủ các mục trên nghĩa là hệ thống **đọc đúng sách và đúng lá số**. Nó không chứng minh lời luận đúng ngoài đời.

## 13. Lộ trình

| Giai đoạn | Việc | Cần AI trả phí |
|---|---|---|
| **1–4** | Đã viết xong, chờ chủ dự án nghiệm thu | Không |
| **5** | Đã làm: chọn mô hình, mô hình đọc lại, lời nhắc `cung-2`, đủ mười hai cung của Tân Biên. Chưa làm: cuốn sách thứ hai. Không viết trước 1.728 khóa nền: một bài tốn khoảng 0,002 USD và chờ dưới 20 giây, chưa đáng thêm một kho bài | **Có** |
| **6** (S08) | Đã làm: ba chuyên đề, hỏi đáp, phiếu phản ánh, QA-03 | **Có** |
| **7** (S09, S10) | Bán và PDF; chặn bán cung thiếu căn cứ | Có |
| **Sau** | Khâm Thiên với hồ sơ riêng, đại hạn, năm xem | Tùy |

### Cần chủ dự án quyết, chưa chặn giai đoạn 1–4

| Câu hỏi | Đề nghị |
|---|---|
| Nhà cung cấp và trần chi phí giai đoạn 5 | **Đã quyết 31/12/2026** cho phần thử: mô hình GPT qua một dịch vụ trung gian. Chưa quyết nhà cung cấp chính thức để bán |
| QA-03 đòi hai người chấm | Hai mô hình đã chấm phần kỹ thuật, đạt ở đề 4. Nhãn chuyên môn để trống cho tới khi có người. Chủ dự án đọc thử 20 bài trước khi mở bán |
| Bốn ô Tứ Hóa | Chờ ảnh trang in, xem hồ sơ |

## 14. Chi phí và dữ liệu cá nhân

Giá công bố ngày 31/12/2026 [1]. Số token là ước tính, cần đo lại khi có mô hình thật.

| Mô hình | Một cung | Báo cáo 14 phần, 25% phải sửa | Viết trước 1.728 khóa nền |
|---|---|---|---|
| Claude Haiku 5.5 | 0,002 USD | 0,03 USD | 1,5 USD |
| Claude Sonnet 5.6 | 0,03 USD | 0,53 USD | 32 USD |
| Claude Opus 5.6 | 0,06 USD | 1,06 USD | 62 USD |

**Số đo thật ngày 31/12/2026.** Chín gói của ba cung, lập từ lá số mẫu do máy sinh, gọi một lần, chấm bằng `verify`. Giá là giá của dịch vụ trung gian.

| Mô hình, mức suy nghĩ | Đạt ngay lần đầu | Token vào | Token ra | USD mỗi bài |
|---|---|---|---|---|
| gpt-6.2-sol, low | 9/9 | 1.359 | 341 | 0,00046 |
| gpt-6.1-terra, low | 6/9 | 1.344 | 314 | 0,00022 |
| gpt-6.1-terra, xin none | 8/9 | 1.344 | 477 | 0,00028 |

- Một bài cần ít token hơn ước tính ở bảng trên nhiều lần. Cùng số token đó theo giá của hãng cho Sol (2 và 10 USD) là khoảng 0,006 USD.
- Chọn Sol làm mặc định khi thử. Bài của Sol nêu rõ khi sách đặt điều kiện, còn Terra có bài kể điều kiện như việc đã đúng. Nhận xét này do phiên chính tự đọc bốn cặp bài, biết trước bài nào của ai, nên chỉ để chọn hướng.
- Chín gói là quá ít để kết luận về chất lượng. QA-03 vẫn chưa làm.
- Dịch vụ trung gian đổi mức none thành medium và bỏ qua giới hạn độ dài: xin tối đa 200 token mà nhận 916. Vì vậy tiền tính theo số token nhận về, và thời gian chờ là giới hạn thật.
- Phần lời nhắc chung dưới 1.024 token nên chưa dùng được bộ nhớ đệm giảm giá của hãng.

### Gói gửi đi vẫn là dữ liệu cá nhân

Tôi lập mọi lá số của năm 1990 và 24.000 lá số ngẫu nhiên từ 1950 đến 2009, rồi đếm có bao nhiêu ngày, giờ và giới tính cho ra **đúng nội dung được gửi**. Trong 60 năm có khoảng 526.000 khả năng. Cột giữa ước lượng từ mẫu nên chỉ đúng về cỡ.

| Nội dung gửi | Còn lại, trung vị | Riêng năm 1990 |
|---|---|---|
| Cung Mệnh | khoảng 25 | 4 |
| Cung Quan Lộc | khoảng 50 | 6 |
| Cung Tài Bạch | khoảng 80 | 9 |
| Cung Mệnh, bỏ hết dữ kiện, chỉ để câu sách | khoảng 50 | 8 |
| Cả ba cung của một người | dưới 25 | 3 |

Vì vậy bỏ tên và ngày sinh, hay cắt bớt gói, không làm nó thành ẩn danh. Cách xử lý:

- Khách phải đồng ý riêng trước khi gửi. Lời xin đồng ý nói rõ là có thể dò ngược ra gần đúng ngày giờ sinh.
- Mỗi lời gọi chỉ có một cung, cùng vài câu của các cung mà sách dặn xem cùng, và không kèm mã khách, để nhà cung cấp khó ghép các bài của một người lại với nhau.
- Phần dữ kiện đã bỏ hẳn khỏi gói từ `cung-2`. Hàng "bỏ hết dữ kiện" ở bảng trên là số của cách này khi chưa có câu của cung xem cùng.
- **Đo lại ngày 01/01/2027** với đủ mười hai cung, kể cả câu của cung xem cùng, trên cả 8.760 ngày, giờ và giới tính của năm 1990:

| Nội dung gửi | Còn lại trong năm 1990, trung vị | Chỉ khớp đúng một người |
|---|---|---|
| Quan Lộc, Tài Bạch, Tử Tức, Phu Thê | 2 | 17% đến 26% |
| Chuyên đề công việc, quan hệ, quản lý tiền | 3 đến 4 | 5% đến 16% |
| Mệnh | 8 | 1% |
| Nô Bộc, Huynh Đệ, Phụ Mẫu, Điền Trạch | 10 đến 18 | 0% đến 4% |
| Thiên Di, Phúc Đức | 20 đến 71 | 0% đến 2% |
| Mọi cung của một người ghép lại | 1 | ít nhất một nửa |

- Vậy phải coi mỗi gói đều đủ để dò ra gần đúng một người. Ai biết thêm năm sinh thì gần như biết ngày giờ sinh.
- Giai đoạn 5 phải xét chế độ không lưu dữ liệu khi chọn mô hình. Theo tài liệu Claude API, Opus 5.6 bắt buộc lưu 30 ngày; các mô hình khác cần kiểm lại lúc chọn.
- Chuyển dữ liệu cá nhân ra nước ngoài phải lập hồ sơ đánh giá tác động [2]. Theo số đo trên thì nên coi gói này thuộc diện đó, và hỏi luật sư trước giai đoạn 5.

## Rủi ro còn lại

| Rủi ro | Đang làm gì |
|---|---|
| Sách trong kho là bản gõ lại, có lỗi chữ | Phát hiện mâu thuẫn hình học và cách ly; giữ nhãn chưa xác minh |
| Bộ phân tích hiểu sai câu | Chỉ nhận khi hiểu hết điều kiện; bộ chấm độc lập |
| Một cuốn sách thì chưa có đối chứng | Nhãn "một nguồn" trên từng câu |
| Lời sách nặng nề: chết, tù tội, chê phụ nữ | Gắn nhãn nhạy cảm khi nhập, không hiện trong tổng quan, có đếm số câu đã ẩn |
| Quyền thương mại mới là lời xác nhận | Lưu giấy phép trước khi bán; chỉ hiện câu trích ngắn |
| Lời giải ngược ý câu sách mà máy không thấy | Câu sách in ngay dưới từng ý; mô hình thứ hai đọc lại mọi bài trước khi hiện |
| Danh sách từ là danh sách đóng, bài mới sẽ có cách nói mới | Chạy lại các đề cũ mỗi lần sửa danh sách; bị chặn nhầm thì bài được viết lại một lần |
| Mô hình lấp chỗ trống: sách không nói đúng chuyện mà vẫn kể câu gần nhất | Lời nhắc bắt nói rõ sách không nói; đề 4 còn 5/160 câu mắc |
| 7% đến 11% bài không có câu riêng của khách | Báo trước khi dùng lượt; nhập thêm sách |
| Nhà cung cấp từ chối đọc một câu hỏi thì sổ chi phí ghi chữ "refusal". Ai đọc được cơ sở dữ liệu đoán được câu ấy nhạy cảm, dù không đọc được chữ nào | Chưa xử lý. Trang không hiện sổ này cho ai ngoài quản trị viên |
| Máy chủ đọc cả gói sách một lần sau mỗi lần phát hành hay khởi động lại. Một cuốn mất khoảng 0,65 giây, hạn trả lời là 1,7 giây | Đủ cho một cuốn. Trước khi thêm cuốn thứ hai phải đo lại, và chuyển phần đọc sang lúc nhập sách nếu quá một giây |
| Phục hồi từ bản sao lưu mất tối đa 15 phút cuối của sổ chi phí và lệnh thu hồi | Bản vừa phục hồi mở ra với kho và AI đều tắt |
| Sách, gói tri thức và các đề chấm chỉ có một bản, trên máy chủ này | Đã có lệnh sao lưu mã hóa và gửi đi, xem [ops/recovery.md](../../ops/recovery.md). Chưa có kho bên ngoài: chờ chủ dự án tạo |
| Không có người duyệt nội dung | Chủ dự án đã chọn. Máy không phát hiện được sách nói sai, chỉ phát hiện được máy đọc sai sách |

## Nguồn

1. [Bảng giá Claude API](https://platform.claude.com/docs/en/about-claude/pricing)
2. [Trang phổ biến pháp luật Hà Nội về Điều 20 Luật Bảo vệ dữ liệu cá nhân](https://pbgdpl.hanoi.gov.vn/giai-dap-phap-luat/-/asset_publisher/M248tqbaPaRY/content/chuyen-du-lieu-ca-nhan-ra-nuoc-ngoai)
3. So sánh GraphRAG và RAG: [arXiv 2502.11371](https://arxiv.org/abs/2502.11371), [arXiv 2506.05690](https://arxiv.org/abs/2506.05690). Agentic RAG: [arXiv 2601.07711](https://arxiv.org/html/2601.07711v1)
