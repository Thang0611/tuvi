# D01 · Phương án local/test

Dùng monorepo theo mục 06 của architecture.md. Chọn Python 3.14.7 và Node 24.19.0 theo máy phát triển, Docker Compose cho PostgreSQL 17 và Redis 7.4. Dùng Next.js 16, FastAPI và Celery 5. Kiểm tương thích trong S00, khóa phụ thuộc chuyển tiếp, digest ảnh và lưu kết quả dựng sạch khi cập nhật phiên bản. CI tiền kiểm cần Python 3.11 trở lên, Pillow theo requirements.txt và OpenSSH có hỗ trợ ký.

Ngân sách local cho dịch vụ bên ngoài bằng 0. Chỉ dữ liệu tổng hợp. Mở proxy trên loopback, chỉ tài khoản nội bộ xem trạng thái. Tách DB và khóa giữa Development và Production. Bí mật ở kho khóa của môi trường, không ghi vào ảnh build, nhật ký, CI của pull request hoặc Git. Mỗi dịch vụ có tài khoản riêng. Chưa bật gọi AI, gửi thư, thu tiền hay deploy.

Diễn tập S00 từ kho sạch. Kiểm tra live, ready và schema. Dừng Redis, xác nhận API chính vẫn phục vụ. Dừng PostgreSQL, xác nhận ready trả 503 và live không phụ thuộc DB. Khôi phục từng dịch vụ, thử lại việc nền, kiểm log đã lọc. Lưu thời điểm, build, trạng thái và ảnh. Đo phục hồi bản sao trong DB cách ly, kiểm số bản ghi, quay lại build trước tương thích schema. Dừng nếu thất bại. NF-04 đo theo tháng, ghi rõ thời gian quan sát thực và phần chưa đo. HLD trang 24 đặt mục tiêu RPO 15 phút và RTO 4 giờ.

[D01 đã duyệt thủ công cho local/test](../docs/tuvi/decisions.md). Dự án có đúng hai môi trường, không có staging. Tài liệu này nói về Development: `APP_ENV` là `local`, hoặc `test` khi máy chạy bài thử. Production ở [production.md](production.md).

## S00.04 · PostgreSQL và Redis nội bộ

Chạy từ gốc dự án với Docker Compose v2 trên máy local. Dùng một tên project chưa có tài nguyên khi khởi tạo. Không dùng môi trường production. Kiểm tra docker context, docker compose ls và docker volume ls trước khi chọn tên. Các lệnh dưới đây giả định project tuvi-s00-local hoàn toàn mới và không có tệp override.

```sh
export TUVI_SECRETS_DIR="$PWD/.secrets"
export COMPOSE_PROJECT_NAME=tuvi-s00-local
docker version
docker compose -f compose.yaml config -q
python3 ops/scripts/init-secrets.py
docker compose -f compose.yaml build migrate
docker compose -f compose.yaml up -d --wait --wait-timeout 120 postgres redis
docker compose -f compose.yaml run --rm migrate
docker compose -f compose.yaml ps -a
```

- Chỉ chạy init-secrets.py một lần cho project mới. Thư mục 0700 giới hạn truy cập trên host. Các file 0444 được mount riêng cho UID trong container. Không di chuyển từng file ra khỏi thư mục riêng. Không tạo lại bí mật khi đã có volume. Cất bản sao theo chính sách vận hành, không đưa vào Git hoặc log. Khi chọn đường dẫn khác, export TUVI_SECRETS_DIR tuyệt đối đồng nhất cho cả Python và Compose.
- PostgreSQL 17.12 chạy db/init.sh trên PGDATA rỗng. Script áp dụng db/bootstrap.sql và đặt mật khẩu SCRAM cho bốn role tách biệt. Job migrate chỉ đọc mật khẩu migrator, chờ dịch vụ khỏe và chạy Alembic tới head. Khi job kết thúc kiểm mã thoát 0. pg_isready và kiểm schema tuvi chỉ xác nhận bootstrap, chưa xác nhận revision của ứng dụng. Nếu init thất bại, giữ volume và log đã lọc để kiểm tra. Không kỳ vọng init tự chạy lại trên volume đã có dữ liệu.
- Redis 7.4.12 nhận mật khẩu qua stdin. AOF everysec dành cho hàng đợi, có thể mất lần ghi gần nhất khi mất điện. Kiểm thử dừng có kiểm soát khác với phục hồi sau mất điện. PostgreSQL dùng pgdata, Redis dùng redisdata. Cả hai cùng mạng backend internal, chỉ kết nối qua DNS postgres và redis từ bên trong. Không có ports hoặc network host.
- Dừng bằng `docker compose -f compose.yaml stop`. Dùng lại đúng thư mục secret, tên project, volume và lệnh up ở trên để chạy lại. Không dùng down -v. Không hạ revision trên DB hiện hữu. Diễn tập rollback trên cluster tạm bằng test_db_foundation.py.
- Để kiểm tra ba lớp dependencies với daemon local, dùng `docker build --target dependencies -f apps/api/Dockerfile .`, lặp lại cho worker và web. Compose chỉ build target migration. Chưa triển khai endpoint web hoặc API.
- Smoke riêng dùng project tuviqa ngẫu nhiên và thư mục .secrets-tuviqa* được loại khỏi Git. Lượt đạt tự xóa project của nó. Lượt hỏng hoặc chạy với `TUVI_KEEP=1` giữ lại và in tên project cùng đường dẫn để kiểm tra. Script tạo hai ID giả, kiểm tra cả hai kho, dừng rồi khởi động từng dịch vụ và kiểm tra lại. Không dùng để nhập dữ liệu vào môi trường khác.

