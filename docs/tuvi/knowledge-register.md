# Sổ kiến thức chưa kiểm chứng

Sổ này liệt kê mọi kiến thức về lịch và tử vi mà phần mềm đang dùng nhưng chưa được đối chiếu với nguồn chuẩn. Chủ dự án yêu cầu lập sổ ngày 30/12/2026: khi có bộ kiến thức chuẩn, chủ dự án sẽ huấn luyện và xác minh đầy đủ theo sổ này.

Quy tắc dùng sổ:

- Chưa mục nào ở trạng thái "đã kiểm chứng". Mọi lá số vì thế mang `status: "unverified"`.
- Một mục chỉ được chuyển sang "đã kiểm chứng" khi có nguồn do chủ dự án chỉ định, ghi rõ tên sách, lần in, trang, ngày kiểm và người kiểm. Khớp với thư viện mã nguồn mở hay với trang web không đủ để chuyển trạng thái.
- Không lấy đầu ra của bộ lập làm đáp án. Lá số mẫu phải do người lập từ nguồn chuẩn rồi mới so với máy.
- Khi sửa một bảng luật, tăng `RULES_VERSION`. Khi sửa quy ước lịch, tăng `CALENDAR_VERSION`. Lá số đã lưu giữ phiên bản lúc lập.
- Thêm kiến thức mới vào mã thì thêm một dòng vào sổ trong cùng thay đổi.
- Khi có sách, một hàng của bảng Tứ Hóa, Khôi Việt, Lưu Hà, Thiên Trù, Thiên Quan, Thiên Phúc hay độ sáng có thể sửa bằng một bản quy tắc ở `/quan-tri` (S06), ghi sách và trang ở ô Nguồn. Lá số lấy từ sách ghi vào `APPROVED` trong `src/domain/rule_samples.py`; danh sách này đang rỗng, và 240 mẫu còn lại do máy sinh nên không phải đáp án.

## Cách đọc cột "Đối chiếu đã có"

Ngày 30/12/2026, một phiên độc lập so bộ lập với hai thư viện mã nguồn mở trên 2.000 lá số ngẫu nhiên: iztro 2.7.1 (theo lối Trung Hoa) và lasotuvi 0.1.2 (theo lối Việt Nam). Bằng chứng nằm ở `docs/tuvi/evidence/lib-eval-2026-12-30/`, ngoài Git.

| Ký hiệu | Nghĩa |
|---|---|
| Khớp 2 | Khớp cả hai thư viện trên 2.000 lá số |
| Khớp lasotuvi | Khớp lasotuvi, iztro không có sao này hoặc cho kết quả khác |
| Khớp iztro | Khớp iztro, lasotuvi cho kết quả khác |
| Lệch cả hai | Không khớp hoàn toàn thư viện nào. Ưu tiên kiểm trước |
| Chưa so | Chưa so với thư viện nào |

