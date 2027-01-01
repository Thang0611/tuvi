# Sao lưu, cảnh báo và phục hồi

Tài liệu cho người trực vận hành. Áp dụng khi ghép `compose.backup.yaml`, ở [production](production.md) cũng như ở project thử. Trong các lệnh dưới, `dc` là lệnh `docker compose` với đủ tên project và các tệp `-f` của bản đang chạy.

## Dịch vụ sao lưu làm gì

| Việc | Nhịp mặc định | Biến |
|---|---|---|
| Sao lưu mã hóa AES-256, giải mã và đọc lại tới khối cuối trước khi nhận | 15 phút | `BACKUP_INTERVAL_SECONDS` |
| Chép danh sách yêu cầu xóa ra ngoài cơ sở dữ liệu | 60 giây | cố định |
| Diễn tập: phục hồi bản mới nhất vào PostgreSQL tạm trong container | 7 ngày, lần đầu ngay sau bản sao lưu đầu | `DRILL_INTERVAL_SECONDS` |
| Dọn bản cũ | quá 7 ngày | `BACKUP_KEEP_DAYS` |

Khi hỏng máy chủ, dữ liệu ghi sau bản sao lưu cuối bị mất, nhiều nhất khoảng 15 phút. Yêu cầu xóa gửi trong 60 giây cuối cũng có thể chưa vào danh sách.

Volume `backups` chứa `tuvi-*.dump.gpg` và `deletions.csv`. Danh sách xóa chỉ có mã hồ sơ, mã chủ và thời điểm, và chỉ dài thêm. Lần chép bị dở, ngắn hơn bản cũ hoặc có dòng hỏng thì bị bỏ và giữ bản cũ; log ghi `journal_failed`, lần sao lưu kế tiếp cũng báo lỗi nếu chưa khắc phục. **Luôn giữ hai loại tệp đi cùng nhau.** Bản sao lưu mà thiếu danh sách xóa thì không phục hồi được, vì hồ sơ đã xóa sẽ sống lại.

Bản sao lưu bỏ qua bảng `account_test_mail` vì bảng này chứa mã xác minh dạng thường. Bước phục hồi tạo lại bảng rỗng.

### Còn thiếu trước khi dùng dữ liệu thật

- **Chưa có kho ngoài thật.** Khi chưa ghép `compose.offsite.yaml`, volume nằm cùng máy với cơ sở dữ liệu, hỏng cả máy thì mất cả hai. Làm theo mục Bản sao ngoài máy chủ.
- Khóa `backup_key`, `profile_key` và `ticket_key` phải được giữ ở một nơi khác máy chủ và khác nơi chứa bản sao lưu. Mất `backup_key` thì mọi bản sao lưu vô dụng. Mất `profile_key` thì không đọc được hồ sơ. Mất `ticket_key` thì không đọc được phiếu phản ánh, và mã khách đang giữ không tra được nữa.
- Chính sách riêng tư phải ghi: hồ sơ khách đã xóa còn nằm trong bản sao lưu mã hóa tối đa khoảng 12 tháng, và bị xóa lại nếu phục hồi. Nội dung phiếu phản ánh quá 90 ngày cũng vậy: API xóa lại trong phút đầu sau khi phục hồi. Phiếu đã xóa bằng lệnh `erase` theo yêu cầu của khách thì phải chạy lại `erase` cho phiếu đó, vì bản cũ hơn vẫn còn nội dung.
- Cảnh báo chỉ hiện ở trang quản trị và trạng thái `unhealthy` của container. Production không có trang quản trị, nên chỉ còn `dc ps`. Chưa có kênh gửi tin.

## Bản sao ngoài máy chủ

Dịch vụ `offsite` gửi bản sao lưu đã mã hóa và danh sách xóa lên một kho tương thích S3, dự định là Cloudflare R2, trong khoảng một phút sau khi chúng có trên máy. Dịch vụ này không có khóa giải mã và không vào được cơ sở dữ liệu. Nó chỉ thêm tệp mới, không xóa và không ghi đè.