## S00.08 · HTTPS nội bộ và diễn tập phục hồi

Chạy trong shell riêng từ checkout sạch. Dùng Docker daemon local qua Unix socket, Compose v2 hỗ trợ `!reset` và `!override` (đã thử 2.40.3), OpenSSL và curl. Kiểm tra context trước khi chạy. Dừng ngay nếu có lệnh lỗi. Tạo project mới mỗi lần chạy trình khởi tạo. Giữ lại tên project và thư mục bí mật đi kèm nếu cần mở lại.

```sh
export COMPOSE_PROJECT_NAME="tuviqa$(python3 -c 'import uuid;print(uuid.uuid4().hex)')"
export TUVI_SECRETS_DIR="$PWD/.secrets-$COMPOSE_PROJECT_NAME"
export BUILD_SHA="$(git rev-parse HEAD)"
export APP_ENV=test WORKER_ENABLED=1
tuvi_s00_compose() {
  docker compose --env-file /dev/null -p "$COMPOSE_PROJECT_NAME" -f compose.yaml \
    -f compose.web.yaml -f compose.edge.yaml --profile workers "$@"
}
tuvi_s00_compose config -q
python3 ops/scripts/init-secrets.py
python3 ops/scripts/init-tls.py
tuvi_s00_compose build migrate api worker web
tuvi_s00_compose up -d --wait --wait-timeout 180 api web worker worker-monitor edge
tuvi_s00_compose ps -a
origin="https://$(tuvi_s00_compose port edge 8443)"
tls="$TUVI_SECRETS_DIR/tls"
tuvi_s00_get() {
  curl --noproxy '*' --cacert "$tls/ca.crt" --cert "$tls/client.crt" \
    --key "$tls/client.key" --max-time 5 --fail-with-body -i "$origin$1"
}
tuvi_s00_get /health/live
tuvi_s00_get /health/ready
tuvi_s00_compose stop
```

