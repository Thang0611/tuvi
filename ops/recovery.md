# Sao lưu, cảnh báo và phục hồi

Tài liệu cho người trực vận hành. Áp dụng khi ghép `compose.admin.yaml`. Trong các lệnh dưới, `dc` là lệnh `docker compose` với đủ tên project và các tệp `-f` của bản đang chạy.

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

- **Volume nằm cùng máy với cơ sở dữ liệu.** Hỏng cả máy thì mất cả hai. Cần chọn nơi chứa ngoài máy và lịch chép; chưa có quyết định.
- Khóa `backup_key` và `profile_key` phải được giữ ở một nơi khác máy chủ và khác nơi chứa bản sao lưu. Mất `backup_key` thì mọi bản sao lưu vô dụng. Mất `profile_key` thì không đọc được hồ sơ.
- Thời hạn giữ 7 ngày là giá trị tạm, chờ D05.
- Cảnh báo chỉ hiện ở trang quản trị và trạng thái `unhealthy` của container. Chưa có kênh gửi tin.

## Phục hồi

Chỉ làm khi mất cơ sở dữ liệu. Muốn đảo một thay đổi quy tắc thì dùng nút Quay lui ở `/quan-tri`.

1. Ngừng ứng dụng để không ai ghi vào bản cũ.

   ```sh
   dc stop api worker worker-monitor backup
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

5. Đọc dòng kết quả, ví dụ `reapplied=1 staff_revoked=3 accounts=4 profiles=2 revision=0008_admin`. `reapplied` là số hồ sơ bị xóa lại.
6. Bật lại và kiểm tra.

   ```sh
   dc up -d --wait api worker worker-monitor backup
   ```

7. Cấp lại quản trị viên đầu tiên từ máy chủ, rồi cấp lại vai trò cho từng người.

   ```sh
   dc run --rm --no-deps migrate python -m db.staff email
   ```

### Điều thay đổi sau khi phục hồi

- Mọi phiên đăng nhập, mã xác minh, thiết bị tạo mã và vai trò nhân sự bị xóa có chủ ý. Người bị rút quyền sau thời điểm sao lưu không lấy lại được quyền.
- Mật khẩu trở về thời điểm sao lưu. Ai vừa đổi mật khẩu phải dùng mật khẩu cũ hoặc khôi phục lại. Chưa có công cụ buộc mọi người đổi mật khẩu; nếu sự cố là lộ mật khẩu thì chưa được mở lại bằng quy trình này.
- Quyền xử lý bằng AI và quyền nhận tiếp thị của mọi khách về trạng thái chưa đồng ý, vì không biết ai đã rút quyền sau bản sao lưu. Khách tự bật lại. Quyền lưu hồ sơ giữ nguyên.
- Bản quy tắc đang phục vụ cũng về thời điểm sao lưu. Xem lại mục "Bản đang phục vụ" ngay sau khi bật.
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
| DRILL_MISSING | Chưa có lần diễn tập nào thành công | Chạy tay `dc exec backup bash /opt/tuvi/backup.sh drill`. Chưa diễn tập được thì coi như chưa có bản sao lưu |
| DRILL_STALE | Hơn tám ngày chưa diễn tập thành công | Như trên |
| DRILL_FAILED | Lần diễn tập gần nhất lỗi | Đọc lỗi khi chạy tay. Kiểm tra khóa, tệp hỏng, dung lượng `/tmp` của container (512 MB) |
| DELETION_QUEUE_SLOW | Có yêu cầu xóa chờ quá 5 phút | Kiểm tra worker. Khách đã mất quyền đọc, nhưng dữ liệu chưa được dọn |
| CHECK_QUEUE_SLOW | Có lượt chạy mẫu chờ quá 5 phút | Kiểm tra worker và biến `RULE_CHECKS_ENABLED` |
| ERROR_RATE_HIGH | Hơn 1% yêu cầu trả lỗi 5xx trong khoảng đang xem | Xem bảng theo đường dẫn, tìm bản dựng và đường dẫn lỗi rồi đối chiếu log theo `request_id` |

Khi cơ sở dữ liệu ngừng, trang quản trị cũng không mở được vì đăng nhập cần cơ sở dữ liệu. Dùng `/internal/status` và `dc ps`.