| Thư mục trong kho | Nội dung | Giữ | Luật khóa | Luật dọn |
|---|---|---|---|---|
| `recent/` | Mọi bản 15 phút | 7 ngày | 7 ngày | 8 ngày |
| `daily/` | Bản đầu tiên mỗi ngày (giờ UTC) | 90 ngày | 90 ngày | 91 ngày |
| `monthly/` | Bản đầu tiên mỗi tháng | 12 tháng | 365 ngày | 366 ngày |
| `deletions/` | Danh sách xóa, mỗi lần đổi và ít nhất mỗi ngày | lâu hơn bản cuối | 400 ngày | 401 ngày |
| `library/` | Kho sách và đề thi, mỗi lần nội dung đổi | không hạn | 365 ngày | **không đặt** |

Thời hạn do luật của kho giữ, không nằm trong mã. Không đặt luật dọn cho `deletions/` ngắn hơn `monthly/`: thiếu danh sách xóa thì không phục hồi được. Không đặt luật dọn cho `library/`: kho sách chỉ được gửi khi có thay đổi, nên bản duy nhất có thể đã rất cũ.

### Cài lần đầu, chủ dự án tự làm trên trang Cloudflare

1. Vào **R2 object storage**, tạo một kho riêng, không bật truy cập công khai.
2. Mở kho, thẻ **Settings**, mục **Bucket lock rules**: thêm năm luật theo bảng trên, mỗi luật một prefix, ví dụ `recent/`.
3. Cũng trong **Settings**, mục **Object Lifecycle Rules**: thêm bốn luật xóa theo bảng trên, trừ `library/`.
4. Tạo khóa truy cập loại **Object Read & Write**, giới hạn đúng một kho này. Không dùng loại Admin, vì loại đó sửa được luật khóa.
5. Trên máy chủ, ghi hai dòng vào tệp `offsite_key` trong thư mục bí mật: dòng đầu là Access Key ID, dòng sau là Secret Access Key. Quyền tệp như các bí mật khác. Không gửi hai giá trị này qua chat hay email.
6. Đặt `OFFSITE_ENDPOINT` (`https://<mã tài khoản>.r2.cloudflarestorage.com`) và `OFFSITE_BUCKET` trong tệp môi trường ngoài Git, ghép `compose.offsite.yaml` sau `compose.backup.yaml` rồi bật.
7. Kiểm tra: `dc run --rm --no-deps offsite list` phải hiện bản mới. Rồi chạy `dc run --rm --no-deps offsite locks`. Lệnh ghi vào mỗi thư mục một tệp rỗng rồi thử xóa chính tệp đó. Cả năm dòng phải là `locked`. Dòng `NOT LOCKED` nghĩa là thư mục đó thiếu luật khóa; sửa rồi chạy lại. Lệnh không biết thời hạn khóa là bao lâu, nên vẫn phải nhìn lại năm con số ở bước 2. Tệp thử rỗng nằm lại tới khi luật dọn xóa, riêng `library/` thì nằm luôn.

Production hiện chỉ có `backup_key`, `offsite_key`, và `ticket_key` khi có ghép `compose.tickets.yaml`. `profile_key` chỉ có khi đã bật tài khoản, `reading_key` chỉ có khi đã bật bài luận AI. Giữ `backup_key`, cùng `profile_key` và `ticket_key` nếu có, ở hai nơi, đều ngoài máy chủ và ngoài tài khoản chứa kho. Ví dụ một bản trong trình quản lý mật khẩu và một bản in cất riêng.

### Khi mất cả máy chủ

Trên máy mới, lấy mã nguồn đúng commit rồi dựng lại thư mục bí mật **đúng thứ tự này**. Lệnh thứ nhất chỉ chạy khi thư mục chưa có, và lệnh cuối cần các tệp do lệnh thứ nhất tạo. Mật khẩu cơ sở dữ liệu mới không ảnh hưởng gì, vì máy chủ mới cũng nhận mật khẩu mới.

