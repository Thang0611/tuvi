# Tử Vi AI · Chuẩn bị trước S00

Dùng hướng dẫn tại gốc thay cho các lệnh cài từ bộ kit gốc. Xem AGENTS.md, ops/local.md và docs/tuvi/handoff.md. Kế hoạch 21 mốc nằm trong docs/tuvi/plan.json. Trường qa là danh sách mã QA và NF. P0 chia thành S00–04, S05–08 và S09–10. P1 và P2 giữ nguyên.

## Tiền kiểm

Dùng Python 3.11+, Git và ssh-keygen. Trong môi trường ảo cài bằng `python -m pip install -r ops/requirements.txt`. Chạy từ gốc.

```sh
python3 tools/ci.py
python3 tools/tuvi_gate.py status
```

CI trên push và pull request chỉ kiểm tra công cụ. Tệp ops/skills.lock.json ghi nguồn và commit của 12 skill tham khảo, 9 đầu kỳ và 3 về sau. Tất cả đang tắt. Không dùng lệnh npx không khóa phiên bản từ kit. Khi muốn nhập, kiểm lại giấy phép, toàn bộ tài nguyên và script tại commit, đưa phần cần thiết vào thay đổi được review, cập nhật kiểm thử. Sáu skill nội bộ được quản lý bằng Git.

## Nghiệm thu

1. Chỉ khi bắt đầu mốc, chạy `python3 tools/tuvi_gate.py init S00` một lần. Thay S00 bằng mã cần xét. Hồ sơ nằm tại docs/tuvi/evidence/S00, bị loại khỏi Git. Lưu bản sao trong kho bằng chứng riêng. Thông tin dùng trong hồ sơ phải là dữ liệu tổng hợp.
2. Tạo tests/stages/S00/test_*.py dùng unittest để chạy tích hợp thật. Sau khi commit và có cây sạch, runner tin cậy chạy `python3 tools/ci.py S00 --issuer ci-bot --run RUN_ID > docs/tuvi/evidence/S00/ci.json`. Thay RUN_ID bằng định danh lần chạy. Không có test, test lỗi hoặc bị bỏ qua đều bị chặn. Chỉ ký kết quả sau khi đối chiếu trạng thái runner, log và commit. Tách dịch vụ ký khỏi nơi chạy mã dự án.
3. Điền từng check trong review.json với PASS, note, build là SHA đầy đủ, evidence là đường dẫn tương đối trong thư mục mốc và sha256 là mã băm tệp. Bốn ảnh PNG dùng đúng chiều rộng. Đính kèm biên bản theo review-template.md. Thêm bằng chứng cho từng mã QA, NF và FR theo HLD trang 24, 26. Không suy diễn số đo chưa có.
4. Mỗi quyết định đến hạn có tệp JSON gồm id, stage, build, status bằng APPROVED, approver, date, choice, reason và rollback. D10 dùng id dạng D10-S11 cho từng mốc. Xem decisions.md để xác định chủ quyết định. S03 và S07 cần benchmark theo tests/README.md.
5. Người duyệt độc lập kiểm nội dung, đối chiếu danh tính với lịch sử Git và hệ thống phân quyền, đặt author, reviewer, build, blocking_issues bằng 0 và decision bằng APPROVED rồi ký review.json cuối cùng. Không cấp khóa ký cho agent. Mỗi lần sửa phải băm và ký lại.
6. Chạy `python3 tools/tuvi_gate.py check S00` trên checkout đầy đủ lịch sử và sạch của bản cần duyệt. Mốc trước phải thuộc lịch sử Git. status chỉ hiển thị hồ sơ, check mới kiểm HEAD. Mã 0 khi đạt, 1 thiếu bằng chứng, 2 lỗi cấu hình. Không tự động phát hành.

## Chữ ký và phân quyền

Đặt TUVI_TRUST là đường dẫn tuyệt đối tới thư mục tin cậy do vận hành quản lý ngoài checkout. Mỗi vai trò có tệp allowed_signers tên review, ci, D01 đến D10. Mỗi dòng gồm định danh chữ thường, khoảng trắng và khóa công khai OpenSSH. Dùng danh tính riêng từng người, tách người viết, người duyệt và dịch vụ CI. Không nhận danh sách khóa từ pull request.

Chủ khóa ký trên máy riêng bằng `ssh-keygen -Y sign -f KEY -n tuvi-ROLE FILE`. Thay ROLE bằng tên tệp tin cậy. Đặt FILE.sig cạnh FILE. Ví dụ D10-S11 dùng tuvi-D10. Chữ ký xác thực người sở hữu khóa theo danh sách tin cậy. Chủ dự án vẫn phải kiểm tra nội dung báo cáo, quyền hạn và nguồn mẫu. Không đưa khóa cá nhân vào dự án.

