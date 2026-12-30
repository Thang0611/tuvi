# Tử Vi AI · Nền tảng S00, trang chủ S01, đối chiếu lịch S02 và trình đọc mẫu S03

Từ ngày 30/12/2026, lịch và lá số được tính thật cho mọi ngày sinh 1900–2100 ở dạng bản phát triển chưa đối chứng. Mục [E01](#e01--lịch-âm-và-bộ-lập-lá-số-thật-bản-phát-triển) mô tả hành vi hiện hành. Các mục S02–S04 bên dưới ghi lại giai đoạn lá số mẫu và chỉ còn đúng ở phần không bị E01 thay.

Dùng hướng dẫn tại gốc thay cho các lệnh cài từ bộ kit gốc. Xem AGENTS.md, ops/local.md và docs/tuvi/handoff.md. Kế hoạch 21 mốc nằm trong docs/tuvi/plan.json. Trường qa là danh sách mã QA và NF. P0 chia thành S00–04, S05–08 và S09–10. P1 và P2 giữ nguyên.

## Tiền kiểm

Dùng Python 3.11+, Git và ssh-keygen. Trong môi trường ảo cài bằng `python -m pip install -r ops/requirements.txt`. Chạy từ gốc.

```sh
python3 tools/ci.py
python3 tools/tuvi_gate.py status
```

CI trên push và pull request chỉ kiểm tra công cụ.

### Skill dùng trong dự án

Thư mục `.agents/skills` có 6 skill nội bộ và 9 skill mã nguồn mở nhóm `start`. Các skill được lưu trực tiếp trong kho, không cần cài toàn máy. Xem [ma trận FR](docs/tuvi/requirements.md) để chọn theo công việc.

| Công việc | Skill bổ trợ | Nguồn và giấy phép |
|---|---|---|
| Giao diện tiếng Việt cùng `tuvi-ui-system` | `frontend-design` | anthropics/skills · [Apache-2.0](.agents/skills/frontend-design/LICENSE.txt) |
| Hiệu năng Next.js và React | `vercel-react-best-practices` | vercel-labs/agent-skills · [MIT](ops/licenses/skills/vercel-react-best-practices.txt) |
| API và dữ liệu | `fastapi-templates`, `postgresql-table-design` | wshobson/agents · [MIT](ops/licenses/skills/wshobson-agents.txt) |
| pytest và kiểm thử trình duyệt | `python-testing-patterns`, `e2e-testing-patterns` | wshobson/agents · [MIT](ops/licenses/skills/wshobson-agents.txt) |
| Viết ca lỗi trước, tìm nguyên nhân, xác minh kết quả | `test-driven-development`, `systematic-debugging`, `verification-before-completion` | obra/superpowers · [MIT](ops/licenses/skills/obra-superpowers.txt) |

[Danh mục](ops/skills.lock.json) ghi nguồn, commit và trạng thái cho 12 skill ngoài. Nhóm `later` gồm `llm-evaluation`, `prompt-engineering-patterns` và `writing-plans` vẫn tắt và chưa cài. [Khóa cài đặt](skills-lock.json) ghi đường dẫn và mã băm của từng thư mục đã nhập. Chạy `python3 tools/ci.py` để đối chiếu ngoại tuyến.

Chỉ cập nhật khi được yêu cầu. Kiểm lại giấy phép, toàn bộ tài nguyên và script tại commit đã chọn, cập nhật hai tệp khóa và ca kiểm thử rồi gửi thay đổi để rà soát. Không dùng lệnh npx không khóa phiên bản từ kit. Script và ví dụ TypeScript trong `systematic-debugging` chỉ là tài liệu tham khảo.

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

Mỗi lần push và pull request, [CI](.github/workflows/ci.yml) chạy các lệnh trên cùng `uv run --frozen pytest -q tests/unit` và `npm run build` trên GitHub, dùng uv 0.14.0, PostgreSQL 17, Redis và Node 24. CI không chạy các bài thử Docker và trình duyệt theo mốc, không ký và không thay cho nghiệm thu.

Test DB dùng PostgreSQL server cục bộ với pg_config, initdb và pg_ctl cùng phiên bản. Chạy `uv run --frozen pytest -q tests/unit/test_db_foundation.py` bằng người dùng thường. Mỗi lần tạo cluster rỗng qua socket riêng trong thư mục tạm, không nghe TCP. Đích S00.04 là PostgreSQL 17. Để chạy toàn bộ test nền tảng dùng `uv run --frozen pytest -q tests/unit`.

### Hợp đồng cho bước tích hợp

- [OpenAPI](contracts/openapi.yaml) và [ví dụ](contracts/examples/) mô tả API dự kiến. Live chỉ kiểm tiến trình. Ready kiểm DB và revision 0007_real_charts. Trả 503 trong giới hạn 2 giây khi DB lỗi hoặc schema lệch. Redis và worker độc lập. Proxy phải bảo vệ cả /internal/status và /v1/internal/status bằng HTTPS và xác thực nội bộ, kể cả khi PostgreSQL mất kết nối. Chặn đường vào trực tiếp, bỏ header nhận dạng do client tự gắn, lọc Authorization, Cookie, URL kết nối và bí mật khỏi log.
- [Probe v1](contracts/events/worker-probe.v1.json) chỉ do bộ giám sát nội bộ phát 30 giây một lần. Worker gửi heartbeat 15 giây một lần, bỏ qua probe trùng ID hoặc quá 10 giây, chỉ ghi thời điểm thành công mới nhất và ID có TTL giới hạn. Đọc trạng thái gần nhất khi tải trang. Chưa có tín hiệu là starting, tín hiệu cũ từ 60 giây là degraded, từ 90 giây là unavailable khi broker còn quan sát được. Redis lỗi thì worker unknown. Không để thông tin cũ báo healthy.
- [Bootstrap](db/bootstrap.sql) chạy một lần bằng quản trị viên trên cluster thử mới với DB tuvi trống. Cấp bí mật riêng từng tài khoản ngoài Git. Chỉ job migration nhận MIGRATION_DATABASE_URL từ kho bí mật. Chạy `uv run --frozen alembic -c db/alembic.ini upgrade head`. Phiên bản lưu ở tuvi.alembic_version. API, worker và backup chỉ đọc bảng phiên bản, không sở hữu schema. Downgrade nền thu hồi quyền, giữ vai trò và schema do bootstrap quản lý.
- Ba Dockerfile dùng build context gốc. S00.04 bổ sung Compose cho hạ tầng và target migration. API và Worker có hướng dẫn riêng bên dưới. .env.example chỉ có địa chỉ mẫu. Không đưa cả tệp biến môi trường cho mọi dịch vụ. Xem [hướng dẫn S00.04](ops/local.md) trước khi khởi động hạ tầng.

## S00.04 · Hạ tầng local

Hạ tầng ban đầu gồm postgres, redis và migrate. Không công bố cổng host. Kiểm tra cấu hình không cần quyền daemon bằng `docker compose config -q` và `docker compose build --print migrate`. Kiểm tra migration và Redis trực tiếp bằng `uv run --frozen pytest -q tests/unit` khi có Docker Compose CLI, pg_config cùng bộ công cụ PostgreSQL server, redis-server trong PATH và tài khoản thường. Các test dùng socket Unix và dữ liệu tạm. Không tính là đã thử container.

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

Khi WORKER_ENABLED=0, API chỉ đọc tình trạng API, DB và Redis. Worker trả unknown, last_success_at bằng null và tổng thể degraded. HTTP không phát probe. HTTP nội bộ chỉ dùng cho local/test. Staging từ chối đường HTTP thường, không tin X-Forwarded-Proto từ client. Xem S00.08 để thử HTTPS trên máy local. Không đưa Basic Auth lên mạng công cộng. OpenAPI được quản lý tại contracts/openapi.yaml, không xuất trang docs công khai.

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

## S00.06 · Celery Worker và Monitor

Dùng Docker local và dữ liệu giả. Chạy từ gốc với Git SHA đầy đủ. Ví dụ dưới đây tạo project và thư mục riêng cho từng lần thử. Giữ cặp tên project và đường dẫn secret khi khởi động lại. Không chạy lại bước tạo secret trên thư mục cũ.

```sh
export COMPOSE_PROJECT_NAME="tuviqa$(python3 -c 'import uuid;print(uuid.uuid4().hex)')"
export TUVI_SECRETS_DIR="$PWD/.secrets-$COMPOSE_PROJECT_NAME"
export BUILD_SHA="$(git rev-parse HEAD)"
export APP_ENV=test WORKER_ENABLED=1
python3 ops/scripts/init-secrets.py
docker compose --env-file /dev/null -f compose.yaml --profile workers build migrate api worker
docker compose --env-file /dev/null -f compose.yaml --profile workers up -d --wait
docker compose --env-file /dev/null -f compose.yaml --profile workers ps
```

Worker và Monitor dùng chung image theo project. Chỉ worker có bước build. Cả hai chạy UID/GID 10001, chỉ nhận tệp secret Redis, chỉ nối mạng backend nội bộ và không mở cổng host. Chạy một Worker với hai tiến trình con prefork cho mỗi project. Worker dùng tối đa 1 CPU và 512 MiB, Monitor 0,75 CPU và 128 MiB. Compose thử khởi động lại tối đa 5 lần khi tiến trình thoát lỗi. Healthcheck kiểm tra tín hiệu riêng của mỗi tiến trình. Trạng thái unhealthy đơn thuần không kích hoạt restart.

Đọc trạng thái ngay bên trong API. Lệnh không đặt mật khẩu trên dòng lệnh. Nếu chỉ thấy starting, đợi một lượt phát và đọc lại.

```sh
docker compose --env-file /dev/null -f compose.yaml exec -T api python - <<'PY'
from base64 import b64encode
from pathlib import Path
from urllib.request import Request, urlopen
password = Path("/run/secrets/status_admin").read_bytes().strip()
token = b64encode(b"admin:" + password).decode()
req = Request("http://127.0.0.1:8000/v1/internal/status", headers={"Authorization": "Basic " + token})
with urlopen(req, timeout=2) as response:
    print(response.read().decode())
PY
docker compose --env-file /dev/null -f compose.yaml --profile workers stop
```

Để thử API riêng sau khi dừng cả profile, đặt `WORKER_ENABLED=0` rồi chạy `docker compose --env-file /dev/null -f compose.yaml up -d --wait api redis`. Cờ này chỉ điều khiển việc API đọc tín hiệu. Profile điều khiển việc chạy hai tiến trình.

### Diễn giải trạng thái

- Worker ghi heartbeat mỗi 15 giây. Monitor độc lập đặt lượt phát mỗi 30 giây và phát ngay khi nhận phiên mới. Chỉ task `worker.probe.v1` trên `tuvi.monitor` được dùng để đo khả năng xử lý. Không có tác vụ nghiệp vụ hay result backend.
- Payload JSON có UUID, thời gian UTC kết thúc bằng Z và TTL 10 giây. Redis TIME là đồng hồ chung. Lua so khớp phiên, loại task hết hạn, trùng ID hoặc đến muộn trong cùng thao tác ghi. TTL chống trùng 300 giây, trạng thái tự hết hạn sau 600 giây nếu không được cập nhật. Khi dừng có kiểm soát, tiến trình cha thu hồi tín hiệu của chính phiên đó. Mỗi lần đổi phiên hoặc Redis run_id cần probe mới.
- Worker giới hạn mềm 5 giây và cứng 8 giây. Không thử lại task cũ. Broker thử kết nối lại tối đa 5 lần. Nếu gửi lỗi, Monitor chờ lượt mới. Cờ published chỉ cập nhật sau khi gửi được. Chỉ consumer cập nhật last_success_at.
- API đọc thời điểm cũ hơn giữa heartbeat và lần xử lý thành công. Tín hiệu thiếu được tính từ lúc bắt đầu phiên. Khi chưa có hash, dùng thời gian API đã chạy. Đủ cả hai tín hiệu dưới 60 giây trả healthy. Thiếu tín hiệu ban đầu trả starting. Từ 60 giây trả degraded, từ 90 giây trả unavailable. Mất Redis, dữ liệu sai, khác epoch hoặc tắt đọc trả unknown với last_success_at bằng null. Khi Worker chưa healthy, trạng thái tổng thể degraded. Live và ready giữ nguyên hợp đồng S00.05.
- Nếu heartbeat vẫn mới nhưng last_success_at cũ, kiểm tra log của worker-monitor và worker cùng độ dài hàng đợi. Không ghi thủ công trạng thái thành công. Sau SIGKILL, API có thể còn thấy tín hiệu cũ trong cửa sổ phát hiện cho tới khi phiên mới được ghi nhận.

### Kiểm thử Docker

```sh
TUVI_WORKER_TEST=1 uv run --frozen pytest -qs tests/integration/test_probe_delivery.py tests/integration/test_worker_docker.py
```

Các ca dùng project ngẫu nhiên riêng. Khi dừng, bộ thử S00.06 trả lại mạng nội bộ trống của project để tránh cạn dải địa chỉ Docker. Volume và thư mục secret được giữ nguyên. Ca đo timeout chèn độ trễ trong tiến trình thử nghiệm. Ca định tuyến sai tạo một lỗi thoát có kiểm soát để kiểm tra chính sách restart, tạm cho Worker nghe một queue riêng rồi khôi phục cấu hình chuẩn. Bài kiểm tra vòng đời dùng image nguyên bản, đo chu kỳ thật, dừng Monitor qua mốc 60/90 giây, khởi động lại, ngắt Redis và gửi SIGKILL cho Worker. Không dùng các lệnh này trên hệ thống thật.

## S00.07 · Trang trạng thái nội bộ

Ứng dụng Next.js dùng App Router và giao diện tiếng Việt. Mở trực tiếp `/internal/status` để đăng nhập nội bộ. Trang chủ `/` dành cho người xem mẫu. Dữ liệu trạng thái lấy từ API qua cùng origin. Dùng tài khoản và mật khẩu thử của đúng project. Không dùng mật khẩu cá nhân.

### Chạy bản local có đủ dịch vụ

Cần Docker Compose v2 trên máy local, Git và Python. Lệnh dưới tạo một project thử mới và đặt secret trong thư mục riêng đã được Git bỏ qua. Khi bật lại, dùng đúng tên project, đường dẫn secret và bản dựng trước đó, bỏ qua lệnh tạo secret.

```sh
export COMPOSE_PROJECT_NAME="tuviqa$(python3 -c 'import uuid;print(uuid.uuid4().hex)')"
export TUVI_SECRETS_DIR="$PWD/.secrets-$COMPOSE_PROJECT_NAME"
export BUILD_SHA="$(git rev-parse HEAD)"
export APP_ENV=test WORKER_ENABLED=1
python3 ops/scripts/init-secrets.py
tuvi_web_compose() {
  docker compose --env-file /dev/null -f compose.yaml -f compose.web.yaml --profile workers "$@"
}
tuvi_web_compose build migrate api worker web
tuvi_web_compose up -d --wait api web worker worker-monitor
printf 'http://%s/internal/status\n' "$(tuvi_web_compose port web 3000)"
```

- Mở địa chỉ vừa in bằng trình duyệt trên máy này. Dùng tài khoản `admin` và mật khẩu trong tệp `status_admin` tại thư mục secret vừa tạo. Mở tệp bằng trình quản lý bí mật hoặc trình soạn thảo local. Không đưa giá trị vào dòng lệnh, ảnh hay báo cáo. Tài khoản `viewer` dùng tệp `status_viewer` để thử lỗi 403.
- Sau đăng nhập, xem thời điểm kiểm tra theo giờ Việt Nam, môi trường, phiên bản Git do API báo, lược đồ PostgreSQL, Redis và lần xử lý thành công gần nhất của Worker. Khi trang đang hiển thị, Web đọc lại báo cáo sau 30 giây và khi quay lại tab. Nút **Làm mới** cho phép kiểm tra ngay. Khi lỗi kết nối, tự cập nhật tạm dừng đến khi thử lại. Hộp thoại **Chi tiết bản dựng** hiển thị toàn bộ SHA, đóng bằng Escape. Khi mất kết nối, thử lại sau khi dịch vụ đã phục hồi.
- Kết thúc bằng **Đăng xuất** và `tuvi_web_compose stop`. Các volume và secret vẫn được giữ. Để quay lại cấu hình không có Web, dừng Web rồi dùng Compose gốc như S00.06. Việc này không thay thế diễn tập rollback image theo D01.

### Giới hạn truy cập

`compose.web.yaml` chỉ mở cổng động trên 127.0.0.1. Web chạy bằng user node, không nhận Docker Secrets. Hai mạng tách cổng trình duyệt và các dịch vụ nội bộ. Không mở cổng host cho API, PostgreSQL, Redis hoặc Worker.

Web chỉ chuyển tiếp GET đến ba đường dẫn cố định của FastAPI. Chỉ đường dẫn trạng thái nhận Basic Auth. FastAPI quyết định quyền ở từng lần đọc. Không chuyển tiếp cookie, tham số URL hay header nhận dạng của client. Thông tin xác thực chỉ giữ trong bộ nhớ của trang. Đăng xuất, tải lại, rời trang hoặc bị từ chối quyền sẽ xóa phiên giao diện. Không dùng Web Storage. Phản hồi trạng thái có no-store và mã yêu cầu.

Lỗi HTTP 401 và 403 trở về đăng nhập. Gateway cục bộ trả 502 khi trạng thái không đọc được, 504 khi hết thời gian. Readiness dùng ngân sách 1.850 ms ở gateway, lỗi phụ thuộc trả 503 cùng Retry-After 5. Healthcheck của container Web chỉ kiểm tra giao diện có thể phục vụ trang đăng nhập. Không dùng nó thay thế readiness của API.

Đây là HTTP trên loopback cho local/test. Dùng cấu hình S00.08 riêng cho HTTPS. Chưa mở staging. Không chuyển tiếp cổng này ra mạng ngoài. D02 chỉ áp dụng cho bản thử. Trang trạng thái dùng phông dự phòng của hệ thống.

### Kiểm tra Web

```sh
npm ci --engine-strict --strict-peer-deps --ignore-scripts --no-audit --no-fund
npm run lint
npm run typecheck
npm test
NEXT_TELEMETRY_DISABLED=1 npm run build
```

`npm run dev` chỉ dùng để phát triển giao diện. Gateway gọi tên dịch vụ `api` trong Docker. Dùng cấu hình Compose ở trên để kiểm tra toàn tuyến.

Bài thử dưới cần Python đã sync bằng uv, Docker local, Chromium và Playwright Node có sẵn trong môi trường kiểm thử. Đặt NODE_PATH đến thư mục node_modules của runner nếu cần và CHROMIUM đến tệp thực thi trình duyệt nếu khác /usr/bin/chromium. Không cài Playwright vào image ứng dụng.

```sh
TUVI_WEB_TEST=1 .venv/bin/pytest -qs tests/integration/test_web_docker.py::test_web_lifecycle
```

Bài thử tự tạo project, không dùng dữ liệu thật. Ảnh của mỗi lượt nằm ngoài Git tại docs/tuvi/evidence/S00/web-&lt;SHA ngắn&gt;-&lt;mã lượt&gt;/. Sau khi dừng, bộ thử kiểm tra hai mạng riêng đã được giải phóng và giữ lại các volume.

## S00.08 · HTTPS và phục hồi trên máy thử

Xem [hướng dẫn vận hành](ops/local.md#s0008--https-nội-bộ-và-diễn-tập-phục-hồi). Ghép ba tệp Compose theo đúng thứ tự để chỉ mở Nginx trên loopback. Trang và API yêu cầu chứng thư máy khách. FastAPI còn kiểm tra tài khoản quản trị khi đọc trạng thái. D01 đã duyệt cho local/test, chỉ dùng dữ liệu tổng hợp.

Chạy từ checkout sạch đã đồng bộ uv, với Docker local, OpenSSL, Chromium và Playwright Node như S00.07. Bài thử HTTPS cần Playwright hỗ trợ clientCertificates. Đã thử với Playwright 1.62.1. Đặt NODE_PATH nếu runner cung cấp module ngoài dự án.

```sh
docker compose --env-file /dev/null -f compose.yaml -f compose.web.yaml -f compose.edge.yaml --profile workers config -q
.venv/bin/python tools/ci.py
TUVI_S00_TEST=1 .venv/bin/python tools/ci.py S00 --issuer local-qa --run "local-$(date +%s)"
```

Hai ca bắt buộc chạy vòng đời HTTPS trên Chromium và thử giao probe Celery. Bài thử tạo các project riêng, dừng container, giữ volume và thư mục bí mật, kiểm tra mạng thử đã được trả lại. Ảnh lưu trong docs/tuvi/evidence/S00. stdout của lệnh cuối chỉ chứa biên nhận JSON khi đạt, log kiểm thử đi tới stderr. Kết quả local chưa có chữ ký CI. Giữ riêng với ci.json và review.json của quy trình nghiệm thu.

## S01 · Trang chủ, lá số mẫu và thông tin

Dùng project local riêng như S00.07 hoặc S00.08. Build lại migrate, API và Web cùng phiên bản, chạy migration đến `0007_real_charts` và kiểm tra `/health/ready` trước khi mở trang chủ. HTTPS local vẫn cần chứng thư client. Các đường dẫn nội dung không yêu cầu tài khoản nội bộ.

| Đường dẫn | Nội dung |
|---|---|
| `/` | Giới thiệu, mở mẫu miễn phí, liên kết hướng dẫn, hỗ trợ và chính sách |
| `/mau` | Đọc `GET /v1/examples/default`, hiển thị 12 cung dạng danh sách hoặc lưới |
| `/thong-tin/{slug}` | Đọc `GET /v1/pages/{slug}`, hiển thị tiêu đề, phiên bản và văn bản |

Chưa có dữ liệu công bố khi cài mới. API trả 404 cho bản nháp hoặc nội dung đã rút, 503 khi nguồn dữ liệu lỗi. Giao diện cho phép thử lại. Hướng dẫn đã công bố vẫn truy cập riêng khi chưa có mẫu. Chỉ dùng dữ liệu tổng hợp để thử. [D02](docs/tuvi/decisions.md) đã duyệt thủ công nhận diện và mẫu tổng hợp cho bản thử tại `c183442` ngày 29/12/2026. Phạm vi này chưa bao gồm công bố mẫu. Chính sách cần chủ sản phẩm duyệt trước khi công bố.

Mỗi bản nội dung mới có khóa `(slug, version)` riêng trong `tuvi.content_versions`. Payload chỉ chứa `palaces` cho mẫu hoặc `title` và `body` cho trang. Sau khi được duyệt, người quản lý dữ liệu ghi thêm quyết định `publish` với phiên bản và người duyệt vào `tuvi.content_reviews`. Mỗi slug lấy quyết định có ID lớn nhất. Để quay lại, ghi thêm `publish` cho bản cũ đã duyệt rồi kiểm tra phiên bản qua API và trang. Ghi `withdraw` để ẩn toàn bộ slug. Không sửa lịch sử. Migration từ chối hạ revision nếu còn dữ liệu. Tài khoản API chỉ đọc nội dung qua view `tuvi.published_content`.

Chạy từ checkout sạch với các công cụ của S00.08.

```sh
TUVI_S01_TEST=1 .venv/bin/python tools/ci.py S01 --issuer local-qa --run "local-$(date +%s)"
```

Bài thử dùng project Docker cách ly, tạo bản nháp tổng hợp, kiểm tra công bố, quay lại bản cũ, rút mẫu và thử lại sau khi PostgreSQL phục hồi. Ảnh lưu trong docs/tuvi/evidence/S01. Biểu mẫu giữ nháp, trình vẽ lá số thật và lưu phiên bản chính sách vào đơn hàng phụ thuộc lần lượt vào S02, S03 và S09.

## S02 · Đối chiếu ngày sinh

D01 và D02 được duyệt thủ công theo [sổ quyết định](docs/tuvi/decisions.md). D03 đang chờ. Dùng project local/test riêng với mTLS theo S00.08 và mở trang chủ qua HTTPS. Chỉ nhập dữ liệu giả. [Miền đã đối chiếu](docs/tuvi/calendar-s02.md) gồm hai năm âm 2000 và 2023. Giờ Việt Nam 23:00–00:59 bị chặn. Khi chưa biết giờ, chọn “Chưa biết” để chỉ đổi ngày. Tạo lá số thật và thanh toán đều chưa mở.

Cơ sở dữ liệu mới được bootstrap với pgcrypto. Với DB thử đã có bootstrap S02, quản trị viên kiểm tra sao lưu và cấp riêng quyền EXECUTE cho tuvi_migrator trên hàm tuvi_crypto.pgp_sym_decrypt(bytea,text) như dòng cuối db/crypto.sql trước khi chạy migration S03. Không chạy lại toàn bộ bootstrap trên DB đó. Với volume cũ, ưu tiên tạo project thử mới. Nếu cần giữ DB thử cũ, quản trị viên phải sao lưu, kiểm tra chưa có schema tuvi_crypto hoặc extension pgcrypto, chạy db/crypto.sql một lần bằng psql với ON_ERROR_STOP=1 rồi áp dụng hai lệnh ALTER ROLE tuvi_api trong db/bootstrap.sql để tắt ghi tham số. Khi có xung đột, dừng và kiểm tra quyền. Khởi động lại API với kết nối mới sau migration. Kiểm tra revision 0007_real_charts, readiness và quyền. Không hạ migration khi còn nháp hoặc dấu hết hạn.

POST /v1/charts/preview và /delete bên dưới đường dẫn đó nhận JSON cùng X-Tuvi-Preview bằng 1. Xem [hợp đồng](contracts/openapi.yaml). Trình duyệt giữ nội dung trong bộ nhớ trang. Cookie tuvi_guest chỉ dành cho `/v1/charts` và các đường dẫn con, Secure, HttpOnly, SameSite Strict, tối đa 48 giờ sau lần cấp gần nhất. Khóa phiên dùng để mã hóa riêng dữ liệu đối chiếu, biệt danh và bối cảnh. DB giữ mã băm phiên. Nháp hết hiệu lực sau 24 giờ. API chạy dọn mỗi phút khi hoạt động, giữ UUID, mã băm phiên và hạn dùng thêm tối đa 24 giờ để báo 410. Nếu API dừng, việc dọn bị hoãn. Sửa hoặc xóa trên trang gửi yêu cầu xóa nháp. Đóng trang hoặc mất phản hồi có thể để lại nháp đến lần dọn sau. Không đưa cookie, nội dung nhập hay bản sao DB vào bằng chứng.

Chạy trên cây sạch với Docker, Chromium và Playwright theo S01.

```sh
TUVI_S02_TEST=1 .venv/bin/python tools/ci.py S02 --issuer local-qa --run "local-$(date +%s)"
```

Bài thử kiểm tra phiên khách, ngày sai, tháng nhuận, gửi trùng, sửa khi đang gửi, xóa, hết hạn và phục hồi sau mất kết nối PostgreSQL. Ảnh và log local trong docs/tuvi/evidence/S02 không thay thế hồ sơ nghiệm thu.

## S03 · Đọc 12 cung trên mẫu tổng hợp

Dùng project Docker thử mới, HTTPS và chứng thư khách như S00.08. Đặt `CHART_ENABLED=1` trong môi trường chạy Compose trước khi khởi tạo API. Chạy migration đến `0007_real_charts`. Khi đối chiếu thành công, API thu hồi cookie S02 ở đường dẫn cũ để tránh xung đột lúc xóa nháp.

1. Mở trang chủ, chọn **Điền ví dụ** rồi **Đối chiếu ngày sinh**. Chỉ [đầu vào mẫu](contracts/examples/preview-solar.json) theo dương lịch, giờ chính xác, giới tính và năm xem đã định mới mở trình đọc. Biệt danh và bối cảnh không tham gia tính.
2. Kiểm tra bản xác nhận và cảnh báo. Chọn **Mở lá số mẫu** để tạo và đọc bản chụp. Chọn từng cung bằng chuột hoặc bàn phím, đối chiếu tam hợp, xung chiếu, sao gốc và lưu tinh. Có thể đổi giữa danh sách và lưới, ẩn đường nối và phóng to.
3. Sửa thông tin để thu hồi bản nháp và bản chụp liên quan. Khi lỗi kết nối, thử lại cùng yêu cầu. Khi quy tắc thay đổi, đối chiếu lại trước khi xác nhận.

API mặc định tắt tạo mẫu. Đặt lại `CHART_ENABLED=0` và tạo lại container API để ngừng tạo mới. Bản đã tạo chỉ đọc được trong cùng phiên khách khi nháp còn hiệu lực. GET đọc bản chụp mã hóa, không chạy lại engine. Không ghi cookie, khóa chống trùng, UUID hay dữ liệu cá nhân vào nhật ký. Không hạ migration nếu còn bản chụp.

| Dữ liệu | Mục đích và giới hạn |
|---|---|
| UUID nháp, bản chụp, phiên đã băm và khóa chống trùng | Ràng buộc quyền theo phiên. Mỗi nháp tối đa một bản chụp. Dọn cùng nháp trong chu kỳ S02 |
| Phiên bản lịch, phiên bản mẫu và dữ kiện mã hóa | Đọc nguyên bản trong thời hạn nháp 24 giờ. Xóa theo nháp. Không sao chép biệt danh hay bối cảnh |
| Nội dung trên trình duyệt | Chỉ giữ trong bộ nhớ trang. Không lưu hồ sơ, tạo đường dẫn chia sẻ hoặc xuất ảnh |

`fixture-s03-v1` chỉ minh họa cấu trúc dữ kiện, chưa có trường phái hay ngày hiệu lực cho quy tắc thật. Trình đọc chỉ chấp nhận dữ kiện đúng với [mẫu hợp đồng](contracts/examples/chart.json), ngoại trừ UUID do API cấp. Các vị trí sao trên mẫu không có giá trị đối chứng chuyên môn. Không dùng mẫu để điền đáp án [QA-01](tests/README.md). Cần chuyên gia duyệt D03, D04 và 200 ca độc lập trước khi mở tính năng thật. Khi nguồn mâu thuẫn, dừng và chuyển trường sai lệch kèm phiên bản cho chuyên gia.

Chạy từ checkout sạch với công cụ S00.08. Bài thử tự bật cờ trên project cách ly, kiểm tra gửi đồng thời, phân quyền, mất PostgreSQL, phục hồi và giao diện qua Chromium. Kết quả local trong `docs/tuvi/evidence/S03` chưa có chữ ký nghiệm thu.

```sh
TUVI_S03_TEST=1 .venv/bin/python tools/ci.py S03 --issuer local-qa --run "local-$(date +%s)"
```

## S04 · Đổi năm và xuất lá số mẫu

Mở lá số tổng hợp như S03 trong project local/test riêng. Chọn năm 2026, 2027 hoặc 2028. Đại vận, tiểu hạn và lưu tinh có công tắc riêng. API đọc lại quyền phiên và hạn nháp khi tải mỗi năm. Ba lớp theo năm là dữ kiện minh họa phiên bản `fixture-s04-v1`, chờ D03/D04 để ứng dụng quy tắc chuyên môn.

Mở **Xem trước bản xuất** để tải PNG màu hoặc đơn sắc, hoặc sao chép bản chữ. Bản xem trước mặc định ẩn biệt danh, ngày giờ sinh và tuổi. Dữ kiện vẫn có thể giúp người xem suy ra thông tin sinh. Trình duyệt tự tạo ảnh và đặt tên tệp cố định `tu-vi-la-so-mau.png`. Khi bị từ chối clipboard, chọn và sao chép bản chữ trên trang.

| Công tắc | Áp dụng |
|---|---|
| `CHART_PERIODS_ENABLED=0` | Tắt API lớp vận khi tạo lại container API |
| `NEXT_PUBLIC_CHART_PERIODS_ENABLED=0` | Ẩn điều khiển lớp vận khi build lại web |
| `NEXT_PUBLIC_CHART_EXPORT_ENABLED=0` | Ẩn xem trước và xuất khi build lại web |

Các công tắc mặc định bật cho mẫu. Tắt lớp vận ở API và web để quay về trình đọc lá số gốc. Tắt xuất độc lập khi cần.

Chạy từ checkout sạch với công cụ S00.08. Bài thử dùng Docker mTLS, Chromium, Playwright và dữ liệu tổng hợp. Ảnh và log local nằm ngoài Git.

```sh
TUVI_S04_TEST=1 .venv/bin/python tools/ci.py S04 --issuer local-qa --run "local-$(date +%s)"
```

## S05 · Tài khoản thử và hồ sơ đã lưu

Chỉ dùng project local/test riêng với mTLS như S00.08 và dữ liệu tổng hợp. Ghép thêm `compose.accounts.yaml` để bật API tài khoản, trang `/ho-so` và việc dọn hồ sơ ở worker. Chạy `ops/scripts/init-secrets.py --add-s05` để tạo `profile_key`, rồi chạy migration đến `0007_real_charts`. Khi tắt công tắc, API trả 404 cho mọi đường dẫn tài khoản và web không có trang `/ho-so`.

Email chỉ nhận địa chỉ `@example.test`. Mã xác minh và mã khôi phục nằm ở bảng `tuvi.account_test_mail` để QA đọc trực tiếp, không gửi thư và không trả qua HTTP. Phiên dùng cookie `tuvi_session` HttpOnly, Secure, SameSite Strict tại `/v1`. Người dùng chọn riêng ba quyền sử dụng dữ liệu, lưu bản đối chiếu thành hồ sơ, tìm, đổi tên, xuất JSON và xóa. Xóa chặn đọc ngay, worker dọn dữ liệu sau. Hồ sơ được mã hóa bằng `profile_key`.

`tuvi_backup` đọc được các bảng tài khoản và hồ sơ để `pg_dump` chạy được. Vai trò này không đọc được `tuvi.account_test_mail`, nên lệnh sao lưu phải có `--exclude-table=tuvi.account_test_mail`. Bản sao lưu vì vậy chứa hồ sơ đã mã hóa. Thời hạn giữ bản sao lưu so với yêu cầu xóa hồ sơ chờ chủ dự án quyết định trước khi dùng dữ liệu thật.

Chạy từ checkout sạch với công cụ S00.08.

```sh
TUVI_S05_TEST=1 .venv/bin/python tools/ci.py S05 --issuer local-qa --run "local-$(date +%s)"
```

Bài thử đăng ký, xác minh, đăng nhập, lưu, xuất và xóa hồ sơ qua API, rồi mở `/ho-so` trên Chromium để đăng nhập bằng bàn phím, đổi một quyền và đăng xuất. Trình điều khiển trình duyệt báo lỗi khi nhận một pha chưa có bước kiểm.

## E01 · Lịch âm và bộ lập lá số thật, bản phát triển

Chủ dự án yêu cầu không chặn trong giai đoạn phát triển: lá số phải hiện sớm và đủ để dễ thấy lỗi. Xem [sổ quyết định](docs/tuvi/decisions.md). Lá số mang `status: "unverified"` cho tới khi D03, D04 và QA-01 xong.

| Phần | Tệp | Nội dung |
|---|---|---|
| Lịch | `src/domain/lunar.py`, `src/domain/calendar.py` | Âm dương lịch Việt Nam 31/01/1900–31/12/2100, Can Chi năm, tháng, ngày, giờ. Xem [calendar.md](docs/tuvi/calendar.md) |
| Bảng luật | `src/domain/tuvi_rules.py` | Dữ liệu thuần, phiên bản `tamhop-vn-0.1-dev`, lựa chọn có tên `tu_hoa` và `hoa_linh` |
| Bộ lập | `src/domain/tuvi_engine.py` | Mệnh, Thân, Cục, 14 chính tinh, 55 phụ tinh, vòng Thái Tuế, Bác Sĩ, Tràng Sinh, Tuần, Triệt, tứ hóa năm sinh, phi hóa 12 cung, Lai Nhân, đại vận; lớp năm xem gồm tiểu hạn, 9 lưu tinh và lưu tứ hóa |
| Bản chụp | `src/domain/chart.py` | Ghép dữ kiện với khối `birth`, kiểm cấu trúc khi đọc. Không tính lại lá số đã lưu |

Thay đổi so với giai đoạn lá số mẫu:

- `POST /v1/charts/preview` nhận mọi ngày dương hoặc âm trong miền, cả giờ Tý. `can_create` bằng true khi biết giờ sinh. Năm xem phải từ năm sinh âm lịch đến hết 120 tuổi.
- `GET /v1/charts/{id}` trả dữ kiện thật theo [hợp đồng](contracts/openapi.yaml). `GET /v1/charts/{id}/periods?year=` nhận mọi năm trong đời lá số, ngoài khoảng đó trả 422 `YEAR_OUT_OF_RANGE`.
- Công tắc đổi tên thành `CHART_ENABLED`, mặc định bật. Đặt `0` để ngừng tạo lá số mới; lá số đã có vẫn đọc được.
- Migration `0007_real_charts` cho `tuvi.save_chart` nhận bản chụp có `is_example` bằng false.
- Lá số đã lưu giữ nguyên bộ luật lúc lập. Mọi thay đổi kết quả của bộ lập phải đi kèm `RULES_VERSION` mới; `test_rules_version_changes_with_the_output` trượt nếu quên.

Kiểm thử miền, không cần Docker:

```sh
uv run --frozen pytest -q tests/unit/test_lunar.py tests/unit/test_calendar.py \
  tests/unit/test_tuvi_engine.py tests/unit/test_chart.py tests/unit/test_periods.py
```

Đáp án trong các tệp này lấy từ lịch công bố và lá số tính tay theo quy tắc, không lấy từ đầu ra của bộ lập. Bản thử công khai dựng theo [ops/public-test.md](ops/public-test.md).

Các pha trình duyệt của S02–S04 trong `tests/integration` đã chuyển sang lá số thật: so mọi sao của phản hồi với màn hình, giờ Tý muộn, tứ trụ, phi hóa, lưu tinh và phần bị ẩn trong bản xuất.

Chưa làm: duyệt bảng luật với chuyên gia bằng sách Tam Hợp Việt Nam in, độ sáng cho phụ tinh ngoài sáu sát tinh, và lựa chọn có tên cho hai điểm trường phái còn mở trong [sổ quyết định](docs/tuvi/decisions.md).