```sh
export TUVI_SECRETS_DIR=/duong/dan/rieng/secrets
python3 ops/scripts/init-secrets.py                        # thư mục mới, mật khẩu mới
cp /noi/da/cat/{backup_key,offsite_key} "$TUVI_SECRETS_DIR"/
chmod 444 "$TUVI_SECRETS_DIR"/{backup_key,offsite_key}
# Chỉ khi máy cũ có ghép compose.tickets.yaml:
cp /noi/da/cat/ticket_key "$TUVI_SECRETS_DIR"/ && chmod 444 "$TUVI_SECRETS_DIR"/ticket_key
# Chỉ khi máy cũ có bật tài khoản:
cp /noi/da/cat/profile_key "$TUVI_SECRETS_DIR"/ && chmod 444 "$TUVI_SECRETS_DIR"/profile_key
python3 ops/scripts/init-secrets.py --add-s07              # tính lại reading_key từ profile_key
# Chỉ khi máy cũ có ghép compose.shop.yaml:
python3 ops/scripts/init-secrets.py --add-s09              # tính lại shop_key, sinh sepay_webhook mới
python3 ops/scripts/init-secrets.py --add-sepay            # dán lại mã API của SePay
# Chỉ khi máy cũ có ghép compose.reports.yaml:
python3 ops/scripts/init-secrets.py --add-s10              # tính lại report_key và mail_key
python3 ops/scripts/init-secrets.py --add-mail             # nếu có compose.mail.yaml: dán lại mật khẩu máy chủ thư
```

Chưa ghép `compose.library.yaml` lúc này: thư mục sách chưa có trên máy mới, và lớp đó làm `backup` không khởi động được. Lấy lại kho sách trước, rồi mới ghép.

`reading_key`, `shop_key`, `report_key` và `mail_key` không cần cất riêng, vì tính lại được từ `profile_key`. `sepay_webhook` là khóa mới, nên phải dán lại vào webhook ở trang SePay; chưa dán thì tin báo bị từ chối và chỉ còn lượt đối soát ghi nhận tiền. Nếu lệnh cuối báo "Thiếu tệp gốc hợp lệ cho postgres" thì lệnh đầu chưa chạy. Tạo chứng thư TLS như lần cài đầu. Rồi:

```sh
dc up -d --wait --no-deps postgres
dc --profile recovery run --rm --no-deps offsite-fetch          # bản mới nhất
dc --profile recovery run --rm --no-deps offsite-fetch list     # hoặc xem các bản có
dc --profile recovery run --rm --no-deps offsite-fetch fetch tuvi-YYYYMMDDTHHMMSSZ.dump.gpg
```

Lệnh này tải bản sao lưu và gộp 200 danh sách xóa gần nhất. Làm tiếp từ bước 4 của mục Phục hồi.

## Kho sách và đề thi

Sách PDF, bản chữ, hồ sơ sách, gói tri thức và đáp án đề thi không nằm trong Git, cũng không nằm trong cơ sở dữ liệu. Ghép `compose.library.yaml` sau `compose.backup.yaml` để sao lưu cả thư mục này.

1. Đặt `TUVI_LIBRARY_DIR` là đường dẫn thư mục. Mọi tệp phải đọc được với người dùng khác: `chmod -R o+rX "$TUVI_LIBRARY_DIR"`. Có tệp không đọc được, liên kết hay thư mục rỗng thì lệnh báo lỗi, không tạo bản thiếu.
2. Bật lại `backup`. Dịch vụ kiểm nội dung mỗi ngày và ngay khi khởi động. Có thay đổi thì tạo `library-*.tar.gpg` bằng cùng khóa `backup_key`, đọc lại toàn bộ rồi mới nhận.
3. Vừa thêm sách thì chạy tay, không cần chờ: `dc exec backup bash /opt/tuvi/backup.sh library`.

Trên máy giữ hai bản mới nhất. Khi ghép `compose.offsite.yaml`, mỗi bản được gửi vào `library/`. Dịch vụ gửi không có khóa mở. Quá ba ngày chưa kiểm được kho sách thì `backup` chuyển `unhealthy`. Gửi kho sách bị lỗi thì sau một giờ `offsite` chuyển `unhealthy`, dù bản sao cơ sở dữ liệu đã đi.

