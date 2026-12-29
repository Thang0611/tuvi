# D01 · Phương án local chờ duyệt

Dùng monorepo theo mục 06 của architecture.md. Chọn Python 3.14.7 và Node 24.19.0 theo máy phát triển, Docker Compose cho PostgreSQL 17 và Redis 7.4. Dự kiến Next.js 16, FastAPI và Celery 5. Kiểm tương thích trong S00, khóa phụ thuộc chuyển tiếp, digest ảnh và lưu kết quả dựng sạch trước khi duyệt D01. CI tiền kiểm cần Python 3.11 trở lên, Pillow theo requirements.txt và OpenSSH có hỗ trợ ký.

Ngân sách local cho dịch vụ bên ngoài bằng 0. Chỉ dữ liệu tổng hợp. Mở proxy trên loopback, chỉ tài khoản nội bộ xem trạng thái. Tách DB và khóa giữa local, test và staging. Bí mật ở kho khóa của môi trường, không ghi vào ảnh build, nhật ký, CI của pull request hoặc Git. Mỗi dịch vụ có tài khoản riêng. Chưa bật gọi AI, gửi thư, thu tiền hay deploy.

Diễn tập S00 từ kho sạch. Kiểm tra live, ready và schema. Dừng Redis, xác nhận API chính vẫn phục vụ. Dừng PostgreSQL, xác nhận ready trả 503 và live không phụ thuộc DB. Khôi phục từng dịch vụ, thử lại việc nền, kiểm log đã lọc. Lưu thời điểm, build, trạng thái và ảnh. Đo phục hồi bản sao trong DB cách ly, kiểm số bản ghi, quay lại build trước tương thích schema. Dừng nếu thất bại. NF-04 đo theo tháng, ghi rõ thời gian quan sát thực và phần chưa đo. HLD trang 24 đặt mục tiêu RPO 15 phút và RTO 4 giờ.

D01 còn cần người chịu trách nhiệm xác nhận phiên bản thực đo, môi trường staging, chi phí, bằng chứng phục hồi và ký lựa chọn. Chưa phê duyệt cấu hình production.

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
- Smoke riêng dùng project tuviqa ngẫu nhiên và thư mục .secrets-tuviqa* được loại khỏi Git. Xem tên project và đường dẫn in ra để kiểm tra lại sau khi stop. Script tạo hai ID giả, kiểm tra cả hai kho, dừng rồi khởi động từng dịch vụ và kiểm tra lại. Không dùng để nhập dữ liệu vào môi trường khác.