Cột này chỉ nói về hai thư viện. Tra cứu ngày 31/12/2026 cho thấy lasotuvi lệch sách ở nhiều chỗ, nên khớp hay lệch thư viện không nói lên đúng sai. Kết quả tra cứu sách nằm ở mục [Đối chiếu nhiều nguồn](#đối-chiếu-nhiều-nguồn); mỗi dòng dưới đây có mã để tra sang mục đó.

## L · Lịch và giờ sinh

Mã nằm ở `src/domain/lunar.py` và `src/domain/calendar.py`. Chi tiết cách tính ở [calendar.md](calendar.md).

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| L01 | Quy đổi âm dương lịch 1900–2100 theo thuật toán thiên văn của Jean Meeus, cách trình bày của Hồ Ngọc Đức. Tháng 11 chứa Đông chí, tháng nhuận là tháng đầu tiên không có trung khí | Khớp lunar-vn 73.384/73.384 ngày. Lệch PyEphem ở 3 tháng có điểm sóc cách nửa đêm dưới 90 giây: 06/1944, 12/2072, 11/2077 | Lịch in chính thức của Việt Nam cho 1901–2100, so riêng ba tháng trên và các năm có nhuận |
| L02 | Múi giờ +7 cho toàn bộ 1900–2100 | Chưa so. Trước 1968, lịch in ở hai miền từng dùng múi giờ khác | Lịch in đương thời cho 1900–1967, danh sách ngày lệch |
| L03 | Giờ Tý muộn 23:00–23:59 tính sang ngày âm hôm sau | Chưa so | Quy định của nguồn chuẩn về giờ Tý |
| L04 | Sinh tháng nhuận an theo số của tháng nhuận đó | Chưa so | Quy định của nguồn chuẩn về tháng nhuận |
| L05 | Giờ sinh là giờ đồng hồ Việt Nam, mỗi giờ địa chi dài hai tiếng tính từ 23:00. Không hiệu chỉnh theo kinh độ nơi sinh hay theo mùa | Chưa so | Nguồn chuẩn có dùng bảng giờ theo tháng hay giờ mặt trời thật không |
| L06 | Tháng an sao là tháng âm lịch, năm đổi ở Tết. Không dùng tiết khí hay Lập Xuân | Chưa so | Xác nhận của nguồn chuẩn |
| L07 | Tứ trụ hiển thị: Can Chi năm, tháng, ngày, giờ. Trụ tháng lấy theo tháng âm lịch, không theo tiết khí như Bát Tự | Một ca tính tay: 22/01/2023 giờ Sửu ra Quý Mão, Giáp Dần, Canh Thìn, Đinh Sửu | Lịch vạn niên in, so Can Chi ngày ở nhiều năm |
| L08 | Chưa biết giờ sinh thì không lập lá số | Không phải kiến thức, là lựa chọn sản phẩm | Chủ dự án quyết |
| L09 | Tuổi tính theo tuổi âm: năm xem trừ năm sinh âm lịch cộng một. Lá số xem được đến 120 tuổi | Chưa so | Xác nhận của nguồn chuẩn |

## K · Khung lá số

Mã nằm ở `src/domain/tuvi_engine.py`, bảng ở `src/domain/tuvi_rules.py`.

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| K01 | Cung Mệnh: từ Dần đếm thuận đến tháng sinh, rồi đếm nghịch đến giờ sinh. Cung Thân: từ cung tháng đếm thuận đến giờ sinh | Khớp iztro 100% | Trang quy tắc của nguồn chuẩn |
| K02 | Mười hai cung theo chiều thuận từ Mệnh: Mệnh, Phụ Mẫu, Phúc Đức, Điền Trạch, Quan Lộc, Nô Bộc, Thiên Di, Tật Ách, Tài Bạch, Tử Tức, Phu Thê, Huynh Đệ | Khớp iztro 100% | Như trên |
| K03 | Can của 12 cung theo ngũ hổ độn từ Can năm sinh | Khớp iztro 100% | Như trên |
| K04 | Cục là ngũ hành nạp âm của Can Chi cung Mệnh. Bảng nạp âm 30 cặp. Thủy nhị, Mộc tam, Kim tứ, Thổ ngũ, Hỏa lục | Khớp iztro 100% | Bảng nạp âm và bảng Cục in |
| K05 | An Tử Vi theo Cục và ngày sinh. Sáu sao nhóm Tử Vi và tám sao nhóm Thiên Phủ theo khoảng cách cố định, Thiên Phủ đối xứng Tử Vi qua trục Dần Thân | Khớp 2 cho cả 14 chính tinh | Bảng an Tử Vi in, 5 Cục nhân 30 ngày |
| K06 | Tuần theo con giáp của năm sinh. Triệt theo Can năm: Giáp Kỷ ở Thân Dậu, Ất Canh ở Ngọ Mùi, Bính Tân ở Thìn Tỵ, Đinh Nhâm ở Dần Mão, Mậu Quý ở Tý Sửu | Khớp lasotuvi 100% | Bảng in |
| K07 | Đại hạn khởi tại Mệnh, tuổi bắt đầu bằng số Cục, mỗi cung 10 năm, dương nam và âm nữ đi thuận, âm nam và dương nữ đi nghịch | Khớp 2 về tuổi bắt đầu | Quy tắc in |
| K08 | Trước đại hạn đầu tiên, các tuổi từ 1 đến trước số Cục tính ở cung Mệnh | Chưa so | Quy tắc in về tuổi trước khi nhập hạn |
| K09 | Mệnh chủ và Thân chủ đều tra theo Chi năm sinh | Mệnh chủ chỉ khớp iztro 14,2% vì iztro tra theo Chi cung Mệnh. Thân chủ khớp iztro 92,7% | Bảng in. Chủ dự án đã chốt giữ cách tra theo Chi năm sinh |
| K10 | Âm dương theo Can năm. Câu quan hệ Mệnh và Cục so hành nạp âm năm sinh với hành của Cục: bình hòa, Mệnh sinh Cục, Cục sinh Mệnh, Mệnh khắc Cục, Cục khắc Mệnh | Chưa so | Cách phát biểu của nguồn chuẩn |
| K11 | Vòng Tràng Sinh khởi theo Cục: Thủy và Thổ ở Thân, Mộc ở Hợi, Kim ở Tỵ, Hỏa ở Dần. Dương nam và âm nữ đi thuận, còn lại đi nghịch | Khớp iztro 100% | Quy tắc in |
| K12 | Tam hợp là hai cung cách bốn cung, xung chiếu là cung đối diện | Chuẩn chung | Không cần |

## S · Phụ tinh

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| S01 | Theo giờ sinh: Văn Xương từ Tuất nghịch, Văn Khúc từ Thìn thuận, Địa Kiếp từ Hợi thuận, Địa Không từ Hợi nghịch, Thai Phụ sau Văn Khúc hai cung, Phong Cáo trước Văn Khúc hai cung | Khớp 2 | Bảng in |
| S02 | Theo tháng sinh: Tả Phù từ Thìn thuận, Hữu Bật từ Tuất nghịch, Thiên Hình từ Dậu thuận, Thiên Riêu từ Sửu thuận | Khớp 2 | Bảng in |
| S03 | Thiên Y đồng cung Thiên Riêu. Địa Giải từ Mùi thuận theo tháng | Khớp lasotuvi, iztro không có | Bảng in |
| S04 | Thiên Giải từ Thân thuận theo tháng | **Lệch cả hai**: iztro 51,0%, lasotuvi 8,6% | Bảng in |
| S05 | Theo ngày sinh: Tam Thai từ Tả Phù thuận, Bát Tọa từ Hữu Bật nghịch, Ân Quang từ Văn Xương thuận đến ngày rồi lùi một cung | Khớp 2 | Bảng in |
| S06 | Thiên Quý từ Văn Khúc nghịch đến ngày rồi tiến một cung | Khớp lasotuvi 100%, iztro 17,4%. Điểm trường phái còn mở | Bảng in |
| S07 | Theo Can năm: Lộc Tồn, Kình Dương sau một cung, Đà La trước một cung, Thiên Quan, Thiên Phúc | Khớp 2 | Bảng in |
| S08 | Thiên Khôi và Thiên Việt: Giáp Mậu ở Sửu Mùi, Ất Kỷ ở Tý Thân, Bính Đinh ở Hợi Dậu, Canh Tân ở Ngọ Dần, Nhâm Quý ở Mão Tỵ | **Lệch cả hai**: iztro 88,5%, lasotuvi 57,3%. Chủ dự án đã chốt giữ bảng này | Bảng in của sách Tam Hợp Việt Nam |
| S09 | Lưu Hà theo Can năm: Giáp Dậu, Ất Tuất, Bính Mùi, Đinh Thân, Mậu Tỵ, Kỷ Ngọ, Canh Mão, Tân Thìn, Nhâm Hợi, Quý Dần | **Lệch**: lasotuvi 69,8%, iztro không có. Còn mở | Bảng in |
| S10 | Thiên Trù theo Can năm: Giáp Tỵ, Ất Ngọ, Bính Tý, Đinh Tỵ, Mậu Ngọ, Kỷ Thân, Canh Dần, Tân Ngọ, Nhâm Dậu, Quý Tuất | Khớp lasotuvi 100%, iztro 89,6%. Còn mở | Bảng in |
| S11 | Quốc Ấn cách Lộc Tồn chín cung thuận, Đường Phù tám cung nghịch, Văn Tinh bốn cung thuận, tính cả cung Lộc Tồn | Khớp lasotuvi, iztro không có | Bảng in |
| S12 | Vòng Bác Sĩ 12 sao từ Lộc Tồn, dương nam và âm nữ đi thuận | Khớp 2 | Bảng in |
| S13 | Vòng Thái Tuế 12 sao từ Chi năm, luôn đi thuận | Khớp 2 | Bảng in |
| S14 | Theo Chi năm: Thiên Không sau Thái Tuế một cung, Thiên Mã, Đào Hoa, Hoa Cái, Kiếp Sát, Cô Thần, Quả Tú, Thiên Khốc, Thiên Hư, Long Trì, Phượng Các, Giải Thần, Hồng Loan, Thiên Hỷ, Thiên Đức, Nguyệt Đức | Khớp 2 | Bảng in |
| S15 | Phá Toái: Tý Ngọ Mão Dậu ở Tỵ, Dần Thân Tỵ Hợi ở Dậu, Thìn Tuất Sửu Mùi ở Sửu | Khớp iztro 100%, lasotuvi 33,4% | Bảng in |
| S16 | Hỏa Tinh và Linh Tinh: cung khởi theo Chi năm, đếm đến giờ sinh. Dương nam và âm nữ thì Hỏa thuận, Linh nghịch; âm nam và dương nữ thì ngược lại | **Lệch cả hai**: iztro khoảng 59%, lasotuvi 77,4%. Chủ dự án đã chốt giữ cách này | Bảng in của sách Tam Hợp Việt Nam, cả cung khởi lẫn chiều đếm |
| S17 | Thiên Tài từ Mệnh thuận đến Chi năm, Thiên Thọ từ Thân thuận đến Chi năm. Thiên Thương ở Nô Bộc, Thiên Sứ ở Tật Ách | Khớp 2 | Bảng in |
| S18 | Đẩu Quân: từ cung Chi năm đếm nghịch đến tháng sinh, rồi thuận đến giờ sinh. Thiên La ở Thìn, Địa Võng ở Tuất | Khớp lasotuvi, iztro không có | Bảng in |
| S19 | Danh sách sao gồm 14 chính tinh và 55 phụ tinh cùng hai vòng. Sách khác có thể có thêm sao hoặc gọi tên khác: Tả Phù hay Tả Phụ, Thiên Riêu hay Thiên Diêu, Tràng Sinh hay Trường Sinh | Chưa so | Danh mục sao của nguồn chuẩn |

## D · Miếu, vượng, đắc, hãm

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| D01 | Bảng độ sáng 14 chính tinh theo 12 cung, 168 ô, năm mức miếu, vượng, đắc, bình, hãm. Bảng `BRIGHTNESS` | Chưa so | So từng ô với bảng in |
| D02 | Kình Dương, Đà La đắc ở Thìn Tuất Sửu Mùi. Hỏa Tinh, Linh Tinh đắc ở Dần Mão Thìn Tỵ Ngọ. Địa Không, Địa Kiếp đắc ở Dần Thân Tỵ Hợi. Các cung khác hãm | Chưa so | Bảng in |
| D03 | Các phụ tinh khác chưa có độ sáng, giao diện để trống | Còn mở | Bảng in cho Xương, Khúc, Tả, Hữu, Khôi, Việt, Lộc Tồn, Thiên Mã và các sao khác |

## H · Tứ Hóa và Phi Tinh

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| H01 | Bảng Tứ Hóa mặc định `vn` theo Can, thứ tự Lộc, Quyền, Khoa, Kỵ. Giáp: Liêm Phá Vũ Dương. Ất: Cơ Lương Vi Âm. Bính: Đồng Cơ Xương Liêm. Đinh: Âm Đồng Cơ Cự. Mậu: Tham Âm Hữu Cơ. Kỷ: Vũ Tham Lương Khúc. Canh: Dương Vũ Đồng Âm. Tân: Cự Dương Khúc Xương. Nhâm: Lương Vi Phủ Vũ. Quý: Phá Cự Âm Tham | Hóa Lộc, Hóa Quyền khớp 2. Hóa Khoa, Hóa Kỵ khớp lasotuvi 100%, iztro 77,8% và 88,5% do hàng Canh và Nhâm. Chủ dự án đã chốt bảng Việt Nam | Bảng in của sách Tam Hợp Việt Nam |
| H02 | Bảng mang tên `trung_chau` trong mã: Canh Khoa ở Thái Âm, Kỵ ở Thiên Đồng; Nhâm Khoa ở Tả Phù. Có sẵn, không mặc định. Tên này gọi sai, xem mục đối chiếu | Với bảng này phi hóa khớp iztro 100% | Đặt lại tên khi chủ dự án chốt bảng |
| H03 | Phi hóa: mỗi cung lấy Can của mình tra bảng Tứ Hóa, bốn hóa bay đến cung đang chứa sao tương ứng | Với bảng `vn` khớp iztro 82,4%, phần lệch do hàng Canh và Nhâm | Sách Phi Tinh do chủ dự án chỉ định |
| H04 | Tự hóa: hóa bay về chính cung phát ra | Chưa so | Như trên, kể cả cách gọi ly tâm và hướng tâm |
| H05 | Cung Lai Nhân: cung có Can trùng Can năm sinh, tìm từ Dần đến Hợi | Chưa so | Như trên |
| H06 | Lớp Phi Tinh dùng chung vị trí sao của lá số Tam Hợp và dùng bảng `vn` cho cả hai lớp | Lựa chọn của chủ dự án ngày 30/12/2026 | Xem các phái Phi Tinh có chấp nhận cách ghép này không |

## N · Lớp năm xem

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| N01 | Tiểu hạn: cung khởi theo Chi năm sinh, Dần Ngọ Tuất ở Thìn, Thân Tý Thìn ở Tuất, Tỵ Dậu Sửu ở Mùi, Hợi Mão Mùi ở Sửu. Nam thuận, nữ nghịch | Chưa so | Bảng in |
| N02 | Chín lưu tinh: Lưu Thái Tuế, Lưu Tang Môn, Lưu Bạch Hổ, Lưu Thiên Khốc, Lưu Thiên Hư, Lưu Thiên Mã theo Chi năm xem; Lưu Lộc Tồn, Lưu Kình Dương, Lưu Đà La theo Can năm xem | Chưa so | Danh sách lưu tinh và cách an của nguồn chuẩn |
| N03 | Lưu Tứ Hóa theo Can năm xem, dùng cùng bảng với H01 | Chưa so | Như H01 |
| N04 | Nguyệt hạn: từ cung tiểu hạn kể là tháng Giêng, đếm nghịch đến tháng sinh, kể cung đó là giờ Tý, đếm thuận đến giờ sinh thì được cung tháng Giêng, mỗi tháng tiến một cung. Tháng nhuận dùng cung của tháng cùng số | Hai sách: Tân Biên mục 10.4 (cách thứ nhất trong ba cách, sách ghi là cách hay dùng), Hàm Số mục Nguyệt hạn. Tháng nhuận theo Khảo Luận | Bản in, và chủ dự án chọn một trong ba cách |
| N05 | Nhật hạn: cung nguyệt hạn là mồng một, mỗi ngày tiến một cung | Hai sách: Tân Biên mục 10.5, Hàm Số | Bản in |
| N06 | Chưa có lưu đại hạn và điểm số theo năm | Chưa làm. Ví dụ lưu đại hạn trong bản số hóa tự mâu thuẫn; không có bảng trọng số nào được duyệt | Bản in, bảng trọng số |
| N22 | Cung tiểu hạn là chuyện chính của năm, cung đại vận là nền của mười năm (`nam.toml`, 24 ý theo cung) | Cách đọc phổ biến: hạn đứng ở cung nào xét cung ấy. Lời tả là của dự án, không đoán việc cụ thể | Nguồn nói nghĩa của từng cung khi hạn tới |
| N23 | Chính tinh ở cung của năm: 14 sao, sáng và tối (28 ý), và một câu cho mười năm (28 câu) | Tân Biên mục 3.2, chỉ lấy hướng thuận hay khó và tính chất. Bỏ mọi câu về đau ốm, tai nạn, kiện tụng, tang, tù, chết, và mọi lời hứa phát tài | Người am hiểu đọc duyệt |
| N24 | Nửa đầu hay nửa sau năm theo nhóm Bắc Đẩu, Nam Đẩu của chính tinh đứng đầu cung. Tử Vi thuộc cả hai nên không nói. Có Tuần, Triệt thì không nói | Tân Biên mục 3.1 cho nhịp, chương 1 mục 3 cho nhóm sao. Một cuốn; cuốn này coi Tuần, Triệt như Bắc Đẩu, máy chọn im lặng | Nguồn thứ hai |
| N25 | CHƯA CÓ SÁCH ĐỠ. Bốn Lưu Hóa vào 12 cung (48 ý) | Tân Biên chỉ nói bốn Hóa nhập hạn, không nói theo cung; Lưu Hóa vốn không có trong các sách Việt đang có (xem N03) | Nguồn Việt về Lưu Hóa |
| N26 | CHƯA CÓ SÁCH ĐỠ. Chín lưu tinh vào 12 cung (108 câu) | Nghĩa chung của từng sao theo Tân Biên mục 3.2, phần riêng cho từng cung là của dự án. Bỏ câu về tang và bệnh | Nguồn nói theo cung |
| N27 | Khi các lớp gặp nhau: đại tiểu hạn trùng cung, Lưu Hóa vào cung tiểu hạn, Lưu Kỵ chiếu, Lộc gặp Lộc, Kỵ gặp Kỵ, Lộc và Kỵ chung cung, Lưu Mã gặp lộc, cung trống, Tuần, Triệt (15 ý) | Trùng phùng và Mã gặp Lộc có ở Tân Biên. Các ý còn lại là hiểu biết chung | Như N23 |
| N28 | Một câu cho mỗi tháng theo cung nguyệt hạn, thêm câu khi cung ấy có Lưu Hóa | Dùng N04. Lời của dự án | Như N04 |
| N29 | Không chấm điểm năm. Màu của cung chỉ cho biết có Lưu Lộc, Quyền, Khoa hay Lưu Kỵ | Theo N06 | Bảng trọng số |

## N · Chọn ngày và lịch ngày

Mã nằm ở `src/domain/day_calendar.py` và `src/domain/day_choice.py`, phiên bản `ngay-dev-1`. Các công cụ trả `status: "unverified"`. Số mục nối tiếp nhóm N phía trên để không trùng mã. Mọi dòng đều **chưa kiểm chứng**; tra cứu ngày 1/1/2027.

Nguồn viết tắt: **HK** là Khâm định Hiệp kỷ biện phương thư, bản Tứ khố trên [Wikisource](https://zh.wikisource.org/wiki/欽定協紀辨方書_(四庫全書本)) (chữ chép lại, chưa đối chiếu bản in), ghi kèm số quyển. **PD** là bài [Những việc hạp kỵ của 28 sao](https://phuongdong.wordpress.com/2009/12/17/ch%C6%B0%C6%A1ng-iii-nh%E1%BB%AFng-vi%E1%BB%87c-h%E1%BA%A1p-k%E1%BB%B5-c%E1%BB%A7a-28-sao). **QT** là trang lịch quantrimang của [29/1/2025](https://quantrimang.com/lich-am/2025-01-29) và [17/2/2026](https://quantrimang.com/lich-am/2026-02-17). **XL** là [xemlicham.com/ngay-ky](https://www.xemlicham.com/ngay-ky) và trang [Dương công kỵ nhật](https://www.xemlicham.com/ngay-ky/duong-cong-ky-nhat).

| Mã | Kiến thức đang dùng | Nguồn và chỗ lệch | Cần để kiểm chứng |
|---|---|---|---|
| N11 | Mười hai Trực theo tháng tiết: Kiến rơi vào ngày có Chi trùng Chi tháng tiết. Ngày có tiết đã thuộc tháng mới nên Trực lặp lại | HK quyển 4. Khớp hai ngày ở QT | Lịch in |
| N12 | Nhị thập bát tú chạy liên tục 28 ngày, mốc 29/1/2025 là Sâm | Mốc lấy từ QT, khớp ngày 17/2/2026 và khớp thứ trong tuần | Lịch in, ngày mốc ở thế kỷ 20 |
| N13 | Xếp loại Kiết, Bình, Hung và việc nên, kỵ của từng tú cho tám việc (bảng `_TU_WORDS`). Câu "mọi việc đều tốt" tính cho cả tám việc, câu chỉ nói khởi công hay tạo tác chỉ tính cho động thổ, cưới, an táng khi bài có nêu. Bỏ mọi ngoại lệ theo Chi ngày | PD. Lệch: bài ca quyết Trung Hoa ở [wannianli.tianqi.com](https://wannianli.tianqi.com/news/291460.html) xếp Giác, Khuê, Sâm, Tinh nửa tốt nửa xấu, Vị và Lâu đại cát, Mão cát ít hung nhiều; có trang xếp Cơ là hung. HK không dùng tú để chọn ngày | Sách chọn ngày do chủ dự án chỉ định; cách đọc từng câu thành bảng |
| N14 | Ngày hoàng đạo, hắc đạo: Thanh Long khởi ở Tý (tháng 1, 7), Dần (2, 8), Thìn (3, 9), Ngọ (4, 10), Thân (5, 11), Tuất (6, 12), tính theo **tháng âm**, tháng nhuận theo số tháng | HK quyển 7, khớp QT ngày 29/1/2025. Lệch: HK tính theo tháng kiến (tiết khí), phần mềm theo tháng âm như lịch Việt | Lịch in; chủ dự án chọn tháng âm hay tháng tiết |
| N15 | Giờ hoàng đạo theo Chi ngày: Dần Thân khởi Thanh Long ở Tý, Mão Dậu ở Dần, Thìn Tuất ở Thìn, Tỵ Hợi ở Ngọ, Tý Ngọ ở Thân, Sửu Mùi ở Tuất | HK quyển 7. Khớp QT | Lịch in |
| N16 | Tiết khí bắt đầu trong ngày nào, theo kinh độ biểu kiến của Mặt Trời (Meeus bản gọn), giờ +7. Sai số cỡ 15 phút, tiết sát nửa đêm có thể lệch một ngày. Phần Bát Tự tính tiết khí riêng, chưa so hai bên | Thuật toán thiên văn | Bảng tiết khí in 1900–2100 |
| N17 | Tam nương: 3, 7, 13, 18, 22, 27. Nguyệt kỵ: 5, 14, 23. Dương công kỵ: 13/1, 11/2, 9/3, 7/4, 5/5, 3/6, 8/7, 29/7, 27/8, 25/9, 23/10, 21/11, 19/12 (ngày âm). Tháng nhuận tính như tháng cùng số. Cả ba loại bị loại khỏi kết quả tìm ngày của mọi việc | XL. Lệch: lịch Trung Hoa tính tháng 7 là mùng 1 và 29. HK quyển 36 coi các ngày kỵ này là thuyết không có căn cứ | Chủ dự án quyết có loại hay chỉ cảnh báo |
| N18 | Trực nên và kỵ cho từng việc, cùng ngày Hợi (cưới), ngày Tỵ (xuất hành), trùng nhật Tỵ Hợi (an táng). Trực bị kỵ thì ngày bị loại. Nhập trạch theo mục "ban di", ký hợp đồng theo "lập khế ước, giao dịch"; mua xe không có trong sách, tạm tính như giao dịch | HK quyển 11. Bỏ phục nhật, đại thời, thiên lại, yếm đối, ngũ mộ, quy kỵ và các thần sát chưa tính | Người am hiểu đọc lại từng mục; lệch với các trang lịch Việt chưa so |
| N19 | Kiếp sát, Tai sát, Nguyệt sát, Nguyệt hình, Nguyệt hại, Nguyệt yếm, Tứ phế, Vãng vong (cản trở) và Nguyệt đức, Nguyệt đức hợp, Thiên xá, tam hợp, lục hợp (ủng hộ), tính theo tháng tiết | HK quyển 3, 5, 6; danh sách dùng cho từng việc ở quyển 11. HK quyển 10 có thứ bậc khi cát và hung gặp nhau, phần mềm chỉ liệt kê | Bảng in; quy tắc thứ bậc |
| N20 | Chi ngày so với Chi năm sinh âm: xung, lục hợp, tam hợp, hại. Tuổi âm bằng năm âm của ngày trừ năm sinh cộng một | HK quyển 6 cho các cặp hợp, xung, hại. Đem so với tuổi là tập quán, chưa có nguồn | Sách chọn ngày |
| N21 | Không chấm điểm ngày. Mỗi ngày liệt kê điều nên và điều kỵ có tên, ngày ít điều kỵ đứng trước, rồi đến ngày nhiều điều nên. Ngày không có mục nào nói riêng về việc đang chọn được để riêng, ghi "chưa đủ căn cứ" | Không có nguồn nào cho biết điều nào nặng hơn; thứ tự là cách trình bày của dự án | Bảng trọng số hoặc quy tắc thứ bậc (HK quyển 10) được duyệt |

Chưa đưa vào vì chưa có nguồn đọc được: Ngọc Hạp thông thư, Lục Diệu, Thụ tử, Sát chủ.

## G · Phân loại và cách hiển thị

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| G01 | Chia phụ tinh thành cát và hung để xếp hai cột trong ô cung. Danh sách hung tinh ở `BAD_STARS`, 35 sao | Chưa so. Chỉ ảnh hưởng cách trình bày | Phân loại của nguồn chuẩn |
| G02 | Đánh dấu "Vô chính diệu" khi cung không có chính tinh | Khớp iztro 100% | Không cần |

## A · Luận giải

Mỗi câu luận giải phải trỏ về một đoạn sách có quyền sử dụng, theo D06 và skill `tuvi-rag-validation`. Từ S07, mọi đoạn sách mang nhãn chuyên môn "chưa xác minh" cho tới khi một người có tên đối chiếu; kiểm kỹ thuật của máy và việc hai mô hình đồng thuận không đổi được nhãn này.

| Mã | Tình trạng | Cần để kiểm chứng |
|---|---|---|
| A01 | Sáu tệp PDF hiện có trong thư mục tài liệu là giáo trình Khâm Thiên Tứ Hóa và Đẩu số tinh thành. Chủ dự án quyết định ngày 30/12/2026 không dùng làm nguồn cho bảng luật | Sách thay thế do chủ dự án chọn |
| A02 | Đã nhập đủ mười hai cung của một cuốn sách, chưa đoạn nào được xác minh chuyên môn. Bài luận và lời đáp đã thử với mô hình thật trên lá số giả. Bộ câu hỏi QA-03 ở `tests/ai/inputs.json` do AI viết, giám khảo cũng là AI | Người am hiểu Tử Vi đọc và chấm một phần các bài |
| A03 | Tám quan hệ "xem cung này phải xem cả cung kia" đều có lời dặn nguyên văn của sách kèm trang (52, 168, 181, 190, 198, 208, 217, 235). Sách không dặn cho Phụ Mẫu, Phúc Đức, Điền Trạch, Thiên Di, nên bốn cung ấy xem một mình | Nguồn thứ hai có cùng lời dặn |
| A04 | Ba chuyên đề lấy Quan Lộc, Phu Thê, Tài Bạch làm cung gốc cho công việc, quan hệ, quản lý tiền. Đây là cách hiểu của dự án: sách chỉ dặn xem cung nào cùng cung nào, không gọi tên chuyên đề. Lối viết `chu-de-2` ghép thêm Mệnh, Thiên Di cho công việc; Nô Bộc, Huynh Đệ cho quan hệ; Quan Lộc, Điền Trạch cho tiền, cũng là lựa chọn của dự án | Chủ dự án hoặc nguồn chuẩn xác nhận |

## LD · Lớp luận điểm

Lời do dự án viết ngày 02/01/2027 bằng AI, phiên bản `luan-diem-3`, chưa người am hiểu Tử Vi nào đọc duyệt. `sach` nghĩa là hợp với ít nhất một sách trong thư viện, chưa phải đã kiểm chứng.

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| LD01 | 28 ý của 14 chính tinh ở Quan Lộc và 24 cặp sao cùng cung (`quan_loc.toml`, `ghep.toml`) | Hướng nghề và mức thuận của từng sao theo một cuốn, mục Quan Lộc. Cảnh minh họa và lời khuyên là của dự án | Người am hiểu đọc duyệt |
| LD02 | Tật Ách: sao che chở, Hóa Khoa, Hóa Lộc, Hóa Quyền, Lộc Tồn, Tả Hữu, nhóm Giải, Tuần, Triệt, cung trống, Tràng Sinh, Đế Vượng, Dưỡng, Cô Quả, Hỏa Linh | Một đến hai cuốn, chỉ lấy phần cứu giải và sức chịu | Như LD01 |
| LD03 | CHƯA CÓ SÁCH ĐỠ. Tật Ách: 23 ý của các chính tinh suy từ tính sao, và các nhóm Kình Dương, Đà La, Không Kiếp, Thiên Hình, Khốc Hư, Thiên Mã, Quang Quý | Không. Sách viết về bệnh và tai nạn, không dùng làm căn cứ | Sách nói về sức chịu và nếp sống ở cung này |
| LD04 | CHƯA CÓ SÁCH ĐỠ. Nô Bộc và Tử Tức: 56 ý của 14 chính tinh (`no_boc.toml`, `tu_tuc.toml`), suy từ tính sao và nghĩa cung | Một cuốn nói Nô Bộc theo nhóm sao, nói Tử Tức theo số con và vận của con. Các nhóm phụ tinh, Tứ Hóa, Tuần, Triệt có sách đỡ một phần. Bỏ hết câu về số con, sinh nở, mất con | Sách tả từng chính tinh ở hai cung này |
| LD05 | CHƯA CÓ SÁCH ĐỠ. 168 cặp sao cùng cung ở bảy cung Phụ Mẫu, Phúc Đức, Điền Trạch, Nô Bộc, Thiên Di, Tử Tức, Huynh Đệ (`ghep.toml`) | Ghép từ tính của từng sao, chưa đối chiếu từng cặp | Như LD01 |
| LD06 | CHƯA CÓ SÁCH ĐỠ. Bốn kiểu người ở Mệnh và 192 đường nối sang 12 cung (`noi.toml`) | Cách chia nhóm Tử Phủ Vũ Tướng, Sát Phá Tham, Cơ Nguyệt Đồng Lương, Cự Nhật là phổ biến; lời nối là của dự án | Người am hiểu đọc duyệt |
| LD07 | Sáng là miếu, vượng, đắc; tối là bình hòa và hãm | Cách gộp của dự án | Nguồn nói rõ mức bình hòa |
| LD08 | Cung trống mượn chính tinh ở cung đối diện | Một cuốn nói ở mục Quan Lộc; dùng cho cả 12 cung là lựa chọn của dự án | Nguồn nói cho từng cung |
| LD09 | Mệnh: tính nết, chỗ mạnh và chỗ lệch của 14 chính tinh, Tứ Hóa, Tuần, Triệt, cung trống và các nhóm phụ tinh (`menh.toml`) | Hai cuốn, mục Mệnh và mục ý nghĩa tính tình. Bỏ hết câu về tuổi thọ, bệnh, tai nạn. Cặp sao cùng cung ở Mệnh ghép từ tính của từng sao | Người am hiểu đọc duyệt |
| LD10 | Mệnh: Thân cư sáu cung, và bốn thế Sát Phá Tham, Tử Phủ Vũ Tướng, Cơ Nguyệt Đồng Lương, Cự Nhật | Cách gọi và cách chia là phổ biến; lời tả là của dự án | Nguồn nói rõ khi nào một thế được tính là đủ |
| LD11 | Phu Thê: kiểu người hợp duyên và chỗ cần nhường, 14 chính tinh, 24 cặp, các nhóm (`phu_the.toml`) | Một cuốn, mục Thê Thiếp, chỉ lấy phần tính tình và mức thuận hòa. Bỏ câu về chia ly, số lần cưới, mất nhau | Người am hiểu đọc duyệt |
| LD12 | Tài Bạch: lối kiếm, giữ và tiêu, 14 chính tinh, 24 cặp, các nhóm (`tai_bach.toml`) | Một cuốn, mục Tài Bạch. Bỏ câu hứa giàu nghèo. Không có lời khuyên đầu tư | Người am hiểu đọc duyệt |
| LD13 | Thiên Di: cách ra ngoài, tiếp xúc, đi xa của 14 chính tinh, Tứ Hóa, Tuần, Triệt, cung trống và các nhóm (`thien_di.toml`) | Một cuốn, mục Thiên Di. Bỏ câu về tai nạn, chết ở xa | Người am hiểu đọc duyệt |
| LD14 | Phúc Đức: nếp nhà, chỗ dựa tinh thần và cách nghỉ, cùng các lớp như LD13 (`phuc_duc.toml`) | Một cuốn, mục Phúc Đức. Bỏ câu về tuổi thọ, mồ mả, họ hàng ly tán | Như LD13 |
| LD15 | Phụ Mẫu: cách cha mẹ và con hiểu nhau, cùng các lớp như LD13 (`phu_mau.toml`) | Một cuốn, mục Phụ Mẫu. Bỏ câu về tuổi thọ của cha mẹ và việc mất sớm | Như LD13 |
| LD16 | Điền Trạch: cách gây dựng và giữ chỗ ở, cùng các lớp như LD13 (`dien_trach.toml`) | Một cuốn, mục Điền Trạch. Không hứa nhà đất, không có lời khuyên mua bán | Như LD13 |
| LD17 | Huynh Đệ: cách anh chị em gần và xa nhau, cùng các lớp như LD13 (`huynh_de.toml`) | Một cuốn, mục Huynh Đệ. Bỏ câu về số anh em và việc mất nhau | Như LD13 |

## R · Cách máy hiểu câu chữ của sách

Mã nằm ở `src/domain/knowledge/`. Đây là các chỗ sách không định nghĩa hoặc định nghĩa chưa đủ, nên máy phải chọn. R01 đến R11 ghi trước khi có báo cáo nào của người chấm. R12 đến R30 ghi sau khi viết xong bộ đọc và trước khi mở đáp án của bộ chấm độc lập. R31 đến R37 ghi sau khi chấm lần đầu, vì xem lại các chỗ máy quá dè dặt; bản dùng chúng phải thi đề khác. R38 đến R40 ghi sau khi chấm đề hai. R41 đến R44 ghi sau khi chấm đề bốn, là đề chấm bộ kiểm bài. R45 đến R61 ghi khi sách có đủ mười hai cung, sau khi đọc chín chương mới và trước khi có đề chấm nào cho chín chương đó. R67 đến R70 ghi ngày 1/1/2027, sau khi xem vì sao nhiều câu hỏi không có câu sách nào, không do đề chấm nào báo. R62 đến R66 ghi sau khi đề năm đã chấm lần chính thức: người viết chưa xem đề năm, chỉ được báo các dạng câu cần xem lại, và căn cứ lấy từ sách. Sách trích là "Tử vi đẩu số tân biên", trang theo tệp PDF.

| Mã | Máy đang hiểu | Căn cứ | Cần để kiểm chứng |
|---|---|---|---|
| R01 | "Hội hợp" là cùng cung, hoặc ở hai cung tam hợp, hoặc ở cung xung chiếu. Sao chỉ ở cung nhị hợp thì chưa xét được | Trang 33: "gặp nhau tại cùng một cung, hay chiếu lẫn nhau". Trang 20 dặn xem cả nhị hợp nhưng không gọi là chiếu | Người đọc sách xác nhận nhị hợp có tính là hội hợp không |
| R02 | "Gặp" không kèm kiểu gặp: cùng cung thì đúng, chỉ chiếu thì chưa xét được | Sách dùng "gặp" cho cả hai nghĩa | Như trên |
| R03 | "Gặp Tuần, Triệt án ngữ" là gặp Tuần hoặc Triệt | Hai dấu này hiếm khi cùng một cung; đặc tính Thái Dương, Thái Âm (trang 36, 38) nói về từng dấu | Như trên |
| R04 | Đề mục ghi hai sao trở lên mà cung chỉ có một phần: chưa xét được. Riêng cặp không bao giờ cùng cung, như Kình Đà, hiểu là "một trong hai" | Kình Dương và Đà La luôn nằm hai bên Lộc Tồn | Như trên |
| R05 | "Sáng sủa tốt đẹp" là miếu, vượng, đắc. Bình hòa: chưa xét được. Sao chưa có độ sáng: chưa xét được | Trang 33 | Bảng độ sáng của phụ tinh, mục D03 |
| R06 | Thái Dương, Thái Âm cùng cung với Tuần hoặc Triệt: sáng hay mờ là chưa xét được | Mục 3.5 và 3.8 của sách nói hai sao này đảo tính khi gặp Tuần, Triệt | Người đọc sách xác nhận quy tắc đảo |
| R07 | "Sát tinh" là Kình Dương, Đà La, Hỏa Tinh, Linh Tinh, Địa Không, Địa Kiếp. Có sao sáng lẫn sao mờ trong cung: chưa xét được | Trang 32 gọi là Lục Sát | Như trên |
| R08 | "Nhiều Sát tinh": từ 0 đến 1 là không, từ 2 trở lên chưa xét được, không bao giờ là đúng | Sách không cho con số | Ngưỡng do người đọc sách chọn |
| R09 | Cung vô chính diệu mượn chính tinh xung chiếu, chỉ cho chương có câu dặn này. Câu có vị trí hoặc độ sáng: chưa xét được | Trang 166 và 197 | Cách tính độ sáng khi mượn |
| R10 | "Tứ Mộ" là Thìn, Tuất, Sửu, Mùi. "Tứ Sinh" là Dần, Thân, Tỵ, Hợi | Cách gọi phổ biến, sách không định nghĩa | Trang sách định nghĩa |
| R11 | Mục 4.2 của sách, "Ảnh hưởng của những sao tọa thủ tại cung Mệnh – Thân", được đọc cho cả cung an Thân | Tên mục | Như R01 |
| R12 | Mục 4.2 nói về một cặp sao: "A, B tọa thủ" là có một trong hai, "A, B đồng cung" là có cả hai | Đề mục gộp hai sao; đa số cặp hiếm khi cùng cung | Người đọc sách xác nhận |
| R13 | Danh sách sao đứng sau "gặp" hoặc ở xa, như "Xương, Khúc hội hợp": đủ cả thì đúng, không có sao nào thì sai, có một phần thì chưa xét được. "Không bị A, B xâm phạm" là không có sao nào | Sách không nói cần đủ hay chỉ cần một | Như trên |
| R14 | Tên viết tắt được hiểu theo thứ tự: sao chủ của đề mục, tên đủ in trong câu phú, sao hay đi kèm (Quyền, Khoa thì Lộc là Hóa Lộc; Tuế, Hổ thì Phù là Quan Phù; Phượng thì Long là Long Trì, Giải là Giải Thần; Tọa thì Thai là Tam Thai; Cáo thì Phụ là Thai Phụ; Bật thì Phù là Tả Phù; Kiếp thì Không là Địa Không; Đào, Hồng thì Hỷ là Thiên Hỷ). Vẫn còn nhiều sao thì mọi cách hiểu phải cho cùng kết quả | Các bộ sao mục 2 và 3 của sách | Bảng tên tắt do người đọc sách lập |
| R15 | "Song Lộc" là Hóa Lộc và Lộc Tồn, cần đủ hai. "Song Hao" trong cung là một trong hai, ở xa là cả hai | Đại Hao và Tiểu Hao luôn xung chiếu nhau | Như R12 |
| R16 | "Đơn thủ" với chính tinh là không có chính tinh khác. Với phụ tinh là cung không có chính tinh | Cách dùng trong chương Quan Lộc, Tài Bạch | Như R12 |
| R17 | "Nam mệnh", "Nữ mệnh", "đàn bà", "tuổi Giáp" là điều kiện về người. "Dương nam, Âm nữ" tính theo can năm sinh. "Ứng hợp với Giáp, Canh" là người có can đó. "Ứng hợp với tuổi A và khắc tuổi B" là câu nói về cả hai nhóm tuổi | Trang 18 về âm dương nam nữ | Như R12 |
| R18 | "A hay B" nối vế cuối với vế ngay trước. Trước đó có nhiều vế cùng loại thì hai cách ghép phải cho cùng kết quả. Câu nêu lại sao, năm sinh hoặc vị trí thì tách thành các trường hợp riêng, phần cung và người đứng trước dùng chung | Ngữ pháp, sách không có quy ước | Như R12 |
| R19 | "Không có X tọa thủ" là X không ở trong cung. "Xa lánh X" là không gặp X. Nhóm như Sát tinh không đếm chính sao đang bàn | Ngữ cảnh các câu ở mục 4.2.19 và 4.2.21 | Như R12 |
| R20 | "Nhiều sao sáng sủa", "nhiều văn tinh", "cung Mệnh sáng sủa tốt đẹp": luôn là chưa xét được | Sách không cho con số hay cách cân | Ngưỡng do người đọc sách chọn |
| R21 | Chương viết theo gạch đầu dòng: dấu phẩy giữa "Đơn thủ tại X" và "Y đồng cung" ngăn hai trường hợp. Gạch "+" mang thêm điều kiện của gạch "-" phía trên | Hai vế không thể cùng xảy ra | Như R12 |
| R22 | "Cung Mệnh hay cung Thân" là cung đang xét, chỉ trong mục 4.2. Câu chỉ nêu cung Thân thì chỉ dùng cho cung an Thân. "Thân cư X" xét tại cung an Thân. "X thủ Mệnh" trong chương khác là sao X ở cung Mệnh | Tên mục và câu đầu mục 4.1 | Như R12 |
| R23 | Chi in thiếu dấu: "Ty", "Tỷ" là Tý hoặc Tỵ, "Thần" là Thân hoặc Thìn. Chỉ thu hẹp khi còn đúng một cách xảy ra được theo vị trí sao hoặc theo các gạch bên cạnh. Câu phú và lời giải in hai chi khác nhau thì cả hai cách phải cho cùng kết quả | Vị trí mười bốn chính tinh | Ảnh trang in |
| R24 | Có chữ máy chưa hiểu nằm giữa điều kiện và lời luận thì câu không bao giờ được tính là đúng. Chữ đó chứa "hay", "hoặc", một cung khác hoặc một loại người thì câu cũng không được tính là sai | Không suy diễn khi thiếu dữ kiện | Bổ sung bộ đọc |
| R25 | "Kỵ gặp X", "rất cần gặp X" là lời dặn của sách, không phải điều kiện | Ngữ pháp | Như R12 |
| R26 | Câu sau trong cùng đoạn mà có điều kiện riêng thì thành một câu riêng, mang theo điều kiện của câu đầu và chỉ thay phần được nói lại (vị trí, tuổi, giới, độ sáng). Câu nhận xét, ví dụ đi kèm câu trước. "Cũng như trên" lấy điều kiện của đoạn trên | Ngữ cảnh | Như R12 |
| R27 | "Cùng với X" giữ kiểu gặp của vế trước. "Dù đắc địa hay hãm địa" không giới hạn gì | Ngữ pháp | Như R12 |
| R28 | Hai chỗ câu phú và lời giải in hai sao khác nhau (mục 4.2.2: Kình hay Hình, mục 4.2.18: Hữu hay Phủ): để mở cả hai | Chưa có ảnh trang in | Ảnh trang in |
| R29 | Tuổi Hợi, Mão, Mùi: câu có Hỏa Tinh là chưa xét được. Trang 11 của bản chữ khởi Hỏa Tinh từ Dần, máy khởi từ Dậu. Nghi bản gõ chép trùng hàng bên cạnh | So trọn mục An sao, trang 7 đến 17 | Ảnh trang in |
| R30 | Chiều tốt xấu và nhãn nhạy cảm gắn bằng bảng từ, chỉ để nhận ra hai câu trái nhau và để ẩn lời nặng nề khỏi phần tổng quan. Đo trên 60 câu lấy ngẫu nhiên, ghi nhãn trước khi xem máy: đúng 54, ngược chiều 1, không chắc 5 | Phép đo ngày 31/12/2026, người ghi nhãn là AI | Người đọc sách ghi nhãn một mẫu |
| R31 | Đề mục ghi đúng một nhóm sao mà mục 3 của sách tả chung trong một mục (Xương Khúc, Tả Hữu, Khôi Việt, Kình Đà, Hỏa Linh, Không Kiếp, Khốc Hư, Cô Quả, Đào Hồng, Quang Quý và các nhóm khác ghi trong hồ sơ nguồn) là nói về từng sao, nên có một sao trong cung là đủ. Cả hai sao chỉ chiếu tới mà không sao nào ở trong cung thì chưa xét được. Đề mục ghi bộ khác vẫn theo R04 | Mục 3, trang 39 đến 48. Chương 8 và 12 kể mỗi sao hoặc cặp một lần rồi mới sang các bộ | Như R12 |
| R32 | Danh sách mà không lá số nào có đủ, ví dụ tám chính tinh trong một cung, hiểu là một trong các sao đó | Vị trí mười bốn chính tinh trên 144 khung | Như R12 |
| R33 | Sửa R15: "Song Hao hội hợp" có đủ hai sao trong tầm thì đúng, chỉ có một sao thì chưa xét được | Hai sao luôn xung chiếu nhau, nên chỉ gặp đủ khi một sao ở trong cung hoặc ở cung xung chiếu | Như R12 |
| R34 | Bổ sung R09: cung mượn chính tinh xung chiếu thì Hóa đi theo chính tinh đó là chưa xét được | Trang 166 và 197 chỉ nói về chính tinh | Sách nói rõ Hóa có đi theo hay không |
| R35 | Hai gạch của mục 4.1.3 về năm sinh và giới in dưới gạch Tuyệt địa mà không nói gì tới Tuyệt địa: đúng khi thỏa cả hai cách đặt, chỉ thỏa một cách thì chưa xét được | Trang 52, 53 | Ảnh trang in |
| R36 | "Dương cư Dương vị", "Bại địa", "Tuyệt địa", chính tinh sinh khắc với cung và Bản Mệnh: đọc theo bảng in của chính sách. Cung có hai chính tinh khác hành mà chỉ một sao thỏa: chưa xét được | Trang 6, 26, 31, 33 đến 38, 52 | Nguồn khác về hành của sao; sách khác có thể ghi khác |
| R37 | Các sao kể sau "nhất là" trong "nhiều sao mờ ám, nhất là A, B" là ví dụ, không phải điều kiện | Ngữ pháp, làm rõ R20 | Như R12 |
| R38 | Sửa R25: "cần phải gặp X mới ...", "phải có X mới ..." là điều kiện, vì lời luận chỉ đúng khi có X. Câu sau trong cùng đoạn không mang theo điều kiện đó. Không có chữ "mới" thì vẫn là lời dặn | Ngữ pháp. Đề hai: một người đọc cho là sai, một người cho là chưa rõ khi máy bỏ qua vế này | Như R12 |
| R39 | "Đắc địa" đứng một mình, nói về chính tinh: sao ở miếu hoặc vượng thì chưa xét được. Có đủ chữ "miếu, vượng hay đắc" thì theo đúng chữ. Phụ tinh chỉ có hai bậc nên không đổi | Trang 32, 33 chia bậc, nhưng có câu dùng "đắc địa" để chỉ mọi nơi tốt | Người đọc sách xác nhận nghĩa của "đắc địa" khi đứng một mình |
| R40 | "Cung Mệnh an tại Sửu hoặc có A xung chiếu": chỉ có vị trí mà không có A thì chưa xét được | Đọc theo mặt chữ thì ai an Mệnh tại Sửu cũng được "phú quý tột bậc", trái với cả đoạn | Ảnh trang in |
| R41 | Câu chỉ đặt tên cho một thế sao, như "gọi là Mệnh vô Chính diệu", không phải lời luận. Bảy câu bị cách ly với lý do `naming`, không hiện và không gửi đi | Trang 53, 54, 56. Đề bốn: mô hình viết bài biến cái tên thành tính nết | Người đọc sách xác nhận bảy câu không mang ý luận nào |
| R42 | Câu chỉ xét thuận lý, nghịch lý hay "độ số cũng bị chiết giảm", và câu chỉ dựa vào tuổi, giới tính, Mệnh và Cục: khách đọc được, nhưng không gửi cho mô hình | Bài luận không được kể lý do của lá số, mà các câu này không có ý nào khác. Đề bốn: khoảng 17 bài kể lại lý do bằng lời vòng | Không cần, đây là cách dùng chứ không phải nghĩa của câu |
| R43 | "Độ số" được chiết giảm hay gia tăng là nói mức tốt xấu, không phải tuổi thọ, nên không gắn nhãn nặng nề | Ngữ cảnh mục 4.1 | Như R12 |
| R44 | Bổ sung R30: lời chê thân thể, trí tuệ, phẩm giá ("kém thông minh", "nghèo hèn", "xấu xí") và lời báo nguy tới tính mạng thì ẩn. Tật thường của tính tình ("nóng nảy", "ghen", "kiêu", "lười") vẫn hiện. "Không thế sống lâu" đọc là "không thể sống lâu". Thêm 36 câu bị ẩn, tổng 337 | Quyết định ẩn câu nặng nề, ngày 31/12/2026. Thấy khi xem trang thật, không phải do ca kiểm thử báo | Chủ dự án đọc lại danh sách câu bị ẩn |
| R45 | Đề mục in dính hoặc thừa khoảng trắng ("13.3.11.Thiên Tướng", "15.2.28 . Quan Đới, Lâm Quan") vẫn là đề mục nếu sau số là chữ hoa. Đề mục in tràn dòng được nối lại | Trang 132, 143, 201, 223. Nếu bỏ sót, câu bên dưới bị gán cho sao của đề mục trước | Ảnh trang in |
| R46 | Đề mục bằng lời thường như "Tiên quyết", "Kết hợp nhận định", "Ảnh hưởng của những sao…" không đặt điều kiện. Tên sao thì chữ nào cũng viết hoa | Trang 168, 198, 217 | Như R12 |
| R47 | Gạch đứng đầu đề mục mà không thêm điều kiện nào là lời chung cho mọi trường hợp của đề mục. Các gạch hẹp hơn bên dưới được ưu tiên, không tính là in chồng. Chỉ gạch đầu tiên được hiểu vậy | Cách trình bày, ví dụ trang 126, 133, 149, 182, 203, 212 | Người đọc sách xác nhận lời chung có còn đúng khi gạch hẹp nói ngược lại không |
| R48 | Bổ sung R21: hai vế cách nhau bằng dấu phẩy là hai trường hợp khi không cách an mười bốn chính tinh nào cho cả hai vế cùng đúng với sao của đề mục. Máy xét trước khi tính tới tên cung vì tên cung có thể in lỗi | Vị trí mười bốn chính tinh trên 144 khung. Ví dụ trang 190, mục 12.3: Đồng đơn thủ tại Mão và Đồng, Nguyệt tại Tý | Như R12 |
| R49 | "Dương cung" là cung Tý, Dần, Thìn, Ngọ, Thân, Tuất; "Âm cung" là sáu cung còn lại | Trang 6, mục 3.2 | Không cần thêm, sách định nghĩa rõ |
| R50 | "Nam Đẩu tinh": Phủ, Tướng, Lương, Sát, Đồng, Nhật, Cơ. "Bắc Đẩu tinh": Nguyệt, Tham, Cự, Liêm, Vũ, Phá. Tử Vi thuộc cả hai. Gạch nói một loại đồng cung thì cung không có sao loại kia và không có Tử Vi | Nhóm sao: đề mục trang 33 đến 38. Vế loại trừ: trang 198, 217 có gạch riêng cho cung có đủ hai loại và cho Tử Vi | Người đọc sách xác nhận vế loại trừ |
| R51 | "Sinh ban ngày", "sinh ban đêm": chưa xét được | Trang 6 chỉ kể mười hai giờ. Sách không nói giờ nào bắt đầu ngày, giờ nào bắt đầu đêm, nhất là giờ Mão và giờ Dậu | Nguồn ghi rõ ranh giới ngày đêm |
| R52 | "Coi Thiên Đồng (…) – Thái Âm (…)" là lời dẫn sang chỗ khác, không phải lời luận và không có điều kiện | Trang 201, 202, 220. Câu được dẫn đã nằm dưới sao kia và đúng cho cùng lá số | Như R12 |
| R53 | Mục 5.1 xét chỗ đứng của Nhật, Nguyệt trên cả lá số, không phải tại cung Phụ Mẫu. Mục này tự nói lúc nào sáng, lúc nào mờ, khác bảng độ sáng của máy. Máy chỉ xét chỗ đứng; phần sáng, mờ và phần Tuần, Triệt để ngỏ | Trang 124, 125 | Người đọc sách viết lại định nghĩa sáng, mờ của mục 5.1 |
| R54 | Gạch con mà không lá số nào thỏa cùng gạch cha thì tách khỏi gạch cha đó. Chỉ tách chính gạch ấy, các gạch sau vẫn theo gạch cha in trên trang | Trang 217: gạch về Nam Đẩu, Bắc Đẩu in dưới gạch về Tử Vi | Ảnh trang in |
| R55 | Chữ thường đứng đầu câu trùng tên sao hay tên chi không phải là sao: "Không những", "Sinh con", "Bệnh tật", "Cơ nghiệp", "Phúc thọ", "Tuyệt tự", "Thần thánh" | Danh sách đóng trong `phrases.py`, lập từ các câu gặp trong sách | Như R12 |
| R56 | "Đàn bà con gái" trong các chương ngoài cung Mệnh là phụ nữ trong họ. Câu nói cả "đàn ông…" lẫn "đàn bà…" kể việc của mỗi bên. Cả hai dạng không đặt điều kiện giới tính cho người có lá số | Trang 133 đến 136, 140 đến 142, 173, 188, 209, 212 | Người đọc sách xác nhận với chương Nô Bộc và Phu Thê |
| R57 | Bổ sung R32: danh sách có phụ tinh, không ghi "đồng cung", mà không lá số nào có đủ tại cung: có thể là một trong các sao, có thể là các sao hội về đủ. Hai cách khác nhau thì chưa xét được | Trang 184: "Lương, Kỵ" dưới Tham Lang; "Đà, Phá, Hình" dưới Thất Sát | Như R12 |
| R58 | Bổ sung R23: tên cung in đủ dấu nhưng sao không bao giờ ở đó theo cách câu nói, còn tên gần giống thì được và chưa gạch nào nhận: coi như in lỗi. Các gạch bên cạnh chỉ còn một cách thì đọc theo cách đó | Trang 160, 161: Cơ, Nguyệt "tại Thìn" đọc là Thân. Trang 129: Thất Sát "tại Tỵ, Ngọ" để ngỏ Tý hay Tỵ | Ảnh trang in |
| R59 | Sách ghi tên cung theo cặp đối nhau ("Tý, Ngọ", "Tỵ, Hợi"). Nếu cách đọc còn lại phá mất một cặp như vậy thì để ngỏ cả hai gạch | Trang 128: Thiên Lương "tại Tỵ, Ngọ" và "tại Ty, Hợi" | Ảnh trang in |
| R60 | "Kiếp (Sát)" là Kiếp Sát, không phải Địa Kiếp. "Đơn thủ tại Tỵ. Ngọ. Mùi" là một danh sách ba cung | Trang 188, 210 | Ảnh trang in |
| R61 | Bổ sung R30, R44, cho các chương gia đình và Tật Ách. Ẩn thêm lời nói mất con, không con ("khó nuôi", "nuôi ít", "tuyệt tự", "sẩy thai", "hiếm muộn"), cha hay mẹ mất trước, tan vỡ ("hình khắc", "sớm khắc", "bỏ nhau", "chia ly", "ly tán", "dị bào", "ngoại tình", "lẽ mọn", "con riêng", nhiều lần lập gia đình), bệnh và tật cụ thể, chuyện tình dục, lời chê nặng ("bất chính", "du đãng", "bất hiếu"). Ẩn thêm lời ngầm nói mất con ("muộn sinh mới dễ nuôi", "may mắn lắm mới có một con"), "sớm xa cách một trong hai thân", cháy nhà và nhà có ma. Vẫn hiện: bất hòa, xa cách, con nuôi, muộn sinh, phá tán, sa sút, thị phi, phiêu bạt. "Xa cách cha mẹ" vì vậy thôi bị ẩn, "ly tổ" vẫn bị ẩn như trước. Tổng 889 trên 2.336 câu bị ẩn, trong đó ba chương cũ thêm 6 câu | Mở rộng quyết định ở R44. Danh sách nhóm chữ do phiên điều phối giao ngày 31/12/2026 | Chủ dự án đọc lại danh sách câu bị ẩn; riêng chương Tật Ách chỉ còn hai câu dùng được mà không bị ẩn |
| R62 | Bổ sung R14: "Điếu" là Điếu Khách, "Toái" là Phá Toái, "Đới" là Quan Đới. "Hỉ" đọc y như "Hỷ": có Đào hoặc Hồng bên cạnh là Thiên Hỷ, không thì để ngỏ giữa Thiên Hỷ và Hỷ Thần. "Qủa" là cách gõ khác của "Quả" | Ba chữ đầu, mỗi chữ chỉ có trong tên một sao: trang 9, 10, 15, mục 3.55 trang 46, 3.64 trang 48, 3.76 trang 50. Lời luận khớp: "Điếu" trang 187 và mục Điếu Khách trang 188 cùng nói ngã đau, có thương tích; "Toái" trang 183 nói câm, trang 246 ghi Phá Toái là cuống họng. "Đới" trang 206. Trang 44 in "Đào, Hồng, Hỷ", trang 234 và 267 in cùng bộ ấy với "Hỉ" | Như R12 |
| R63 | "Đức" đứng một mình (trang 205) và "Tam Không" (trang 141, 142, 224): chưa xét được | Bốn sao có chữ Đức: Thiên Đức, Nguyệt Đức, Long Đức, Phúc Đức. "Tam Không" ở trang 119 được giảng là Tuần, Triệt, Thiên Không, Địa Không, tức bốn dấu; trang 142 lại kể Tuần, Triệt riêng với Tam Không | Trang sách định nghĩa hai tên này |
| R64 | Thay R57, và thay R32 với dạng này: gạch chỉ có tên sao, như "Hình" hay "Hình, Riêu", không nói cần một hay đủ các sao, cũng không nói ở trong cung hay chiếu tới. Đủ các sao trong cung thì đúng; không sao nào trong cung, tam hợp, xung chiếu hay nhị hợp thì sai; còn lại chưa xét được. "Kình, Đà" không bao giờ cùng cung nên một sao trong cung là đủ. Danh sách toàn chính tinh không thể cùng cung ("Tham, Phá", "Nhật, Sát") thì đúng khi một sao trong cung và các sao kia hội về. Danh sách có ghi "sáng sủa", "mờ ám" ở trang 163, 164 vẫn theo R32 | Trang 131, 153, 179, 182 đến 188. Riêng trang 163, 164: ba nhóm sao chia hết mười bốn chính tinh, nên là chia theo chính tinh trong cung | Người đọc sách nói rõ gạch loại này cần một sao hay đủ bộ, và có tính sao chiếu không |
| R65 | Bổ sung R48: "A đồng cung, B đồng cung" mà một trong hai sao không bao giờ cùng cung với sao của đề mục vẫn là hai trường hợp. Trường hợp không thể có thì không lá số nào thỏa, trường hợp kia vẫn được xét | Sách in một gạch dưới cả hai sao: trang 134 dưới Thiên Phủ lặp gạch của Tử Vi ở trang 132, trang 176 dưới Thái Âm lặp gạch của Thiên Đồng ở trang 175, cùng một lời luận | Như R12 |
| R66 | Làm đúng thứ tự của R14: tên đủ in trong câu phú được xét trước sao đi kèm, kể cả khi sao đi kèm đã cho một nghĩa. "Tướng" ở trang 62 và 75 là Tướng Quân, không phải Thiên Tướng | Trang 62: câu phú in "hội Tướng Quân", và ví dụ của sách có Liêm, Tướng cùng ở cung Thân, trong khi Liêm Trinh và Thiên Tướng chỉ cùng cung tại Tý, Ngọ. Trang 75: câu phú in "Tướng Quân xung", và Thiên Tướng không bao giờ xung chiếu Cơ, Lương | Như R12 |
| R67 | Thay cách ẩn của R30, R44, R61 khi hiển thị: chỉ ẩn câu nặng lời, không ẩn cả lời luận. Chỗ ẩn in "(…)", dấu này dùng chung với R76. Câu ngay sau câu bị ẩn mà mở đầu bằng "nhưng", "nếu", "vì", "nên", "cũng"… thì ẩn theo. Câu đứng trước một câu bị ẩn mà câu ấy rút lại ("nhưng", "tuy nhiên", "trừ", "nếu không") cũng ẩn theo. Phần còn lại dưới ba chữ, còn điều kiện hay tên sao ở giữa, hoặc còn chữ nặng thì vẫn ẩn cả lời luận | Không có trong sách, là cách biên tập. Lý do: nhiều lời luận dài bị ẩn chỉ vì một câu, làm một nửa số câu hỏi thường ngày không còn câu sách nào để dựa vào | Chủ dự án đọc lại một mẫu câu đã cắt. Người đọc sách xác nhận phần còn lại không nói khác sách |
| R68 | Câu chỉ dạy cách xem ("Coi Chính diệu xung chiếu như Chính diệu tọa thủ", "nên chú trọng", "ảnh hưởng", "chi phối") không phải lời nói về người có lá số, nên không gửi cho AI và không tính là câu để luận. Lời luận có ít nhất một câu nói về người thì vẫn dùng | Phần đầu mỗi chương và mục về cung vô chính diệu, ví dụ trang 171 | Như R12 |
| R69 | Bảng 9.1 (Mệnh với Nô Bộc): một lời đoán đúng khi cung Mệnh có sao thuộc nhóm ở cột trái và cung Nô Bộc có sao thuộc nhóm ở cột phải, mọi sao trong nhóm đang ở cung ấy cùng sáng hoặc cùng mờ. Cung có chính tinh của hai nhóm thì chưa xét được. Dòng "Sát tinh" chỉ dùng khi Nô Bộc vô chính diệu, vì sách dặn có Chính diệu đồng cung thì chỉ xét Chính diệu. Cung Mệnh vô chính diệu thì không dùng bảng | Trang 168 đến 171. Bảng được dựng lại từ tọa độ chữ trong PDF, không gõ lại. Tám lời đoán ghép nhóm Sát, Phá, Liêm, Tham với nhóm Vũ, Tướng không lá số nào có, vì hai nhóm luôn cách nhau một số chẵn cung còn Mệnh với Nô Bộc cách nhau năm cung | Người đọc sách xác nhận cung có hai nhóm sao thì theo dòng nào |
| R70 | "…Tham, sáng sủa tốt đẹp" đọc như không có dấu phẩy trước "sáng sủa": chữ ấy nói về bốn sao vừa kể | Trang 163. Năm gạch cùng mục viết không có dấu phẩy này | Ảnh trang in |
| R71 | Bổ sung R30, R44, R61: lời gọi người là "vô dụng", "vô hạnh", lời báo "sầu khổ", "việc gì cũng thất bại", "hung họa", "chỉ có tu hành mới…", "phóng hỏa" thì ẩn như lời nặng nề. Câu mở đầu bằng "chỉ có" dựa vào câu trước, nên ẩn theo (R67). Mười câu của gói sách đổi nhãn | Đọc lại các bài do AI viết thử ngày 01/01/2027: những lời này lọt qua danh sách cũ | Quyết định biên tập của dự án, không phải kiến thức tử vi. Cần chủ dự án duyệt danh sách |
| R72 | Lời dặn cho AI giải nghĩa ba chữ cũ: "không có định kiến" là không giữ một ý kiến nhất định, "lưu động" là hay di chuyển, "vợ" hay "chồng" ở cung Phu Thê là bạn đời của người đọc | Sách tự giải ở câu về Thiên Đồng thủ Mệnh: "không có định kiến, hay thay đổi chí hướng". "Lưu động" luôn đi cạnh "thích di chuyển" | Người đọc sách xác nhận ba nghĩa này, và chỉ thêm chữ cũ khác nếu có |
| R73 | Bổ sung R71: "nuôi ít" hay "nuối ít" khi nói về con, "chiết ở", "than khóc", nhà "nhiều ma", nhà "bị cháy", và lời khuyên "muốn sống lâu thì…" cũng ẩn, vì ngầm báo mất con, chết hay sống ngắn | Rà soát ngày 01/01/2027 trên câu sách mà trang đang in | Như R71 |
| R74 | Câu sách nhắc tới sao, tuổi hay vị trí mà điều kiện của câu không kiểm thì trang vẫn in, kèm lời báo "máy chưa đối chiếu", nhưng không gửi cho AI | Máy đọc điều kiện từ đề mục và phần đầu câu. Tên sao nằm giữa lời luận có thể là một điều kiện nữa. Gói `tan-bien-11` có 163 trên 2.371 câu như vậy | Người đọc sách xem 163 câu, câu nào là điều kiện thì ghi vào hồ sơ đọc sách |
| R75 | Hai câu chung về cung vô chính diệu ở hai mục 8.45 và 12.56 chỉ dùng khi không rơi vào hai trường hợp ngoại lệ in ngay dưới | Hai mục này in câu chung trước, ngoại lệ sau | Như R12 |
| R76 | Ở cung Mệnh, Thân, Phu Thê, Tài Bạch, Quan Lộc, Nô Bộc, Thiên Di, Tật Ách, chữ "trai", "đàn ông" chỉ người nam xem lá số, "gái", "đàn bà" chỉ người nữ. Mỗi người chỉ đọc vế của mình, vế kia in "(…)". Câu chỉ nói về giới tính kia thì không dùng. Ở các cung còn lại hai chữ ấy là anh em, con cái, họ hàng nên giữ nguyên | Sách viết "trai lấy vợ…, gái lấy chồng…". Trước đó người nữ được in vế của người nam. Gói `tan-bien-11` có 105 câu như vậy, 47 câu ở Phu Thê. Ba câu nói về "vợ" mà không có chữ "trai", như "sợ vợ", vẫn in cho cả hai: máy không tự suy ra câu ấy chỉ nói về người nam | Người đọc sách xác nhận cách hiểu ở từng cung, và cho biết ba câu kia nói về ai |

Điều đã biết là sai mà chưa sửa: một câu ở trang 54 về cung Mệnh vô chính diệu có Hồng, Đào, Sát tinh bị máy đọc sai điều kiện. Câu này thuộc loại lời nặng nên không hiện ra và không gửi cho AI.

## B · Bát Tự

Mã nằm ở `src/domain/bat_tu.py`, `src/domain/bat_tu_rules.py` và `src/domain/solar_terms.py`. Bát Tự là hệ riêng, không dùng các quy ước của nhóm K, S, D, H. Kết quả mang `status: "unverified"`. Các nguồn dưới đây là trang web, bản chép sách cổ trên Wikisource hoặc mã nguồn mở, đọc ngày 01/01/2027; không nguồn nào do chủ dự án chỉ định.

| Mã | Kiến thức đang dùng | Nguồn đã đọc và chỗ lệch | Cần để kiểm chứng |
|---|---|---|---|
| B01 | Giờ phút tiết khí theo hoàng kinh biểu kiến của mặt trời: VSOP87D rút gọn, chương 22 và 25 sách Meeus, Delta T của Espenak và Meeus | https://ftp.imcce.fr/pub/ephem/planets/vsop87/VSOP87D.ear, https://eclipse.gsfc.nasa.gov/SEhelp/deltatpoly2004.html. Lệch không quá 1 phút so với https://www.hko.gov.hk/en/gts/astron2015/Solar_Term_2015.htm (12 tiết và 3 khí), https://en.wikipedia.org/wiki/Lichun và https://en.wikipedia.org/wiki/Jingzhe (2016–2036). Chưa so năm trước 2015; sau hiện tại Delta T là dự báo | Lịch thiên văn in cho 1900–2100 |
| B02 | Năm đổi ở Lập Xuân, tháng đổi ở 12 tiết, so theo thời điểm tuyệt đối. Can tháng theo can năm, can giờ theo can ngày. Ngày theo chu kỳ 60 (L07). Từ 23:00 tính sang ngày sau (L03). Giờ đồng hồ +7, không dùng giờ mặt trời thật (L05) | https://zh.wikipedia.org/wiki/八字, https://www.hko.gov.hk/en/gts/time/stemsandbranches.htm. Lệch: có phái giữ nguyên trụ ngày từ 23:00 đến 24:00; có phái định giờ theo mặt trời thật | Nguồn chuẩn chọn phái |
| B03 | Ngũ hành và âm dương của mười can | https://zh.wikipedia.org/wiki/天干 | Sách in |
| B04 | Tàng Can của 12 chi; can đầu là bản khí và cho hành của chi | Bài "地支藏遁歌" trong https://zh.wikisource.org/zh-hant/淵海子平大全; thứ tự bản khí theo https://en.wikibooks.org/wiki/Ba_Zi/Earthly_Branches. Lệch: có bản chép Tý tàng cả Nhâm và Quý | Sách in, cả thứ tự trung khí và dư khí |
| B05 | Thiên can ngũ hợp và tương xung (Giáp Canh, Ất Tân, Bính Nhâm, Đinh Quý). Không kết luận hợp hóa | https://zh.wikipedia.org/wiki/天干 | Sách in, điều kiện hợp hóa |
| B06 | Địa chi lục hợp, tam hợp, tam hội (chỉ khi đủ ba chi), lục xung, lục hại, tương hình (hai chi bất kỳ trong một nhóm), tự hình | https://zh.wikipedia.org/wiki/地支, đối chiếu mục hình và hại ở https://zh.wikisource.org/wiki/三命通會_(四庫全書本)/全覽. Lệch: hành hóa của lục hợp khác nhau giữa các nguồn nên không ghi; bán hợp, ám hợp, tương phá chưa làm | Sách in, cách tính hình khi chỉ có hai chi |
| B07 | Thập Thần so với can ngày theo ngũ hành sinh khắc và âm dương | https://zh.wikisource.org/zh-hant/淵海子平大全 | Sách in |
| B08 | Nạp âm của cặp can chi, dùng chung bảng của K04 | https://zh.wikisource.org/wiki/三命通會_(四庫全書本)/全覽 | Như K04 |
| B09 | Đếm ngũ hành: đếm riêng tám chữ hiện và các tàng can, không cộng trọng số | Lựa chọn của dự án, không phải kiến thức từ sách | Chủ dự án quyết cách đếm |
| B10 | Đại vận: dương nam và âm nữ đi thuận, âm nam và dương nữ đi nghịch, bắt đầu từ trụ liền sau hoặc liền trước trụ tháng | https://zh.wikisource.org/wiki/三命通會_(四庫全書本)/全覽, mục đại vận | Sách in |
| B11 | Khởi vận tính từ lúc sinh đến tiết kế tiếp (thuận) hoặc tiết trước (nghịch), ba ngày bằng một năm | Như B10. Cách xử lý phần lẻ là của dự án: tính theo phút, một ngày thành bốn tháng, tháng 30 ngày, tuổi là tuổi tròn. https://github.com/6tail/lunar-javascript tính theo giờ địa chi nên có thể lệch vài ngày đến vài tuần | Nguồn chuẩn chọn cách làm tròn và cách tính tuổi |
| B12 | Lưu niên là Can Chi của năm xem, tính từ Lập Xuân đến Lập Xuân sau | Suy từ B02 | Sách in |
| B13 | Giờ chưa chính xác: nếu khoảng giờ có thể sinh (khung giờ, ước lượng cộng trừ một giờ, hoặc cả ngày khi chưa biết giờ) chứa một tiết thì hỏi lại. Giờ chính xác cách tiết không quá 2 phút thì vẫn lập và cảnh báo | Lựa chọn của dự án | Chủ dự án quyết độ rộng |
| B14 | Vượng suy, dụng thần, cách cục: không làm, vì chưa có bộ quy tắc được duyệt | Không phải kiến thức | Bộ quy tắc được duyệt |
| B15 | CHƯA CÓ SÁCH ĐỠ. Tính nết của mười Nhật Chủ (`tu_tru.toml`) | Hình ảnh cây lớn, dây leo, mặt trời, ngọn đèn… là cách ví phổ biến. Lời tả là của dự án | Sách Bát Tự do chủ dự án chọn |
| B16 | CHƯA CÓ SÁCH ĐỠ. Hành của Chi tháng sinh so với Nhật Chủ, 5 ý. Không kết luận vượng suy | Hiểu biết chung về nguyệt lệnh | Như B15 |
| B17 | CHƯA CÓ SÁCH ĐỠ. Hành có nhiều chữ nhất và hành không có chữ nào, đọc theo nhóm Thập Thần | Đếm như B09, không kể Can ngày. Hai hành bằng nhau thì nói cả hai | Cách đếm được duyệt |
| B18 | CHƯA CÓ SÁCH ĐỠ. Mười Thập Thần của Can đại vận và Can năm (20 ý) | Hiểu biết chung, chưa xét Chi | Như B15 |
| B19 | CHƯA CÓ SÁCH ĐỠ. Trụ năm là gốc gác, trụ tháng là cha mẹ và chỗ làm, trụ ngày là bạn và người bạn đời, trụ giờ là con cái; nghĩa của hợp, xung, hình, hại giữa hai trụ | Cách chia cung vị phổ biến | Như B15 |
| B20 | Không nói dụng thần, cách cục, mạnh yếu | Theo B14 | Như B14 |

## Q · Quẻ Dịch

Mã nằm ở `apps/web/lib/que.ts` và `que-text.ts`. Đối chiếu ngày 01/01/2027 bằng trang web, nên chưa mục nào là đã kiểm chứng.

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| Q01 | Thứ tự Văn Vương và hình sáu hào của 64 quẻ | Khớp cả 64 giữa <https://zh.wikipedia.org/wiki/六十四卦> và dòng "X下Y上" ở từng trang <https://zh.wikisource.org/wiki/周易>; không thấy lệch với <https://en.wikipedia.org/wiki/List_of_hexagrams_of_the_I_Ching> | Bản in do chủ dự án chỉ định |
| Q02 | Tên Hán Việt đầy đủ của 64 quẻ | Khớp cả 64 tên và số giữa bảng ở <https://vi.wikipedia.org/wiki/Kinh_Dịch> và <https://cohoc.net/64-que-dich.html> | Như Q01 |
| Q03 | Ý chính 2 đến 4 câu mỗi quẻ | Dự án tự viết, không chép bản dịch nào, không phán tốt xấu | Người am hiểu Kinh Dịch duyệt |
| Q04 | Lời Thoán chữ Hán của 64 quẻ | Chép từ Wikisource tiếng Trung như Q01, một nguồn; trang ở đó tự ghi chất lượng chưa hoàn chỉnh. Chỉ bỏ đánh dấu wiki và khoảng trắng thừa | So từng câu với bản in |
| Q05 | Gieo ba đồng xu: ngửa 3, sấp 2; 6 và 9 là hào động; hào 1 ở dưới cùng | Chưa so với sách | Nguồn chuẩn về cách gieo |

## P · So sánh hai người và nhóm

Mã nằm ở `src/domain/pairing.py`. Trang chỉ liệt kê dữ kiện, không kết luận tốt xấu, không chấm điểm vì chưa có bộ trọng số được duyệt. Các bảng được dùng lại: nạp âm bản mệnh (K04, B08), ngũ hành sinh khắc (cùng bảng của K10), thiên can ngũ hợp và tương xung (B05), địa chi lục hợp, tam hợp, xung, hại, hình (B06). Can và chi là của năm âm lịch lúc sinh.

| Mã | Kiến thức đang dùng | Đối chiếu đã có | Cần để kiểm chứng |
|---|---|---|---|
| P01 | CHƯA KIỂM CHỨNG. Cung đọc cho 11 mục của FR-45: lực hút Phu Thê; bất đồng Thiên Di; hòa giải Phúc Đức; vai trò Mệnh; thời điểm cung an Thân; gắn bó Huynh Đệ; hợp tác Quan Lộc, Tài Bạch; sống chung Điền Trạch; áp lực Tật Ách; giao tiếp Nô Bộc; bối cảnh: tình yêu Phu Thê, Phúc Đức; đối tác Tài Bạch; quản lý Quan Lộc; đồng nghiệp Nô Bộc, Quan Lộc; gia đình Phụ Mẫu, Tử Tức, Huynh Đệ; bạn bè Nô Bộc | Lựa chọn biên tập của dự án, không lấy từ sách nào | Người am hiểu Tử Vi hoặc nguồn do chủ dự án chỉ định chọn cung cho từng mục |
| P02 | CHƯA KIỂM CHỨNG. So quan hệ Can năm và Chi năm giữa hai người; hai chi khác nhau cùng nhóm tam hợp thì ghi là cùng nhóm tam hợp | Bảng của B05, B06; dùng bảng Bát Tự để đọc giữa hai người là lựa chọn của dự án | Nguồn chuẩn về cách xem tuổi giữa hai người |

## Việc cần làm khi có kiến thức chuẩn

1. Chủ dự án chỉ định nguồn chuẩn cho từng nhóm L, K, S, D, H, N. Ghi tên sách, lần in vào [decisions.md](decisions.md) ở D03 và D04.
2. So từng dòng của sổ với nguồn. Ghi kết quả vào cột mới "Đã kiểm chứng" của dòng đó: nguồn, trang, ngày, người kiểm, khớp hay phải sửa.
3. Với dòng phải sửa: viết ca kiểm theo nguồn trước, sửa bảng luật, tăng `RULES_VERSION`.
4. Lập bộ lá số mẫu QA-01: ít nhất 200 lá số do người lập từ nguồn chuẩn, phủ đủ giờ, giới tính, năm Cục, giờ Tý, ngày Tết, tháng nhuận và ranh giới đại hạn. Chạy `quality.benchmark("S03", ...)` theo [tests/README.md](../../tests/README.md).
5. Khi mọi dòng nhóm L, K, S, D, H, N đã kiểm chứng và QA-01 đạt, bỏ nhãn `unverified` bằng một phiên bản luật không còn hậu tố `dev`.

## Đối chiếu nhiều nguồn

Tra cứu ngày 30–31/12/2026 theo yêu cầu của chủ dự án. Báo cáo đầy đủ và ghi chú có đường dẫn từng nguồn lưu ngoài Git, trong thư mục `reports` và `research_notes` cạnh kho mã. Phần này chỉ tóm tắt các nguồn nói gì. Nó không thay cho việc kiểm chứng.

### Giới hạn của lần tra cứu

- Không nguồn nào là sách giấy. Sách Việt Nam đọc được qua bản đánh máy lại, bản chụp hoặc OCR trên mạng, và qua trích dẫn trên diễn đàn.
- Bản "Tử vi đẩu số tân biên" đọc được là bản đánh máy lại 277 trang, có lỗi đánh máy thấy rõ. Không dùng nó làm gốc.
- Nhiều sách và phần mềm Việt Nam chép từ Tân Biên, nên "đa số nguồn Việt" phần lớn là Tân Biên và các sách chịu ảnh hưởng của nó. Nguồn Việt độc lập nhất là sách của Thiên Lương.
- Không đọc được bản in của Nguyễn Phát Lộc, Việt Viêm Tử, Vũ Tài Lục.

Ký hiệu nguồn: TB là "Tử vi đẩu số tân biên" của Thái Thứ Lang. KL là "Tử vi khảo luận" của Hoàng Thường và Hàm Chương. TL là "Tử vi nghiệm lý" của Thiên Lương. HS là "Tử vi hàm số" của Nguyễn Phát Lộc, chỉ có bản trích. HV là "Muốn luận đoán đúng số Tử Vi" ghi tác giả Huyền Vi. TT là "Tử vi đẩu số toàn thư" bản chữ Hán trên Wikisource. TC là phái Trung Châu của Vương Đình Chi.

### Thứ tự nên kiểm bằng sách giấy

| Thứ tự | Mã | Vì sao |
|---|---|---|
| 1 | L02 | Lịch trước 1968 có thể sai năm sinh âm lịch của người sinh sát Tết |
| 2 | H01 | Bốn ô Canh Khoa, Canh Kỵ, Tân Quyền, Nhâm Khoa có hai truyền bản. Máy trùng "Tử vi áo bí" cả 40 ô. Xem [tu-hoa-doi-chieu.md](tu-hoa-doi-chieu.md) |
| 3 | N03 | Lưu Tứ Hóa không có trong ba sách Tam Hợp Việt Nam đọc được |
| 4 | S09 | Lưu Hà có ba dị bản |
| 5 | S06 | Câu "lùi lại một cung" của Thiên Quý mơ hồ, sách không có ví dụ |
| 6 | K09 | Mệnh chủ tra theo Chi năm hay Chi cung Mệnh |
| 7 | S07 | Kình Dương và Đà La có đổi chỗ theo âm dương nam nữ không |
| 8 | N01, K11 | Chiều tiểu hạn và chiều vòng Tràng Sinh |
| 9 | D01 | Các ô độ sáng mà HV hoặc KL khác TB |
| 10 | L05 | Giờ sinh trong các giai đoạn giờ chính thức bị đổi |

### L · Lịch

| Mã | Các nguồn nói gì |
|---|---|
| L01 | Nguồn chuẩn nên dùng: "Lịch Việt Nam thế kỷ XX–XXI (1901–2100)" của Trần Tiến Bình, Ban Lịch Nhà nước, NXB Văn hóa Thông tin 2005. Lịch dùng thực tế trong lịch sử: sách của Lê Thành Lân. Ban Lịch Nhà nước từng nêu tên ba cuốn chép số liệu Trung Quốc, không nên dùng: "Lịch vạn niên dịch học phổ thông", "Lịch vạn niên thực dụng", "Lịch và lịch vạn niên". Ba tháng 05/2054, 12/2072, 11/2077 có điểm sóc sát nửa đêm, chỉ lịch in mới phân xử được |
| L02 | Theo Hồ Ngọc Đức, trước 1968 ở miền Bắc và trước 1976 ở miền Nam, âm lịch dùng tại Việt Nam theo lịch Trung Quốc, tức tính theo múi +8. Có hai phép so, cho hai con số khác nhau. Phép thứ nhất do phiên chính chạy trên thuật toán của kho ở múi +7 và +8 cho 1901–1967: ngày mồng một lệch ở 25 tháng; Tết lệch ở 1903, 1916, 1935, 1965; tháng nhuận khác ở 1917, 1922, 1938. Phép thứ hai do người tra cứu làm, so bảng lịch sử của Hồ Ngọc Đức với phép tính múi +7, chưa chạy trên máy của kho: 21 tháng và cũng ba năm nhuận ấy, Tết chỉ lệch ở 1903, 1935, 1965. Hai danh sách trùng nhau ở 21 tháng. Bốn tháng chỉ phép thứ nhất có là các tháng bắt đầu 24/04/1906, 18/11/1914, 04/02/1916 (Tết Bính Thìn) và 11/11/1920; ở bốn tháng này bảng lịch sử lại trùng phép tính múi +7. Nghĩa là lịch dùng thời đó không phải cứ tính lại theo múi +8 là ra, và muốn sửa thì phải dùng bảng lịch sử, không chỉ đổi múi giờ. Giai đoạn 1968–1975 có thêm bốn tháng lệch, gồm Tết 1968 và 1969, nếu miền Nam vẫn theo lịch cũ. Chưa rõ: bảng của ông ghi Tết 1925 ngày 25/01, thuật toán cho 24/01 |
| L03 | Sách Tam Hợp Việt Nam đọc được không nói rõ. "Tử vi chỉ nam", qua bản chép trên diễn đàn, gọi đó là giờ Tý của ngày hôm sau, giống máy. Vương Đình Chi đổi ngày lúc 0 giờ. iztro tách Tý sớm, Tý muộn và mặc định tính Tý muộn sang ngày sau |
| L04 | Theo số tháng nhuận: KL khi nói về nguyệt hạn, lasotuvi. Chia đôi ở ngày 15: Vương Đình Chi, mặc định của iztro. Tính sang tháng sau: Nghê Hải Hạ. Theo tiết khí: một số tác giả Đài Loan. TB không nói gì |
| L05 | Sách Việt dùng giờ đồng hồ cố định. HS, qua bản chép trên diễn đàn, bảo trừ một đến hai giờ trong các giai đoạn giờ chính thức bị đổi; máy chưa làm việc này. Bảng đổi giờ trong sách tử vi lệch với lịch sử giờ của Trần Tiến Bình ở ba mốc. TB bản đọc được không có bảng giờ theo tháng; bảng đang lan truyền trên mạng tự mâu thuẫn |
| L06 | Tháng âm lịch và đổi năm ở Tết là cách của đa số. Lập Xuân là thiểu số, có trong iztro như một tùy chọn |

### K, N · Khung lá số và lớp năm xem

| Mã | Các nguồn nói gì |
|---|---|
| K07 | Máy trùng cách thứ nhất của TB, cùng KL, HV, TC, lasotuvi, iztro. TT khởi đại hạn từ cung kế bên Mệnh, giống cách thứ hai của TB |
| K09 | Bảng tên sao đúng. Tra theo Chi năm: TC và Quản Xuân Thịnh qua lời thuật trên diễn đàn. Tra theo Chi cung Mệnh: TT, phần mềm lyso.vn, mặc định của iztro. Thân chủ tuổi Tý là Linh Tinh ở nguồn Việt, iztro ghi Hỏa Tinh |
| K11 | Cung khởi thống nhất ở mọi nguồn. Chiều của máy trùng TB, HV, KL, TC, lasotuvi, iztro. TT chia theo giới tính. TL cho tuổi âm nam, dương nữ khởi ở tứ chính rồi đi nghịch. Không sách nào nói "luôn đi thuận"; đó chỉ là ý một bài viết trên mạng |
| N01 | Nam thuận, nữ nghịch: TB, HV, TT, lasotuvi, iztro. TL và KL chủ trương đi theo âm dương, dù thừa nhận cách kia là của cổ thư. TC không dùng tiểu hạn |
| N02 | Chín lưu tinh và cách an trùng đúng danh sách của TB; KL và HV liệt kê cùng chín sao |
| N03 | Bốn Lưu Hóa không có trong TB, KL, HV. Nguồn tiếng Việt duy nhất là một chú thích của Đằng Sơn. Còn lại là cách làm của Trung Hoa |

### S · Phụ tinh

| Mã | Các nguồn nói gì |
|---|---|
| S01, S02, S05 | Mọi nguồn trùng máy. Ví dụ của TB dùng làm ca kiểm: Văn Khúc ở Thìn thì Thai Phụ ở Ngọ, Phong Cáo ở Dần; máy cho đúng như vậy |
| S04 | Máy trùng TB, KL, HV. lasotuvi an Thiên Giải theo cách nhảy cung, không thấy trong sách. Sao 解神 của iztro là sao khác. Mức lệch thư viện vì thế không đáng lo |
| S06 | Sách Việt đếm nghịch từ Văn Khúc, sách Trung Hoa đếm thuận. Câu "lùi lại một cung" trong TB, KL, HV mơ hồ. Máy hiểu như lasotuvi, khiến Thiên Quý đối xứng Ân Quang qua trục Sửu Mùi; câu phú "Sửu Mùi, Ân, Quý tương phùng" ủng hộ gián tiếp |
| S07 | Lộc Tồn, Thiên Quan, Thiên Phúc: mọi nguồn trùng. Kình, Đà cố định như máy: TB và nguồn Trung Hoa. KL và phái TL an Kình đồng cung Lực Sĩ, Đà đồng cung Quan Phủ, nên đổi chỗ với âm nam, dương nữ |
| S08 | Máy trùng TB, TL, KL và TC. TT và mặc định của iztro an tuổi Canh ở Sửu Mùi. lasotuvi lệch ở Đinh, Mậu, Canh, Nhâm, không thấy sách nào như vậy |
| S09 | Ba dị bản ở Đinh, Canh, Tân. Máy trùng TL và KL: Đinh Thân, Canh Mão, Tân Thìn. TB và lasotuvi: Đinh Thìn, Canh Thân, Tân Mão |
| S10 | Quý ở Tuất trong ba sách Việt đọc được. Nguồn Trung Hoa an Quý ở Hợi |
| S11, S12, S13, S14, S17, S18 | Mọi nguồn Việt trùng máy. Vòng Thái Tuế bên Trung Hoa chỉ khác tên năm vị trí. TC đổi chỗ Thiên Thương, Thiên Sứ cho âm nam, dương nữ |
| S15 | Máy trùng sách. lasotuvi lệch |
| S16 | Cung khởi và chiều theo âm dương nam nữ trùng cả ba sách Việt đọc được. Nguồn Trung Hoa cho cả hai sao đếm thuận. Ô Hỏa Tinh tuổi Hợi Mão Mùi trong bản đánh máy TB có dấu hiệu gõ sai |

### D · Độ sáng

| Mã | Các nguồn nói gì |
|---|---|
| D01 | Máy trùng bản đánh máy TB ở cả 168 ô. HS trùng, trừ ba lỗi chép. HV khác 17 ô ở sáu sao: Tử Vi, Liêm Trinh, Thái Dương, Thiên Cơ, Thái Âm, Thất Sát. KL đổi "đắc" thành "bình hòa" ở vài cung và khác ở Tử Vi. Bảng Trung Hoa dùng bảy bậc, khác khoảng 45 ô khi quy về ba mức |
| D02 | Máy trùng TB, KL. HS cho Đà La đắc thêm ở Tỵ, Hợi. HV cho Hỏa, Linh đắc ở tám cung. Bảng Trung Hoa tách riêng Kình với Đà và Hỏa với Linh |
| D03 | Có bảng cho nhiều phụ tinh. Thống nhất cao: Hóa Kỵ, Thiên Hình, Đại Hao, Tiểu Hao, Tang Môn, Bạch Hổ, Thiên Mã. Bất đồng: Văn Xương, Văn Khúc, Thiên Riêu, Thiên Khốc, Thiên Hư, Hóa Lộc, Hóa Quyền, Hóa Khoa. Không tìm được độ sáng cho Khôi, Việt |

### H · Tứ Hóa và Phi Tinh

| Mã | Các nguồn nói gì |
|---|---|
| H01 | Bảy Can giống nhau ở mọi nguồn. **Nhâm hóa Khoa**: máy ghi Thiên Phủ, trùng câu quyết TT, TC, lasotuvi, lyso.vn; cả bốn sách Việt đọc trực tiếp (TB bản đánh máy, TL bản OCR, KL ảnh trang 69, "Tử vi hoàn toàn khoa học" của Đằng Sơn bản OCR) ghi Tả Phụ, bảng của Bửu Đình theo lời thuật trên diễn đàn cũng vậy, và TL nói rõ Thiên Phủ là chép sai. **Canh**: máy ghi Đồng Khoa, Âm Kỵ, trùng TL và KL; bản đánh máy TB, Đằng Sơn, dòng Khâm Thiên và iztro ghi Âm Khoa, Đồng Kỵ. Các bản chép TT mâu thuẫn nhau ở hàng Canh. **Tân hóa Quyền**: TB in Thiên Lương, các sách khác và máy ghi Thái Dương; người có bản in cũ xác nhận sách in như vậy và nghi in sai. **Mậu hóa Khoa**: máy ghi Hữu Bật như đa số; TC ghi Thái Dương. Cả bảng của máy trùng lasotuvi ở mười Can. Bảng thứ hai của máy, khóa `trung_chau`, trùng bảng trong bản đánh máy TB ở chín Can và chỉ khác ô Tân hóa Quyền; nó cũng là bảng của iztro và, theo giáo trình đang có, của dòng Khâm Thiên. Nếu bản in TB đúng như bản đánh máy thì theo TB, lá số gốc và lớp Phi Tinh dùng chung một bảng. Chú thích cũ trong mã gọi bảng mặc định là bảng Thái Thứ Lang là sai và đã được sửa |
| H02 | Bảng mang tên `trung_chau` thực ra là bảng của dòng Khâm Thiên, phần lớn sách Đài Loan, iztro, và cũng là bảng trong bản đánh máy TB. Phái Trung Châu thật ghi khác: Mậu Khoa ở Thái Dương, Canh Khoa ở Thiên Phủ, Nhâm Khoa ở Thiên Phủ |
| H03 | Quy tắc phi hóa có nguồn ở sách hiện đại của Đài Loan, không có trong cổ thư. Lá số nào cũng có đủ mười Can trên mười hai cung, nên chọn bảng nào cũng làm đổi phi hóa Khoa, Kỵ từ cung Canh và cung Nhâm trên mọi lá số |
| H04 | Tự hóa ly tâm là Can cung hóa sao trong chính cung, như máy đang tính. Tự hóa hướng tâm là Can cung đối diện hóa sao trong cung; chỉ có trong tài liệu dòng Khâm Thiên, máy chưa có |
| H05 | Cung có Can trùng Can năm sinh, bỏ Tý và Sửu, như máy. Bảng cố định Giáp Tuất, Ất Dậu, Bính Thân, Đinh Mùi, Mậu Ngọ, Kỷ Tỵ, Canh Thìn, Tân Mão, Nhâm Dần, Quý Hợi; máy cho đúng bảng này |
| H06 | Dòng Khâm Thiên chỉ dùng 18 sao: 14 chính tinh cùng Tả, Hữu, Xương, Khúc, vị trí như lá số thường. Không sách in nào bàn việc ghép bảng Việt Nam với phép phi hóa Khâm Thiên; chỉ có ý kiến trên mạng, có người khuyên không ghép |

### A · Sách đề xuất

| Dùng cho | Sách | Ghi chú |
|---|---|---|
| Chuẩn chính an sao Tam Hợp | Thái Thứ Lang, "Tử vi đẩu số tân biên", bản in Tín Đức Thư Xã hoặc bản 427 trang | Sách mà phần mềm và giới nghiên cứu Việt Nam lấy làm gốc. Phải dùng sách giấy |
| Đối chiếu thứ hai | Nguyễn Phát Lộc, "Tử vi hàm số" | Chưa đọc được bản in |
| Đối chiếu thứ ba | Việt Viêm Tử, "Tử vi áo bí biện chứng học"; Hoàng Thường và Hàm Chương, "Tử vi khảo luận" | Khảo luận có bản chụp trên mạng; "Hi Di khảo luận" 2007 là cùng văn bản |
| Phân xử dị bản | "Tử vi đẩu số toàn thư", bản dịch Vũ Tài Lục và bản NXB Hồng Đức | Cổ thư |
| Phái khác cần biết | Thiên Lương, "Tử vi nghiệm lý" | Phái riêng, không lấy làm chuẩn an sao |
| Phi Tinh, dòng Khâm Thiên | Hai sách của 蔡明宏 (Thái Minh Hoành); 葉易 2011; 梁若瑜 thuộc Lương phái | Chưa thấy bản dịch tiếng Việt có giấy phép |
| Lịch | Trần Tiến Bình 2005; Lê Thành Lân | Xem L01 |

"Đẩu số tinh thành" đang có là 《紫微斗数精成》 của 大德山人, một sách tổng hợp theo lối Tam Hợp của Trung Quốc đại lục, không phải sách Khâm Thiên. Tệp ghi tên Lưu Kim Phủ tự nhận là bản dịch máy.

Bản quyền: luật Việt Nam bảo hộ suốt đời tác giả cộng 50 năm. Chưa xác minh được năm mất của Thái Thứ Lang. Sách Thiên Lương còn bảo hộ đến khoảng 2034–2035. Các tác giả còn lại phải mặc định là cần xin phép trước khi đưa vào kho tri thức, theo D06.