Lấy lại kho sách. Trên máy mới, dựng lại thư mục bí mật trước, như mục Khi mất cả máy chủ. Bỏ hai lệnh đầu nếu bản cần dùng còn trên máy.

```sh
dc --profile recovery run --rm --no-deps offsite-fetch list            # các bản có trong kho ngoài
dc --profile recovery run --rm --no-deps offsite-fetch fetch library   # bản mới nhất, hoặc ghi tên tệp
set -o pipefail
mkdir kho_moi && dc run --rm --no-deps -T backup library-restore | tar -xk -C kho_moi && echo DU
```

Ghi tên tệp sau `library-restore` để lấy bản cũ hơn. Lệnh kiểm từng tệp trong bản lưu trước khi đưa ra byte đầu tiên. Bản hỏng hoặc sai khóa thì không đưa ra gì. Chỉ dùng thư mục khi thấy chữ `DU`. Muốn kiểm lại lần nữa, trỏ `TUVI_LIBRARY_DIR` vào thư mục mới, tạo lại `backup` rồi chạy `library`: không có tệp `library-*` mới nghĩa là nội dung khớp từng byte.

## Phục hồi

Chỉ làm khi mất cơ sở dữ liệu. Muốn đảo một thay đổi quy tắc thì dùng nút Quay lui ở `/quan-tri`.

1. Ngừng ứng dụng để không ai ghi vào bản cũ. Không ghép `compose.readings.yaml` thì bỏ `worker-readings` ở bước này và bước 6. Production không có worker nào: chỉ ghi `api backup`, và làm thêm `dc stop tunnel` để khách không gặp trang lỗi.

   ```sh
   dc stop api worker worker-monitor worker-readings backup
   ```

2. Chọn bản sao lưu. Lệnh này cũng chạy được khi dịch vụ sao lưu đã dừng.

   ```sh
   dc run --rm --no-deps --entrypoint ls backup -l /var/lib/postgresql/data
   ```

3. Dựng một máy chủ PostgreSQL **mới, rỗng** trong cùng project. Chép volume cũ sang tên khác để điều tra trước khi xóa nó. Thay `PROJECT` bằng tên project. Kiểm tra bản chép có dữ liệu rồi mới chạy `volume rm`. Lệnh phục hồi từ chối máy chủ đã có dữ liệu.

   ```sh
   dc rm -sf postgres
   docker volume create PROJECT_pgdata_hong
   docker run --rm --network none -v PROJECT_pgdata:/cu:ro -v PROJECT_pgdata_hong:/giu \
     --entrypoint cp postgres:17-bookworm -a /cu/. /giu/
   docker run --rm --network none -v PROJECT_pgdata_hong:/giu:ro --entrypoint du postgres:17-bookworm -sh /giu
   docker volume rm PROJECT_pgdata
   dc up -d --wait --no-deps postgres
   ```

4. Phục hồi. Bỏ tên tệp để dùng bản mới nhất.

   ```sh
   dc --profile recovery run --rm --no-deps restore restore tuvi-YYYYMMDDTHHMMSSZ.dump.gpg
   ```

   Trong lúc chạy, API, worker và tài khoản sao lưu không kết nối được. Quyền kết nối chỉ mở lại sau khi đã áp dụng danh sách xóa. Nếu lệnh lỗi giữa chừng, máy chủ mới vẫn đóng; bỏ nó và làm lại từ bước 3.

5. Đọc dòng kết quả, ví dụ `reapplied=1 staff_revoked=3 accounts=4 profiles=2 revision=0021_real_addresses`. `reapplied` là số hồ sơ bị xóa lại. Mọi liên kết chia sẻ bị xóa và mọi vòng so sánh bị đóng, vì không biết cái nào đã được thu hồi sau bản sao lưu. Liên kết với tài khoản Google cũng bị bỏ: người dùng vào bằng mật khẩu, hoặc xin thư đặt lại mật khẩu, rồi liên kết lại.
6. Bật lại và kiểm tra.

   ```sh
   dc up -d --wait api worker worker-monitor worker-readings backup    # thêm shop-worker nếu có bán hàng, worker-reports và worker-mail nếu có báo cáo
   ```