## S00.01–03 · Kiểm tra khung dự án

Dùng uv 0.13.12 với Python 3.14, Node 24 và npm 11–12. Lockfile của npm ở gốc do apps/web là workspace. Chạy từ gốc, không cần Docker cho các bước sau.

```sh
uv lock --check
uv sync --frozen
uv pip check
uv run --frozen ruff check apps db src tests/unit
uv run --frozen ruff format --check apps db src tests/unit
uv run --frozen mypy
uv run --frozen pytest -q tests/unit/test_contracts.py
uv run --frozen python tools/ci.py
npm ci --engine-strict --strict-peer-deps --ignore-scripts --no-audit --no-fund
npm run lint
npm run typecheck
npm test
```

Test DB dùng PostgreSQL server cục bộ với pg_config, initdb và pg_ctl cùng phiên bản. Chạy `uv run --frozen pytest -q tests/unit/test_db_foundation.py` bằng người dùng thường. Mỗi lần tạo cluster rỗng qua socket riêng trong thư mục tạm, không nghe TCP. Đích S00.04 là PostgreSQL 17. Để chạy toàn bộ test nền tảng dùng `uv run --frozen pytest -q tests/unit`.

### Hợp đồng cho bước tích hợp

- [OpenAPI](contracts/openapi.yaml) và [ví dụ](contracts/examples/) mô tả API dự kiến. Live chỉ kiểm tiến trình. Ready kiểm DB và revision 0001_platform_foundation. Trả 503 trong giới hạn 2 giây khi DB lỗi hoặc schema lệch. Redis và worker độc lập. Proxy phải bảo vệ cả /internal/status và /v1/internal/status bằng HTTPS và xác thực nội bộ, kể cả khi PostgreSQL mất kết nối. Chặn đường vào trực tiếp, bỏ header nhận dạng do client tự gắn, lọc Authorization, Cookie, URL kết nối và bí mật khỏi log.
- [Probe v1](contracts/events/worker-probe.v1.json) chỉ do bộ giám sát nội bộ phát 30 giây một lần. Worker gửi heartbeat 15 giây một lần, bỏ qua probe trùng ID hoặc quá 10 giây, chỉ ghi thời điểm thành công mới nhất và ID có TTL giới hạn. Đọc trạng thái gần nhất khi tải trang. Chưa có tín hiệu là starting, tín hiệu cũ từ 60 giây là degraded, từ 90 giây là unavailable khi broker còn quan sát được. Redis lỗi thì worker unknown. Không để thông tin cũ báo healthy.
- [Bootstrap](db/bootstrap.sql) chạy một lần bằng quản trị viên trên cluster thử mới với DB tuvi trống. Cấp bí mật riêng từng tài khoản ngoài Git. Chỉ job migration nhận MIGRATION_DATABASE_URL từ kho bí mật. Chạy `uv run --frozen alembic -c db/alembic.ini upgrade head`. Phiên bản lưu ở tuvi.alembic_version. API, worker và backup chỉ đọc bảng phiên bản, không sở hữu schema. Downgrade nền thu hồi quyền, giữ vai trò và schema do bootstrap quản lý.
- Ba Dockerfile dùng build context gốc và chỉ chuẩn bị lớp phụ thuộc. S00.04 bổ sung Compose cho hạ tầng và target migration. Chưa có tiến trình API, worker hoặc trang web. .env.example chỉ có địa chỉ mẫu. Không đưa cả tệp biến môi trường cho mọi dịch vụ. Xem [hướng dẫn S00.04](ops/local.md) trước khi khởi động hạ tầng.

## S00.04 · Hạ tầng local

Compose chỉ có postgres, redis và migrate. Không công bố cổng host. Kiểm tra cấu hình không cần quyền daemon bằng `docker compose config -q` và `docker compose build --print migrate`. Kiểm tra migration và Redis trực tiếp bằng `uv run --frozen pytest -q tests/unit` khi có Docker Compose CLI, pg_config cùng bộ công cụ PostgreSQL server, redis-server trong PATH và tài khoản thường. Các test dùng socket Unix và dữ liệu tạm. Không tính là đã thử container.

Khi có quyền Docker local, chạy `bash ops/scripts/smoke-compose.sh --run` để thử một project mới ngẫu nhiên. Script giữ lại volume, tệp bí mật và container đã dừng. Chi tiết về khởi động, bảo toàn dữ liệu và xử lý lỗi trong [ops/local.md](ops/local.md).

