# Tử Vi AI

Mã đã có từ S00 đến S10. Tài khoản, AI, cửa hàng và báo cáo mới chạy ở Development, production để tắt. Việc tiếp theo nằm ở [docs/tuvi/roadmap.md](docs/tuvi/roadmap.md).

Từ ngày 30/12/2026, lịch và lá số được tính thật cho mọi ngày sinh 1900–2100 ở dạng bản phát triển chưa đối chứng. Mục [E01](#e01--lịch-âm-và-bộ-lập-lá-số-thật-bản-phát-triển) mô tả hành vi hiện hành. Các mục S02–S04 bên dưới ghi lại giai đoạn lá số mẫu và chỉ còn đúng ở phần không bị E01 thay.

Dùng hướng dẫn tại gốc thay cho các lệnh cài từ bộ kit gốc. Xem AGENTS.md, ops/local.md và docs/tuvi/handoff.md. Kế hoạch 21 mốc nằm trong docs/tuvi/plan.json. Trường qa là danh sách mã QA và NF. P0 chia thành S00–04, S05–08 và S09–10. P1 và P2 giữ nguyên.

## Tiền kiểm

Dùng Python 3.11+ và Git. Trong môi trường ảo cài bằng `python -m pip install -r ops/requirements.txt`. Chạy từ gốc.

```sh
python3 tools/ci.py
python3 tools/tuvi_gate.py status
```

Workflow Preflight chạy hai lệnh này trên mỗi lần đẩy. Workflow CI chạy thêm lint, kiểu, unit và build.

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

Chủ dự án bỏ biên nhận mốc, hồ sơ `review.json` và chữ ký SSH ngày 30/12/2026. Yêu cầu còn lại: mọi kiểm thử phải đạt đủ. Một mốc được coi là đạt khi cả bốn điều sau đúng trên cùng một commit.

1. CI trên GitHub xanh: ruff, định dạng, mypy, toàn bộ `tests/unit`, tiền kiểm, và lint, kiểu, test, build của web.
2. Bộ thử tích hợp trong Docker của mốc đó và của mọi mốc trước đạt, không bỏ qua ca nào:

   ```sh
   .venv/bin/python tools/ci.py all          # mọi mốc đã có bộ thử
   .venv/bin/python tools/ci.py S03 S04      # hoặc từng mốc
   ```

   Lệnh tự bật `TUVI_Sxx_TEST=1` cho mốc được nêu tên. Mã thoát 0 chỉ khi mọi ca đạt. stdout in một dòng cho mỗi mốc và một dòng tổng kết có mã commit; nếu cây làm việc còn thay đổi chưa commit, dòng tổng kết và tên thư mục bằng chứng ghi rõ điều đó. Log kiểm thử đi tới stderr.
3. Số ca, mã thoát, lỗi và phần chưa chạy được ghi vào [sổ bàn giao](docs/tuvi/handoff.md).
4. Chủ dự án chấp thuận. Quyết định ghi tại [decisions.md](docs/tuvi/decisions.md).

Ảnh chụp và log của bộ thử nằm trong `docs/tuvi/evidence/Sxx`, bị loại khỏi Git. `python3 tools/tuvi_gate.py status` liệt kê mốc nào đã có bộ thử. Hàm `quality.benchmark` vẫn giữ tiêu chí của bộ mẫu đối chứng QA-01 và QA-03 theo [tests/README.md](tests/README.md). Phần kiến thức tử vi và lịch chưa được kiểm chứng ghi tại [knowledge-register.md](docs/tuvi/knowledge-register.md).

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

- [OpenAPI](contracts/openapi.yaml) và [ví dụ](contracts/examples/) mô tả API dự kiến. Live chỉ kiểm tiến trình. Ready kiểm DB và revision 0021_real_addresses. Trả 503 trong giới hạn 2 giây khi DB lỗi hoặc schema lệch. Redis và worker độc lập. Proxy phải bảo vệ cả /internal/status và /v1/internal/status bằng HTTPS và xác thực nội bộ, kể cả khi PostgreSQL mất kết nối. Chặn đường vào trực tiếp, bỏ header nhận dạng do client tự gắn, lọc Authorization, Cookie, URL kết nối và bí mật khỏi log.
- [Probe v1](contracts/events/worker-probe.v1.json) chỉ do bộ giám sát nội bộ phát 30 giây một lần. Worker gửi heartbeat 15 giây một lần, bỏ qua probe trùng ID hoặc quá 10 giây, chỉ ghi thời điểm thành công mới nhất và ID có TTL giới hạn. Đọc trạng thái gần nhất khi tải trang. Chưa có tín hiệu là starting, tín hiệu cũ từ 60 giây là degraded, từ 90 giây là unavailable khi broker còn quan sát được. Redis lỗi thì worker unknown. Không để thông tin cũ báo healthy.
- [Bootstrap](db/bootstrap.sql) chạy một lần bằng quản trị viên trên cluster thử mới với DB tuvi trống. Cấp bí mật riêng từng tài khoản ngoài Git. Chỉ job migration nhận MIGRATION_DATABASE_URL từ kho bí mật. Chạy `uv run --frozen alembic -c db/alembic.ini upgrade head`. Phiên bản lưu ở tuvi.alembic_version. API, worker và backup chỉ đọc bảng phiên bản, không sở hữu schema. Downgrade nền thu hồi quyền, giữ vai trò và schema do bootstrap quản lý.
- Ba Dockerfile dùng build context gốc. S00.04 bổ sung Compose cho hạ tầng và target migration. API và Worker có hướng dẫn riêng bên dưới. .env.example chỉ có địa chỉ mẫu. Không đưa cả tệp biến môi trường cho mọi dịch vụ. Xem [hướng dẫn S00.04](ops/local.md) trước khi khởi động hạ tầng.

## S00.04 · Hạ tầng local

Hạ tầng ban đầu gồm postgres, redis và migrate. Không công bố cổng host. Kiểm tra cấu hình không cần quyền daemon bằng `docker compose config -q` và `docker compose build --print migrate`. Kiểm tra migration và Redis trực tiếp bằng `uv run --frozen pytest -q tests/unit` khi có Docker Compose CLI, pg_config cùng bộ công cụ PostgreSQL server, redis-server trong PATH và tài khoản thường. Các test dùng socket Unix và dữ liệu tạm. Không tính là đã thử container.

Khi có quyền Docker local, chạy `bash ops/scripts/smoke-compose.sh --run` để thử một project mới ngẫu nhiên. Lượt đạt tự xóa project và tệp bí mật của nó, lượt hỏng giữ lại. Chi tiết về khởi động, bảo toàn dữ liệu và xử lý lỗi trong [ops/local.md](ops/local.md).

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

Khi WORKER_ENABLED=0, API chỉ đọc tình trạng API, DB và Redis. Worker trả unknown, last_success_at bằng null và tổng thể degraded. HTTP không phát probe. HTTP nội bộ chỉ dùng cho local/test. Production từ chối đường HTTP thường, không tin X-Forwarded-Proto từ client. Xem S00.08 để thử HTTPS trên máy local. Không đưa Basic Auth lên mạng công cộng. OpenAPI được quản lý tại contracts/openapi.yaml, không xuất trang docs công khai.

Pool mặc định 5 kết nối giữ lại và tối đa 5 kết nối bổ sung. DB_POOL_SIZE, DB_MAX_OVERFLOW và HEALTH_TIMEOUT_SECONDS có thể chỉnh qua Compose. Thời hạn mặc định 1,7 giây, service giới hạn tối đa 1,8 giây để có dư thời gian trả HTTP. Log request dạng JSON chỉ ghi tên route, method đã lọc, mã HTTP, thời lượng, mã phiên bản, môi trường, thời gian và request ID. Dùng UUID hợp lệ của client hoặc sinh mới. Mọi phản hồi ứng dụng có Cache-Control no-store.

### Kiểm thử

Chạy từ gốc với môi trường uv đã sync. Dùng bộ công cụ PostgreSQL server, Redis và Docker Compose CLI như S00.04.

```sh
uv run --frozen pytest -q tests/unit
uv run --frozen ruff check apps src db tests/unit tests/integration ops/scripts
uv run --frozen mypy
TUVI_DOCKER_TEST=1 uv run --frozen pytest -qs tests/integration/test_api_docker.py
```

Test Docker cần quyền daemon local, sử dụng project ngẫu nhiên mới, xác minh không dùng chung volume, chạy cả khi Redis chưa có, thử sai revision, khóa bảng, mất từng dịch vụ và restart. Kiểm tra log cùng mã yêu cầu. Lượt đạt thì tự xóa đúng project của nó, gồm container, mạng, volume, ảnh và thư mục bí mật. Lượt hỏng hoặc chạy với `TUVI_KEEP=1` thì giữ lại tất cả và in tên project để điều tra. Không chạy trên môi trường thật. Chưa phải hồ sơ đóng S00.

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

Các ca dùng project ngẫu nhiên riêng. Lượt đạt thì tự xóa đúng project của nó, gồm container, mạng, volume, ảnh và thư mục bí mật. Lượt hỏng hoặc chạy với `TUVI_KEEP=1` thì giữ lại tất cả và in tên project để điều tra. Ca đo timeout chèn độ trễ trong tiến trình thử nghiệm. Ca định tuyến sai tạo một lỗi thoát có kiểm soát để kiểm tra chính sách restart, tạm cho Worker nghe một queue riêng rồi khôi phục cấu hình chuẩn. Bài kiểm tra vòng đời dùng image nguyên bản, đo chu kỳ thật, dừng Monitor qua mốc 60/90 giây, khởi động lại, ngắt Redis và gửi SIGKILL cho Worker. Không dùng các lệnh này trên hệ thống thật.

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

Đây là HTTP trên loopback cho local/test. Dùng cấu hình S00.08 riêng cho HTTPS. Production có hướng dẫn riêng ở [ops/production.md](ops/production.md). Không chuyển tiếp cổng này ra mạng ngoài. D02 chỉ áp dụng cho bản thử. Trang trạng thái dùng phông dự phòng của hệ thống.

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

Bài thử tự tạo project, không dùng dữ liệu thật. Ảnh của mỗi lượt nằm ngoài Git tại docs/tuvi/evidence/S00/web-&lt;SHA ngắn&gt;-&lt;mã lượt&gt;/. Lượt đạt tự xóa project của nó, lượt hỏng giữ lại để điều tra.

## S00.08 · HTTPS và phục hồi trên máy thử

Xem [hướng dẫn vận hành](ops/local.md#s0008--https-nội-bộ-và-diễn-tập-phục-hồi). Ghép ba tệp Compose theo đúng thứ tự để chỉ mở Nginx trên loopback. Trang và API yêu cầu chứng thư máy khách. FastAPI còn kiểm tra tài khoản quản trị khi đọc trạng thái. D01 đã duyệt cho local/test, chỉ dùng dữ liệu tổng hợp.

Chạy từ checkout sạch đã đồng bộ uv, với Docker local, OpenSSL, Chromium và Playwright Node như S00.07. Bài thử HTTPS cần Playwright hỗ trợ clientCertificates. Đã thử với Playwright 1.62.1. Đặt NODE_PATH nếu runner cung cấp module ngoài dự án.

```sh
docker compose --env-file /dev/null -f compose.yaml -f compose.web.yaml -f compose.edge.yaml --profile workers config -q
.venv/bin/python tools/ci.py
.venv/bin/python tools/ci.py S00
```

Hai ca bắt buộc chạy vòng đời HTTPS trên Chromium và thử giao probe Celery. Bài thử tạo các project riêng, rồi tự xóa khi đạt và giữ lại khi hỏng. Ảnh lưu trong docs/tuvi/evidence/S00. stdout của lệnh cuối chỉ chứa dòng tóm tắt từng mốc, log kiểm thử đi tới stderr.

## S01 · Trang chủ, lá số mẫu và thông tin

Dùng project local riêng như S00.07 hoặc S00.08. Build lại migrate, API và Web cùng phiên bản, chạy migration đến `0021_real_addresses` và kiểm tra `/health/ready` trước khi mở trang chủ. HTTPS local vẫn cần chứng thư client. Các đường dẫn nội dung không yêu cầu tài khoản nội bộ.

| Đường dẫn | Nội dung |
|---|---|
| `/` | Giới thiệu, mở mẫu miễn phí, liên kết hướng dẫn, hỗ trợ và chính sách |
| `/mau` | Đọc `GET /v1/examples/default`, hiển thị 12 cung dạng danh sách hoặc lưới |
| `/thong-tin/{slug}` | Đọc `GET /v1/pages/{slug}`, hiển thị tiêu đề, phiên bản và văn bản |

Chưa có dữ liệu công bố khi cài mới. API trả 404 cho bản nháp hoặc nội dung đã rút, 503 khi nguồn dữ liệu lỗi. Giao diện cho phép thử lại. Hướng dẫn đã công bố vẫn truy cập riêng khi chưa có mẫu. Chỉ dùng dữ liệu tổng hợp để thử. [D02](docs/tuvi/decisions.md) đã duyệt thủ công nhận diện và mẫu tổng hợp cho bản thử tại `c183442` ngày 29/12/2026. Phạm vi này chưa bao gồm công bố mẫu. Chính sách cần chủ sản phẩm duyệt trước khi công bố.

Mỗi bản nội dung mới có khóa `(slug, version)` riêng trong `tuvi.content_versions`. Payload chỉ chứa `palaces` cho mẫu hoặc `title` và `body` cho trang. Sau khi được duyệt, người quản lý dữ liệu ghi thêm quyết định `publish` với phiên bản và người duyệt vào `tuvi.content_reviews`. Mỗi slug lấy quyết định có ID lớn nhất. Để quay lại, ghi thêm `publish` cho bản cũ đã duyệt rồi kiểm tra phiên bản qua API và trang. Ghi `withdraw` để ẩn toàn bộ slug. Không sửa lịch sử. Migration từ chối hạ revision nếu còn dữ liệu. Tài khoản API chỉ đọc nội dung qua view `tuvi.published_content`.

Chạy từ checkout sạch với các công cụ của S00.08.

```sh
.venv/bin/python tools/ci.py S01
```

Bài thử dùng project Docker cách ly, tạo bản nháp tổng hợp, kiểm tra công bố, quay lại bản cũ, rút mẫu và thử lại sau khi PostgreSQL phục hồi. Ảnh lưu trong docs/tuvi/evidence/S01. Biểu mẫu giữ nháp, trình vẽ lá số thật và lưu phiên bản chính sách vào đơn hàng phụ thuộc lần lượt vào S02, S03 và S09.

## S02 · Đối chiếu ngày sinh

D01 và D02 được duyệt thủ công theo [sổ quyết định](docs/tuvi/decisions.md). D03 đang chờ. Dùng project local/test riêng với mTLS theo S00.08 và mở trang chủ qua HTTPS. Chỉ nhập dữ liệu giả. [Miền đã đối chiếu](docs/tuvi/calendar-s02.md) gồm hai năm âm 2000 và 2023. Giờ Việt Nam 23:00–00:59 bị chặn. Khi chưa biết giờ, chọn “Chưa biết” để chỉ đổi ngày. Tạo lá số thật và thanh toán đều chưa mở.

Cơ sở dữ liệu mới được bootstrap với pgcrypto. Với DB thử đã có bootstrap S02, quản trị viên kiểm tra sao lưu và cấp riêng quyền EXECUTE cho tuvi_migrator trên hàm tuvi_crypto.pgp_sym_decrypt(bytea,text) như dòng cuối db/crypto.sql trước khi chạy migration S03. Không chạy lại toàn bộ bootstrap trên DB đó. Với volume cũ, ưu tiên tạo project thử mới. Nếu cần giữ DB thử cũ, quản trị viên phải sao lưu, kiểm tra chưa có schema tuvi_crypto hoặc extension pgcrypto, chạy db/crypto.sql một lần bằng psql với ON_ERROR_STOP=1 rồi áp dụng hai lệnh ALTER ROLE tuvi_api trong db/bootstrap.sql để tắt ghi tham số. Khi có xung đột, dừng và kiểm tra quyền. Khởi động lại API với kết nối mới sau migration. Kiểm tra revision 0021_real_addresses, readiness và quyền. Không hạ migration khi còn nháp hoặc dấu hết hạn.

POST /v1/charts/preview và /delete bên dưới đường dẫn đó nhận JSON cùng X-Tuvi-Preview bằng 1. Xem [hợp đồng](contracts/openapi.yaml). Trình duyệt giữ nội dung trong bộ nhớ trang. Cookie tuvi_guest chỉ dành cho `/v1/charts` và các đường dẫn con, Secure, HttpOnly, SameSite Strict, tối đa 48 giờ sau lần cấp gần nhất. Khóa phiên dùng để mã hóa riêng dữ liệu đối chiếu, biệt danh và bối cảnh. DB giữ mã băm phiên. Nháp hết hiệu lực sau 24 giờ. API chạy dọn mỗi phút khi hoạt động, giữ UUID, mã băm phiên và hạn dùng thêm tối đa 24 giờ để báo 410. Nếu API dừng, việc dọn bị hoãn. Sửa hoặc xóa trên trang gửi yêu cầu xóa nháp. Đóng trang hoặc mất phản hồi có thể để lại nháp đến lần dọn sau. Không đưa cookie, nội dung nhập hay bản sao DB vào bằng chứng.

Chạy trên cây sạch với Docker, Chromium và Playwright theo S01.

```sh
.venv/bin/python tools/ci.py S02
```

Bài thử kiểm tra phiên khách, ngày sai, tháng nhuận, gửi trùng, sửa khi đang gửi, xóa, hết hạn và phục hồi sau mất kết nối PostgreSQL. Ảnh và log local trong docs/tuvi/evidence/S02 không thay thế hồ sơ nghiệm thu.

## S03 · Đọc 12 cung trên mẫu tổng hợp

Dùng project Docker thử mới, HTTPS và chứng thư khách như S00.08. Đặt `CHART_ENABLED=1` trong môi trường chạy Compose trước khi khởi tạo API. Chạy migration đến `0021_real_addresses`. Khi đối chiếu thành công, API thu hồi cookie S02 ở đường dẫn cũ để tránh xung đột lúc xóa nháp.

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

Chạy từ checkout sạch với công cụ S00.08. Bài thử tự bật cờ trên project cách ly, kiểm tra gửi đồng thời, phân quyền, mất PostgreSQL, phục hồi và giao diện qua Chromium. Ảnh và log nằm trong `docs/tuvi/evidence/S03`.

```sh
.venv/bin/python tools/ci.py S03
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
.venv/bin/python tools/ci.py S04
```

## S05 · Tài khoản thử và hồ sơ đã lưu

Chỉ dùng project local/test riêng với mTLS như S00.08 và dữ liệu tổng hợp. Ghép thêm `compose.accounts.yaml` để bật API tài khoản, trang `/ho-so` và việc dọn hồ sơ ở worker. Chạy `ops/scripts/init-secrets.py --add-s05` để tạo `profile_key`, rồi chạy migration đến `0021_real_addresses`. Khi tắt công tắc, API trả 404 cho mọi đường dẫn tài khoản và web không có trang `/ho-so`.

Chỉ địa chỉ trong `ACCOUNT_EMAILS` có tài khoản và nhận thư: địa chỉ hoặc tên miền, cách nhau bằng dấu phẩy, mặc định `example.test`. API và `worker-mail` phải nhận cùng một danh sách. Mã xác minh và mã khôi phục nằm ở bảng `tuvi.account_test_mail` để QA đọc trực tiếp, không gửi thư và không trả qua HTTP. Phiên dùng cookie `tuvi_session` HttpOnly, Secure, SameSite Strict tại `/v1`. Người dùng chọn riêng ba quyền sử dụng dữ liệu, lưu bản đối chiếu thành hồ sơ, tìm, đổi tên, xuất JSON và xóa. Xóa chặn đọc ngay, worker dọn dữ liệu sau. Hồ sơ được mã hóa bằng `profile_key`.

`tuvi_backup` đọc được các bảng tài khoản và hồ sơ để `pg_dump` chạy được. Vai trò này không đọc được `tuvi.account_test_mail`, nên lệnh sao lưu phải có `--exclude-table=tuvi.account_test_mail`. Bản sao lưu vì vậy chứa hồ sơ đã mã hóa. Thời hạn giữ bản sao lưu so với yêu cầu xóa hồ sơ chờ chủ dự án quyết định trước khi dùng dữ liệu thật.

Chạy từ checkout sạch với công cụ S00.08.

```sh
.venv/bin/python tools/ci.py S05
```

Bài thử đăng ký, xác minh, đăng nhập, lưu, xuất và xóa hồ sơ qua API, rồi mở `/ho-so` trên Chromium để đăng nhập bằng bàn phím, đổi một quyền và đăng xuất. Trình điều khiển trình duyệt báo lỗi khi nhận một pha chưa có bước kiểm.

## S06 · Quản trị, quy tắc và phục hồi

Chỉ dùng project local/test riêng với mTLS và dữ liệu tổng hợp. Ghép `compose.backup.yaml` rồi `compose.admin.yaml` sau `compose.accounts.yaml`, chạy `ops/scripts/init-secrets.py --add-s06` để tạo `backup_key`. Lớp quản trị bật API `/v1/admin`, trang `/quan-tri` và việc chạy mẫu ở worker; dịch vụ `backup` nằm ở lớp sao lưu. Khi tắt, API trả 404 và web không có trang. Production chặn cả hai đường dẫn.

Quản trị viên đầu tiên chỉ cấp được từ máy chủ, cho tài khoản đã xác minh email:

```sh
docker compose <các tệp -f như trên> run --rm --no-deps migrate python -m db.staff email@example.test
```

Người đó mở `/quan-tri`, đăng nhập, đăng ký thiết bị tạo mã rồi cấp vai trò cho người khác. Mỗi phiên cần mã một lần, có hiệu lực một giờ. Ai mất thiết bị thì quản trị rút hết vai trò rồi cấp lại; mọi phiên cũ phải nhập mã lại và người đó đăng ký thiết bị mới.

| Vai trò | Được làm | Không được làm |
|---|---|---|
| Biên tập | Soạn thay đổi quy tắc, chạy lại mẫu, xem kho tri thức và thẻ AI | Phát hành, đổi cài đặt AI |
| Hỗ trợ | Tra trạng thái một yêu cầu xóa theo mã | Xem tên, ngày sinh, chủ hồ sơ |
| Tài chính | Xem số liệu vận hành, xem chi phí ở thẻ AI | Mọi việc khác |
| Quản trị | Soạn, chạy lại mẫu, phát hành và quay lui cả quy tắc lẫn sách, thu hồi sách, đổi cài đặt AI, cấp quyền, xem nhật ký | Đổi quyền của chính mình, phát hành bản chưa đạt lượt kiểm |

Không vai trò nào đọc được nội dung hồ sơ của khách. Theo quyết định 31/12/2026 của chủ dự án, không có người duyệt: một quản trị viên tự làm được cả vòng đời, và lượt kiểm tự động là điều kiện duy nhất để phát hành.

Vòng đời một thay đổi quy tắc:

1. Biên tập hoặc quản trị chọn hàng cần đổi và ghi nguồn. Bản lưu không sửa được, gắn với bản dựng và mã băm.
2. Worker lập 240 lá số mẫu bằng quy tắc mới rồi so với bản đang phục vụ. Mẫu này do máy sinh, chỉ kiểm cấu trúc và cho biết bao nhiêu lá số thay đổi. Danh sách mẫu có đáp án từ sách (`APPROVED` trong `src/domain/rule_samples.py`) đang rỗng, nên đạt mẫu không có nghĩa quy tắc đúng.
3. Đạt đủ mẫu thì được phát hành, không cần ai ký. Đổi bản dựng hoặc bản phục vụ đổi thì phải chạy lại mẫu, vì khác biệt đã khác. Đối chiếu bằng AI chưa có, chờ phần AI của S07 và nguồn sách.
4. Quản trị phát hành cho 5–100% khách. Mỗi khách giữ một phía chừng nào còn phiên khách 48 giờ. Muốn tăng tỷ lệ thì lượt kiểm phải còn hiệu lực. Nhật ký ghi số mẫu đã đạt và số mẫu có đáp án từ sách ở mỗi lần phát hành.
5. Quay lui là đổi con trỏ về bản đã từng phục vụ toàn bộ khách hoặc bản trong mã nguồn, không phục hồi cơ sở dữ liệu. Lá số đã lập giữ nguyên quy tắc lúc lập.

Bản sao ngoài máy chủ là lớp riêng, tắt khi không ghép: thêm `compose.offsite.yaml` sau `compose.backup.yaml`, cần tệp `offsite_key`, `OFFSITE_ENDPOINT` và `OFFSITE_BUCKET`. Giữ bản 15 phút trong 7 ngày, bản mỗi ngày trong 90 ngày, bản mỗi tháng trong 12 tháng. Cách cài và phục hồi ở [ops/recovery.md](ops/recovery.md).

Số liệu vận hành là số đếm theo giờ, không có dữ liệu cá nhân. Đơn hàng, giao luận giải và phản hồi chưa có nguồn dữ liệu cho tới S08–S09; trang ghi rõ là chưa có, không hiện số 0. Chi phí AI nằm ở thẻ **AI**.

Sao lưu, cảnh báo và các bước phục hồi nằm ở [ops/recovery.md](ops/recovery.md).

```sh
.venv/bin/python tools/ci.py S06
```

Bài thử dùng ba người trên Chromium để soạn, duyệt, phát hành và quay lui, xóa một hồ sơ sau khi sao lưu, hủy máy chủ cơ sở dữ liệu của project thử, phục hồi vào máy chủ mới rồi kiểm tra: hồ sơ đã xóa không trở lại, phiên cũ và quyền nhân sự bị thu hồi, lá số còn lại không đổi.

## S07 · Tổng quan có căn cứ, kho tri thức và bài luận từng cung

Kiến trúc, tiêu chí và kết quả đo nằm ở [ai-architecture-plan.md](docs/tuvi/ai-architecture-plan.md). Ba phần tách rời nhau:

| Phần | Người đọc thấy gì | Cần AI | Cần đăng nhập |
|---|---|---|---|
| Tổng quan | Dưới lá số: Mệnh, Thân, Mệnh–Cục có gì, sách nói gì, trang nào | Không | Không |
| Kho tri thức | Thẻ **Kho tri thức** ở `/quan-tri` | Không | Biên tập, quản trị |
| Bài luận từng cung | Trong hồ sơ đã lưu, sau khi khách đồng ý xử lý bằng AI | Mặc định là mô hình giả lập, mô hình thật phải bật riêng | Có |

Chưa phát hành sách nào thì lá số vẫn hiện, phần tổng quan ghi là chưa có tài liệu.

### Bật lớp bài luận

Tổng quan và kho tri thức có sẵn trong API. Bài luận cần thêm một worker riêng: ghép `compose.readings.yaml` sau `compose.admin.yaml`, chạy `ops/scripts/init-secrets.py --add-s07` để tạo `reading_key`. Khóa này suy ra từ `profile_key`, nên worker viết bài không giữ khóa hồ sơ.

`worker-readings` thuộc profile `workers` như các worker khác. Lệnh `up` có liệt kê tên dịch vụ thì phải ghi cả tên này, ví dụ `up -d --wait api worker worker-monitor worker-readings`. Quên thì trang vẫn nhận yêu cầu nhưng bài nằm chờ; sau nửa giờ máy dừng bài và trả lượt.

Cơ sở dữ liệu dựng trước S07 cần quản trị viên PostgreSQL chạy thêm hai lệnh trong `db/bootstrap.sql`, để tham số câu lệnh của worker không lọt vào log:

```sql
ALTER ROLE tuvi_worker SET log_parameter_max_length = 0;
ALTER ROLE tuvi_worker SET log_parameter_max_length_on_error = 0;
```

Cơ sở dữ liệu dựng trước S08 cần thêm hai lệnh cùng loại cho `tuvi_migrator`, vì lệnh `db.tickets` dùng vai trò này:

```sql
ALTER ROLE tuvi_migrator SET log_parameter_max_length = 0;
ALTER ROLE tuvi_migrator SET log_parameter_max_length_on_error = 0;
```

### Nhập và phát hành một cuốn sách

Sách và hồ sơ nguồn không nằm trong Git. Hồ sơ mẫu là `tests/fixtures/knowledge/sach-gia.toml`.

```sh
uv run --frozen python tools/knowledge.py build HO_SO.toml GOI.json   # dựng gói, từ chối nếu thiếu dù một chữ
uv run --frozen python tools/knowledge.py check GOI.json
docker compose <các tệp -f như trên> run --rm --no-deps -T migrate python -m db.knowledge import < GOI.json
```

Nhập chỉ làm được bằng lệnh trên máy chủ. Sau đó quản trị phát hành, quay lui, thu hồi hoặc khôi phục một nguồn ở thẻ **Kho tri thức**. Nơi không mở `/quan-tri`, như production, thì phát hành bằng `python -m db.knowledge publish TEN_BAN MA_GOI`, quay lui bằng `rollback TEN_BAN` và ngừng dùng bằng `off`, cùng cách chạy như lệnh `import` ở trên. Thu hồi có hiệu lực ngay: tổng quan bỏ câu của sách đó và bài đã viết gỡ các ý dựa vào nó. Khi bộ đọc sách đổi phiên bản (`CHECKER`), gói cũ vẫn phục vụ nhưng muốn phát hành lại phải dựng gói mới.

Nhãn "đã xác minh chuyên môn" chỉ ghi được bằng `python -m db.knowledge review`, kèm tên người, nguồn và ngày. API, worker và trang quản trị không có quyền này. Hiện chưa có câu nào mang nhãn đó.

### Mô hình, ngân sách và công tắc

Thẻ **AI** ở `/quan-tri` chọn mô hình viết, mô hình đọc lại, độ dài tối đa, thời gian chờ, trần chi phí mỗi tháng, số lượt mỗi khách trong 24 giờ và công tắc. Mặc định là tắt. Nút chạy thử viết một bài trên lá số mẫu do máy sinh, tính vào ngân sách, và chạy được cả khi công tắc đang tắt.

- Tắt hoặc chạm trần: yêu cầu mới bị từ chối có lời giải thích, bài cũ vẫn đọc được, không ai mất lượt.
- Bài viết xong được phần mềm kiểm, rồi mô hình đọc lại so từng ý với câu sách nó dẫn. Ý bị báo lỗi thì bỏ, còn ít ý quá thì viết lại đúng một lần. Vẫn sai thì khách thấy câu sách do máy ghép và được trả lượt. Bài chưa được đọc lại thì không hiện.
- Hai mô hình phải cùng là thật hoặc cùng là giả lập. `gia-lap-soat` là bản giả lập luôn tìm ra lỗi, để thử đường này.
- Trang tách ba phần của mỗi ý: sách nói gì, AI suy ra gì, bạn có thể thử gì.
- Mọi mô hình hiện chỉ có ở `local` và `test`. Thêm nhà cung cấp là một lớp có hàm `write` và một dòng trong `MODELS` của `src/adapters/writers.py`.
- Mẫu lệnh không bao giờ sửa dưới cùng một tên. Đổi lời thì thêm tên mới vào `PROMPTS`.

### Bật mô hình thật, có tốn tiền

Chỉ dùng với dữ liệu giả. Địa chỉ và khóa không ghi vào kho. Khóa đi qua ống lệnh, không gõ trực tiếp trên dòng lệnh:

```sh
sed -n 's/^TEN_BIEN *= *//p' /duong/dan/.env | python3 ops/scripts/init-secrets.py --add-writer
export WRITER_URL=https://dia-chi-nha-cung-cap/v1
docker compose <các tệp -f như trên> -f compose.writer.yaml --profile workers up -d --wait api worker-readings
```

Sau đó vào thẻ **AI**, đặt ngân sách tháng, chọn cả hai mô hình rồi bấm chạy thử trước khi mở cho hồ sơ. Chỉ `worker-readings` giữ khóa và có đường ra ngoài. Khi dịch vụ không trả lời, nhật ký của worker ghi mã, ví dụ `provider_http_401` thường là sai khóa, `provider_http_402` hết tiền, `provider_http_429` gọi quá nhanh. Đổi khóa: xóa tệp `writer_key` rồi chạy lại lệnh đầu.

Bộ kiểm thử dùng máy chủ giả trong máy, không gọi ra ngoài:

```sh
.venv/bin/python tools/ci.py S07
```

Bài thử dùng một cuốn sách giả. Nó đi từ lá số chưa có tài liệu, nhập và phát hành sách, viết bài, đọc lại, mất kết nối cơ sở dữ liệu giữa chừng, gửi trùng, hai worker, bài sai hai lần, tắt AI, rút quyền đồng ý, thu hồi sách, xóa hồ sơ, tới phục hồi từ bản sao lưu.

## S08 · Chuyên đề, hỏi đáp và phiếu phản ánh

### Chuyên đề và hỏi đáp trên lá số

Cả hai chạy trên lớp bài luận của S07: cùng worker, cùng cách kiểm hai lượt, cùng ngân sách. Không có thêm dịch vụ nào.

- **Ba chuyên đề**: công việc, quan hệ, quản lý tiền. Chuyên đề chỉ mở khi sách dặn xem các cung đó cùng nhau.
- **Hỏi đáp**: mỗi hồ sơ có một cuộc trò chuyện. Khách gõ câu hỏi, không phải chọn chủ đề. Công tắc và số lượt mỗi ngày nằm ở thẻ **AI**, tách khỏi công tắc của bài luận.

Đường đi của một câu hỏi:

1. Máy chủ che thư điện tử, số điện thoại, ngày tháng, dãy số dài và đường dẫn. Câu nói thẳng ý muốn chết được trả ngay số điện thoại hỗ trợ, không lưu, không gửi đi.
2. Một lời gọi ngắn chọn chủ đề, hoặc báo câu hỏi thuộc loại không luận: bệnh, sống chết, kiện tụng, đầu tư, vay mượn, cờ bạc, hoặc không phải chuyện lá số.
3. Mô hình viết chỉ nhận câu sách đúng với lá số ở chủ đề đó, câu hỏi và tối đa ba lượt trước. Có một câu sách nói tới là đủ để trả lời; không có thì trang nói sách không nói tới.
4. Phần mềm kiểm, rồi mô hình thứ hai đọc lại, như bài luận.

Khách không mất lượt khi câu hỏi bị từ chối, sách không nói tới, hoặc máy không viết được. Xóa cuộc trò chuyện là xóa hẳn, kể cả sau khi phục hồi từ bản sao lưu.

### Phiếu phản ánh

Khách báo lỗi và hỏi bằng một phiếu, kể cả khi không có tài khoản. Phần này không gọi AI. Nó chạy được khi tài khoản, trang quản trị và AI đều tắt, nên dùng được ở production.

| Nơi gửi | Loại |
|---|---|
| Dưới một bài luận đã xong | `useful`, `wrong_fact`, `unclear`, `worrying` |
| Dưới lá số, nút Báo lá số sai | `chart_wrong` |
| Trang `/ho-tro` | `site`, `privacy`, `other`, và ô theo dõi phiếu bằng mã |

Ghép thêm một lớp để bật. Khi chưa ghép, API trả 404 và trang nói kênh đang tắt.

```sh
python3 ops/scripts/init-secrets.py --add-s08      # tạo ticket_key
# rồi thêm -f compose.tickets.yaml vào các tệp Compose đang dùng
```

- Mã phiếu có 80 bit ngẫu nhiên. Cơ sở dữ liệu chỉ giữ dấu băm và bốn ký tự đầu, nên khách làm mất mã thì không ai tìm lại được. Mã chỉ đi trong thân yêu cầu, không nằm trong địa chỉ và nhật ký.
- Máy chủ tự ghi phiên bản quy tắc, sách, lời nhắc và hai mô hình. Trích đoạn bài và ngày giờ sinh chỉ được lưu khi khách tự đánh dấu, và mất khi hồ sơ hay bài đó bị xóa.
- Mọi lời viết được mã hóa bằng `ticket_key`, và bị xóa 90 ngày sau lần cập nhật cuối. Dấu người gửi chỉ giữ một giờ, để đếm.
- Phiếu có lời nói thẳng ý muốn chết vẫn được nhận, và trang hiện số điện thoại hỗ trợ cạnh mã phiếu. Câu hỏi AI có lời như vậy thì khác: không lưu, không gửi đi.
- Trả lời ở trang quản trị, tab Phản ánh, hoặc bằng `python -m db.tickets` trên máy chủ. Lệnh này cũng xóa được nội dung một phiếu khi khách yêu cầu. Xem [production.md](ops/production.md#phiếu-phản-ánh).

Bộ thử Docker và Chromium:

```sh
.venv/bin/python tools/ci.py S08
```

## S09 · Mua hàng ở chế độ thử

Khách mở bài luận và mua câu hỏi bằng chuyển khoản hoặc bằng xu. **Chưa thu tiền thật.** Worker đối soát không chịu chạy ở `production` và không nhận địa chỉ API của tài khoản thật. Cửa hàng cần tài khoản khách, mà tài khoản chỉ bật được ở `local` và `test`. Lý do chọn cổng, giá và cách hoàn nằm trong [decisions.md](docs/tuvi/decisions.md).

| Sản phẩm | Giá khởi điểm | Trả bằng |
|---|---|---|
| Trọn lá số, tính theo số phần có đủ câu sách, kèm 2 câu hỏi mỗi phần | 9 xu một phần | Chuyển khoản hoặc xu |
| Một phần | 15 xu | Xu |
| 10 câu hỏi | 20 xu | Xu |
| Nạp 50, 100, 300 xu | Nhận 50, 105, 330 xu | Chuyển khoản |

1 xu là 1.000 đồng. Giá là dữ liệu, đổi ở trang quản trị và có ngày bắt đầu. Đơn cũ giữ giá cũ. Nội dung của một gói là mã nguồn, có số phiên bản.

### Bật cửa hàng thử

```sh
python3 ops/scripts/init-secrets.py --add-s09       # suy ra shop_key, sinh sepay_webhook
python3 ops/scripts/init-secrets.py --add-sepay     # dán mã API của tài khoản thử SePay, rồi Enter
# rồi thêm -f compose.shop.yaml sau compose.accounts.yaml trong các tệp Compose đang dùng
```

Ghép lớp này rồi thì cửa hàng vẫn đóng. Quản trị viên mở ở trang quản trị, tab Bán hàng. Ba chế độ là tắt, tạm ngưng và mở. Khi tắt, khách dùng lượt miễn phí mỗi ngày như trước. Khi tạm ngưng, khách không mua thêm được nhưng vẫn đọc phần đã mua. Ở cả ba chế độ, tiền của đơn cũ vẫn được ghi nhận.

Ở trang SePay, bật chế độ thử rồi làm bốn việc:

1. Cấu trúc mã thanh toán: thêm hai tiền tố `TVA` (đơn hàng) và `TVR` (hoàn tiền), theo sau là 8 ký tự chữ và số.
2. Tạo webhook trỏ tới `https://<tên miền>/v1/payments/webhook`. Chọn sự kiện **Tất cả**, vì nhiều ngân hàng không có loại chỉ báo tiền ra. Chọn xác thực HMAC SHA-256, khóa là nội dung tệp `sepay_webhook`. Dùng khóa SePay tự tạo (`whsec_…`) cũng được: ghi khóa đó vào tệp `sepay_webhook`, tạo lại dịch vụ `api`.
3. Bật **Tự động gửi lại khi server trả lỗi**. Không bật thì lúc máy chủ bận, tin báo mất luôn và phải chờ lượt đối soát.
4. Tạo mã API chỉ có quyền đọc giao dịch, dùng cho lệnh `--add-sepay` ở trên.

Nút "Gửi thử" của SePay gửi số liệu mẫu, không đúng số tài khoản, nên máy chủ trả lỗi 422. Muốn thử thì tạo giao dịch giả lập.

Chưa kiểm với SePay thật: mã tham chiếu và giờ giao dịch trong tin báo có trùng hẳn với danh sách hay không. SePay không nói rõ. Nếu lệch, mỗi khoản sẽ hiện thêm một dòng chờ nhân viên xem, không ai được cộng hai lần. Hãy tạo một giao dịch giả lập và xem dòng đó có cả hai dấu "đã báo" và "có trong danh sách" trước khi dùng.

### Tiền đi đường nào

1. Khách xem báo giá, có hiệu lực 15 phút, rồi xác nhận. Máy chủ tạo đơn, mã chuyển khoản và mã VietQR. Bấm hai lần hay mở hai cửa sổ vẫn là một đơn.
2. SePay báo có tiền. Máy chủ kiểm chữ ký, giờ gửi và số tài khoản, rồi ghi khoản tiền và mở quyền trong cùng một giao dịch. Báo lại mười lần vẫn chỉ mở một lần.
3. Tin báo có thể mất, nên worker `shop-worker` đọc danh sách giao dịch của SePay mỗi 10 phút và ghi khoản còn thiếu. Lượt nào cũng đọc lại từ lần đọc trọn gần nhất, lùi thêm 3 ngày, nên worker nghỉ bao lâu cũng không sót khoản nào.

| Trường hợp | Kết quả |
|---|---|
| Đúng tiền, kể cả trễ hạn hoặc đơn đã hủy | Mở phần đã mua |
| Thiếu, thừa, trả lần hai, hoặc phần đó đã mở bằng đơn khác | Cả khoản đổi thành xu, làm tròn xuống nghìn đồng |
| Dưới 1.000 đồng | Chỉ ghi lại |
| Không có mã đơn, hoặc giống một khoản đã ghi mà không khớp hẳn | Chờ nhân viên xem |
| Phần đã mua nhưng chưa viết, hoặc viết không đạt | Khách tự lấy lại xu |

Hoàn tiền thật thì vai trò tài chính tạo yêu cầu, chuyển khoản tay kèm mã `TVR…`, và hệ thống tự đóng yêu cầu khi thấy khoản tiền ra. Khoản tiền ra không khớp yêu cầu nào thì hiện ở mục **Việc đang chờ** để nhân viên xem. Số dư xu không ai sửa được: sổ chỉ ghi thêm, mỗi dòng gắn với một đơn, một khoản tiền hay một lần hoàn.

Từ lần đầu có người mở bán, cơ sở dữ liệu chỉ cho ghi tiền khi có đúng `shop_key`. Worker viết bài dùng chung vai trò với worker đối soát nhưng không có khóa này.

Sau khi phục hồi bản sao lưu, cửa hàng tự chuyển sang tạm ngưng. Chạy một lượt đối soát dài, xem các khoản chưa rõ, rồi mới mở lại:

```sh
docker compose … run --rm shop-worker python -m apps.worker.shop --since 2027-01-01
```

Bộ thử Docker và Chromium dùng một ngân hàng giả nằm trong mạng kín của bài thử:

```sh
.venv/bin/python tools/ci.py S09
```

## S10 · Báo cáo PDF và thư báo

Ai mua trọn lá số, hoặc mua lẻ cho đến khi đủ mọi phần, thì tải được một tệp PDF, không trả thêm tiền. Tệp gồm lá số, phần đọc tổng quan, dữ kiện của năm muốn xem, các bài luận và câu sách kèm số trang. **Chưa gửi thư thật cho ai.** Tài khoản, AI, cửa hàng, báo cáo và thư chỉ bật được ở `local` và `test`.

### Một báo cáo đi đường nào

1. Khách bấm **Làm báo cáo**. API chụp lại mọi thứ do code tính hoặc khách gõ vào, mã hóa rồi cất. Lá số hay sách đổi sau đó cũng không làm tệp đổi theo. Bấm hai lần với cùng nội dung vẫn là một báo cáo.
2. Phần nào chưa có bài thì vào hàng đợi của worker viết bài, sau câu hỏi và bài lẻ của các khách khác. Phần đã có bài thì dùng lại, không viết lại.
3. Đủ bài thì `worker-reports` dàn trang bằng Typst, kiểm tệp, mã hóa rồi cất. Tệp giữ 30 ngày. Hết hạn thì dựng lại không mất tiền.
4. Tệp có rồi thì `worker-mail` gửi một thư báo. Thư chỉ có đường dẫn, không có tên, ngày sinh hay tệp đính kèm. Thư hỏng thì tệp vẫn nằm trong tài khoản.

Mỗi lần tải, API kiểm lại độ dài và mã SHA-256 của tệp. Sai thì không giao, và báo khách bấm làm lại.

| Chuyện xảy ra | Kết quả |
|---|---|
| Worker chết giữa chừng | Worker khác làm tiếp từ bài dang dở, không viết lại bài đã xong |
| Một bài viết không đạt hai lần trong 24 giờ | Báo cáo dừng. Bấm lại hay đổi năm cũng không gọi AI thêm cho phần đó tới hôm sau. Khách trả phần đó lấy lại xu được |
| Khách rút đồng ý, trả lại phần đã mua hoặc xóa hồ sơ | Không giao tệp, không gửi thư |
| Sách trong tệp bị thu hồi | Tệp cũ đóng lại, khách dựng tệp mới |
| Quá 30 phút chưa xong | Trang nói rõ là trễ và đưa mã báo cáo để hỏi hỗ trợ |

### Bật ở máy phát triển

```sh
python3 ops/scripts/init-secrets.py --add-s10       # suy ra report_key và mail_key
# rồi thêm -f compose.reports.yaml sau compose.shop.yaml và compose.readings.yaml
```

Muốn có thư thì thêm lớp thứ hai. Thiếu lớp này, báo cáo vẫn chạy và trang không nhắc tới thư:

```sh
python3 ops/scripts/init-secrets.py --add-mail      # dán mật khẩu máy chủ thư, rồi Enter
export MAIL_HOST=... MAIL_FROM='Tên trang <bao@ten-mien>' SITE_URL=https://ten-mien
# MAIL_PORT mặc định 587, MAIL_TLS mặc định starttls, MAIL_USER để trống nếu máy chủ không hỏi
# rồi thêm -f compose.mail.yaml sau compose.reports.yaml
```

### Đăng nhập bằng Google (S11)

Tắt khi không ghép tệp. Cần một OAuth client loại "Web application" của Google, địa chỉ nhận về là `SITE_URL/dang-nhap/google`.

```sh
python3 ops/scripts/init-secrets.py --add-google   # dán client secret
# đặt GOOGLE_CLIENT_ID và SITE_URL, rồi thêm -f compose.google.yaml sau compose.accounts.yaml
```

API vẫn không có đường ra mạng ngoài. Một cổng riêng chỉ biết đúng một địa chỉ của Google chuyển lời hỏi đi.

`worker-reports` không có đường ra Internet, và phải giữ như vậy: Typst tự tải gói về nếu có mạng. `worker-mail` có đường ra, nên nó không giữ khóa nào mở được lá số hay bài luận. Nó vẫn dùng chung vai trò cơ sở dữ liệu với các worker khác, phải tách trước khi gửi thư thật.

`worker-mail` chỉ gửi tới người có trong `ACCOUNT_EMAILS`, mặc định là `example.test`. Mở trên production còn phải đổi phép kiểm `APP_ENV`.

Bộ thử Docker và Chromium dùng ngân hàng, mô hình và hộp thư giả nằm trong mạng kín của bài thử:

```sh
.venv/bin/python tools/ci.py S10
```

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

Đáp án trong các tệp này lấy từ lịch công bố và lá số tính tay theo quy tắc, không lấy từ đầu ra của bộ lập. Trang công khai dựng theo [ops/production.md](ops/production.md).

Các pha trình duyệt của S02–S04 trong `tests/integration` đã chuyển sang lá số thật: so mọi sao của phản hồi với màn hình, giờ Tý muộn, tứ trụ, phi hóa, lưu tinh và phần bị ẩn trong bản xuất.

Chưa làm: duyệt bảng luật với chuyên gia bằng sách Tam Hợp Việt Nam in, độ sáng cho phụ tinh ngoài sáu sát tinh, và lựa chọn có tên cho hai điểm trường phái còn mở trong [sổ quyết định](docs/tuvi/decisions.md).