7. Cấp lại quản trị viên đầu tiên từ máy chủ, rồi cấp lại vai trò cho từng người. Production chưa có tài khoản thì bỏ bước này.

   ```sh
   dc run --rm --no-deps migrate python -m db.staff email
   ```

8. Mở lại kho tri thức và phần AI. Ở production chỉ có việc 2, bằng lệnh; muốn bỏ một nguồn thì phát hành bản khác không có nguồn đó. Cả hai **tắt có chủ ý** sau khi phục hồi: sách đã thu hồi hoặc công tắc đã tắt sau bản sao lưu sẽ sống lại nếu máy tự bật. Trong lúc chờ, lá số vẫn hiện và phần tổng quan ghi là chưa có tài liệu.

   1. Mở thẻ **Kho tri thức**, thu hồi lại các nguồn đã thu hồi sau bản sao lưu.
   2. Ở cùng thẻ đó, quay lui về bản đã phục vụ, hoặc chạy `dc run --rm --no-deps migrate python -m db.knowledge rollback TEN_BAN`.
   3. So sổ chi phí ở thẻ **AI** với hóa đơn của nhà cung cấp. Sổ thiếu phần sau bản sao lưu, nhiều nhất khoảng 15 phút; hạ trần nếu cần. Sau đó mới bật công tắc.

9. Chỉ khi có bán hàng: đối chiếu tiền rồi mới mở bán lại. Cửa hàng **tự tạm ngưng** sau khi phục hồi.

   1. Đọc lại danh sách giao dịch từ ngày của bản sao lưu: `dc run --rm --no-deps shop-worker python -m apps.worker.shop --since YYYY-MM-DD`. Mã thoát 1 nghĩa là còn khoản chưa ghi được, xem log rồi chạy lại. `shop-worker` cũng tự đọc lại từ lần đọc trọn gần nhất, lùi thêm 3 ngày. Lệnh này chỉ để biết ngay là đã đủ chưa.
   2. Mở thẻ **Bán hàng**, xem các khoản chưa rõ. Khoản mang mã của một đơn đặt sau bản sao lưu sẽ nằm ở đây, vì đơn đó đã mất. Khách đặt lại thì gắn khoản tiền vào đơn mới, không thì hoàn tiền.
   3. Xem **Tiền ra chưa khớp yêu cầu hoàn**. Khoản nào là tiền đã trả cho khách thì đó là lần hoàn làm sau bản sao lưu. Mở lại yêu cầu hoàn cho đơn đó, rồi gắn khoản tiền ra vào mã hoàn mới. Đừng chuyển tiền lần nữa.
   4. Xong thì chuyển sang chế độ mở bán.

10. Chỉ khi có báo cáo PDF: không phải làm gì thêm. Báo cáo đang dở chạy tiếp khi công tắc AI được bật lại. Thư đang đợi gửi lúc sao lưu thì **bị hủy**, vì có thể đã gửi rồi. Khách vẫn thấy tệp trong tài khoản và bấm gửi lại thư được.

### Điều thay đổi sau khi phục hồi

- Mọi phiên đăng nhập, mã xác minh, thiết bị tạo mã và vai trò nhân sự bị xóa có chủ ý. Người bị rút quyền sau thời điểm sao lưu không lấy lại được quyền.
- Mật khẩu trở về thời điểm sao lưu. Ai vừa đổi mật khẩu phải dùng mật khẩu cũ hoặc khôi phục lại. Chưa có công cụ buộc mọi người đổi mật khẩu; nếu sự cố là lộ mật khẩu thì chưa được mở lại bằng quy trình này.
- Quyền xử lý bằng AI và quyền nhận tiếp thị của mọi khách về trạng thái chưa đồng ý, vì không biết ai đã rút quyền sau bản sao lưu. Khách tự bật lại. Quyền lưu hồ sơ giữ nguyên.
- Bản quy tắc đang phục vụ cũng về thời điểm sao lưu. Xem lại mục "Bản đang phục vụ" ngay sau khi bật.
- Kho tri thức không phục vụ sách nào và công tắc AI tắt, cho tới khi làm xong bước 8. Bản phát hành cuối có thể phải phát hành lại nếu nó ra sau bản sao lưu.
- Bài luận đang chờ viết lúc sao lưu bị dừng và khách được trả lượt.
- Ví xu, đơn hàng và phần đã mở về thời điểm sao lưu. Xu đã tiêu sau đó trở lại ví, còn phần đã mở bằng số xu đó đóng lại. Tiền chuyển khoản sau bản sao lưu được ghi lại từ danh sách của SePay.
- Ngày giờ sinh khách gửi kèm phiếu từ một bản nháp chưa lưu thành hồ sơ bị xóa khỏi phiếu, vì danh sách xóa không ghi bản nháp nào đã bị xóa. Lời nhắn của phiếu còn nguyên.
- Khách mất phần lưu trong khoảng giữa bản sao lưu cuối và sự cố. Cần báo cho họ.