- Chỉ edge công bố cổng ngẫu nhiên trên 127.0.0.1. Tránh chạy lại project này bằng cấu hình HTTP hai tệp. Healthcheck của edge kiểm cấu hình Nginx, của API kiểm live. Đọc ready qua HTTPS để xác nhận DB và revision. Kiểm thêm trạng thái worker sau một chu kỳ probe.
- Mở cổng edge bằng `https://`. Nếu mở bằng `http://` trên `127.0.0.1` hoặc `localhost` với cổng hiện hành, edge chuyển GET về trang chủ HTTPS. Trình duyệt cần chứng thư khách của đúng project. Yêu cầu ghi qua HTTP bị từ chối.
- Chứng thư chỉ dùng trong project này, hạn 7 ngày. Khóa CA chỉ tồn tại khi cấp chứng thư. Khi hết hạn hãy tạo project thử mới. Không bỏ xác minh TLS, không nhập CA vào kho tin cậy toàn máy, không cấp khóa client cho container. Bài thử Chromium dùng client.crt và client.key riêng cho origin của project. Thiếu chứng thư trả 403. Với chứng thư hợp lệ, GET /v1/internal/status thiếu tài khoản trả 401, viewer trả 403, admin trả 200. Không ghi mật khẩu vào lệnh, URL hay log.
- Edge sinh X-Request-ID mới, chỉ chuyển Authorization tới đúng đường dẫn trạng thái API. Log truy cập JSON chỉ ghi thời gian, dịch vụ, ID, mã HTTP và thời lượng. Tắt log lỗi Nginx chứa dòng yêu cầu thô trong cấu hình thử. Tra ID ở log API để biết route và build.
- Để thử lỗi tự động, chạy lệnh S00 trong README trên checkout sạch. Khi DB sai revision, bị khóa hoặc dừng, ready phải trả 503 trong 2 giây, có Retry-After 5. Redis dừng thì ready vẫn 200. Khi API dừng, proxy trả 503 cho ready và API trạng thái trả 502 khi kết nối thất bại hoặc 504 khi hết thời gian chờ. Sau mỗi lần bật lại, xác nhận dữ liệu mới và quyền truy cập.
- Bài thử dùng tuvi_backup để sao lưu schema tuvi và pg_restore trong một giao dịch vào DB mới cùng cluster thử. Lệnh sao lưu loại bảng `tuvi.account_test_mail` bằng `--exclude-table` vì hộp thư thử chứa mã dạng rõ và tuvi_backup không có quyền đọc bảng này. Áp lại quyền CONNECT theo bootstrap và thu hồi quyền công cộng trước khi phục hồi. Kiểm tra một dòng phiên bản, quyền chỉ đọc và đăng nhập qua socket bằng tuvi_api, tuvi_worker và tuvi_backup. Không sửa DB đang dùng để phục hồi. Phép thử sai revision và khóa bảng chỉ chạy riêng trên DB nguồn tổng hợp của project ngẫu nhiên. Không dùng bước này cho DB hiện hữu.
- Trước khi thay ảnh API, lưu ID ảnh tốt và kiểm ready 200. Bài thử tạo ảnh lỗi từ cùng mã với DB_HOST sai. Khi live 200 nhưng ready 503, chạy lại đúng cấu hình ban đầu bằng `tuvi_s00_compose up -d --no-build --no-deps --pull never --wait api` với tag gốc còn trỏ đến ảnh tốt. Đối chiếu ID ảnh, ready và trạng thái các dịch vụ. Dừng nếu sai ID hoặc chưa phục hồi. Không hạ migration hay xóa volume. Bài thử không chuyển giữa hai bản phát hành Git và chưa đo mất cả cluster, RPO, RTO hay độ sẵn sàng theo tháng.

## S03 · Bản chụp thử nghiệm

- Chỉ dùng project riêng với HTTPS S00.08 và DB thử mới. Bản dựng cần revision `0021_real_addresses`. Hướng dẫn cho người quản trị DB thử cũ nằm tại [README](../README.md#s02--đối-chiếu-ngày-sinh).
- Biến `CHART_ENABLED` của API mặc định bằng 0. Để xem mẫu, đặt bằng 1 trước khi khởi động Compose. Trong phiên trình duyệt mới, chọn **Điền ví dụ** và kiểm tra cảnh báo mẫu tổng hợp khi đối chiếu. Không dùng hồ sơ thật.
- Nếu dữ kiện sai, đặt lại bằng 0 và tạo lại API trong cùng project. Xác nhận preview mới trả `can_create: false`, nháp cũ chưa hết hạn vẫn đọc được bản chụp của chính phiên đó. Khoanh vùng theo `rules_version` và `calendar_version`, chỉ thống kê số lượng. Không sửa dữ kiện cũ hoặc hạ schema khi còn bản chụp. Tạo phiên bản mới sau khi rà lại nguồn và chạy đối chứng.

### Chạy S03 qua HTTP trên máy dev

Chạy các lệnh sau ở thư mục gốc. Project dùng dữ liệu tổng hợp và chỉ mở cổng `127.0.0.1:8080`. Dùng tên và thư mục bí mật của cùng project khi mở lại. Chỉ chạy lệnh tạo bí mật nếu thư mục chưa tồn tại.

```sh
export TUVI_SECRETS_DIR="$PWD/.secrets-tuviqa-s03dev-http"
export BUILD_SHA="$(git rev-parse HEAD)" CHART_ENABLED=1
test -d "$TUVI_SECRETS_DIR" || python3 ops/scripts/init-secrets.py
tuvi_dev_compose() {
  docker compose --env-file /dev/null -p tuvis03dev -f compose.yaml \
    -f compose.web.yaml -f compose.edge.yaml -f compose.dev-http.yaml "$@"
}
tuvi_dev_compose up -d --build --wait api web edge
```

Mở `http://127.0.0.1:8080/`, chọn **Điền ví dụ**, **Đối chiếu ngày sinh**, rồi **Mở lá số mẫu**. Khi cần dừng, chạy `tuvi_dev_compose stop`.