## S00.05 · Backend FastAPI

`apps.api.main:create_app` tạo ứng dụng. Lifespan cấp một pool SQLAlchemy async dùng Psycopg và một Redis client cho mỗi tiến trình, rồi đóng chúng khi dừng. Mỗi probe DB có session riêng dùng tuvi_api. Không chạy migration trong request. Compose chạy job migrate trước API, không yêu cầu Redis để khởi động. API không có cổng host. Docker healthcheck dùng live, hệ thống điều phối cần dùng ready trước khi nhận lưu lượng.

### Chạy trong project local riêng

Dùng Docker context local. Chọn tên project và thư mục bí mật mới hoặc dùng lại đúng cặp đã cấp. Chỉ tạo bí mật lần đầu.

```sh
export COMPOSE_PROJECT_NAME=tuvi-s00-local
export TUVI_SECRETS_DIR="$PWD/.secrets"
export BUILD_SHA="$(git rev-parse HEAD)"
export APP_ENV=local
python3 ops/scripts/init-secrets.py
docker compose -f compose.yaml up -d --build --wait api redis
docker compose -f compose.yaml exec -T api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/health/ready').read())"
docker compose -f compose.yaml stop
```

Khi nâng cấp từ S00.04, thay lệnh khởi tạo bằng `python3 ops/scripts/init-secrets.py --add-status`. Lệnh này yêu cầu thư mục riêng của chủ hiện tại và đủ sáu tệp cũ. Chỉ thêm status_admin và status_viewer nếu còn thiếu. Giữ nguyên mọi mật khẩu cũ và volume. Kiểm tra SHA đầy đủ 40 ký tự và cây sạch trước khi lấy bằng chứng. Không đưa thư mục bí mật vào Git.

### Quy ước HTTP

| GET | Hành vi |
|---|---|
| /health/live | 200 nếu tiến trình phục vụ được HTTP. Không gọi dịch vụ ngoài. |
| /health/ready | 200 nếu DB truy cập được và revision tương thích. Lỗi kết nối hoặc quá hạn trả 503 DEPENDENCY_UNAVAILABLE. Sai hoặc thiếu bảng phiên bản trả 503 SCHEMA_NOT_READY. Cả hai có Retry-After 5. |
| /v1/internal/status | Basic Auth admin qua status_admin. Viewer đúng mật khẩu status_viewer nhận 403. Thiếu hoặc sai thông tin trả 401. Admin nhận 200 với trạng thái từng thành phần kể cả khi DB lỗi. |

S00.05 chỉ đọc tình trạng API, DB và Redis. Worker chưa kết nối, luôn unknown, last_success_at bằng null và tổng thể degraded. Không phát probe. HTTP nội bộ chỉ dùng cho local/test. Staging từ chối đường HTTP thường, không tin X-Forwarded-Proto từ client. Chưa cấu hình đường HTTPS tin cậy của S00.08. Không đưa Basic Auth lên mạng công cộng. OpenAPI được quản lý tại contracts/openapi.yaml, không xuất trang docs công khai.

Pool mặc định 5 kết nối giữ lại và tối đa 5 kết nối bổ sung. DB_POOL_SIZE, DB_MAX_OVERFLOW và HEALTH_TIMEOUT_SECONDS có thể chỉnh qua Compose. Thời hạn mặc định 1,7 giây, service giới hạn tối đa 1,8 giây để có dư thời gian trả HTTP. Log request dạng JSON chỉ ghi tên route, method đã lọc, mã HTTP, thời lượng, mã phiên bản, môi trường, thời gian và request ID. Dùng UUID hợp lệ của client hoặc sinh mới. Mọi phản hồi ứng dụng có Cache-Control no-store.

### Kiểm thử

Chạy từ gốc với môi trường uv đã sync. Dùng bộ công cụ PostgreSQL server, Redis và Docker Compose CLI như S00.04.

```sh
uv run --frozen pytest -q tests/unit
uv run --frozen ruff check apps src db tests/unit tests/integration ops/scripts
uv run --frozen mypy
TUVI_DOCKER_TEST=1 uv run --frozen pytest -qs tests/integration/test_api_docker.py
```

Test Docker cần quyền daemon local, sử dụng project ngẫu nhiên mới, xác minh không dùng chung volume, chạy cả khi Redis chưa có, thử sai revision, khóa bảng, mất từng dịch vụ và restart. Kiểm tra log cùng mã yêu cầu. Cuối bài dừng container, giữ volume và thư mục .secrets-tuviqa* để điều tra. Không chạy trên môi trường thật. Chưa phải hồ sơ đóng S00.