## Cảnh báo ở trang Vận hành

| Mã | Nghĩa | Việc cần làm |
|---|---|---|
| DATABASE_DOWN | API không truy vấn được PostgreSQL | `dc ps postgres`, xem log và dung lượng đĩa. Không xóa volume. Mất dữ liệu thì theo mục Phục hồi |
| REDIS_DOWN | Hàng đợi không phản hồi | `dc ps redis`, bật lại. Trang chủ và lá số vẫn chạy |
| WORKER_DOWN | Worker không xử lý việc thử định kỳ | `dc logs worker`, bật lại. Yêu cầu xóa và lượt chạy mẫu sẽ chờ tới khi worker chạy |
| BACKUP_MISSING | Chưa có bản sao lưu nào thành công | Kiểm tra dịch vụ `backup` có chạy và có `backup_key` |
| BACKUP_STALE | Hơn một giờ chưa có bản thành công | `dc logs backup`, kiểm tra đĩa và kết nối. Chạy tay `dc exec backup bash /opt/tuvi/backup.sh backup` |
| BACKUP_FAILED | Lần gần nhất lỗi | Như trên. Dịch vụ tự thử lại sau một phút. Lỗi "deletion list is incomplete" là hết đĩa, mất kết nối hoặc `deletions.csv` đã hỏng; không xóa tệp này, tìm và sửa dòng hỏng |
| OFFSITE_MISSING | Đã bật kho ngoài nhưng chưa bản nào ra khỏi máy chủ | `dc logs offsite`. Mã 403 là sai khóa, sai kho hoặc luật khóa chặn ghi đè; 404 là sai tên kho |
| OFFSITE_STALE | Hơn một giờ chưa có bản mới ra khỏi máy chủ | Như trên. Kiểm tra cả BACKUP_STALE, vì không có bản mới thì không có gì để gửi |
| DRILL_MISSING | Chưa có lần diễn tập nào thành công | Chạy tay `dc exec backup bash /opt/tuvi/backup.sh drill`. Chưa diễn tập được thì coi như chưa có bản sao lưu |
| DRILL_STALE | Hơn tám ngày chưa diễn tập thành công | Như trên |
| DRILL_FAILED | Lần diễn tập gần nhất lỗi | Đọc lỗi khi chạy tay. Kiểm tra khóa, tệp hỏng, dung lượng `/tmp` của container (512 MB) |
| DELETION_QUEUE_SLOW | Có yêu cầu xóa chờ quá 5 phút | Kiểm tra worker. Khách đã mất quyền đọc, nhưng dữ liệu chưa được dọn |
| CHECK_QUEUE_SLOW | Có lượt chạy mẫu chờ quá 5 phút | Kiểm tra worker và biến `RULE_CHECKS_ENABLED` |
| ERROR_RATE_HIGH | Hơn 1% yêu cầu trả lỗi 5xx trong khoảng đang xem | Xem bảng theo đường dẫn, tìm bản dựng và đường dẫn lỗi rồi đối chiếu log theo `request_id` |

Khi cơ sở dữ liệu ngừng, trang quản trị cũng không mở được vì đăng nhập cần cơ sở dữ liệu. Dùng `/internal/status` và `dc ps`.
