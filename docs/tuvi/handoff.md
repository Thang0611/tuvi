# Sổ bàn giao

Đã tích hợp S00.05 local, nhánh feature/S00-platform-foundation từ efde9f5. Chưa có mốc được duyệt. D01 chờ chủ kỹ thuật. Xem quyết định đề xuất trong ops/local.md.

| Mốc và FR | Nhánh và commit | Tệp và người ghi | Hợp đồng | Test và bằng chứng | Điểm chặn | Bước tiếp |
|---|---|---|---|---|---|---|
| S00.02 | efde9f5 | tuvi-api ghi db/** và tests/unit/test_db*.py | Alembic 0001_platform_foundation | chờ thử | PostgreSQL 17 chưa chạy | kiểm SQL |
| S00.03 | efde9f5 | tuvi-devops ghi .env.example, .dockerignore, apps/{api,worker,web}/Dockerfile | build context gốc | kiểm tĩnh | thiếu quyền Docker | chờ S00.04 |
| S00.01–03 | efde9f5 | Phiên chính ghi contracts/**, tests/unit/test_contracts.py, docs/tuvi/handoff.md, README.md, .gitignore, pyproject.toml, uv.lock, package*.json, apps/web/{package.json,tsconfig.json,eslint.config.mjs,lib/**}, apps/{api,worker}/__init__.py, src/** | NF-04, NF-06 | tiền kiểm | D01 | tích hợp |

### Hợp đồng chốt trước khi phân công

- OpenAPI 3.1, GET /health/live 200 alive chỉ tiến trình. GET /health/ready 200 ready khi DB và schema tương thích, 503 not_ready kèm DEPENDENCY_UNAVAILABLE hoặc SCHEMA_NOT_READY và Retry-After 5. Mọi phản hồi có X-Request-ID UUID và Cache-Control no-store. GET /v1/internal/status 200 sau xác thực nội bộ qua proxy HTTPS, 401/403 khi thiếu xác thực/quyền. API và worker không công bố cổng host. Không phụ thuộc Redis cho readiness.
- Celery worker.probe.v1 mang ID, thời điểm gửi UTC và hạn 10 giây. Chu kỳ 30 giây, heartbeat 15 giây, cảnh báo 60, mất tín hiệu 90. Redis lỗi thì worker unknown. Không có tác dụng nghiệp vụ.
- PostgreSQL 17, DB tuvi, schema tuvi do tuvi_migrator sở hữu, Alembic version trong schema này. API và worker chỉ được đọc phiên bản theo nhu cầu, backup chỉ đọc. Không bảng khách. MIGRATION_DATABASE_URL cho Alembic, DATABASE_URL cho API, WORKER_DATABASE_URL cho worker, REDIS_URL cho broker. Driver postgresql+psycopg.
- Python 3.14 uv sync --frozen --no-dev, npm workspace apps/web Node 24, lockfile ở gốc. Dockerfile chỉ chuẩn bị môi trường phụ thuộc, chưa có tiến trình ứng dụng S00.05–07.

Phiên chính tích hợp sau bàn giao DevOps, giữ apps/web/tsconfig.test.json và điều chỉnh Dockerfile, .dockerignore cho cấu hình kiểm thử đã chốt. Hồ sơ S00 đã tồn tại, không init lại.

### Bàn giao S00.01–03

Đã chạy lại từ bản sao sạch của Git index. uv sync cả runtime và dev, kiểm import, uv pip check, Ruff, mypy, pytest 9 ca và 3 ca con, tiền kiểm 7 ca, npm ci, ESLint, tsc và 2 test Node đều trả 0. Ban đầu thiếu hợp đồng nên 6 test đỏ. Bổ sung OpenAPI và schema để khắc phục. Node hệ thống thiếu hỗ trợ TypeScript trực tiếp nên dùng tsc trước node --test. PostgreSQL 18.4 tạm qua socket riêng đã thử quyền, chạy migration đồng thời và downgrade rồi upgrade. Đây là kiểm tra nền tảng, chưa phải nghiệm thu S00.

S00.04 còn chờ quyền Docker. Kiểm chứng PostgreSQL 17 và Redis 7.4, build ba image và cấu hình Compose sau khi được giao. Chưa kiểm dịch vụ HTTP, worker thật, UI, staging, phục hồi hạ tầng hay NF-04 theo tháng. D01 và review độc lập vẫn chờ. Không init lại hồ sơ, không ghi PASS thay người duyệt.

### S00.04 · Phân công từ 9158eaf

Giữ nguyên OpenAPI, probe và revision 0001_platform_foundation. Compose gồm postgres:17-bookworm, redis:7.4-bookworm và migrate (stage migration trong apps/api/Dockerfile). Dùng network backend internal, volume pgdata và redisdata, không có ports. Chỉ thử local với dữ liệu giả. Không khởi động API, worker hoặc web.
- tuvi-devops giữ apps/{api,web,worker}/Dockerfile và .dockerignore. Xác minh digest registry và bàn giao digest postgres, redis cho phiên chính.
- tuvi-api giữ db/init.sh, db/migrate.py và tests/unit/test_db_foundation.py. Mount db/init.sh vào /docker-entrypoint-initdb.d/10-init.sh và db/bootstrap.sql vào /opt/tuvi/bootstrap.sql chỉ đọc. Đọc /run/secrets/{migrator,api,worker,backup} dạng hex 64 ký tự. python -m db.migrate chạy upgrade head với secret migrator, host postgres. Không đổi bootstrap.sql hoặc revision.
- tuvi-qa giữ tests/unit/test_compose.py, ops/scripts/smoke-compose.sh. Smoke riêng project mới, không down -v. Kiểm tra restart và dữ liệu tổng hợp. Tên service postgres, redis, migrate. POSTGRES_USER=postgres, POSTGRES_DB=tuvi. Redis đọc /run/secrets/redis. Tạo secret riêng bằng python3 ops/scripts/init-secrets.py với TUVI_SECRETS_DIR tuyệt đối.
- Phiên chính giữ compose.yaml, ops/scripts/init-secrets.py, ops/redis.conf, .gitignore, .env.example, README.md, ops/local.md, docs/tuvi/handoff.md và tích hợp sau bàn giao. Secrets file trong thư mục riêng, gồm postgres, migrator, api, worker, backup, redis.

Sau khi nhận bàn giao ba agent, phiên chính tích hợp pyproject.toml, tests/unit/test_redis_foundation.py, tests/unit/test_compose.py và ops/scripts/smoke-compose.sh. Kiểm thử PostgreSQL 17 và Redis 7.4 độc lập qua socket tạm.

### Kết quả S00.04 · Chờ kiểm chứng Docker

Cấu hình từ commit nền 9158eaf. Chưa có FR riêng. HLD trang 24, 26 và plan.json giữ NF-04, NF-06, chưa đủ điều kiện đo cả hai ở S00.04. D01 chờ duyệt. API, web và worker chưa chạy.

- Ban đầu thiếu compose.yaml, test Compose thất bại. Sau bổ sung, docker compose config -q và build --print migrate trả 0. Không ports, network backend internal, hai volume theo project, bí mật theo dịch vụ. Năm tham chiếu image khóa digest. Không coi render là build.
- Đã sửa đường dẫn import db khi gọi pytest trực tiếp. PostgreSQL 17.12 từ gói Debian giải nén riêng và Redis 7.4.12 biên dịch tạm qua Unix socket. Đạt kiểm tra SCRAM bốn role, giới hạn quyền, hai migration đồng thời, downgrade/upgrade, restart giữ dữ liệu tổng hợp và Redis AOF có xác thực. Không dùng DB hiện hữu. Chạy lại cùng bộ trên PostgreSQL 18.4 và Redis 8.0.6 cũng đạt.
- pytest 14 ca và 7 ca con, preflight 7, Node 2. uv lock --check, sync --frozen, pip check, Ruff, mypy, npm ci, lint, typecheck, bash -n, git diff --check đều trả 0. SHA-256 review.json giữ nguyên.
- docker version và smoke-compose.sh --run trả 1 do tài khoản hiện tại không truy cập được /var/run/docker.sock. Chưa tạo container hoặc volume. Chờ chủ máy cung cấp quyền Docker local theo phương án đã duyệt. Giữ phạm vi S00.04, kiểm build ba Dockerfile, chạy smoke theo ops/local.md, kiểm entrypoint, healthcheck thực, cổng host và volume sau restart trước khi kết luận. Không tự chuyển S00.05.

### S00.04 · Kiểm chứng lại Docker tại 6840507

Tài khoản đã thuộc nhóm docker, phiên cũ chưa nhận nhóm. Dùng sg docker theo từng lệnh, không đổi quyền. Docker Engine 28.5.2+dfsg4. Compose config và ba build target dependencies (api, worker, web) trả 0. Smoke Compose trả 0, build migrate, xác nhận revision 0001_platform_foundation. PostgreSQL và Redis healthy, không publish cổng, backend internal. Lần lượt dừng và khởi động lại từng dịch vụ, dịch vụ còn lại vẫn phản hồi, hai ID giả được giữ ở cả hai kho. Mỗi vòng dừng đến xác minh mất 7 giây. pytest 14 ca và 7 ca con đạt.

Project tuviqa538893840e1ad5b8a278c44641d200ee đã dừng cả hai container với mã 0. Giữ nguyên volume và thư mục bí mật thử. Log local ngoài Git trong docs/tuvi/evidence/S00/docker-6840507-41d200ee/. Không còn điểm chặn Docker cho các kiểm tra này. D01 và nghiệm thu S00 vẫn chờ, chưa chuyển S00.05.

### S00.05 · Từ 45b1263, chỉ Backend Foundation

- tuvi-planner và tuvi-review chỉ đọc. Phiên chính giữ apps/api/*.py, tests/unit/test_api.py, README.md, handoff.md, pyproject.toml, uv.lock và tích hợp cuối.
- tuvi-api ghi src/application/system_health.py, src/adapters/{database,cache}.py và tests/unit/test_system_health.py. Giao diện Python Health(db_host: str, db_password: str, redis_host: str, redis_password: str, pool_size: int, max_overflow: int, timeout: float) trong system_health.py. async close(), async readiness() trả None hoặc chuỗi code 503, async services() trả dict services chính xác như OpenAPI. Worker chưa chạy, unknown và last_success_at null, tổng thể degraded. Thời hạn chung dưới 2s. Giữ Alembic 0001_platform_foundation và probe v1.
- tuvi-devops giữ compose.yaml, apps/api/Dockerfile, .dockerignore, .env.example, ops/scripts/{init-secrets.py,smoke-compose.sh}, tests/unit/{test_compose,test_redis_foundation}.py. Service api:8000 internal, user 10001, uvicorn apps.api.main:create_app --factory --no-access-log --no-proxy-headers. Runtime copy contracts/openapi.yaml và source. BUILD_SHA bắt buộc khi chạy API, APP_ENV local/test. Secrets api, redis, status_admin, status_viewer 64 hex trong /run/secrets. API chờ migrate hoàn thành, không phụ thuộc Redis.
- tuvi-qa giữ tests/integration/test_api_docker.py. Kiểm thử Docker project mới riêng, không dùng volume sẵn có, không xóa volume. Không publish cổng. Gọi qua docker compose exec -T api python (stdlib). Auth Basic username admin đọc được, viewer xác thực đúng trả 403, sai 401. HTTP nội mạng chỉ local/test, staging cần HTTPS. Không sửa OpenAPI. Mọi phản hồi có Request ID UUID và no-store. Kiểm thời gian, outage và khôi phục, crash-free shutdown, log.

Tích hợp sau bàn giao do phiên chính giữ các tệp nêu trên, bổ sung healthcheck API, đối chiếu contract và QA Docker. Báo cáo tổng thể degraded khi chưa có worker, DB sai revision trả SCHEMA_NOT_READY, lỗi truy vấn do mất kết nối hoặc timeout trả DEPENDENCY_UNAVAILABLE.

### Bàn giao S00.05 · Dừng sau Backend Foundation

- 14be7e9 triển khai factory, cấu hình, logging, lifespan, xác thực, DB, Redis và Docker. Test đỏ ban đầu thiếu ứng dụng, sau đó 404 ở ready và status. Lần đầu tích hợp đọc sai số trường kết quả probe, sửa tại 24dec40. Hai ca Docker sau đó đạt trong 54,33 giây.
- 7d606bb bổ sung nâng cấp từ sáu secret cũ bằng --add-status, xử lý các tác vụ còn chờ sau ba timeout khi shutdown và kiểm tra ba lần khóa bảng thật. Review độc lập tuvi-review xác nhận các sửa P0/P1/P2 và không phát hiện điểm chặn mới trong phạm vi diff và log. Chưa có phê duyệt chính thức.
- Bằng chứng local ngoài Git tại docs/tuvi/evidence/S00/api-7d606bb-evHcpRSb/ gồm docker.log, regression.log, review-regression.log và log build lớp phụ thuộc worker/web. Kết quả 35 ca đơn vị + 7 ca con, 2 kiểm thử tích hợp opt-in, 7 tiền kiểm, 2 Node đều đạt. Ruff, format, mypy trong phạm vi Backend, npm lint, typecheck, smoke S00.04 và Docker build thành công. Quét Ruff toàn kho còn 22 cảnh báo trước S00.05 ở hai bộ kit gốc, tools và tests/test_preflight.py, không thay đổi ngoài phạm vi.
- Docker PostgreSQL 17.12 và Redis 7.4.12, 91 request, 57,54 giây. Live độc lập. Ready 503 khi sai revision, DB mất hoặc khóa bảng quá hạn (1702–1711 ms), 200 khi Redis dừng. Admin 200, viewer 403, thiếu hoặc sai thông tin 401. Ba đợt 15 request đồng thời. Sau tải và khi phục hồi khóa bảng không còn session DB bận. Khi dịch vụ khởi động lại, thời gian từ lệnh up qua kiểm tra Redis 6,22 giây, PostgreSQL 6,32 giây, API 6,34 giây. Không phát hiện secret thử trong log API, có log startup/shutdown. Đã dừng project thử, giữ volume và khóa riêng.
- Dừng tại S00.05. Chưa chạy worker, trạng thái unknown và tổng thể degraded là dự kiến. HTTPS qua proxy, UI, NF-06, giám sát NF-04 theo tháng, D01 và chữ ký nghiệm thu vẫn chờ. Khi được giao S00.06, dùng worker.probe.v1, không thay đổi readiness khi broker lỗi. Không init lại review.json.

### S00.06 · Phân công từ e0b73ba

Giữ nguyên OpenAPI, worker.probe.v1 và revision DB. Chỉ project thử mới. Worker đơn (prefork 2), monitor độc lập, Redis DB 0 riêng theo project. Profile Compose workers, API đọc khi WORKER_ENABLED=1 (mặc định 0). APP_ENV local/test, BUILD_SHA và /run/secrets/redis như API.

- tuvi-planner và tuvi-review chỉ đọc. Phiên chính quản lý src/adapters/probe_store.py, src/application/probe.py, tests/unit/test_probe_store.py, tests/integration/test_probe_delivery.py, README.md, handoff.md, pyproject.toml và tích hợp cuối.
- tuvi-reports ghi apps/worker/*.py và tests/unit/test_worker_runtime.py. python -m apps.worker.celery_app chạy worker, python -m apps.worker.monitor chạy monitor, python -m apps.worker.healthcheck worker hoặc monitor. apps.worker.celery_app.create_app() đọc biến và tạo Celery, task worker.probe.v1 nhận một dict positional, queue tuvi.monitor, JSON, expires 10. Không worker DB. Heartbeat ngay khi worker ready rồi 15s. Monitor thử claim mỗi giây, chu kỳ 30s. Timeout mềm 5 cứng 8. Log JSON trường cho phép.
- tuvi-api ghi src/application/{system_health,worker_health}.py, src/adapters/{cache,worker_status}.py, tests/unit/test_worker_status.py và nếu cần apps/api/{main,settings}.py. Không phát task, giữ readiness độc lập. Dùng Redis async pipeline INFO server, HGETALL và TIME. Không đổi API JSON. Cờ tắt hoặc mất Redis trả unknown/null. Phân loại theo tín hiệu cũ nhất 60/90, không có heartbeat hoặc success dùng started_us, không có hash khi bật dùng thời điểm API bật. Sai epoch Redis không healthy.
- tuvi-devops ghi compose.yaml, apps/worker/Dockerfile, .dockerignore, .env.example, tests/unit/test_compose.py. Profile workers, service worker và worker-monitor cùng image project riêng, runtime copy apps/worker/*.py, src và contracts/events/*.json, UID 10001. Chỉ secret redis. Command và healthcheck như trên. API lấy WORKER_ENABLED mặc định 0. Không phá cấu hình mặc định.
- tuvi-qa ghi tests/integration/test_worker_docker.py opt-in TUVI_WORKER_TEST=1. Test Docker riêng qua sg docker do phiên chính chạy. Dùng --profile workers với WORKER_ENABLED=1 APP_ENV=test, kiểm thời gian thực, API auth, ngừng monitor 90s, kill/restart Worker, Redis outage và recovery, connection, log và shutdown. Không xóa volume. Phiên chính lo duplicate, concurrent, expired và task timeout riêng.

Giao diện chung do phiên chính cung cấp. src.adapters.probe_store.ProbeStore(client, environment) nhận redis.Redis sync decode_responses=True, environment là str. store.heartbeat(session: str) trả None, session UUID tạo một lần trước fork tại worker (không dùng hostname). store.claim() trả dict payload hoặc None, gọi mỗi giây, phát ngay khi có session mới. store.record(payload: object, session: str) trả chuỗi success/invalid/expired/duplicate/stale, không ghi khi sai phiên. store.recent(kind: str) trả bool cho healthcheck worker hoặc monitor. RedisError có thể phát sinh, caller xử lý và tự phục hồi. Redis hash tuvi:{environment}:monitor:v1, trường epoch (Redis run_id), session (UUID, thiếu nếu monitor chạy trước), started_us, heartbeat_us, published_us, sent_us và success_us (số nguyên microsecond UTC theo Redis TIME, trường chưa có thì vắng). Khi đổi epoch hoặc session phải có probe mới để healthy. worker last_success_at theo success_us. TTL hash 600s, dedup 300s. Không phát từ HTTP.

#### S00.06 · Tích hợp A–C và E

- tuvi-planner đối chiếu plan/HLD 24, 26 và phiếu S00. Phạm vi NF-04 và NF-06, không thấy FR riêng. Rủi ro AOF và đổi phiên cần thử trực tiếp. Cổng S00 thiếu build, chưa ký D01.
- A/B. Ca đầu chưa import được module. Sau triển khai, hợp đồng và parser 19 đạt, mypy đạt sau sửa kiểu Redis eval. Docker Redis 7.4, 12 claim chỉ 1 thắng, 12 ghi cùng ID chỉ 1 success. Celery 6 bản sao chỉ ghi 1 lần, 1 expired. Prefork bắt ngắt mềm 4,99s, tiến trình con bị dừng ở 8,10s, xử lý lại được probe mới. Khóa không đổi, uv pip check đạt.
- C. Phiên chính bổ sung claimed_us để tách đặt lượt khỏi published_us khi gửi xong, tuvi-reports gọi store.published sau send_task. Nếu broker lỗi chờ lượt kế, không gửi lại task cũ.
- E. tuvi-devops bàn giao 5 tệp. Profile đỏ 2 ca, sau sửa đạt 5. Phiên chính tiếp quản các tệp này để chốt restart và bổ sung tên nhóm UID/GID 10001 trong image sau cảnh báo Celery. Không đổi quyền host.
- D. tuvi-api bàn giao 7 tệp. Ban đầu 8 lỗi, sau sửa 37 đạt và 33 ca con. Đọc một transaction Redis trong deadline chung với DB, không đổi live, ready, OpenAPI hoặc quyền. Cờ chỉ nhận 0/1. Phiên chính tiếp quản tệp API và tests/integration/test_worker_docker.py sau bàn giao QA.
- E/F. Lần chạy đầu Docker phát hiện Monitor có publish thật nhưng healthcheck vượt 3s khi import Python với 0,25 CPU. Bật compile bytecode khi build, giữ timeout. Đã thêm restart on-failure:5, UID/GID có tên trong image. Ba ca đỏ về restart, GID và xác nhận publish đã xanh. Giữ bằng chứng cục bộ trong docs/tuvi/evidence/S00/worker-e0b73ba-befuVkTt.

#### S00.06 · Kiểm thử sự cố và tích hợp tiếp

- A/C. tuvi-reports bàn giao Worker và runtime test cho phiên chính. 21 ca worker đạt. Chỉ log các sự kiện cho phép, không ghi args, traceback hay địa chỉ broker. Worker prefork 2, JSON, không backend, không remote control. Monitor gửi với expires=10, không retry task cũ. Docker kiểm chứng sau nâng cấp.
- D. Bổ sung kiểm tra cặp sent_us và success_us trong adapter. Ba ca đỏ khi mất một trường hoặc khoảng xử lý từ 10s, sau sửa 11 ca cùng 36 ca con đạt. Không chấp nhận kết quả không thể xuất hiện trong giao dịch Redis hợp lệ.
- E. Compile bytecode chưa đủ. Quan sát redis.asyncio import mất 5,31s khi Monitor 0,25 CPU bị tranh chấp. Tăng giới hạn lên 0,75 CPU, giữ timeout 3s và RAM 128 MiB. Trên f5bef11 ba lần healthcheck đầu 0,72–0,80s và Monitor khởi động bình thường. Worker 1 CPU và 512 MiB.
- F. 32 task sai có trường riêng đều bị từ chối, số client Redis giữ 12 trước và sau, không thấy giá trị đánh dấu trong log. S00.04 smoke đạt, kiểm tra Redis và PostgreSQL sau dừng/khởi động mất 6/7s. Hồi quy S00.05 Docker 2 ca đạt, 58,34s. Kiểm tra bổ sung tình huống Worker vẫn heartbeat nhưng nghe sai hàng đợi, giữ Monitor chạy thật.

#### S00.06 · Sau review lần 1

tuvi-review đọc e0b73ba..7178ee3 và bằng chứng, chưa đạt. Phiên chính xử lý P1 mất mã thoát Celery, P2 tín hiệu cũ sau dừng có kiểm soát, bảo vệ biến broker và kiểm log hai luồng. Phiên chính tiếp quản apps/worker/*.py và tests/unit/test_worker_runtime.py. Thử thêm tự restart sau tiến trình thoát lỗi, nhiều đợt kết nối, TTL số nguyên 10.0 theo JSON Schema. Không thay đổi hợp đồng, không ký.

#### S00.06 · Tài nguyên Docker thử nghiệm

Lượt api-committed trên b5c2580 lỗi exit 1 vì Docker báo hết dải subnet mặc định. Lượt review-outages bị ngắt sau quan sát degraded. Phiên chính đã dừng đúng project 2ae5fdce…, giải phóng sáu network rỗng của sáu ca delivery trong phiên sau khi đối chiếu nhãn, xác minh volume Redis còn nguyên. Phiên chính sở hữu thêm tests/integration/worker_network.py và tests/unit/test_worker_network.py để kiểm tra, trả lại riêng network rỗng của từng lần chạy S00.06, không đụng volume, secret, database hay project khác.

#### S00.06 · Kết quả sau sửa và hồi quy

- tuvi-review lần hai gỡ P1, không phát hiện lỗi chặn mới trong diff đã đọc. 6 ca đỏ gồm lỗi Celery trả 0 thay vì 1. cd71971 dùng trực tiếp Worker controller, thu hồi tín hiệu đúng phiên khi dừng có kiểm soát, từ chối ghi đè broker và backend, kiểm JSON log kể cả nhánh sai queue. Nhận 10.0 theo JSON Schema và loại 10.1. b5c2580 kiểm thêm stderr và lượng kết nối sau ba đợt. 4477f1b trả lại mạng thử rỗng, có 6 ca bảo vệ.
- Ngoài Git tại docs/tuvi/evidence/S00/worker-e0b73ba-befuVkTt. verified-static.log trên 4477f1b, exit 0. uv lock, sync frozen và pip check đạt. Ruff và format đạt trong 37 tệp ứng dụng, DB, kiểm thử và script. mypy 32 + 5 tệp. 95 ca đơn vị, 43 ca con, 7 tiền kiểm, npm lint, typecheck và 2 test Node đạt. Hai profile Compose config và git diff --check đạt. Ruff toàn kho còn 22 lỗi trên 6 tệp có từ e0b73ba, không sửa các kit tham khảo, tools hoặc tests/test_preflight.py.
- api-retry.log trên b5c2580, 2 ca Docker đạt exit 0 trong 64,30s. Đã đối chiếu đầu vào API, compose và test S00.05 không đổi so với 4477f1b. Ready 503 khi sai schema, DB mất hoặc bảng bị khóa (1.714–1.719 ms), vẫn 200 khi Redis dừng. Khôi phục PostgreSQL 6,52s, Redis 6,54–6,67s, API 6,44s. Không thay đổi OpenAPI, event, revision hoặc lock.
- verified-delivery.log trên 4477f1b, 1 ca đạt exit 0 trong 23,14s. 12 tranh chấp claim chỉ 1 thắng, 12 ghi đồng thời chỉ 1 thành công. Celery 6 bản sao, 1 success và 5 duplicate. 1 expired. Ba đợt 32 payload sai đều bị loại, 14 client trước và sau từng đợt. Soft/hard 4,96/8,13s, nhận probe mới thành công. Không thấy secret hay marker thử.
- verified-queue.log trên 4477f1b, 1 ca đạt exit 0 trong 116,69s. Docker tự restart đúng một lần sau khi chủ động tái hiện lỗi thoát. Worker nghe sai queue vẫn gửi heartbeat và Monitor vẫn phát. API lần lượt ghi nhận starting, degraded, unavailable ở 9,585s, 61,987s và 92,026s từ lúc bắt đầu phiên. Phục hồi sau sửa queue 7,461s. Shutdown 2,600s. Kiểm tra log, mã thoát, volume đạt.
- verified-outages.log trên 4477f1b, 2 ca đạt exit 0 trong 215,30s. Heartbeat 15,005s và probe 30,088s. Khi Monitor dừng, mẫu 59,216s còn healthy, 61,962s degraded, 88,805s vẫn degraded và 91,862s unavailable. Biên 60/90 chính xác kiểm bằng unit test. Từ lệnh bật lại đến mẫu healthy mới, Monitor 3,458s, restart Worker 6,672s, khởi động Redis 11,977s, khởi động Worker sau SIGKILL 7,612s. Restart có kiểm soát trả starting/null từ mẫu đầu ở 0,138s. Redis lỗi trả unknown/null. Live, ready tiếp tục 200. Tổng thể healthy chỉ khi bốn dịch vụ đều healthy. Thiếu auth 401, viewer 403, admin 200. Dừng cuối 2,501s, cả ba tiến trình thoát 0.
- Giới hạn giám sát. SIGKILL không thể chạy shutdown hook. Tại mẫu 31,006s sau thành công cuối, API vẫn healthy trong cửa sổ phát hiện, số kết nối Worker 0 và có task chờ. Ca này chủ động bật lại Worker khi quan sát thấy task chờ. Không suy ra phát hiện tức thời. Thử tự restart kiểm riêng bằng mã thoát lỗi. Chỉ hỗ trợ một Worker prefork 2 trên project. Không suy ra không rò rỉ dài hạn từ ba đợt tải ngắn.
- Review bổ sung cd71971..4477f1b không phát hiện chặn mới, yêu cầu chứng minh mạng được trả lại và đề nghị kiểm driver, scope, ID. Sau 6 ca đỏ, b93cf55 kiểm bridge local, ID trùng, đối chiếu lại danh sách mạng không lọc và volume. 13 ca helper đạt. bridge-static.log trên b93cf55 ghi SHA và 102 unit + 43 ca con, 7 tiền kiểm, 2 Node, Ruff, format, mypy, npm lint/typecheck và Compose config đều đạt exit 0. bridge-delivery.log đạt exit 0 trong 20,49s, ba đợt 13→13 client, timeout mềm 4,96s và cứng 8,08s. network-proof.log đối chiếu độc lập 4 mạng vắng và 6 volume còn nguyên cho verified-delivery, verified-outages, verified-queue, bridge-delivery. Không còn container tuviqa chạy. Phần thay đổi sau 4477f1b chỉ liên quan kiểm thử dọn mạng và tài liệu.
- Dừng tại S00.06. Sẵn sàng kỹ thuật để đề xuất S00.07 khi được giao. Gate S00 P0 Thiếu build. Chưa đủ hồ sơ NF-04 theo tháng, NF-06, HTTPS qua proxy, D01 và chữ ký có thẩm quyền. Không đổi review.json, không phát hành, không ký nghiệm thu.
