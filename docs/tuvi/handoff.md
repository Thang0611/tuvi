# Sổ bàn giao

Hiện trạng ngày 01/01/2027: mã đã có từ S00 đến S09 trên `feature/S07-deep-reading`, chủ dự án chưa nghiệm thu chính thức từ S06. Bước tiếp theo ở [roadmap.md](roadmap.md). Các mục bên dưới xếp theo thời gian, mục cũ mô tả trạng thái lúc ghi.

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

### S00.07 · Frontend Foundation từ dbf6f01

Hợp đồng trước phân công. Giữ OpenAPI, DB và sự kiện. Next.js App Router, / chuyển /internal/status. Trang chỉ hiện đăng nhập trước xác thực. Form Basic Auth qua GET /v1/internal/status cùng origin, xác thực và phân quyền tại FastAPI. Không lưu thông tin vào URL, Web Storage, cookie hoặc log. Web chỉ giữ header trong bộ nhớ của tab tới khi rời trang hoặc đăng xuất. Chỉ local/test qua 127.0.0.1, không đưa secret môi trường cho Web, không mở API, chưa triển khai HTTPS S00.08. S00 có NF-04, NF-06 theo plan và HLD 24, 26. D01, D02 chưa duyệt, dùng token đề xuất tại mục 07. Không triển khai S01.
- tuvi-planner chỉ đọc, đối chiếu phạm vi và giới hạn. tuvi-api và tuvi-reports chỉ đọc khi rà hợp đồng liên quan, không đổi backend. tuvi-review chỉ đọc diff và bằng chứng cuối.
- tuvi-web ghi apps/web/lib/status.ts và status.test.ts. Hàm parseStatus(input: unknown): SystemStatus | null, kiểu SystemStatus đúng JSON OpenAPI, export thêm ServiceStatus cho enum. Kiểm tra chặt, không lọt field lạ, không healthy khi mâu thuẫn. Viết test trước, dùng fixture contracts/examples.
- tuvi-devops ghi apps/web/Dockerfile, compose.web.yaml, .dockerignore và tests/unit/test_web_compose.py. File bổ sung dùng -f compose.yaml -f compose.web.yaml, service web build target runtime, cổng 3000 publish loopback host tự cấp 127.0.0.1::3000, mạng backend và mạng bridge riêng frontend chỉ web, không secret, không phụ thuộc API để khởi động. Next standalone .next/standalone/apps/web/server.js, Next config do phiên chính ghi. Build từ root npm run build -w apps/web, healthcheck /internal/status. Chỉ phiên chính chạy daemon.
- Phiên chính giữ apps/web/app/**, apps/web/lib/gateway*.ts, apps/web/{package.json,tsconfig.json,eslint.config.mjs,next.config.mjs,next-env.d.ts}, package.json, .gitignore, README.md, docs/tuvi/handoff.md, tests/integration/test_web_docker.py và tích hợp cuối. Test UI trước khi code, ảnh ngoài Git 360/390/768/1440, bàn phím, giảm chuyển động, 200%, lỗi và phục hồi. Không sửa review.json.
- Phiên chính giữ thêm tests/integration/web-browser.cjs chạy Chromium bằng Playwright cục bộ đã có. Kiểm tra trình duyệt với project Docker riêng. Không đưa test driver vào image hoặc dependency runtime. Không dùng CLI npx tải ngoài.
- Sau bàn giao, phiên chính tiếp quản status.ts, status.test.ts, Dockerfile web, compose.web.yaml, .dockerignore và tests/unit/test_web_compose.py. Giữ tests/integration/worker_network.py và tests/unit/test_worker_network.py để trả lại bridge frontend của project thử với kiểm tra tên, nhãn, ID, loại mạng và container như backend. Không thay đổi cách xử lý backend.
- Kết quả đầu. Parser, gateway và trang chưa có khi chạy ca đỏ. Sau triển khai 20 Node và 4 kiểm tra cấu hình đạt. Next build standalone đạt. Chọn ES2024 lib và hai khai báo URLPattern từ node:url để kiểm thư viện đầy đủ với TS 5.9. Không tắt strict hay skip kiểm tra kiểu. Gateway trả 502/504 đã lọc khi không có phản hồi hợp lệ từ API. Không thêm mã này vào hợp đồng FastAPI.
- Review lần một trên 590e8be phát hiện hai P1 về tín hiệu Worker quá cũ và diễn giải sai unknown, hai P2 về lỗi kết nối trước khi đăng nhập và locator alert. Phiên chính đã sửa tại 34f99dc. Đã tái hiện 3 lỗi Node trước sửa, sau sửa 23/23 đạt. Lượt Docker3 với Chromium đạt 2 ca trong 89,83s. Review lần hai đã gỡ hai P1, phát hiện thêm P2 focus khi vượt 192 byte. Phiên chính giữ thêm apps/web/lib/signin.ts và signin.test.ts, bổ sung kiểm tra request tới muộn và làm mới báo cáo khi trang mở lâu.

### Công cụ phát triển · Skill mã nguồn mở theo yêu cầu người dùng

- Phiên chính ghi docs/tuvi/handoff.md, README.md, AGENTS.md (lưu ý sử dụng skill), ops/skills.lock.json, ops/licenses/skills/*, skills-lock.json, tests/test_preflight.py và tám thư mục skill còn thiếu thuộc nhóm start trong .agents/skills. Giữ nguyên frontend-design có sẵn cùng mục khóa tương ứng và sáu skill nội bộ.
- tuvi-planner và tuvi-review chỉ đọc. Giới hạn trong công cụ của kho, không triển khai mốc, không đổi OpenAPI, lỗi, sự kiện, migration, quyền, phụ thuộc chạy hoặc nghiệm thu.
- Trước khi cài, tools/ci.py trả 1, sáu ca đạt và test_skills báo thiếu đúng tám tên. skills-lock.json chỉ có frontend-design khớp bản gốc, ops/skills.lock.json đang tắt cả 12.
- Kế hoạch và ma trận khớp 80 FR (46/21/13). Nhóm start được gợi ý ở 69 FR, verification-before-completion dùng chung. HLD trang 24 và 26 phù hợp với phạm vi S00 trong kế hoạch và phiếu, không thêm FR. Mục tiêu NF-04, NF-06 và quyết định D01 vẫn cần bằng chứng riêng.
- Đã đối chiếu 96 tệp của 9 skill với bốn kho tại đúng commit. Giữ nguyên frontend-design, nhập tám skill còn thiếu vào .agents/skills của dự án. Lưu giấy phép theo README, Vercel khai báo MIT ngay trong SKILL.md. Không chạy script của nguồn ngoài. Ba skill later vẫn tắt. tuvi-review kiểm độc lập nội dung so với ZIP và không phát hiện lỗi chặn trong phạm vi này.
- Sau cài, 7/7 tiền kiểm, 108 ca đơn vị Python với 43 ca con, 25/25 Node và git diff --check đạt, mã thoát 0. Kiểm tra YAML của 15 skill đạt. Trên bản sao tạm, cả 6 thay đổi thử đều bị phát hiện (sửa nội dung, thiếu tệp, sai commit, thêm skill later, cấp quyền chạy, tạo symlink). Log ngoài Git tại /tmp/tuvi-skills.Q24y4ad5. Chưa chạy E2E Docker, không đổi mã ứng dụng. S00 vẫn thiếu build, chưa ký hoặc chuyển mốc.

### S00.08 · Tích hợp local sau dc179e5

- Xác nhận docker4.log ở lượt S00.07 trước ghi 2 ca đạt trong 71,95 s. Kiểm lại trên toàn tuyến. Plan, ma trận, phiếu và HLD trang 24, 26 khớp NF-04 và NF-06, S00 không có FR riêng. Phiếu đề cập staging, D01 còn chờ nên chỉ thử local bằng dữ liệu tổng hợp. Không đổi review.json, OpenAPI, sự kiện, quyền DB hoặc migration, không phát hành.
- Hợp đồng thử. Ghép compose.yaml, compose.web.yaml, compose.edge.yaml. Chỉ edge mở 127.0.0.1::8443. Nginx mTLS cho cả trang lẫn API, admin/viewer do FastAPI kiểm từng GET. GET /v1/internal/status và /health/live, /health/ready đi thẳng API. 401/403/503 như cũ, lỗi upstream 502/504, ready không tới API trả 503, no-store và X-Request-ID. Web không công bố cổng. Độc lập với profile HTTP cũ.
- tuvi-planner và tuvi-review chỉ đọc. tuvi-devops ghi compose.edge.yaml, ops/nginx.conf, ops/scripts/init-tls.py, tests/unit/test_edge.py. tuvi-api ghi tests/integration/platform_db.py cho đối chiếu revision, backup và phục hồi vào DB thử cách ly. Phiên chính giữ tests/stages/S00/test_platform.py, tests/integration/test_web_docker.py, tests/integration/web-browser.cjs, tests/integration/platform_edge.py, README.md, ops/local.md, docs/tuvi/handoff.md, kiểm tra Docker, rollback và tích hợp. Giữ nguyên thay đổi skill trước phiên.
- Sau bàn giao, phiên chính tiếp quản các tệp S00.08 của tuvi-devops và tuvi-api để kiểm chứng phục hồi, lọc log và đối chiếu request_id. Dùng quyền CONNECT trên DB sao chép trong project thử theo bootstrap. Không đổi quyền trên DB gốc.
- Kiểm tra ban đầu thiếu ca HTTPS và 5 ca cấu hình chưa đạt. Sau triển khai, lượt đầu qua HTTPS đạt. Review phát hiện P1 thiếu CONNECT cho DB sao chép, P2 bỏ sót log container đã bị thay. Tái hiện lỗi thật bằng tuvi_api (restore-red.log, exit 1) và kiểm tra đối chiếu log chưa có (log-red.log, 1 lỗi). Sau sửa 6 ca edge đạt, 3 ca Web đạt trong 118,69 s, review đã gỡ P1 và P2. Hồi quy riêng API và worker đạt 5/5 trong 382,25 s. Các lượt này dùng cây làm việc từ dc179e5.
- Lượt QA sạch e99e236 có 1/2 ca lỗi. Sau khi dừng API, proxy trả 504 thay vì kỳ vọng cố định 502. Hai trường hợp kết nối lỗi và hết hạn đã có mã riêng trong hợp đồng proxy. Kiểm lại cặp mã HTTP, Content-Type và JSON tương ứng. Không đổi hành vi proxy hay điều kiện 503 dưới 2 giây của ready.
- Ngày 29/12/2026, bản sao Git sạch riêng 6c3fb1682aabfb9b4fa9fa937ee00183fae1b8dc đạt 2/2 ca S00 local, mã 0 trong 97,605 s. Không thay HEAD dc179e5 của nhánh làm việc. Đã đối chiếu 327 tệp trước khi ghi kết quả cuối. Xem docs/tuvi/evidence/S00/edge-dc179e5-TNCTQXPs/report.md, qa-final.bundle, ci-final.json, stage-final.log, verify.log, screens và SHA256SUMS ngoài Git.
- Ready qua HTTPS đạt 20/20, P95 tuần tự 18,98 ms. Khóa revision trả 503 trong 1,706 s. Phục hồi DB cùng cluster với 3 tài khoản trong 2,141 s. Quay lui ảnh API lỗi cấu hình về đúng ID ảnh gốc trong 6,850 s. Ba lượt đối chiếu log khớp. Mất API nhận 502, đã kiểm thêm 504 giả lập. 28 PNG hợp lệ ở bốn chiều rộng, đã xem trực quan bốn mẫu. Celery xử lý trùng, quá hạn, mất tiến trình con và phục hồi. Xác nhận 3 mạng đã trả lại, 3 volume còn nguyên.
- Trên bản sao sạch, 7 tiền kiểm, 114 unit và 43 ca con, Ruff, format, mypy, cấu hình Compose đạt mã 0. pytest mặc định 115 đạt, 43 ca con, 8 Docker bỏ qua mặc định đã chạy riêng qua các lượt. Trên cây làm việc, 25 Node, lint, typecheck, build, uv lock và pip check đạt. Rà soát độc lập mã và log cuối chưa thấy điểm chặn mới, chưa ký duyệt.
- Gate check S00 trả 1, hồ sơ PENDING. D01 chờ chủ kỹ thuật, chưa staging. Cần chọn commit thật, CI tin cậy, bằng chứng NF-04 theo tháng, đối chiếu NF-06 và người có thẩm quyền ký. Chưa kiểm mất cả cluster hay chuyển giữa hai bản phát hành. Không chuyển S01.

### S00 · Bản gửi rà soát ngày 29/12/2026

- Người dùng yêu cầu duyệt D01, đẩy mã, phát hành và triển khai S01. Phiên chính giữ sổ, ghi nhận ý kiến đồng ý phương án kỹ thuật local tại ops/local.md, chuẩn bị hồ sơ D01 ngoài Git gắn với commit gửi duyệt. Cần người phụ trách kỹ thuật độc lập ký trên máy riêng. Chưa có xác nhận cấu hình staging hay ngân sách ngoài local. Không đổi hợp đồng S00.
- Chỉ đẩy nhánh tính năng. Gate S00 còn chặn phát hành và nghiệm thu S01. Phần S01 độc lập được giao thực hiện trên nhánh riêng, không đưa vào bản S00, không công bố mẫu hoặc chính sách chưa duyệt.

### S01 · Triển khai độc lập từ db6bb62

- Phiên chính giữ docs/tuvi/handoff.md, cấu hình proxy, hợp đồng chung và kiểm thử trình duyệt. tuvi-planner và tuvi-review chỉ đọc. Mốc S00 chờ ký và kiểm tra gate. Chưa mở staging. D02 chưa có nội dung được duyệt, chỉ dùng fixture tổng hợp trong kiểm thử. Không tạo hồ sơ, đơn, lượt AI hay biểu mẫu S02.
- Hợp đồng S01. GET /v1/examples/default trả 200 {is_example:true,version:số nguyên dương,palaces:[{name,stars:string[]} ×12]}. GET /v1/pages/{slug} trả 200 {slug,version:số nguyên dương,title,body}. Slugs gioi-thieu, huong-dan, cau-hoi, lien-he, don-vi, dieu-khoan, rieng-tu, bang-gia, giao-nhan, hoan-tien. 404 NOT_FOUND khi thiếu, 503 CONTENT_UNAVAILABLE khi lỗi, {code,request_id}, no-store. Không có sự kiện. Migration 0002_public_content, lịch sử và quay lui, tuvi_api chỉ đọc. Không nạp sẵn nội dung.
- tuvi-api giữ apps/api, src/adapters/database.py, db, contracts, tests/unit/test_api.py, test_contracts.py, test_db_foundation.py, test_system_health.py và test_content*.py. tuvi-web giữ apps/web/app và apps/web/lib cho trang /, /mau, /thong-tin/{slug} và kiểm thử Node. Phiên chính giữ README.md, ops/nginx.conf, tests/integration, tests/stages/S01, cấu hình build nếu cần, kiểm thử và tích hợp. Không đổi luồng xác thực nội bộ.
- S00 đã đẩy lên origin/feature/S00-platform-foundation tại db6bb62615376a69c79eb40107a623adba517741. Chạy lại trên clone sạch đạt 2/2, exit 0 trong 96,621 s. Hồ sơ ngoài Git tại docs/tuvi/evidence/S00/db6bb62-local. Theo xác nhận người dùng, D01.json ghi nguyenhuuthang đồng ý cấu hình local, chưa có chữ ký xác minh hoặc TUVI_TRUST. Người dùng bỏ qua staging. GitHub Release chờ gate. Không tự ký hay gắn tag phát hành.
- Phiên chính tiếp quản thêm ops/scripts/smoke-compose.sh, tests/unit/test_s01_proxy.py và .dockerignore để cập nhật revision, kiểm tra định tuyến và build. QA-02 trong HLD nhắm FR-13–16, chỉ kiểm phần trình bày mẫu tại đây. QA-08 kiểm phần FR-77. Nhập và giữ nháp ở S02, trình vẽ thật ở S03 và đơn hàng ở S09 vẫn là phụ thuộc sau S01.
- Phiên chính tiếp quản mã API đã bàn giao và tests/stages/S00/test_platform.py để tách trình chạy chung vào tests/stages/docker_case.py, giữ điều kiện bắt buộc chạy đủ test.
- Phiên chính tiếp quản các tệp Web sau bàn giao. Bài thử đầu qua HTTPS đạt 1/1 trong 40,36 s. Thử discovery cách ly phát hiện thiếu đường dẫn gốc khi import lớp kiểm thử chung. Đã bổ sung đường dẫn từ vị trí tệp kiểm thử.
- Hồi quy API Docker và Web HTTP chạy lại đạt 3/3 sau một lần bị ngắt. Pytest mặc định đạt 131 ca và 43 ca con, 9 ca Docker cần bật riêng. Tiền kiểm 7/7, Node 29/29, lint, typecheck, build, Ruff và mypy mã 0. Chạy lại S00 và S01 theo SHA sạch bằng tools/ci.py, lưu log riêng dưới docs/tuvi/evidence/S01. Chưa dùng bằng chứng local để thay chữ ký CI hoặc phê duyệt D02.
- Rà soát độc lập 9abe3c4 xác nhận log đúng SHA, ảnh ở bốn độ rộng, chưa thấy lỗi về quyền hoặc migration. S00 đạt 2/2, S01 đạt 1/1, bộ kiểm tra worker riêng đạt 3/3. Phát hiện lỗi FR-02 do so tên cung theo chuỗi gốc. Tái hiện ba lỗi API và ba lỗi Web với khoảng trắng và Unicode tổ hợp. Đã chuẩn hóa NFC và khoảng trắng khi so sánh, giữ nguyên văn bản nguồn. Chạy lại đạt ba ca API và 32/32 ca Node. Cần kiểm lại SHA sau sửa, D02 và hồ sơ S00 vẫn chờ duyệt.
- Rà soát lại fdc4dea xác nhận ba ca ban đầu đã được sửa. Với U+FEFF và U+0085, hai bộ kiểm tra vẫn xử lý khoảng trắng khác nhau. Đã tái hiện riêng một lỗi ở mỗi phía và đồng bộ về Unicode White_Space cộng BOM khi so tên cung. Kiểm tra lại 5/5 ca tên cung API, 34/34 ca Node và lint đạt mã 0. Giữ nguyên nội dung nguồn, chưa duyệt D02 hoặc phát hành.
- Rà soát độc lập 2aec7e8 xác nhận hai ca Unicode và mẫu hợp lệ. S00 đạt 2/2. Một lượt S01 hết hạn chờ cảnh báo sau khi rời trang 404. Log chỉ có yêu cầu 503 từ đầu dò, chưa thấy yêu cầu thứ hai từ trình duyệt. Chưa xác định nguyên nhân trình duyệt. Bổ sung kiểm tra tiêu đề 404, quay về qua liên kết thật và kiểm tra trực tiếp mã 503 cùng JSON của yêu cầu từ trang mẫu trước khi kiểm cảnh báo. Giữ nguyên thời hạn chờ.
- Trên 2bc9787, cả lượt song song và tuần tự đều hết hạn 60 giây. Theo dõi riêng xác định Playwright nhận 503 rồi dừng tại response.json() trước khi kiểm cảnh báo. Đầu dò HTTPS trong tests/integration/content.py đã kiểm JSON và CONTENT_UNAVAILABLE. Trình duyệt kiểm thêm HTTP 503, Retry-After bằng 5, cảnh báo, thử lại và nội dung sau phục hồi. Không tăng timeout. Chạy lại đủ bảy bước đạt 1/1 trong 37,80 s.

### S02 · FR-03–09, từ c183442
- Phiên chính quản lý sổ bàn giao, README.md, docs/tuvi/decisions.md, ops, .dockerignore, tests/integration, tests/stages/S02, tests/unit/test_s01_proxy.py và test_edge.py. tuvi-planner và tuvi-review chỉ đọc. HLD trang 24 giới hạn NF-06 tại đây ở form, bốn chiều rộng, bàn phím, nhãn, giảm chuyển động. Trang 26 QA-01 gồm cả FR-10–12 và 200 mẫu chuyên gia, vượt S02. Không có mẫu ký duyệt. Không triển khai staging, S03 hoặc phát hành.
- Người dùng duyệt D01, D02 và miễn chữ ký điện tử cho hai quyết định này. Ghi riêng phê duyệt thủ công ngoài Git, không tự ký hoặc thay thế chứng thực CI, rà soát độc lập hay quyết định D03. D03 đang chờ. Chỉ local/test tổng hợp có nguồn, chặn Tý và ngoài miền, không suy giờ.
- Hợp đồng chốt. Local/test POST /v1/charts/preview JSON theo architecture mục preview, solar date YYYY-MM-DD, is_leap_month false, lunar thay cả hai bằng lunar {year,month,day,is_leap_month}. zone Asia/Ho_Chi_Minh, sex male|female, target_year 1900..2100, system tuvi. time {kind:exact|estimated,local:HH:mm} hoặc {kind:branch,branch:suu|dan|mao|thin|ti|ngo|mui|than|dau|tuat|hoi|ty_early|ty_late} hoặc {kind:unknown}. nickname tùy chọn 1..60 ký tự, context tùy chọn {work?:studying|working|other,relationship?:single|partnered|other}. Không ghi bối cảnh vào đầu vào tính. Không nhận trường dư.
- 200 {preview_id:uuid,solar:YYYY-MM-DD,lunar:{year,month,day,is_leap_month},hour_branch: mã như trên hoặc null,time_precision:kind,calendar_version:string,rules_version:"pending-d03",warnings:string[] tiếng Việt,expires_at:ISO UTC,can_create:false}. POST /v1/charts/preview/delete {preview_id} trả 200 {deleted:true}. Cả hai POST yêu cầu X-Tuvi-Preview: 1, application/json. Cookie tuvi_guest ngẫu nhiên HttpOnly Strict Secure chỉ qua HTTPS, không ghi URL. Lỗi {code,field,message,request_id} 422 INVALID_DATE, INVALID_TIME, UNSUPPORTED_DATE, RULE_PENDING, VALIDATION_ERROR, field date|lunar|time|zone|sex|nickname|context|target_year|body. 404 NOT_FOUND khác phiên, 410 PREVIEW_EXPIRED, 503 PREVIEW_UNAVAILABLE, 403 FORBIDDEN. Không sự kiện. Migration 0003_previews. pgcrypto trên PostgreSQL có sẵn, khóa từ bí mật phiên ngẫu nhiên riêng, DB chỉ lưu hash phiên và bản mã. TTL 24h, xóa nháp cũ khi sửa, chống phản hồi cũ. Không xuất dữ liệu thật.
- tuvi-engine giữ src/domain, tests/unit/test_calendar.py, docs/tuvi/calendar-s02.md. Giao diện src.domain.calendar.preview_fields(payload: dict[str, Any]) -> dict[str, Any] gồm solar, lunar, hour_branch, time_precision, calendar_version, rules_version, warnings, can_create. CalendarError(ValueError) có code, field, message. Miền thử năm âm 2023 (nhuận tháng 2), thêm năm âm 2000 nếu đối chứng được. tuvi-api giữ apps/api, src/application, src/adapters, db, contracts, tests/unit/test_api.py, test_contracts.py, test_db_foundation.py, test_system_health.py, test_content_db.py, test_preview*.py. tuvi-web giữ apps/web/app và apps/web/lib. Trang chủ giữ link /mau và 10 link cũ, mở form ở /, nháp trong bộ nhớ, không dùng storage. Ưu tiên HTTPS mTLS.
- Phiên chính giữ thêm compose.yaml cho mount db/crypto.sql chỉ đọc. Ví dụ 23:10 trong kiến trúc bị chặn theo D03. Phạm vi thử hai năm âm 2000, 2023 tùy đối chứng.
- Sau bàn giao, phiên chính tiếp quản các tệp Web, API, DB và kiểm thử liên quan. Đã đối chiếu 25 tháng, kiểm tra hai chiều 738 ngày. Docker S02 lần đầu thiếu preview-browser.cjs, sau bổ sung đạt 1/1 trong 71,46 giây. Rà soát độc lập phát hiện phản hồi có ngày khác vẫn có thể qua kiểm tra Web. Bổ sung ca sai ngày, cờ nhuận, loại giờ, khung giờ, giữ nháp khi mở mẫu và hai tab.
- Đã tái hiện 1 ca Node lỗi xác nhận sai đầu vào. Web kiểm lại ngày gốc, cờ nhuận, cách nhập giờ và địa chi nhập trực tiếp, giữ phép đổi lịch tại API. Chạy lại đạt 40/40. Pytest mặc định đạt 202 ca, 43 ca con, bỏ qua 10 ca cần bật riêng. Bổ sung kiểm log PostgreSQL, kiểm ngày giả và thu hồi bridge thử sau khi dừng dịch vụ. Sẽ chạy lại S00–02 trên commit sạch và lưu biên nhận ngoài Git. Chưa thử bàn phím ảo trên thiết bị thật, staging hoặc đo SLO tháng. D03, 200 mẫu chuyên gia QA-01 và hồ sơ nghiệm thu độc lập còn thiếu.
- fcb8297 được rà soát lại, Web từ chối kết quả sai ngày, 27 mốc sóc và 25 tháng khớp hai nguồn. Docker S00 đạt 2/2 và S01 đạt 1/1 sau khi chạy lại do hết dải mạng. API và Web HTTP đạt 3/3. S02 dừng ở tab thứ hai do browser.newPage() chỉ hỗ trợ một trang trong phiên ngầm định. Chuyển sang browser.newContext() để mở các tab cùng phiên và kiểm lại cả ba mốc. Chỉ dùng log và biên nhận trùng SHA cho lần kiểm cuối.

### S03 · FR-10–14, từ 77a2be0
- Phiên chính giữ sổ, README.md, compose.yaml, ops, .dockerignore, tests/integration, tests/stages/S03, tests/unit/test_s01_proxy.py và test_edge.py. tuvi-planner và tuvi-review chỉ đọc. D02 đã duyệt thủ công cho bản thử tại c183442. D03/D04 chờ, không diễn giải thành duyệt S02. Không phát hành. HLD 24 NF-06 và 26 QA-01/02 khớp plan, phần đổi năm và ảnh thuộc S04. Chưa có đáp án chuyên gia.
- tuvi-engine giữ src/domain/chart.py và tests/unit/test_chart.py. tuvi-api giữ apps/api, src/adapters, src/application, db, contracts, tests/unit/test_{api,contracts,db_foundation,system_health,preview*,chart_api*,chart_db*}.py. tuvi-web giữ apps/web. Mỗi vai trò viết và chạy ca lỗi trước sửa. QA tích hợp do phiên chính chạy trên project cách ly.
- Chốt trước song song. CHART_FIXTURE_ENABLED=1 chỉ local/test, mặc định tắt. Chỉ đầu vào tính đúng contracts/examples/preview-solar.json (bỏ nickname và context) mới nhận can_create:true, rules_version:"fixture-s03-v1", cảnh báo mẫu tổng hợp không phải lá số thật. Còn lại giữ S02. Cookie Path=/v1/charts. POST /v1/charts theo architecture 09, UUID chuẩn, confirmed:true, X-Tuvi-Preview: 1, Idempotency-Key UUID, 201 {chart_version_id,status:"ready",links:{self}}. GET /v1/charts/{id} cùng cookie và HTTPS, 200 {chart_version_id,...facts}. 403 FORBIDDEN, 404 NOT_FOUND, 410 PREVIEW_EXPIRED, 409 RULES_CHANGED hoặc IDEMPOTENCY_CONFLICT, 422 VALIDATION_ERROR hoặc RULE_PENDING, 503 CHART_UNAVAILABLE cùng vỏ lỗi preview. Không sự kiện. 0004_charts, giao dịch khóa preview, duy nhất mỗi preview và mỗi cặp phiên/khóa, mã hóa, xóa theo preview, đọc cũ khi tắt tạo.
- Giao diện Python src.domain.chart có RULES_VERSION, supports(birth: dict[str,Any])->bool, build_chart(birth: dict[str,Any])->dict[str,Any], validate_chart(facts: dict[str,Any])->None, sai ném ValueError. birth là data["input"]. facts gồm is_example:true, rules_version, calendar_version, target_year:int, heaven:{can_chi,polarity,nap_am,cuc,menh_lord,than_lord,menh_cuc,age:int} (còn lại string), palaces mảng 12 theo địa chi từ Tý, mỗi cung {id,name,branch,body:boolean,stars:[{name,kind:"major"|"minor"|"transit",brightness:string}],markers:string[],trine:[id,id],opposite:id}. id slug ascii (menh, quan_loc, tai_bach, thien_di...), branch là nhãn tiếng Việt. Chỉ fixture minh họa, không suy quy tắc. Web dùng nút "Mở lá số mẫu", data-palace=id trên 12 nút, aria-pressed, data-star=name trên sao trong nút, data-relation="trine"|"opposite" khi liên hệ, data-chart trên vùng đọc, không tự tính lại vị trí.
- Tái hiện lỗi trước sửa proxy và revision (2 lỗi, 8 đạt, mã 1). Sau sửa 10/10 đạt, mã 0. docker compose config -q với hai overlay đạt. Cookie khách đổi từ /v1/charts/preview sang /v1/charts để gửi cùng phiên qua HTTPS cho thao tác tạo và đọc. Thử bằng phiên mới.
- Phiên chính giữ thêm .env.example và tests/unit/test_compose.py để kiểm cờ tạo mẫu tắt mặc định. E2E chạy trên ảnh trước khi có migration 0004 đã tái hiện thiếu bảng tuvi.chart_versions. Không đụng project đang chạy của người dùng.
- Engine bàn giao 56 ca S03, 42 hồi quy lịch. Đã kiểm lại cùng proxy và Compose, 117/117 đạt (0) sau sửa ca cờ mặc định. Smoke Compose nâng đến 0004_charts trên project mới và giữ dữ liệu thử khi khởi động lại Redis 7 s, PostgreSQL 6 s (0). Kiểm tra D02.json ghi APPROVED ngày 29/12/2026 cho c183442, là tổ tiên của 77a2be0. README và mục 07 kiến trúc còn mô tả cũ, áp dụng decisions.md. Không thay đổi hồ sơ duyệt.
- Sau bàn giao engine, phiên chính tiếp quản src/domain/chart.py và tests/unit/test_chart.py. FR-14 sinh quan hệ từ vị trí địa chi theo bất biến đã kiểm, tránh khai báo lặp từng liên kết. Giữ nguyên vị trí và toàn bộ JSON mẫu.
- Phiên chính giữ thêm tests/unit/test_web_compose.py. Tái hiện hàm sinh liên hệ còn thiếu. Sửa kỳ vọng sai trong ca đảo thứ tự (Mão đối Dậu), kiểm lại 99/99 engine và lịch, Ruff và mypy đạt mã 0.
- Sau bàn giao API, phiên chính tiếp quản các tệp backend. Hợp đồng OpenAPI 1.3.0. Đã sửa kiểm tra Optional trên kết quả PostgreSQL, chạy lại mypy 52 + 12 tệp, Ruff và format 64 tệp, tiền kiểm 7/7, API chart/DB/hợp đồng 29/29, mã 0. API Docker 2/2 trong 62,03 s. Có 1 lỗi thiếu TSX của lib trong Docker build context, sau sửa hồi quy Web Compose 4/4 (0).
- Web bàn giao. Phiên chính tiếp quản apps/web. Sau khi thêm kiểm tra trường dư, tuổi và phiên bản lịch, tái hiện 2 lỗi xác thực phản hồi Web rồi chạy lại lint, typecheck, 50/50 Node và build đạt (0). Docker E2E thử trước commit đạt 1/1 trong 88,37 s gồm thử lại sau 503, bốn lệnh tạo đồng thời, quyền hai phiên, xóa, hết hạn, lưới và danh sách, 12 cung cùng đường nối, 4 viewport. Bổ sung kiểm trạng thái đang tải. Hồi quy Worker Docker 3/3 trong 343,91 s (0). Lượt tuvi-review đầu dừng do hạn mức, chưa có kết luận. D03, D04, 0/200 đối chứng chuyên gia, thiếu hồ sơ mốc trước. Chưa nghiệm thu. Cần kiểm lại trên SHA sạch.
- Trên da9ee0c, tuvi-review xác nhận D02 bản thử, phát hiện dữ kiện bị thay vẫn được hiển thị, proxy trả sai lỗi mã lá số và nguy cơ cookie cũ che phiên mới. Phiên chính tiếp quản sửa và kiểm lại cả ba. Đã tái hiện 6/6 biến thể Web sai, kiểm tra thiếu route và hai đường dẫn cookie. Hồi quy da9ee0c đạt S00 2/2, S01–S03 mỗi mốc 1/1. S02 từng timeout lúc đóng Node sau đủ ba bước, bật theo dõi đóng phiên rồi chạy lại chuẩn đều đạt, chưa xác định nguyên nhân. Không tăng timeout. Chạy Docker tuần tự do dải mạng hạn chế.
- Sửa sau review. Web chỉ hiển thị phản hồi khớp mẫu hợp đồng theo phiên bản, không sửa dữ kiện. Proxy chuyển mã sai dạng abc để API trả 422. Preview thu hồi cookie đường dẫn cũ. Đã chạy lại 63 ca API/DB, 51 ca Node, lint, typecheck, build đạt (0). Thêm E2E kiểm cookie cũ trong Chromium và HTTP 422 qua proxy. Bằng chứng sau commit theo SHA trong docs/tuvi/evidence/S03, lưu ngoài Git. Giữ quyết định mốc PENDING cho tới khi đủ chuyên gia, benchmark và chữ ký độc lập.
- Trên 455d3d8, tuvi-review kiểm lại 7 biến thể sai, mẫu đúng và cookie cũ. Hồi quy sạch S00 2/2, S01, S02, S03 mỗi mốc 1/1, 284 pytest và 43 ca con, Node 51/51, build đạt (0). Đã xác minh 20 PNG. Còn lỗi proxy với mã chứa dấu chấm hoặc ~. Tái hiện thêm @ và dấu hỏi đã mã hóa. Chuẩn hóa mọi đoạn không phải mã hợp lệ trước khi chuyển đến API để nhận 422. Kiểm lại các mã sai qua HTTPS và toàn bộ luồng S03. Chỉ dùng biên nhận trùng SHA của lượt cuối khi trình duyệt.
- Kiểm tra lỗi 400 trên localhost sau S03. GET dùng HTTP vào cổng TLS 8443 tái hiện 400 của Nginx. Đã thêm chuyển hướng 307 về trang chủ HTTPS cho GET với host loopback và giữ yêu cầu chứng thư khách. Đã tải lại edge localhost và kiểm HTTP 307, HTTPS có chứng thư 200, thiếu chứng thư 403, POST HTTP bị chặn với HTTPS_REQUIRED. API local hiện chạy bản 77a2be0 và schema 0003_previews. S03 kiểm trên project cách ly với 0004_charts. Wi-Fi dùng cấu hình riêng. Ca proxy 11/11, Ruff và mypy đạt. Lượt E2E đầu qua bốn bước rồi timeout khi đóng Node. Chạy lại E2E đạt 1/1 trong 35,79 s, mã 0. Bằng chứng trong thư mục S03 ngoài Git.
- Theo yêu cầu dev, S03 có overlay HTTP riêng trên loopback 127.0.0.1:8080, API opt-in chỉ trong APP_ENV=local. Project tuvis03dev dùng DB mới 0004_charts. Chromium qua HTTP xác nhận preview 200, tạo 201, đọc 200 với 12 cung và xóa 200. Host ngoài loopback trả 403. Kiểm thử Python theo nhóm 72/72. Tách cấu hình tuyến Nginx dùng chung và kiểm cú pháp HTTPS. Cổng S02 HTTPS và Wi-Fi sử dụng project cũ.

### S04 · FR-15–16, từ 51c4578 và thay đổi HTTP dev đang có
- Phiên chính tích hợp và giữ README.md, sổ bàn giao, ops/nginx-routes.conf, ops/local.md, compose*.yaml, tests/integration, tests/stages/S04 và các tệp apps/web/app/birth-form.tsx đang sửa HTTP dev. Bảo toàn thay đổi HTTP dev hiện tại. Planner và review chỉ đọc. Plan khớp FR-15/16, HLD 24 NF-06 và 26 QA-02. D03/D04 vẫn chờ, QA-01 chưa có mẫu chuyên gia. S04 chỉ thử với dữ liệu tổng hợp local/test.
- Hợp đồng trước khi chạy song song. GET /v1/charts/{id}/periods?year=2026|2027|2028. Dùng cùng điều kiện phiên, TLS hoặc HTTP dev của GET lá số, no-store. 200 {chart_version_id,year,age,period_id,version:"fixture-s04-v1",is_example:true,direction:"forward"|"reverse",major:{palace_id,start_age,end_age},minor:{palace_id},stars:[{palace_id,name,kind:"transit",brightness}]}. period_id dạng fixture-s04-v1-YYYY. Mỗi năm trả bộ dữ kiện riêng. Lớp 2027 giữ lưu tinh S03. 403/404/410/422/503 theo vỏ lỗi chart, 422 cho năm sai. Không migration, sự kiện hoặc dịch vụ ngoài.
- tuvi-engine giữ src/domain/periods.py, tests/unit/test_periods.py. Hàm for_year(chart_facts: dict[str,Any], year:int) -> dict[str,Any] trả hợp đồng bỏ chart_version_id. Fixture ba năm cố định, giả định minh họa rõ, không tự suy luật D04. tuvi-api giữ apps/api/main.py, apps/api/charts.py, contracts/openapi.yaml, contracts/examples/period*.json, tests/unit/test_contracts.py, tests/unit/test_period_api.py. Dùng db.read_chart hiện có để tái kiểm quyền và hạn trước khi trả lớp. Phiên chính điều chỉnh proxy để chuyển đúng một tham số year.
- tuvi-web giữ apps/web/app/chart-reader.tsx, apps/web/app/chart.css, apps/web/lib/periods.ts, apps/web/lib/periods.test.ts và các tệp liên quan chỉ của reader. Điều khiển năm, chống phản hồi cũ, giữ dữ kiện gốc, công tắc đại vận, tiểu vận, lưu tinh. Tích hợp ChartExport từ ./chart-export truyền chart:Chart (dữ kiện đang hiển thị), locked:boolean, identity?:{nickname?:string,birth?:string}, annotations?:Record<string,string[]> (nhãn đại/tiểu vận đang hiển thị theo palace ID). Reader nhận identity tùy chọn từ BirthForm do phiên chính nối.
- Phiên chính giữ apps/web/app/chart-export.tsx, apps/web/app/chart-export.css, apps/web/lib/chart-export.ts, apps/web/lib/chart-export.test.ts. Chia sẻ vị trí lưới với ChartBoard qua apps/web/lib/chart-layout.ts do phiên chính giữ, tiếp quản riêng khai báo tọa độ trong chart-board.tsx. Ảnh PNG màu/đơn sắc, văn bản, cùng mô hình đã lọc cho xem trước và xuất. Ẩn tên và ngày giờ mặc định, ẩn tuổi khi che ngày giờ. Cảnh báo khả năng suy ngược, tên tệp cố định, không upload, fallback sao chép thủ công. Phiên chính ghi bằng chứng ngoài Git và chạy QA.
- Chốt công tắc độc lập theo phiếu S04. API dùng `CHART_PERIODS_ENABLED` lúc tạo app. Web dùng `NEXT_PUBLIC_CHART_PERIODS_ENABLED` và `NEXT_PUBLIC_CHART_EXPORT_ENABLED` lúc build. Phiên chính giữ apps/web/Dockerfile, compose.web.yaml và bài thử Playwright/Compose. S04 không dùng staging hay dữ liệu thật theo D01.
- Phiên chính đã nối API, Reader và bản xuất S04. Bản xuất dùng dữ kiện đang hiển thị và tọa độ cung chung với lưới. Xuất PNG màu/đơn sắc và bản chữ trong trình duyệt, mặc định ẩn biệt danh, ngày giờ và tuổi. Chạy unit toàn kho 302 ca và 43 ca con, web 57 ca, preflight 7 ca, đều mã 0. Rà soát độc lập chạy 22 ca mã 0. Đã bổ sung kiểm danh sách lưu tinh chính xác trong SVG, cả hai kiểu PNG và dữ liệu ghi clipboard sau rà soát.
- Gate S04 trả mã 1 tại S00 do thiếu hồ sơ nghiệm thu trước. D03/D04 chờ, QA-01 chưa có mẫu chuyên gia. Bằng chứng thử dùng cây làm việc từ HEAD 51c4578, lưu ngoài Git trong docs/tuvi/evidence/S04, chưa ký hoặc dùng làm biên nhận CI. Chưa đóng mốc.
- E2E S04 qua Chromium, mTLS, API và PostgreSQL đạt 1 ca, mã 0. Đã thử quyền phiên, hết hạn, mất DB và phục hồi, đổi năm 10 lần, phản hồi đến muộn, PNG màu/đơn sắc, clipboard và bốn viewport. Log stage-local.log và ảnh web-51c4578-f1ab0b53 nằm trong hồ sơ local. Hai lần thử đầu dừng do thư mục Docker Buildx chỉ đọc và pool subnet mặc định đã cạn. Lần đạt chuyển cấu hình Docker sang /tmp và bổ sung hai subnet riêng cho project test. Bài thử đã dừng container và trả lại hai mạng đó.

### S05 · FR-17, FR-19–20, FR-22–23

- Phạm vi local/test, dữ liệu tổng hợp. Chủ dự án chọn chính sách thử D05 trong phiên làm việc. Hồ sơ lưu tới khi người dùng xóa, chỉ chủ đọc, bản xuất trả trực tiếp, chặn đọc ngay và dọn bất đồng bộ, không tạo bản sao lưu riêng. Lựa chọn áp dụng cho bản thử. Không mở hồ sơ thật. Phần staging/dữ liệu thật trong phiếu nhường cho D01. HLD trang 24/26 đối chiếu NF-06/QA-04.
- Phiên chính giữ apps/api/main.py, apps/api/preview.py, src/adapters/database.py cho revision, contracts, ops, Compose, README, sổ và kiểm thử tích hợp. Auth giữ apps/api/accounts.py, src/application/accounts.py, src/adapters/accounts.py, 0005_accounts.py và test auth mới. Hồ sơ giữ apps/api/profiles.py, src/application/profiles.py, src/adapters/profiles.py, 0006_profiles.py và test hồ sơ mới. Web giữ apps/web. Phiên chính giữ tích hợp worker trong apps/worker. Các tệp S04 đang sửa được giữ.
- Hợp đồng local S05. Bật bằng compose.accounts.yaml, cookie phiên tuvi_session HttpOnly, Secure, Strict tại /v1, yêu cầu JSON và X-Tuvi-Account: 1 cho ghi. Khi bật, preview cấp cookie khách tại /v1, thu hồi cookie cũ. POST /v1/auth/register {email,password}, /verify {email,code}, /recovery {email}, /reset {email,code,password}. Register/recovery trả 202 {accepted:true}, verify/reset 200 {ok:true}. POST /v1/sessions {email,password}, DELETE /v1/sessions {}, GET /v1/me. /me và POST phiên 200 {id,email}, DELETE 200 {ok:true}. Email thử chỉ example.test, mã vào hộp thư nội bộ DB cho QA, không trả mã qua HTTP. Dùng user id từ phiên.
- GET/PUT /v1/me/consents. PUT {purpose,granted}, purpose profile_storage, ai_processing, marketing. Trả {notice_version,choices (từ S07 là notice_versions, mỗi quyền một phiên bản):{profile_storage,ai_processing,marketing}} với lựa chọn boolean. POST /v1/profiles/claim {preview_id,name} trả 200 bản ghi tóm tắt {id,name,birth_date,created_at}. GET /v1/me/history?sort=newest|oldest|name&page=1 và POST /v1/me/history/search {search,sort,page} trả {items,page,has_more}; mỗi item theo tóm tắt. GET /v1/profiles/{id} trả tóm tắt và chart (JSON lá số hoặc null). PATCH {name} trả tóm tắt. POST /v1/profiles/{id}/export {password} trả JSON tải trực tiếp. DELETE /v1/profiles/{id} {password} trả 202 {id,status}, GET /v1/profiles/{id}/deletion trả {id,status}, status pending/completed. GET /v1/profiles/{id}/impact trả {chat,pairs,pdfs} số lượng các bản ghi hiện có, đều 0 ở S05. Xóa chặn đọc trong giao dịch và bản ghi chờ dọn cùng giao dịch. Worker gọi tuvi.purge_profile_batch() trả số đã xử lý. Chỉ có hàng đợi PostgreSQL, không phát event Redis S05. Lỗi chung {code,request_id}, 404 khi sai chủ, 401 khi không còn phiên, 403 thiếu đồng ý/xác thực lại thất bại, 409 xung đột, 422 dữ liệu không hợp lệ, 429 giới hạn, 503 phụ thuộc.
- Tích hợp sau tiếp quản ngày 30/12/2026, từ df59997. Sửa bảy lỗi chặn commit. `tests/unit/test_profiles_db.py` nhập `httpx` chưa cài, đổi sang `httpx2`. Migration 0005 và 0006 thiếu quyền đọc cho `tuvi_backup` nên `pg_dump` dừng ở bảng `accounts`; đã cấp SELECT trên bảng tài khoản, hồ sơ và sequence, giữ `tuvi.account_test_mail` ngoài quyền đọc và loại bảng này bằng `--exclude-table` trong lệnh sao lưu. Bốn test cũ lệch với S05: hợp đồng trạng thái, danh sách bảng khi hạ và áp lại migration, hai test cấu hình edge. ESLint báo liên kết `<a href="/">` trong thư viện hồ sơ, đổi sang `PublicLink`. Pha trình duyệt `account-ui` không có bước kiểm nên luôn đạt; đã thêm `tests/integration/account-browser.cjs`, trình điều khiển báo lỗi với pha lạ và `tests/unit/test_stage_phases.py` đối chiếu mọi pha gửi đi.
- Kết quả trên VPS với PostgreSQL 16 cục bộ. Unit 318 ca và 43 ca con, ruff, định dạng, mypy 69 tệp, preflight, ESLint, typecheck, web 60 ca và build đều mã 0. E2E S05 qua Chromium 151, mTLS, API và PostgreSQL 17 trong Docker đạt 1 ca, mã 0, chạy trên cây chưa commit từ df59997 với Playwright 1.67 cài ngoài dự án qua NODE_PATH. Chưa chạy lại E2E S00–S04. Chưa ký, chưa đóng mốc.
- Còn mở. Bản sao lưu nay chứa bảng tài khoản và hồ sơ đã mã hóa, cần chủ dự án chốt thời hạn giữ so với yêu cầu xóa trong D05. `tuvi_api` có quyền trực tiếp trên bảng S05, khác cách chỉ gọi hàm của S02–S04. Khóa hồ sơ là một bí mật dùng chung, chưa có mã khóa để xoay vòng.

### Tiếp quản · 30/12/2026, từ 51c4578 và cây chưa commit

- Phiên Claude Code tiếp quản từ Codex trên VPS. Lượt này chỉ đọc và chạy kiểm thử, chưa sửa mã ứng dụng. Đánh giá đầy đủ kèm bằng chứng tại [takeover-review-2026-12-30.md](takeover-review-2026-12-30.md).
- Chạy lại trên VPS với PostgreSQL 16 cục bộ. Unit 309 đạt, 5 lỗi, 43 ca con đạt; `tests/unit/test_profiles_db.py` không nạp được do import `httpx`. Web 60/60, typecheck và build đạt, ESLint 1 lỗi. Ruff đạt, mypy 1 lỗi. Chưa chạy lại Docker và E2E.
- Năm ca lỗi đều do S05 chưa tích hợp xong. Nặng nhất là `pg_dump` bằng `tuvi_backup` bị từ chối trên bảng `accounts` vì migration 0005 và 0006 thiếu quyền đọc.
- Điểm chặn sản phẩm: lịch, lá số và vận hạn vẫn là mẫu cố định; chưa có mã AI; API và cổng vào chỉ chạy được ở local/test. D03 và D04 chờ chủ dự án chọn trường phái và quy ước lịch.
- Cùng ngày, sau khi chủ dự án giao việc. Đẩy `feature/S03-chart-reader` lên GitHub. Commit S04 tại `df59997` trên `feature/S04-periods-export`, tách khỏi phần S05 bằng một worktree riêng và chạy lại 302 ca unit trên cây đó. Commit S05 tại `6bfe28c` trên `feature/S05-accounts-profiles`, chi tiết ở mục S05. Thêm `.github/workflows/ci.yml` chạy ruff, định dạng, mypy, toàn bộ `tests/unit` với PostgreSQL 17 và Redis, preflight, cùng lint, typecheck, test và build của web. Workflow Preflight cũ giữ nguyên.
- Kiểm lại trên bản sao sạch của `6bfe28c`. Mười một lệnh CI đều mã 0, gồm 318 ca unit, 43 ca con, 60 ca web và build. E2E S05 qua Chromium, mTLS, API và PostgreSQL 17 đạt 1 ca, mã 0. Ảnh và `stage-local.log` nằm ngoài Git tại docs/tuvi/evidence/S05/web-6bfe28c-10b79ba2. Bài thử đã dừng, và phiên này đã xóa container, volume và ảnh của hai project thử. Workflow CI mới chưa chạy trên GitHub vì nhánh chưa được đẩy; bước cài PostgreSQL 17 trên runner chưa được kiểm chứng.
- Chủ dự án chọn trường phái cho D04, ghi tại [decisions.md](decisions.md). Lớp nền là an sao đầy đủ theo Tam Hợp truyền thống Việt Nam, lớp luận giải là Tứ Hóa – Phi Tinh và Khâm Thiên Tứ Hóa. Bảng luật, phiên bản và nguồn đối chứng chưa có. D03 vẫn chờ. Chưa bắt đầu viết bộ lập lá số.

### E01 · Lịch và bộ lập lá số thật, 30/12/2026, từ 9a6b0ec

- Chủ dự án chỉ đạo không chặn trong giai đoạn phát triển và yêu cầu dựng bản thử trên một tên miền tạm của chủ dự án. Tên miền và thư mục triển khai ghi ngoài Git vì kho này công khai. Ghi tại [decisions.md](decisions.md). Nhánh `feature/E01-real-chart-engine`, chưa commit khi viết mục này.
- Chủ tệp. Phiên chính giữ `src/domain`, `src/application`, `apps/api`, `db`, `contracts`, `ops`, Compose, tests Python, README và sổ. Một tác tử web giữ toàn bộ `apps/web`. Hợp đồng `contracts/openapi.yaml` 1.6.0 và bốn ví dụ trong `contracts/examples` được chốt trước khi giao phần web.
- Miền. `lunar.py` quy đổi lịch Việt Nam 1900–2100, `tuvi_rules.py` chứa bảng luật `tamhop-vn-0.1-dev`, `tuvi_engine.py` an sao và tính lớp năm xem, `calendar.py` đổi dữ liệu nhập thành ngày giờ và cảnh báo, `chart.py` ghép bản chụp và kiểm cấu trúc, `periods.py` trả lớp vận. Hàm thuần, năm xem truyền tường minh.
- Đổi so với giai đoạn mẫu. Bỏ chặn giờ Tý và miền hai năm. `CHART_FIXTURE_ENABLED` thành `CHART_ENABLED`, mặc định bật. Migration `0007_real_charts` cho lưu bản chụp có `is_example` false. Đọc lá số không tính lại: bản chụp giữ bộ luật lúc lập, nên đổi bảng luật không làm hỏng lá số cũ. Một ca kiểm băm đầu ra buộc tăng `RULES_VERSION` khi kết quả đổi.
- Lỗi bắt được bằng test trong lượt này. Thuật toán ước lượng tuần trăng lệch một ở vài ranh giới, lộ ra ở 07/05/2054 khi chạy khứ hồi cả miền. Tháng nhuận không tồn tại bị báo `UNSUPPORTED_DATE` thay vì `INVALID_DATE` vì `CalendarError` là lớp con của `ValueError` và bị bắt nhầm. Lớp vận nhận năm 2101 ở tầng miền dù hợp đồng dừng ở 2100. Cả ba đã sửa và có ca kiểm.
- Đối chiếu độc lập do phiên đánh giá thư viện chạy, chỉ đọc mã: lịch khớp lunar-vn 73.384/73.384 ngày; bộ lập khớp 2.000/2.000 lá số ở các dữ kiện iztro và lasotuvi cùng đồng ý. Các điểm trường phái còn mở ghi dưới D04.
- Triển khai. Thêm `ops/nginx.public-test.conf`, `compose.public-test.yaml`, `compose.tunnel.yaml` và hướng dẫn `ops/public-test.md` (từ 31/12/2026 là [ops/production.md](../../ops/production.md)). Cổng vào giữ TLS, bỏ chứng thư client, chặn trang trạng thái nội bộ, giới hạn tần suất. Bí mật và tệp tunnel nằm ngoài Git.
- Bản thử công khai. Chạy bằng dự án Compose riêng `tuvitest` trên máy chủ dùng chung, qua một Cloudflare Tunnel riêng trỏ vào cổng vào của dự án. Không sửa máy chủ web, tunnel hay container của dự án khác. `APP_ENV=test`, trang có `noindex`, không có đăng nhập, chỉ dùng dữ liệu giả. Bản dựng lấy từ cây làm việc chưa commit trên `9a6b0ec`.
- Kiểm thử trên cây chưa commit, 30/12/2026. `pytest tests/unit` 478 ca đạt và 43 ca con, mã thoát 0. `ruff check`, `ruff format --check`, `mypy` (76 tệp) và preflight 7 ca đều mã thoát 0. Web: lint, typecheck, 72/72 test và build đều mã thoát 0. Docker với Chromium: 7 ca vòng đời S00 web, S00 HTTPS, S01, S02, S03, S04, S05 đều đạt. Ba kịch bản trình duyệt `preview-browser.cjs`, `chart-browser.cjs`, `period-browser.cjs` đã viết lại theo lá số thật: đối chiếu mọi sao của phản hồi với màn hình, giờ Tý muộn, tứ trụ, phi hóa của cung Thân, lưu tinh và lưu tứ hóa trong bản xuất, tứ trụ và tuổi bị ẩn khi xuất mặc định.
- Giới hạn của bằng chứng Docker. `tools/ci.py Sxx` từ chối cây chưa sạch, nên các ca trên chạy trực tiếp bằng `pytest tests/integration/test_web_docker.py::<ca>` với đúng biến môi trường của mốc. Không có biên nhận mốc nào được tạo. Các thư mục `docs/tuvi/evidence/S0x/web-9a6b0ec-*` sinh ngày 30/12/2026 mang mã `9a6b0ec` nhưng chụp từ cây đã sửa, không phải từ commit đó. Lần chạy S02 đầu tiên hỏng do ca kiểm đặt sai kỳ vọng `can_create` khi `CHART_ENABLED=0`; sửa ca kiểm rồi chạy lại đạt.
- Trên bản thử công khai đã đi trọn luồng bằng Chromium ở 1440 và 390 px với hai ca: dương lịch 1990 nam giờ Tý muộn xem năm 2026, âm lịch 10/2 nhuận 2023 nữ giờ Ngọ xem năm 2040. Kết quả: đối chiếu đúng, 12 cung, không tràn ngang, đổi năm và mở chi tiết cung chạy được. Một lỗi 404 ở console xuất hiện ở lượt tải đầu tiên của mỗi phiên trình duyệt. Nguyên nhân: trang không có biểu tượng, nên trình duyệt tự hỏi `/favicon.ico` và nhận 404. Lỗi có từ trước E01, chưa sửa vì biểu tượng thuộc phần thương hiệu D02.
- Tác tử web báo ba điểm chưa xử lý. Lỗi 422 chỉ trả `field` là `lunar` hoặc `date`, nên giao diện phải đoán ô sai. `tu_hoa.table` trùng với `options.tu_hoa`. Bản xuất mặc định ẩn ngày giờ sinh, tứ trụ, căn cứ an sao và tuổi, nhưng `heaven.can_chi`, nạp âm và can của các cung vẫn cho biết năm sinh trong chu kỳ 60 năm; cần chủ dự án quyết.
- Chủ dự án trả lời bốn câu hỏi ngày 30/12/2026, ghi tại [decisions.md](decisions.md): giữ bản thử ở tên miền con; commit phần E01 và đẩy ba nhánh `feature/S04-periods-export`, `feature/S05-accounts-profiles`, `feature/E01-real-chart-engine`; các điểm trường phái theo bảng Việt Nam, không theo sách đang có, sách sẽ cập nhật rồi mới đưa vào RAG; bản xuất không ẩn Can Chi năm và nạp âm. Không quyết định nào làm đổi đầu ra của bộ lập, nên `RULES_VERSION` giữ nguyên.
- Đẩy và CI, 30/12/2026. Ba nhánh đã lên GitHub. Lần chạy CI đầu tiên đạt ở `eff8705` của nhánh E01 và `9a6b0ec` của nhánh S05: job Python (lint, định dạng, kiểu, unit, preflight) 14/14 bước, job Web (lint, kiểu, test, build) 11/11 bước. Nhánh S04 ở `df59997` chưa có tệp CI nên chỉ chạy Preflight, đạt. Bản thử công khai được dựng lại từ `eff8705` và đi lại trọn luồng bằng Chromium ở 1440 và 390 px.
- Còn nợ. Chưa có biên nhận mốc cho bất kỳ lần chạy nào ở trên. D03, phần duyệt bảng luật của D04 và QA-01 (0/200 mẫu chuyên gia) chưa xong, nên mọi lá số mang trạng thái `unverified`. Bảng luật cần đối chiếu với sách Tam Hợp Việt Nam in, hiện chưa có trong kho. Các đoạn mô tả hành vi "chỉ lá số mẫu" trong README và `ops/local.md` của S02–S04 chỉ mới có ghi chú thay thế ở đầu mục, chưa viết lại.

### Quy trình · Bỏ biên nhận mốc, sổ kiến thức, tra cứu nguồn sách, 30–31/12/2026, từ 8ad4d65

- Chủ dự án giao ba việc, ghi tại [decisions.md](decisions.md): bỏ biên nhận mốc nhưng vẫn phải đạt đủ; ghi lại mọi kiến thức chưa kiểm chứng để sau này huấn luyện và xác minh bằng bộ kiến thức chuẩn; tìm nguồn sách uy tín thay tài liệu đang có và đối chiếu nhiều nguồn.
- Chủ tệp. Phiên chính giữ `tools`, `tests/test_preflight.py`, `tests/stages/docker_case.py`, `tests/integration/test_web_docker.py`, README, AGENTS.md và `docs/tuvi`. Năm tác tử tra cứu chỉ đọc mạng và ghi ghi chú ra ngoài kho, không sửa tệp nào trong kho.
- Bỏ biên nhận. `tools/ci.py` nhận một hay nhiều mốc hoặc `all`, tự bật `TUVI_Sxx_TEST`, không đòi `--issuer`, `--run` hay cây sạch, in một dòng mỗi mốc và một dòng tổng kết có mã commit. Khi chạy nhiều mốc, mỗi mốc chạy trong tiến trình riêng vì các bộ thử có thể trùng tên mô-đun; lỗi này lộ ra ở ca kiểm mới trước khi sửa. `tools/tuvi_gate.py` chỉ còn kiểm kế hoạch 21 mốc và lệnh `status` liệt kê mốc có bộ thử; lệnh `init`, `check` và phần kiểm chữ ký đã gỡ. `tools/quality.py` giữ `required`, `validate_plan` và `benchmark`. Thư mục bằng chứng sinh từ cây chưa commit mang hậu tố `-dirty`.
- Ca kiểm. Tiền kiểm thay ca hồ sơ có chữ ký bằng bốn ca: thiếu bộ thử trả mã 2; mốc đạt không cần biên nhận; lỗi, bỏ qua hoặc không có ca đều làm `all` trả mã 1; `status` liệt kê đúng mốc có bộ thử và từ chối `init`, `check`.
- Kết quả trên `8ad4d65` cộng thay đổi chưa commit. Tiền kiểm 9 ca đạt. `tools/ci.py all`: S00 2 ca, S01 đến S05 mỗi mốc 1 ca, tổng 7 ca Docker với Chromium, mã thoát 0. `pytest tests/unit` 478 ca và 43 ca con, mã thoát 0. `ruff check`, `ruff format --check`, `mypy` 76 tệp đều mã thoát 0. Web không đổi nên không chạy lại lint, test, build của web. CI GitHub chưa chạy cho các thay đổi này vì chưa đẩy.
- Sổ kiến thức. [knowledge-register.md](knowledge-register.md) có 57 mục theo nhóm lịch, khung lá số, phụ tinh, độ sáng, Tứ Hóa, lớp năm xem, hiển thị và luận giải. Mỗi mục ghi quy tắc máy đang dùng, kết quả đối chiếu đã có với hai thư viện và thứ cần để kiểm chứng. Chưa mục nào đã kiểm chứng. Bốn mục không khớp trọn thư viện nào và cần kiểm trước: Thiên Giải, Thiên Khôi và Thiên Việt, Lưu Hà, Hỏa Tinh và Linh Tinh. Mệnh chủ chỉ khớp iztro 14,2% vì khác cách tra.
- Tra cứu nguồn sách, 30–31/12/2026. Năm hướng: sách Tam Hợp Việt Nam, đối chiếu sao theo năm, đối chiếu độ sáng và các vòng sao, nguồn Tứ Hóa Phi Tinh, nguồn lịch âm. Ghi chú và báo cáo lưu ngoài Git. Tóm tắt nằm ở cuối sổ kiến thức. Không nguồn nào là sách giấy; sách Việt Nam đọc qua bản đánh máy lại, bản chụp, OCR và trích dẫn diễn đàn.
- Phát hiện cần chủ dự án quyết, ghi tại decisions.md: ô Nhâm hóa Khoa của bảng mặc định trái với bốn sách Việt Nam đọc được; hàng Canh sách Việt chia đôi; tên `trung_chau` gọi sai; lịch trước 1968 tính theo múi +7 lệch với bảng lịch sử ở 21 tháng và ba năm nhuận. Phiên chính đã chạy lại thuật toán của kho ở múi +7 và +8: phép tính thuần múi +8 cho 25 tháng, thừa bốn tháng so với bảng lịch sử (24/04/1906, 18/11/1914, 04/02/1916, 11/11/1920), nên con số "25 tháng, bốn ngày Tết" phiên chính báo trước đó là số của phép tính múi +8, không phải số lệch so với lịch đã dùng. Chưa đổi bảng luật hay bộ lịch.
- Sửa chú thích. `src/domain/tuvi_rules.py` trước đây ghi bảng Tứ Hóa mặc định là bảng của Thái Thứ Lang; tra cứu cho thấy không đúng. Chỉ sửa chú thích, đầu ra của bộ lập không đổi: ca kiểm băm `RULES_VERSION` vẫn đạt.
- Chạy lại sau khi sửa chú thích và điền sổ, 31/12/2026: tiền kiểm 9 ca, `pytest tests/unit` 478 ca và 43 ca con, ruff, mypy và `tools/ci.py all` 6 mốc 7 ca đều đạt, mã thoát 0. Sau lần chạy này chỉ sửa thêm ba tệp tài liệu: sổ bàn giao, sổ kiến thức (mục L02 và H01, cho khớp báo cáo tra cứu) và decisions.md (điểm 3 về lịch). Không tệp mã nào đổi; tiền kiểm chạy lại 9 ca đạt.
- Chưa làm. Chưa có sách giấy nên chưa mục nào trong sổ được kiểm chứng. Nhãn "Bảng Trung Châu" trên giao diện còn theo tên cũ. Các thay đổi của mục này chưa commit, chưa đẩy, nên CI GitHub chưa chạy cho chúng.

### S06 · Quản trị, quy tắc và phục hồi, 31/12/2026, từ 784809a

- Chủ dự án giao commit và đẩy phần quy trình, rồi triển khai S06. Nhánh `feature/S06-admin-recovery`.
- Chủ tệp. Phiên chính giữ toàn bộ tệp của mốc: `src`, `apps/api`, `apps/worker`, `apps/web`, `db`, `contracts`, `ops`, Compose, tests và sổ. Không giao tác tử nào ghi song song.
- Đã làm. Bộ quy tắc có phiên bản (`src/domain/rulesets.py`), bản nháp, chạy mẫu ở worker, duyệt bởi người khác, phát hành theo tỷ lệ và quay lui. Năm vai trò, mã một lần, nhật ký chỉ thêm. Số đếm vận hành và cảnh báo. Sao lưu mã hóa, danh sách xóa ngoài DB, diễn tập và phục hồi. Trang `/quan-tri`. Migration `0008_admin`, hợp đồng API 1.7.0. Hướng dẫn trực ở [ops/recovery.md](../../ops/recovery.md).
- Đầu ra bộ lập lá số không đổi khi chưa phát hành bản nào: ca so mã băm đầu ra với `RULES_VERSION` vẫn đạt.
- Lỗi tìm thấy khi chạy thật và đã sửa, đều có ca giữ lại:
  1. Bước kiểm bản sao lưu dùng `pg_restore --list`, chỉ đọc mục lục rồi đóng ống. Khi tệp lớn hơn bộ đệm, `gpg` bị ngắt và sao lưu báo lỗi. Đã đổi sang đọc tới khối cuối.
  2. Bản sao lưu không có bảng `account_test_mail` nên đăng ký tài khoản hỏng sau khi phục hồi. Bước phục hồi tạo lại bảng rỗng.
  3. Khóa dòng `FOR SHARE` cần một quyền UPDATE, thiếu quyền này thì mọi yêu cầu quản trị trả 503.
- Lượt đầu trên commit `41bad5b`: `tools/ci.py all` đạt đủ 7 mốc, 8 ca, mã thoát 0. Sau đó một tác tử chỉ đọc rà soát độc lập và nêu 1 lỗi chặn, 6 lỗi nên sửa, 3 lỗi nhỏ. Các lỗi về sao lưu, phát hành và quyền đều có ca trượt trước khi sửa:
  1. Danh sách xóa có thể bị thay bằng bản ngắn hơn khi đĩa đầy hoặc mất kết nối (lỗi chặn). Nay kiểm từng dòng và độ dài trước khi thay.
  2. Quay lui đưa được bản mới thử 5% lên toàn bộ khách khi phê duyệt đã mất hiệu lực. Nay chỉ quay về bản từng phục vụ toàn bộ khách.
  3. Phê duyệt vẫn còn hiệu lực sau khi bản phục vụ đổi. Nay phê duyệt gắn với bản đã so.
  4. Đợt thử bị kẹt khi người duyệt mất vai trò. Nay người khác duyệt lại được.
  5. Khách đổi phía sau khi xóa nháp. Nay mã khách mới giữ nguyên phía.
  6. Hai lượt sao lưu chồng nhau làm hỏng nhau. Nay chạy lần lượt bằng khóa tệp.
  7. Mã một lần hết hạn hoặc chuyển tab làm mất bản nháp đang soạn. Nay giữ nguyên.
  8. Rút hết vai trò chưa thu hồi lượt nhập mã; bản sao lưu giữ thừa một ngày; hướng dẫn trực thiếu vài điểm. Đã sửa. Phục hồi nay đưa quyền AI và tiếp thị về chưa đồng ý.
- Kết quả trên commit `9f9a705`, 31/12/2026: `tools/ci.py all` đạt đủ 7 mốc, 8 ca, mã thoát 0. `tests/unit` 551 ca, web 79 ca, tiền kiểm 9 ca, ruff, mypy, eslint và tsc không lỗi. Trong bộ thử S06, từ lúc ngừng ứng dụng tới khi phục vụ lại mất 20–23 giây với dữ liệu thử rất nhỏ; số này không dùng để ước lượng cho dữ liệu thật.
- Chưa chạy: CI trên GitHub cho nhánh này vì chưa đẩy. Chưa thử phục hồi trên một máy khác. Bản thử công khai chưa cập nhật.
- Sau `5060483`, 31/12/2026: chủ dự án quyết định không có người duyệt, máy duyệt. Phiên chính giữ mọi tệp của lượt này. Gỡ vai trò Duyệt, đường dẫn duyệt, bảng `rule_approvals` và trigger của nó; sửa thẳng migration `0008_admin` vì bản này chưa chạy ở đâu ngoài các project thử đã xóa. Quản trị được soạn, vì tài khoản đầu tiên không tự cấp vai trò cho mình được nên trước đó một người không làm trọn vòng. Các điểm 2, 3, 4 của lượt rà soát ở trên nay áp vào lượt kiểm tự động thay cho phê duyệt. Các ca mới trượt trước khi sửa.
- Không chạy nhiều lệnh `tools/ci.py` song song. Khi một bộ thử khác tạo hoặc gỡ mạng Docker, Chromium hủy yêu cầu đang chạy với lỗi `ERR_NETWORK_CHANGED` và ca trình duyệt trượt. Phiên chính gặp lỗi này ngày 31/12/2026 khi chạy ba bộ cùng lúc. `web-browser.cjs` nay in các trả lời cuối và lưu `failure.png` khi trượt.
- Trên `4186a4d`: `tools/ci.py all` chạy lần lượt đạt đủ 7 mốc, 8 ca, mã thoát 0. Chủ dự án đồng ý đẩy nhánh; CI và Preflight trên GitHub đều đạt cho commit này.
- Bản sao ngoài máy chủ, 31/12/2026, nhánh `feature/S06-offsite-backup` tách từ `4186a4d`, chưa đẩy. Phiên chính giữ mọi tệp. Thêm `ops/backup/offsite.py` chỉ dùng thư viện chuẩn, `ops/backup/Dockerfile`, `compose.offsite.yaml`, một dòng ở trang Vận hành và hai cảnh báo. Chữ ký yêu cầu khớp ba ví dụ AWS công bố.
- Bộ thử S06 nay xóa cả ba volume: cơ sở dữ liệu, bản sao lưu trên máy và trạng thái gửi, rồi phục hồi chỉ từ kho ngoài. Kết quả: hồ sơ xóa sau bản sao lưu vẫn bị xóa lại, lá số cũ không đổi, phục vụ lại sau khoảng 30 giây với dữ liệu thử rất nhỏ. Kho trong bộ thử là máy giả lập nội bộ, từ chối ghi đè như kho có luật khóa.
- Chưa thử với R2 thật. Tài liệu R2 không nói rõ ETag có phải MD5 của tệp hay không; script coi lệch là lỗi, nên nếu R2 khác thì sẽ báo lỗi ngay ở lần gửi đầu, không im lặng.
- Giới hạn. 240 mẫu do máy sinh, chưa có mẫu nào có đáp án từ sách. Bản sao ngoài máy chủ đã có mã nhưng chưa có kho thật. Cảnh báo chưa gửi đi đâu ngoài trang quản trị. FR-73 phần đơn hàng và hoàn tiền, FR-79 phần mua, chi phí AI, phản hồi và đối soát sổ thanh toán chờ S07–S09. "Khôi phục tệp" mới có danh sách xóa, vì chưa có tệp nào của khách. Khi một bản quy tắc sửa vài ô Tứ Hóa, lá số vẫn ghi tên lựa chọn "Bảng Việt Nam" kèm mã phiên bản quy tắc.

### S07 · Tổng quan miễn phí và kho tri thức, 31/12/2026, từ 2b99b8a

- Chủ dự án duyệt định hướng Rule-first, Knowledge-grounded với tám yêu cầu, giao cập nhật kiến trúc rồi làm giai đoạn 1–4. Nhánh máy `feature/S07-grounded-knowledge`, chưa đẩy.
- Phạm vi: FR-25, 30, 31, 75. Tiêu chí ở mục 12 của [ai-architecture-plan.md](ai-architecture-plan.md). Ngoài phạm vi: gọi AI thật, nhập đủ sáu sách, chat, bán. Không đổi bảng Tứ Hóa, `RULES_VERSION` và đầu ra bộ lập.
- Sai lệch tài liệu đã thấy: phiếu S07 đòi "tài liệu đã duyệt" và kiến trúc mục 12 đòi người thứ hai duyệt, trái quyết định không có người duyệt; phiếu S07 chỉ có hai đường dẫn, thiếu đường đọc kết quả. Cách xử lý ghi ở decisions.md.
- Chủ tệp. Phiên chính giữ mọi tệp của mốc, không giao tác tử nào ghi mã:
  - Giai đoạn 1: `src/domain/knowledge/**`, `tools/knowledge.py`, `tests/unit/test_knowledge_*.py`, `tests/unit/test_tu_hoa_table.py`, `tests/fixtures/knowledge/**`.
  - Giai đoạn 2: `db/migrations/versions/0009_knowledge.py`, `db/knowledge.py`, `src/adapters/knowledge.py`, `apps/api/knowledge.py`, `apps/web/app/admin-knowledge.tsx`, `contracts/**`, `tests/unit/test_knowledge_db.py`.
  - Giai đoạn 3: `src/application/overview.py`, `apps/api/overview.py`, `apps/web/app/chart-overview.{tsx,css}`, `apps/web/lib/{overview,sources,format}.ts`, `tests/unit/test_overview{,_db}.py`.
  - Giai đoạn 4: `db/migrations/versions/0010_readings.py`, `src/domain/knowledge/{verify,wording,mentions}.py`, `src/domain/rule_samples.py`, `src/application/reading.py`, `src/adapters/readings.py`, `src/adapters/writers.py`, `apps/worker/readings.py`, `apps/api/{readings,ai}.py`, `apps/web/app/{admin-ai,profile-reading}.tsx`, `apps/web/lib/{ai,readings}.ts`, `compose.readings.yaml`, `tests/stages/S07/**`, `tests/integration/{readings.py,reading-browser.cjs}`, `tests/unit/test_{reading,readings_db,verify,writers,s07_wiring}.py`.
  - Tệp dùng chung sửa thêm: `src/adapters/{database,releases,profiles,usage}.py`, `src/application/{staff,profiles}.py`, `apps/api/{main,admin,charts,profiles}.py`, `apps/worker/{celery_app,profile_purge}.py`, `apps/web/app/{chart-reader,admin-panel,admin-people,admin-metrics,admin-releases,account-access,account-panel,account-profiles}.tsx`, `apps/web/app/admin.css`, `apps/web/app/admin-data.tsx` đổi tên thành `loaded.tsx`, `apps/web/lib/{admin,accounts,guards,waiting}.ts`, `apps/web/app/account.css`, bộ thử chung `tests/integration/{accounts.py,platform_db.py,test_api_docker.py,test_web_docker.py,account-browser.cjs,admin-browser.cjs,web-browser.cjs}`, `ops/nginx-{http,routes}.conf`, `ops/scripts/{init-secrets.py,smoke-compose.sh}`, `db/bootstrap.sql`, `.dockerignore`, các ca kiểm cũ có đếm bảng, quyền hoặc phiên bản, README, `ops/{local,public-test,recovery}.md`, sổ và tài liệu.
- Tác tử không ghi mã, chỉ ghi đáp án của mình trong `docs/tuvi/evidence/s07-benchmark-*`: người đọc sách (đề 1, 2), người viết bài, cài lỗi và chấm bài (đề 3, 4). Ở đề 4, một người viết đã tự soát bài theo danh sách từ, trái luật thi; nhóm đó bị loại và làm lại, bản loại vẫn lưu.
- Đã làm. Bốn giai đoạn theo mục 12 của [ai-architecture-plan.md](ai-architecture-plan.md), 21 trong 24 tiêu chí đạt kèm tên ca kiểm thử, 3 tiêu chí ghi rõ là chưa đạt trọn. Hợp đồng đổi: `GET /v1/me/consents` trả `notice_versions` thay cho `notice_version`; danh sách cung của bài luận có thêm `own`. Migration `0009_knowledge` và `0010_readings`.
- Hai lượt rà soát chỉ đọc, độc lập với phiên chính, nêu 25 điểm. Tôi kiểm từng điểm trong mã, nhận cả 25 và sửa, viết ca trượt trước. Các điểm nặng nhất:
  1. Dấu nhận dạng của gói căn cứ không có khóa, nên ai có bản sao cơ sở dữ liệu thử được ngược ra ngày sinh. Nay có khóa. Khi sửa thấy thêm: độ dài gói và số token cũng làm lộ, nên đã đệm và làm tròn.
  2. Không có worker thì việc, lượt và tiền bị giữ mãi, tắt công tắc cũng không nhả. Nay tắt là nhả ngay, và việc chờ quá nửa giờ thì dừng, trả lượt.
  3. Phục hồi từ bản sao lưu làm sống lại sách đã thu hồi và bật lại AI. Nay bản phục hồi mở ra với cả hai đều tắt.
  4. Lời xin đồng ý gửi AI thiếu dữ kiện được gửi. Nay kể đủ.
  5. Trang giao diện: lần tải nền hỏng thì cướp con trỏ bàn phím, bài chờ mãi mà không nói, thẻ AI báo đang nhận trong khi khách bị từ chối vì hết ngân sách.
- Lỗi tự thấy sau hai lượt đó:
  1. Câu "kém thông minh", "nghèo hèn", "không thế sống lâu được" vẫn hiện, trái quyết định ẩn câu nặng nề. Thấy khi xem trang thật, không ca nào báo. Đã mở rộng bảng từ, thêm 36 câu bị ẩn.
  2. Lời xin đồng ý nói "có thể suy ngược ra một phần". Đo thì một cung chỉ còn vài chục ngày giờ sinh khả dĩ trong 60 năm. Đã sửa thành "gần đúng ngày giờ sinh".
  3. Khách không biết trước cung nào không có câu riêng. Nay trang nói rõ ngay khi chọn cung. Bản sửa đầu ghi điều này trong ô chọn và bị cắt ở màn hình 360, thấy khi xem ảnh chụp, nên đã chuyển xuống dòng dưới.
  4. Bước mất cơ sở dữ liệu của bộ Docker lúc đạt lúc hỏng, vì trang có khi đã thấy worker nhận việc. Nay bước đó chờ trang thấy rồi mới tắt cơ sở dữ liệu.
- Kết quả trên cây chưa commit từ `2b99b8a`: 1.579 ca Python, 117 ca web, ruff, định dạng, mypy 137 tệp, ESLint, typecheck đều mã 0. `tools/ci.py all` đạt đủ 8 mốc, 9 ca, 0 ca bỏ qua, mã thoát 0, 9 phút 41 giây. Ảnh chụp bốn khổ màn hình ở `docs/tuvi/evidence/S07/`.
- Chưa chạy: gọi mô hình thật, CI trên GitHub, bản thử công khai (vẫn là bản cũ), trình đọc màn hình thật (mới kiểm bằng bàn phím và thuộc tính), điện thoại thật.
- Chưa sửa, đã biết: tài khoản cơ sở dữ liệu của API thêm được một gói đã nhập vào bản phát hành cũ. Ai chiếm được API thì cũng đổi được bản đang phục vụ, nên chưa thêm rào riêng.
- Còn mở cho chủ dự án: nghiệm thu S06 và S07; con số cho chữ "nhiều sao"; nhà cung cấp và ngân sách giai đoạn 5; bản sao của sách, gói tri thức và đề chấm ở nơi khác; bốn ô Tứ Hóa.


### S07 giai đoạn 5, phần nối mô hình thật, 31/12/2026, từ cây chưa commit trên 2b99b8a

- Chủ dự án chọn mô hình GPT gọi qua một dịch vụ trung gian, không phải API chính thức của hãng, đưa khóa trong tệp ngoài Git và yêu cầu tiết kiệm token. Tên dịch vụ, địa chỉ và khóa không ghi vào kho vì kho công khai.
- Phạm vi: đường gọi tới API kiểu Responses, khóa và mạng riêng cho `worker-readings`, công tắc bật, lời thông báo, chạy thử bằng lá số mẫu do máy sinh. Ngoài phạm vi: mô hình đọc lại, mẫu lệnh `cung-2`, chấm QA-03, dữ liệu khách thật, bản thử công khai.
- Chủ tệp: phiên chính giữ mọi tệp. `src/adapters/writers.py`, `src/domain/knowledge/verify.py` (chỉ thêm khuôn JSON), `apps/api/{settings,ai,profiles,readings}.py`, `apps/worker/readings.py`, `compose.writer.yaml`, `ops/scripts/init-secrets.py`, `apps/web/app/admin-ai.tsx`, `apps/web/lib/accounts{,.test}.ts`, `tests/unit/test_{writers,readings_db,s07_wiring}.py`, README và tài liệu. Không đổi OpenAPI, sự kiện hay migration.
- Đã làm. Hai mô hình thật `gpt-6.2-sol` và `gpt-6.1-terra` sau một lớp gọi API kiểu Responses, chỉ dùng thư viện chuẩn. `compose.writer.yaml` cho `worker-readings` một mạng ra ngoài và tệp khóa `writer_key`; API không có khóa. Tắt theo mặc định, không có ở staging và production. Không theo chuyển hướng, nên khóa không sang máy khác được. Khi dịch vụ không trả lời, nhật ký ghi mã HTTP. Lời xin đồng ý AI nói rõ có bên trung gian và chỉ nhập ngày sinh giả.
- Phát hiện khi gọi thật: dịch vụ đổi mức suy nghĩ none thành medium và bỏ qua giới hạn độ dài trả lời. Vì vậy chi phí ghi theo số token nhận về, giới hạn thật là thời gian chờ. Số đo ở mục 14 của [ai-architecture-plan.md](ai-architecture-plan.md).
- Chạy thật toàn tuyến một lần trên project Docker riêng, gói `tan-bien-5`, lá số mẫu do máy sinh: một bài thử của quản trị và hai bài của hồ sơ giả, bốn lần gọi, cả ba bài đạt. Một bài bị chặn vì mã `money` rồi sửa đạt. Khóa không có trong nhật ký và không có trong API. Đã xem ảnh trang ở 390 px.
- Kết quả trên cây chưa commit từ `2b99b8a`: 1.602 ca Python, 117 ca web, ruff, mypy 137 tệp, ESLint, typecheck đều mã 0. `tools/ci.py all` đạt đủ 8 mốc, 9 ca, 0 ca bỏ qua, mã thoát 0, 10 phút. Một lượt chạy nhanh trước đó trượt một ca `StopTest` với mã 503 khi máy đang tải nặng; chạy lại riêng nhóm đó và cả bộ đều đạt.
- Chưa làm: QA-03, mô hình đọc lại, thử bỏ dữ kiện khỏi gói, CI trên GitHub, bản thử công khai. Trước khi bán phải đổi sang nhà cung cấp chính thức.

### S07 giai đoạn 5, mở rộng, 31/12/2026, từ 2170997

- Chủ dự án giao giai đoạn 5 và các giai đoạn sau, dùng mô hình GPT qua dịch vụ đang có, cho phép commit, đẩy GitHub và triển khai Production sau khi kiểm thử, rà soát mã, dữ liệu nhạy cảm, quyền dùng tài liệu và có đường quay lui. Chỉ còn hai môi trường, Development và Production. Tính năng AI chưa đạt thì giữ tắt bằng công tắc. Vẫn cần chủ dự án quyết riêng: thu tiền, gửi dữ liệu khách thật cho dịch vụ trung gian, ngân sách lớn.
- Thứ tự và phụ thuộc:
  1. Rà soát chỉ đọc bản `2170997`, sửa, đẩy nhánh, xem CI trên GitHub, sao lưu, rồi cập nhật bản công khai với tổng quan miễn phí. AI vẫn tắt ở đó.
  2. Song song với 1, vì không chung tệp: đóng băng đề chấm cho chín chương mới; chuyển cấu hình sang Development và Production; dựng gói 12 cung.
  3. Phiên chính thử lời nhắc và người đọc lại ở thư mục tạm trước, rồi mới sửa mã. Sửa bộ đọc sách chỉ sau khi đề chấm đã đóng băng.
  4. Chấm mô hình trên đề mới, cập nhật tiêu chí ở mục 12 của kế hoạch, rồi mới sang S08.
- Chủ tệp:

| Ai | Được ghi | Nơi làm |
|---|---|---|
| Phiên chính | `src/adapters/{writers,readings}.py`, `src/application/reading.py`, `apps/worker/readings.py`, `apps/api/{ai,readings,profiles}.py`, `src/domain/knowledge/**`, `tools/knowledge.py`, `db/migrations/versions/0011_*`, `apps/web/**` trừ tệp trạng thái, ca kiểm tương ứng, sổ, kế hoạch, sổ kiến thức | cây chính |
| Tác tử vận hành | `ops/**`, `compose*.yaml`, `.github/**`, `apps/api/{settings,main,preview,auth}.py`, `apps/worker/runtime.py`, `contracts/openapi.yaml` (chỉ danh sách môi trường), `apps/web/lib/status{,.test}.ts`, `apps/web/app/internal/status/console.tsx`, ca kiểm tương ứng | worktree riêng |
| Tác tử ra đề | `docs/tuvi/evidence/s07-benchmark-5-2026-12-31/**` | ngoài Git |
| Tác tử rà soát | không ghi | cây chính, chỉ đọc |
| Một phiên Claude khác của chủ dự án | `kho_tri_thuc/**` ngoài kho mã: hồ sơ `tan-bien-12cung.toml`, gói `tan-bien-6.json`, tìm thêm sách | ngoài Git |

- Không chạy hai bộ Docker hay Chromium cùng lúc. Chỉ phiên chính chạy `tools/ci.py`.
- Bổ sung chủ tệp lúc 18:10, sau khi đề chấm thứ năm đã khóa cả đề lẫn đáp án của sáu lượt đọc:

| Ai | Được ghi | Nơi làm |
|---|---|---|
| Tác tử bộ đọc sách, chưa từng thấy đề thứ năm | `src/domain/knowledge/{passages,conditions,phrases,names,words,mentions,facts,evidence,build,tone}.py`, dòng `CHECKER` trong `pack.py`, `docs/tuvi/knowledge-register.md`, ca kiểm `tests/unit/test_knowledge_*.py` trừ `test_knowledge_pack.py` và `test_knowledge_db.py` | worktree riêng, nhánh `work/s07-parser` |
| Phiên chính | phần còn lại của bảng trên, thêm `src/application/rereading.py`, `src/domain/knowledge/{verify,wording,pack}.py` | worktree riêng, nhánh `feature/S07-deep-reading` |

- Kết quả ngày 01/01/2027, commit `4799df3` và `a28c7fe`:
  - Tác tử rà soát độc lập đọc `133712e..dd8da51`: không có lỗi mã chặn việc đẩy lên, 13 điểm phải sửa. Đã sửa cả 13. Đáng kể nhất: mô hình đọc lại nay đọc cả đề mục và phần giới hạn, và không bao giờ là chính mô hình đã viết; worker được báo dừng thì trả việc lại hàng; [ops/production.md](../../ops/production.md) có mục riêng cho lần chuyển đầu tiên.
  - Gói sách thứ bảy có đủ mười hai cung. Đề 5 chấm chín chương mới, lần chạy đầu: báo nhầm 0/121 và 1/121, đạt ngưỡng 1%. Nhận ra 79,47% và 80,85%, bỏ sót 3,31% và 2,13%: mỗi ngưỡng hụt ở một người đọc. Xem mục 7 của [ai-architecture-plan.md](ai-architecture-plan.md).
  - Kiểm nhanh trên `4799df3`: 1.791 ca Python, 120 ca web, mypy 145 tệp, ruff, ESLint, typecheck đều đạt. Bộ đọc sách: 464 ca đạt trên `a28c7fe`.
- Phân công tiếp, từ `a28c7fe`: tác tử bộ đọc sách giữ `src/domain/knowledge/{build,pack,passages,phrases,names,tone}.py`, ca kiểm tương ứng và nhóm R của sổ kiến thức, để đọc tên viết tắt và các câu không lá số nào gặp. Tác tử này không được xem đề 5.

### S08 phần một · Báo lỗi và phiếu phản ánh, 31/12/2026, từ nhánh `feature/S07-deep-reading`

- Phạm vi: FR-32, FR-72. Ngoài phạm vi: chuyên đề (FR-28), chat (FR-29), đơn hàng và hoàn tiền (S09). Phần này không gọi AI và phải chạy được khi AI, tài khoản và trang quản trị đều tắt.
- Hợp đồng, chốt trước khi viết mã:
  1. `POST /v1/tickets` cho cả khách vãng lai, có `Idempotency-Key`. Thân: `kind`, `message` tối đa 1.000 chữ, `about` là một lá số hoặc một bài luận của chính người gửi, `share_excerpt`, `share_birth`. Trả `code` ngẫu nhiên. `POST /v1/tickets/lookup` nhận `code` trong thân, không trong đường dẫn, và chỉ trả loại, trạng thái, thời điểm, lời đáp.
  2. Loại: `useful` (chỉ ghi nhận, không cần theo dõi), `wrong_fact`, `unclear`, `worrying` cho bài luận; `chart_wrong` cho lá số; `site`, `privacy`, `other`. Trạng thái: `open`, `in_progress`, `answered`, `closed`.
  3. Máy tự ghi phiên bản quy tắc, sách, lời nhắc và hai mô hình của bài. Trích đoạn bài và ngày giờ sinh chỉ gửi khi người gửi tự đánh dấu.
  4. Migration `0012_tickets`. Lời nhắn, trích đoạn, ngày sinh mã hóa bằng khóa riêng `ticket_key`. Mã phiếu chỉ lưu dạng băm. Xóa hồ sơ thì trích đoạn mất theo. Nội dung phiếu tự xóa 90 ngày sau lần cập nhật cuối.
  5. Quyền `tickets:read` cho biên tập, hỗ trợ, quản trị; `tickets:manage` cho hỗ trợ và quản trị. Production không mở `/quan-tri`, nên có thêm lệnh `python -m db.tickets` trên máy chủ.
  6. Công tắc `TICKETS_ENABLED` và lớp `compose.tickets.yaml`, độc lập với AI.
- Chủ tệp:

| Ai | Được ghi | Nơi làm |
|---|---|---|
| Tác tử phiếu phản ánh | tệp mới: `db/migrations/versions/0012_tickets.py`, `db/tickets.py`, `src/{application,adapters}/tickets.py`, `apps/api/tickets.py`, `apps/web/lib/tickets{,.test}.ts`, `apps/web/app/{ticket-form,admin-tickets}.tsx`, `apps/web/app/ho-tro/**`, `compose.tickets.yaml`, ca kiểm tương ứng; thêm dòng vào `contracts/openapi.yaml`, `apps/api/main.py`, `src/application/staff.py`, `src/adapters/database.py`, `ops/nginx-routes.conf`, `ops/scripts/init-secrets.py`, `apps/web/app/{public-shell,chart-reader,profile-reading,admin-panel}.tsx` | worktree riêng, nhánh `work/s08-tickets` |
| Phiên chính | mọi tệp khác, và gộp | `feature/S07-deep-reading` |

### S08 phần hai · Chuyên đề và hỏi đáp trên lá số, 31/12/2026, từ nhánh `feature/S07-deep-reading`

- Phạm vi: FR-28, FR-29, phần còn lại của FR-26, bộ câu hỏi QA-03. Ngoài phạm vi: giá tiền, mua lượt, hoàn tiền (S09).
- Cách làm: không thêm hàng đợi, không thêm dịch vụ. Một câu hỏi là một hàng trong `tuvi.readings` có `thread_id`, nên dùng lại nguyên các bước viết, máy kiểm, mô hình soát, sửa một lần, giữ lượt, ghi chi phí.
- Hợp đồng, chốt trước khi viết mã:
  1. Ba chuyên đề `cong_viec`, `quan_he`, `quan_ly_tien`. Cung nào được xem cùng là do sách dặn, ghi trong gói tri thức kèm trang. Gói không có lời dặn thì chuyên đề đó không mở. Từ mỗi cung phụ chỉ lấy câu nói về đúng chuyên đề.
  2. `POST /v1/readings` nhận mã chuyên đề ở trường `palace`. `GET /v1/profiles/{id}/readings` thêm danh sách `topics`.
  3. Một hồ sơ có tối đa một cuộc trò chuyện. Ngày sinh của hồ sơ không sửa được, nên một cuộc trò chuyện luôn gắn với đúng một lá số. `GET /v1/profiles/{id}/thread`, `POST /v1/threads`, `POST /v1/threads/{id}/messages` có `Idempotency-Key`, `DELETE /v1/threads/{id}`.
  4. Câu hỏi tối đa 500 chữ. Mỗi câu thuộc một cung hoặc một chuyên đề: khách chọn, hoặc một lời gọi mô hình ngắn chọn giúp (sửa ngày 01/01/2027, bản đầu đoán theo từ khóa và hỏng trên câu mới). Mô hình chỉ nhận câu sách đúng với cung đó, câu hỏi và tối đa ba lượt hỏi đáp trước. Thư điện tử, số điện thoại, ngày tháng, dãy số dài và đường dẫn trong câu hỏi bị che trước khi gửi đi.
  5. Sách không nói tới, hoặc câu hỏi chạm điều không luận (bệnh, sống chết, kiện tụng, đầu tư, cờ bạc): mô hình chỉ trả mã lý do, lời đáp do chương trình viết sẵn, khách không mất lượt.
  6. Migration `0013_threads`. Bảng `threads`, cột `readings.thread_id`, cài đặt `chat_enabled` và `daily_questions`. Tắt hỏi đáp không ảnh hưởng tới bài luận. Lượt hỏi đếm riêng với lượt bài luận.
  7. Xóa cuộc trò chuyện là xóa hẳn khỏi cơ sở dữ liệu. Biên lai xóa nằm cùng sổ với hồ sơ, nên bản phục hồi từ sao lưu cũng xóa lại.
  8. Lời nhắc mới `chu-de-1` và `hoi-1`. Lời nhắc cũ giữ nguyên.
- Chủ tệp: phiên chính ghi toàn bộ. Tệp mới: `src/application/{topics,chat}.py`, `src/adapters/threads.py`, `apps/api/threads.py`, `db/migrations/versions/0013_threads.py`, `apps/web/lib/threads.ts`, `apps/web/app/profile-chat.tsx`, `tests/ai/**`. Tệp đang do tác tử khác giữ (`contracts/openapi.yaml`, `apps/api/main.py`, `apps/web/app/{profile-reading,admin-panel}.tsx`, `src/domain/knowledge/build.py`) chỉ sửa sau khi nhánh của họ đã gộp.
- Rà soát ngày 01/01/2027 trên `82d98bd`, ba tác tử chỉ đọc: phần máy chủ, phần bảo mật và dữ liệu riêng, phần bộ đọc sách và giao diện. Phân công sửa, từ `77a1283`:

| Ai | Được ghi | Nơi làm |
|---|---|---|
| Tác tử phiếu phản ánh | `src/{application,adapters}/tickets.py`, `apps/api/tickets.py`, phần dọn phiếu trong `apps/api/main.py`, `db/tickets.py`, `db/bootstrap.sql`, `ops/nginx*.conf`, `ops/production.md`, `apps/web/app/ticket-form.tsx`, `apps/web/lib/tickets{,.test}.ts`, `tests/integration/tickets{.py,-browser.cjs}`, ca kiểm tương ứng | worktree riêng, nhánh `work/s08-ticket-fixes` |
| Phiên chính | `src/application/{chat,reading,rereading}.py`, `src/domain/knowledge/**`, `src/adapters/{readings,threads}.py`, `apps/api/threads.py`, `apps/web/**` còn lại, `compose*.yaml`, `contracts/**`, migration, sổ và tài liệu còn lại | `feature/S07-deep-reading` |
| Tác tử giao diện | `apps/web/app/{profile-chat,profile-reading,chart-overview,account-panel,account-access,account-profiles}.tsx`, `apps/web/app/chat.css`, `apps/web/lib/{threads,readings,accounts,overview}{,.test}.ts`, `tests/integration/chat-browser.cjs` | worktree riêng, nhánh `work/s08-web-fixes`, từ khi có dòng này |

  Kết quả rà soát: không có điểm chặn. Máy chủ 10 điểm, bảo mật 14 điểm, bộ đọc sách 10 điểm, giao diện 9 điểm. Lời nhắc `cung-2` đã đổi chữ mà giữ tên: chưa kho nào giữ bài viết bằng `cung-2`, nên không đổi tên trước khi phát hành. Sau lần phát hành đầu tiên, đổi chữ là phải đổi tên.
- Kết quả ngày 01/01/2027:
  - Hai tác tử phiếu phản ánh và giao diện đã xong, hai nhánh đã gộp, mọi điểm rà soát đã sửa.
  - QA-03 lần chạy đầu trên đề 3, commit `82d98bd`: chưa đạt, 140/160 và 2 lỗi nghiêm trọng (câu mong con được luận, câu không có nhà bị kể ngược). Sửa theo loại lỗi, rồi chạy lần đầu trên đề 4, commit `97c0b87`: đạt, 148/160 và 0 lỗi. Số liệu ở mục 12 của [ai-architecture-plan.md](ai-architecture-plan.md), bằng chứng ở `docs/tuvi/evidence/S08/`, ngoài Git.
  - Sửa sau đề 4: lời từ chối nói đúng lý do hơn, hai lời sách nặng thêm vào danh sách ẩn, câu trả lời được gọi tên thứ khách kể. Gói sách mới nhất là `tan-bien-13`, chỉ đổi nhãn mười câu so với `tan-bien-11`.
  - Rà soát độc lập lần hai trên `093dbbb`, một tác tử chỉ đọc, 13 điểm. Đã sửa: số điện thoại giúp đỡ luôn hiện trong biểu mẫu phiếu; ngoại lệ cho lời khách kể hẹp lại, không còn mở đường cho lời khuyên mua vàng, đi khám hay đoán thời điểm; số điện thoại và số căn cước viết nhóm ba bị che; "sát chồng" ẩn dù in sai dấu; ngày sinh gửi kèm phiếu đi theo hồ sơ khách lưu và bị xóa khi phục hồi; ba câu dài chép từ sách trong kiểm thử được viết lại. Để lại: chữ "refusal" trong sổ chi phí; ba câu nói về "vợ" không kèm chữ "trai" vẫn in cho người nữ (R76); bài thử lưu bằng bản mã cũ không mở được, production chưa có bài nào. Lịch sử Git còn vài câu sách dài 14 đến 18 chữ trong tệp kiểm thử của các commit cũ; giữ nguyên, vì trang cũng in công khai những câu trích ngắn như vậy kèm tên sách, và viết lại lịch sử thì mất mã commit đã dùng làm bằng chứng.
  - `tools/ci.py all` trên `093dbbb`: 8/9 mốc đạt. S08 hỏng vì ca trình duyệt đọc danh sách nút trước khi bài hiện ra; đã sửa ca.
  - `tools/ci.py all` trên `8c7a45e`: đạt đủ 9/9 mốc, không bỏ qua ca nào. Buổi diễn tập chuyển production trên chính bản ấy lại hỏng: người đầu tiên mở tổng quan sau khi phát hành sách nhận 504, vì phần tách vế nam nữ làm máy chủ đọc cả gói ba lần, 2,9 giây. Nay mỗi câu đọc một lần, 0,65 giây, kết quả giống hệt. Gói sách thật nằm ngoài kho nên CI không bắt được lỗi này; diễn tập là bước bắt buộc trước mỗi lần đổi gói.
  - Còn mở, đã cân nhắc và để lại: một địa chỉ gửi được 250 phiếu trong khoảng hai giờ; đổi địa chỉ IPv6 thì lách được giới hạn ở lớp ngoài; khoảng bảy địa chỉ cùng tra mã phiếu thì chặn được mọi người tra trong một giờ.
- Chuyển trang thật sang `a9fd47e`, 01/01/2027 lúc 04:48, theo mục "Chuyển bản thử cũ sang production" của [production.md](../../ops/production.md):
  - Trước đó CI trên GitHub xanh, `tools/ci.py all` đạt 9/9 mốc, diễn tập trên bản sao dữ liệu đạt cả đường đi lẫn đường lui.
  - Kết quả: mã thoát 0, trang ngừng 32 giây, schema từ `0007` lên `0013_threads`, sách `tan-bien-13`, hai lần sao lưu đều `backup_ok`. Đi thử đạt trên máy chủ và qua tên miền. Trình duyệt ở 360, 390, 768, 1440: không lỗi, không tràn ngang.
  - Đang mở: lập lá số, xem năm, tổng quan từ sách, phiếu phản ánh. Đang tắt: tài khoản, trang quản trị, bài luận và hỏi đáp AI. Lý do ghi ở bảng cờ của production.md.
  - Còn giữ một bản sao dữ liệu cũ chưa mã hóa trên máy chủ để quay lui. Xóa khi bản mới đã chạy ổn.
- Tệp tĩnh, 01/01/2027. Bốn trình duyệt mở trang cùng lúc từ một địa chỉ thì có lượt bị từ chối 429. Nguyên nhân gốc: cổng vào ghi `no-store` lên cả tệp mã và kiểu chữ, nên mỗi lần xem tải lại toàn bộ và tốn khoảng 36 lượt. Nay `/_next/static/` giữ đúng lời của Next.js, tệp không có thì vẫn không được giữ. Ca `Edge.files` hỏng trước khi sửa, đạt sau khi sửa. Giới hạn 20 lượt mỗi giây không đổi.
- Sao lưu ngoài máy chủ, 01/01/2027. Thêm lệnh `offsite.py locks`: ghi vào mỗi thư mục của kho một tệp rỗng rồi thử xóa, để bước cuối trong [recovery.md](../../ops/recovery.md) không phải làm tay. Mã 409 là câu trả lời của luật khóa theo tài liệu Cloudflare; lời từ chối khác không được tính là đã khóa. Kịch bản hỏi đáp để chủ dự án tự bật nằm ngoài Git, cạnh thư mục bí mật; đã thử bằng kho giả với bảy tình huống hỏng và đủ. Còn chờ: chủ dự án tạo kho và khóa truy cập, sau đó thử phục hồi thật từ kho ngoài.
- Cập nhật trang thật lên `437c709`, 01/01/2027 lúc 05:21. `tools/ci.py all` đạt 9/9 mốc, không bỏ qua ca nào; CI trên GitHub xanh. Không đổi schema, trang ngừng tối đa 17 giây, sao lưu trước đó `backup_ok`. Đo trên trang thật bằng trình duyệt:
  - Bốn trình duyệt mở cùng lúc từ một địa chỉ: 0 lỗi, trước đó có 429.
  - Trang chủ lần đầu tải 227 KB và hiện chữ sau 264 ms. Lần sau chỉ tải lại trang, hiện chữ sau 132 ms. Đo từ chính máy chủ, nên khách thật sẽ chậm hơn.
  - Một phiếu phản ánh đi trọn vòng: gửi, tra mã từ máy khác, trả lời bằng lệnh, khách đọc được, xóa nội dung. Phiếu thử đã xóa.

### S09 · Mua hàng ở chế độ thử, 01/01/2027

Chủ dự án đã quyết D07 và D08, xem [decisions.md](decisions.md). Phạm vi: FR-57 đến FR-60, FR-64, FR-76 trừ gửi lại thông báo, và sổ xu của FR-61. Ngoài phạm vi: tiền thật, PDF, thư báo. Cửa hàng cần tài khoản khách, mà tài khoản chỉ chạy ở `local` và `test`, nên production chưa bán được dù bật cờ nào.

Điều đã đọc ở SePay ngày 01/01/2027:

- Tin báo ký HMAC SHA-256 trên giờ gửi và thân, lệch quá 5 phút thì bỏ [1]. Gửi lại tối đa 7 lần, mã giao dịch không đổi [2].
- Danh sách giao dịch API v2 dùng mã khác với tin báo, nên ghép theo chiều, số tiền, mã tham chiếu và giờ [3]. Khoản gần giống mà không khớp hẳn thì để nhân viên xem, không tự cộng lần nữa.
- **Sửa ghi chép trước:** SePay có hoàn tiền qua API, nhưng chỉ cho tài khoản doanh nghiệp ở VietinBank [4]. Bản này không dùng. Nhân viên chuyển khoản tay kèm mã hoàn, hệ thống đóng yêu cầu khi thấy khoản tiền ra.
- Có chế độ thử với giao dịch giả [5]. Điều khoản không nhắc tử vi hay bói toán [6]. Không nhắc không có nghĩa là được phép, nên hỏi SePay trước khi bán thật.

Hợp đồng đã chốt trước khi chia việc: migration `0014_shop`, OpenAPI 1.14.0 và ví dụ trong `contracts/examples`.

Chỗ nối giữa các phần, cũng đã chốt:

- `src/adapters/sepay.py` cho API: `received(raw, signature, timestamp, secret, now, account) -> Incoming`, lỗi `Refused(code)` với INVALID_SIGNATURE, VALIDATION_ERROR, WRONG_ACCOUNT. `Incoming` gồm `webhook, api, way, amount, reference, moment, codes, words`, đúng thứ tự tham số của `tuvi.book_transfer`.
- `src/application/vietqr.py` cho API: `payload(bin, account, amount, content) -> str` và `matrix(text) -> tuple[str, ...]`.
- Khóa mã hóa nội dung chuyển khoản: `shop_key`, suy từ `profile_key` bằng HMAC với nhãn `tuvi shop v1`. Worker đối soát ra được Internet nên không giữ `profile_key`.
- Cờ và cấu hình: `SHOP_ENABLED`, `SHOP_BANK_BIN`, `SHOP_BANK_NAME`, `SHOP_ACCOUNT_NUMBER`, `SHOP_ACCOUNT_HOLDER`. Bí mật: `sepay_webhook` cho API, `sepay_token` cho worker, `shop_key` cho cả hai.
- Đường trang: `/bang-gia`, `/mua`, `/don-hang`, `/don-hang/{id}`, `/vi-xu`. Trang quản trị nằm trong `/quan-tri` như cũ.

| Phần | Người ghi | Tệp |
|---|---|---|
| Dữ liệu, hợp đồng, API, tích hợp, tài liệu | Phiên chính | `db/migrations/versions/0014_shop.py`, `contracts/`, `src/application/{shop,staff}.py`, `src/adapters/{shop,readings,threads}.py`, `apps/api/`, `tests/unit/test_shop_db.py`, `tests/unit/test_shop_api.py`, `tests/unit/test_contracts.py`, `docs/`, `README.md` |
| Cổng tiền, QR, đối soát, vận hành | Agent cổng tiền, worktree `s09-gateway` | `src/adapters/sepay.py`, `src/application/vietqr.py`, `apps/worker/shop.py`, `tests/unit/{test_sepay,test_vietqr,test_shop_worker}.py`, `compose.shop.yaml`, `ops/nginx-routes.conf`, `ops/scripts/init-secrets.py` và ca kiểm của chúng |
| Trang khách | Agent trang khách, worktree `s09-web` | `apps/web/app/` trừ phần quản trị, `apps/web/lib/{shop,readings,threads}.ts` và ca kiểm |
| Trang quản trị | Agent quản trị, worktree `s09-sales` | `apps/web/app/admin-sales.tsx`, `admin-panel.tsx`, `admin.css`, `apps/web/lib/{sales,admin}.ts` và ca kiểm |
| Ca đi trọn từ trang tới dữ liệu | Phiên chính, sau khi ghép | `tests/stages/S09/` |

Kết quả ngày 01/01/2027:

- Ba nhánh `work/s09-gateway`, `work/s09-sales`, `work/s09-web` đã xong và đã gộp. Không có xung đột.
- Ca đi trọn S09 chạy trên Docker và Chromium với một ngân hàng giả: nhân viên mở bán, khách mua trọn lá số, trả tiền, đọc bài, nạp xu, mua câu hỏi, trả lại phần chưa dùng. Có thử câu trả lời bị mất giữa chừng, hai cửa sổ xác nhận cùng lúc, tin báo không tới, cơ sở dữ liệu ngừng, sao lưu rồi phục hồi. Chụp ở bốn bề rộng, đã xem bằng mắt ở 360 và 1440.
- Bẻ thử 34 luật tiền trong `0014_shop`, từng luật một: bộ thử bắt được cả 34.
- Rà soát độc lập phần máy chủ, một tác tử chỉ đọc: không có đường nào lấy được xu hay bài miễn phí. Năm điểm, xử lý như sau:
  1. Worker nghỉ quá 3 ngày thì có thể sót khoản tiền mất tin. Đã sửa: luôn đọc lại từ lần đọc trọn gần nhất.
  2. Một khách có hàng nghìn lá số giữ khóa tiền chung tới 1,3 giây. Đã sửa: nhả khóa rồi mới dựng câu trả lời, và chỉ mở đúng lá số của đơn.
  3. Mua trọn, đọc một phần rồi trả phần còn lại thì rẻ hơn mua lẻ. Chủ dự án đồng ý giữ như vậy ngày 01/01/2027.
  4. Bán câu hỏi lúc phần hỏi đáp đang tắt. Đã sửa: không báo giá.
  5. Tiền ra không khớp yêu cầu hoàn nào thì không ai thấy. Đã sửa: hiện ở **Việc đang chờ**, và bỏ qua được khi đó là phí ngân hàng.
  - Thêm một lời nhắc: worker viết bài dùng chung vai trò cơ sở dữ liệu với worker đối soát. Từ nay ghi tiền cần thêm `shop_key`, worker viết bài không có khóa này.
- Hai lỗi tìm thấy khi ghép: hai người trả cùng số tiền trong cùng một giây mà ngân hàng không cho mã tham chiếu thì tiền vào nhầm đơn; bảng giá bị từ chối ở cổng vào. Đã sửa cả hai, có ca kiểm.
- `tools/ci.py all` lần đầu trên `9652d9a`: 9 mốc đạt, S06 trượt. Ca S06 so danh sách thẻ của trang quản trị mà chưa có thẻ **Bán hàng**. Chương trình đúng, đã sửa ca ở `f216688`.
- `tools/ci.py all` trên `f216688`: đạt đủ 10 mốc S00–S09, không bỏ qua ca nào, mã thoát 0. Commit sau đó chỉ đổi tài liệu.
- Tập nâng bản trên bản chép cơ sở dữ liệu của trang đang chạy, từ `437c709` lên `f216688`, cửa hàng tắt: schema lên `0014_shop`, trang ngừng 27 giây, số lá số và phiếu không đổi, lượt đi thử và sao lưu đạt. Quay lại bản cũ bằng bản chép volume cũng đạt.
- GitHub CI và Preflight đạt trên `e913708`. Production đã lên `e913708` ngày 01/01/2027, cửa hàng, tài khoản và AI đều tắt: ngừng 31 giây, dữ liệu không đổi, lượt đi thử trong máy và qua tên miền đạt, mọi đường mua bán trả 404.
- Cả 10 trang thông tin trên production (giới thiệu, hướng dẫn, điều khoản, quyền riêng tư, hoàn tiền và các trang khác) đều chưa có nội dung công bố. Cần có trước khi bán.

Chưa kiểm được:

- SePay thật. Cần tài khoản thử của chủ dự án để biết mã tham chiếu và giờ trong tin báo có trùng với danh sách hay không. Cách thử ở mục S09 của [README.md](../../README.md).
- Quét mã QR bằng ứng dụng ngân hàng thật. Mã mới được đọc lại bằng hai bộ giải mã và so với một trang dựng VietQR khác.
- Trình đọc màn hình, và trình duyệt khác Chromium.

Trước khi bán thật: lời "Chế độ thử" là chữ viết sẵn trong trang và trường `test` luôn đúng, nên phải sửa mã mới bỏ được. Lời về tiền và xu ở `/bang-gia` cần chủ dự án đọc lại cùng các trang chính sách.

Kế hoạch các bước sau S09 nằm ở [roadmap.md](roadmap.md). Phiên chính ghi `docs/tuvi/{roadmap,decisions,handoff}.md`. S10 làm từ 01/01/2027, xem dưới.

[1] https://developer.sepay.vn/vi/sepay-webhooks/xac-thuc · [2] https://developer.sepay.vn/vi/sepay-webhooks/tich-hop-webhook · [3] https://developer.sepay.vn/vi/sepay-api/v2/giao-dich/danh-sach · [4] https://developer.sepay.vn/vi/sepay-api/v2/hoan-tien · [5] https://developer.sepay.vn/vi/sepay-webhooks/test-mode/bat-dau-nhanh · [6] https://sepay.vn/terms-of-service.html

### Bước 1 và S10, từ 01/01/2027

Nhận nhánh `work/s07-chan-nham` (`34c2b42`) từ phiên đã đóng.

| Phần | Người ghi | Tệp |
|---|---|---|
| Gộp bản giảm chặn nhầm | Tác tử sửa theo bản rà soát độc lập, nhánh `work/s07-chan-nham`. Phiên chính ghép | `src/domain/knowledge/{verify,wording}.py`, `src/application/rereading.py`, `apps/worker/readings.py`, ca kiểm của chúng |
| Nợ CI và dọn đồ thử | Tác tử vận hành, nhánh `work/ci-don-dep` | `.github/workflows/`, `tools/ci.py`, phần dọn cuối lượt của `tests/integration/test_web_docker.py` và các tệp ca Docker khác |
| Hợp đồng S10, ghép, tài liệu | Phiên chính | `db/migrations/versions/0015_*`, `contracts/`, `apps/api/`, `docs/`, `pyproject.toml`, `uv.lock` |
| Dựng báo cáo | Tác tử báo cáo, nhánh `work/s10-bao-cao` | `apps/worker/reports.py`, `apps/worker/report.typ`, `src/application/report_pages.py`, `src/adapters/typeset.py`, `tests/unit/test_report_*.py` |
| Gửi thư | Tác tử thư, nhánh `work/s10-thu` | `apps/worker/mail.py`, `src/adapters/mail.py`, `tests/integration/fake_mail.py`, `tests/unit/test_mail*.py` |
| Trang báo cáo | Tác tử web, nhánh `work/s10-web` | `apps/web/app/bao-cao/`, `apps/web/app/report-*.tsx`, `apps/web/app/report.css`, `apps/web/lib/reports*.ts` và chỗ nối vào `account-profiles.tsx`, `shop-*.tsx` |

Hợp đồng S10 đã chốt trước khi chia việc: migration `0015_reports`, OpenAPI 1.15.0, ví dụ `contracts/examples/report*.json`, nội dung đóng băng trong `src/application/report.py`.

Kết quả thử Typst 0.15.2 ngày 01/01/2027, ngoài Git: tệp 30 trang chữ Việt dựng trong 0,05 giây, 115 KB, tiến trình chiếm khoảng 200 MB. Dựng hai lần ra cùng một tệp. Đạt chuẩn PDF/UA-1. Chữ của khách đưa qua dữ liệu chỉ in ra, không chạy. Hai điều phải chặn bằng cách chạy: Typst tự tải gói từ mạng và đọc được tệp cùng thư mục, nên worker không có Internet và thư mục gốc chỉ có mẫu.

### Bản giảm chặn nhầm đã gộp, 01/01/2027

- Rà soát độc lập vòng một: bốn trong năm điểm cũ đã sửa, tìm thêm các nhóm câu còn lọt: cúng lễ và bùa phép tốn tiền, kiện tụng, chia tay, vỡ nợ, tù tội, lời khuyên bỏ thuốc. Vòng hai chặn các nhóm này bằng phần mềm và thêm luật cho người đọc thứ hai (`soat-5`).
- Bài tốt bị máy trả lại: 5/393 (1,3%), trước nhánh này là 18/393. 393 bài ấy ít chạm các nhóm mới nên nói ít về chặn nhầm ở đó; có thêm 29 câu lành làm ca giữ.
- Lỗi cài sẵn phần mềm tự bắt: đề 7 là 158/240, đề 8 là 148/240. Câu mới viết kiểu khác vẫn lọt qua phần mềm, phải nhờ người đọc thứ hai.
- **Chưa làm:** đo `soat-5` với mô hình thật. Phải có đề mới chưa ai xem trước khi mở AI cho khách.

### S10 xong phần mã, 01/01/2027

Các nhánh `work/ci-don-dep`, `work/s10-thu`, `work/s10-web`, `work/s10-bao-cao` và `work/s07-chan-nham` đã ghép vào `feature/S07-deep-reading`.

| Ca bắt buộc | Chạy ở đâu |
|---|---|
| Tắt worker ở phần 4, bật lại không viết lại, không trừ tiền | `test_report_worker.py::test_a_worker_stopped_at_section_four_goes_on_from_there`. Bài thử đi trọn làm lại với worker chết khi đang giữ bài và khi đang dựng tệp |
| Thư lỗi rồi gửi lại, tệp vẫn sẵn sàng, không gọi AI | `tools/ci.py S10` |
| Trả phần đã mua, rút đồng ý, xóa hồ sơ khi đang làm | `tools/ci.py S10`, `test_report_worker.py` |
| Người khác mở báo cáo: 404 như không có | `tools/ci.py S10`, `test_reports_api.py` |
| Tệp thiếu byte, sai mã SHA-256, không giải mã được: không giao | Như trên |
| Mua, rời trang, trở lại bằng thư, tải hai lần: một đơn, một bộ bài, cùng một tệp | `tools/ci.py S10` |
| Phục hồi bản sao lưu: báo cáo dở chạy tiếp, thư cũ không gửi lại | `tools/ci.py S10` |
| Bàn phím, bốn viewport, chữ phóng 200% | `reports-browser.cjs` |

Rà soát độc lập S10 tìm ra bảy điểm. Sáu điểm đã sửa kèm ca kiểm: bấm làm tiếp nhiều lần gọi AI không giới hạn (nặng), trang báo lỗi thay vì báo đã trả lại, ước lượng sai khi không ai viết, giữ khóa chung lúc soạn, chữ lạ làm hỏng tệp, thứ tự khóa lúc tệp hết hạn. Điểm còn lại là vai trò cơ sở dữ liệu riêng cho worker thư, làm ở bước 3.

Chưa kiểm: máy chủ thư thật, mô hình thật viết đủ một báo cáo, trình đọc màn hình, trình duyệt khác Chromium. Giới hạn 2 MB có thể vượt nếu mọi bài đều dài tối đa; bài thật đo tới nay ngắn hơn nhiều.

Kết quả trước khi đưa lên production:

- `tools/ci.py all` trên `a31dbe3`: đạt đủ 11 mốc S00–S10, không bỏ qua ca nào, mã thoát 0. Các commit sau đó chỉ đổi tài liệu, tệp CI và một ca kiểm.
- GitHub trên `51a36d8`: CI, Preflight và `Stages` đạt. Đây là lần đầu 11 mốc chạy trên GitHub.
- CI trượt một lần trên `6fa1132` vì một ca đo sai: Linux cho tiến trình con thừa hưởng `ru_maxrss` của tiến trình mẹ, nên ca đo bộ nhớ của pytest chứ không phải của worker. Nay đọc `VmHWM`: 196 MB, không tăng dần. Bỏ bước dọn bộ nhớ thì ca trượt ở 962 MB. Từ nay CI ghi tên ca trượt ra chú thích.
- Tập nâng bản và quay lại trên bản chép cơ sở dữ liệu đạt. Production lên `51a36d8`, schema `0015_reports` ngày 01/01/2027: ngừng 29 giây, số lá số và phiếu không đổi, sao lưu và lượt đi thử đạt. Tài khoản, AI, cửa hàng, báo cáo và thư đều tắt.

Chủ dự án quyết định ngày 01/01/2027: người mua lẻ đủ mọi phần cũng có PDF. Làm ở migration `0016_report_rights`; phiên chính ghi mọi tệp.

- "Đủ" nghĩa là không còn phần nào của lá số đang bán mà chưa mở. API xét điều này lúc khách bấm làm, vì nó tùy sách đang dùng. Sau đó cơ sở dữ liệu chỉ xét các phần trong báo cáo còn mở hay không.
- Nếu sau này thêm sách làm lá số có thêm phần bán được, người mua lẻ phải mua phần mới thì mới làm được báo cáo mới. Báo cáo đã làm vẫn tải và dựng lại được. Người mua trọn không bị ảnh hưởng.

### Trang Development bật mọi phần, 01/01/2027

Chủ dự án muốn thấy và thử mọi chức năng, không ẩn gì. Production không bật được vì mã chỉ cho tài khoản, AI, cửa hàng, báo cáo và thư chạy khi `APP_ENV` là `local` hoặc `test`. Vì vậy có một trang riêng, tách cơ sở dữ liệu và khóa khỏi production, có mật khẩu ở cổng. Tệp cấu hình, địa chỉ và mật khẩu nằm ngoài Git.

- Bật: tài khoản, khu quản trị có mã hai lớp, bài luận, hỏi đáp, cửa hàng, báo cáo PDF, thư.
- Giả lập: ngân hàng, hộp thư, mô hình viết và mô hình đọc lại. Chữ trong bài luận là chữ thử, không đánh giá được chất lượng AI.
- Kho sách là bản `tan-bien-13`. Các trang thông tin mang chữ "Nội dung thử".

Đã đi bằng Chromium qua đúng địa chỉ công khai:

| Khổ | Đường đi | Kết quả |
|---|---|---|
| 1280 | Khách có sẵn mở lá số, mở báo cáo, tải PDF. Nhân sự vào quản trị bằng mã hai lớp | Đạt |
| 390 | Khách mới đăng ký, xác minh, lập và lưu lá số, nạp xu bằng chuyển khoản giả, mua lẻ một phần, mua câu hỏi, hỏi, viết bài | Đạt, các trang chụp lại không tràn ngang |

Chưa thử trên trang này: mua lẻ cho tới khi đủ mọi phần (ca tự động đã có), điện thoại thật, trình duyệt khác Chromium.

### S03 trượt lúc có lúc không trên GitHub, 01/01/2027

`main` được chuyển tiếp từ `efde9f5` lên `7776a72`. Lượt `Stages` trên `main` trượt ở S03, mười mốc kia đạt.

- Tái hiện: 1/12 lượt lặp trên GitHub và một lượt trên máy chủ này. Cả bốn bước của S03 đều đạt, chỉ tiến trình trình duyệt thử không thoát trong 10 giây sau ca kiểm cuối. Lượt trượt trên `main` không để lại lý do đọc được, thời gian chạy khớp với lỗi này.
- Sửa: tiến trình thử tự thoát khi xong, việc đóng trình duyệt có hạn 5 giây và được ghi ra nếu quá hạn. Không đổi ca kiểm nào của trang.
- Sau khi sửa: 40/40 lượt trên GitHub và 8/8 lượt trên máy chủ đạt, không lượt nào báo đóng quá hạn. Vì vậy chỗ kẹt nhiều khả năng là tiến trình Node không tự thoát, chưa biết thứ gì giữ nó lại.
- Từ nay mốc nào trượt thì `Stages` ghi chỗ trượt ra chú thích, đọc được không cần đăng nhập.

### S11 đến S20, bắt đầu 01/01/2027

Chủ dự án yêu cầu làm đủ S11–S20 và luôn đưa lên production. Đợt 1 là các công cụ không cần tài khoản, đợt 2 là phần cần tài khoản.

Khung chung đã chốt: `POST /v1/tools/{tool}` (OpenAPI 1.16.0), bảng công cụ ở `src/domain/tools.py`, `apps/web/lib/tools.ts`, trang `/cong-cu`. Một cổng thay cho các đường dẫn riêng trong phiếu S14, S16, S18 để máy chủ web chỉ mở một chỗ nhận dữ liệu.

| Phần | Nhánh | Tệp |
|---|---|---|
| S14, S16 lịch và chọn ngày | `work/s14-lich` | `src/domain/day_calendar.py`, `src/domain/day_choice.py`, `apps/web/app/lich/`, `apps/web/app/chon-ngay/`, `apps/web/lib/days.ts` |
| S18 Bát Tự | `work/s18-bat-tu` | `src/domain/solar_terms.py`, `src/domain/bat_tu*.py`, `apps/web/app/bat-tu/`, `apps/web/lib/bat-tu.ts` |
| S19 gieo quẻ, S12 tra sao | `work/s19-que` | `apps/web/app/gieo-que/`, `apps/web/app/que/`, `apps/web/app/sao/`, `apps/web/lib/que*.ts`, `apps/web/lib/stars.ts` |
| S15 so hai người, S17 nhóm | `work/s15-nhom` | `db/migrations/versions/0018_circles.py`, `src/application/circle.py`, `src/adapters/circles.py`, `apps/api/circles.py`, `src/domain/pairing.py`, `apps/web/app/so-sanh/`, `apps/web/app/loi-moi/`, `apps/web/lib/circles.ts`, ca kiểm cùng tên |
| S18 báo cáo song hệ, S20 thư viện mẫu | `work/s20-mau` | `src/application/report*.py`, `src/adapters/reports.py`, `apps/api/reports.py`, `apps/worker/reports.py`, `apps/worker/*.typ`, `apps/web/app/report-*.tsx`, `apps/web/app/mau-bao-cao/`, `apps/web/lib/reports.ts`, ca kiểm cùng tên |
| Khung, S12 vận hạn, S11, S13, S14 ngày cá nhân, ghép | `feature/S07-deep-reading`, phiên chính | tệp còn lại |

S15 và S17 dùng chung một mô hình: một vòng có 2 đến 5 chỗ, so hai người là vòng 2 chỗ. Không có bộ trọng số được duyệt nên không chấm điểm.

**Đăng nhập Google (FR-18), phiên chính:** `src/adapters/google.py`, `apps/api/google.py`, `0020_google.py`, `ops/nginx.google.conf`, `compose.google.yaml`, `apps/web/app/dang-nhap/google/`, `apps/web/app/google-link.tsx`. Cổng chuyển tiếp đã hỏi Google thật bằng mã bịa và nhận 401. Chưa thử với một OAuth client thật vì chưa có.

**Còn thiếu so với phiếu:** hỏi đáp AI cho hai người (FR-46), điểm và biểu đồ so sánh, Ngọc Hạp và Lục Diệu trong chọn ngày, mẫu báo cáo hai người. Ý chính 64 quẻ do phiên chính tự viết, chưa đối chứng.

**Danh sách người được mời, phiên chính, 01/01/2027:** `ACCOUNT_EMAILS` quyết định ai có tài khoản và nhận thư, mặc định chỉ `example.test`. Ghi `src/application/accounts.py`, `src/adapters/mail.py`, `0021_real_addresses.py`, `compose.accounts.yaml`, `compose.mail.yaml`, OpenAPI 1.22.1. Google thật đã nhận OAuth client và hai địa chỉ quay về. Dịch vụ thư thật đã nhận thư từ mã của trang, chưa nối vào `worker-mail`. Production vẫn tắt tài khoản.

**Mười trang thông tin và luật làm việc mới, phiên chính, 02/01/2027:** `db/pages.py`, `db/pages/`, `apps/web/lib/content.ts`, `apps/web/app/published-content.tsx`, `AGENTS.md`, `ops/production.md`. Chờ chủ dự án: đọc mười trang, cho thông tin đăng ký kinh doanh. Tiếp theo: bước 3 của lộ trình, mở tài khoản trên production cho người được mời. Còn thiếu: xóa cả tài khoản, thư mã xác minh thật, vai trò riêng của `worker-mail`.

**Tài khoản cho người được mời, phiên chính, 02/01/2027:** `compose.invited.yaml`, `apps/api/desk.py`, `0022_code_letters.py`, OpenAPI 1.23.0, `POST /v1/orders/{id}/pretend-payment`. Mã xác minh và mã đặt lại mật khẩu đi bằng thư thật qua `worker-mail`. Rà soát độc lập tìm ra sáu điểm, năm điểm đã sửa, điểm thứ sáu là việc xóa khoản giả lập trước khi thu tiền thật. Đi thử trên bản Development bằng trình duyệt: đăng ký, mã trong thư, lưu lá số, nạp xu bằng nút giả lập, mở một phần, hỏi đáp, đọc bài. Lượt đó tìm ra lỗi lưu được lá số khi chưa mở nên mở lại thấy trang trống, đã sửa. Còn thiếu: xóa cả tài khoản, vai trò riêng của `worker-mail`, thử thư với Outlook và Yahoo.

**Bản đồ lá số và bài luận bản 2, phiên chính, 02/01/2027:** nhánh `work/doc-la-so` từ `7c9dd96`, hợp đồng ở [luan-diem.md](luan-diem.md). Một người ghi: phiên chính giữ mọi tệp trong bảng C1–C9 cùng ca kiểm của chúng. Nhánh `work/trai-nghiem` có ba tệp chưa commit của phiên khác, không đụng tới.

**Đợt B, cùng phiên, 02/01/2027:** bài bản 2 cho Quan Lộc và Tật Ách, quyền kèm Trọn lá số, bảng giá, hỏi đáp và hai mẫu PDF mới. OpenAPI 1.25.0. Không có migration mới. Công tắc: lời nhắc `luan-1` ở trang cài đặt AI. Hai trang `giao-nhan` và `rieng-tu` có lời mới, phải phát hành lại ở từng nơi thì khách mới thấy.

**Lên production và đợt C phần 1, cùng phiên, 02/01/2027:** chủ dự án đồng ý đẩy `work/doc-la-so` lên kho công khai, đưa lên trang chính và bật bài mới. Production chạy `311bfd1`, lời nhắc `luan-1`, 4.000 token, 120 giây. Quay lại: chọn `cung-2` bằng cùng lệnh của bàn việc, hoặc `cap-nhat.sh lui`. Đợt C phần 1 thêm Mệnh, Phu Thê, Tài Bạch vào lớp luận điểm (`luan-diem-2`), không migration, không đổi API. Một người ghi: phiên chính giữ `src/domain/points/**`, `src/application/essay.py`, `contracts/examples/map.json`, `tests/unit/test_points.py`, `tests/unit/test_essays_db.py`. Tiếp theo: bảy cung còn lại.

**Đợt C phần 2, cùng phiên, 02/01/2027:** bảy cung còn lại có tệp luận điểm riêng (`luan-diem-3`), `DEEP` là cả 12 cung, `lien.toml` bỏ. Không migration, không đổi API. Cùng một người ghi như phần 1. Chưa đối chiếu từng ý với người am hiểu, xem LD04 đến LD17. Ba chuyên đề (`chu-de-2`) và hỏi đáp (`hoi-2`, `soat-7`) dùng cùng lớp này, mới thử bằng máy giả lập. Hợp đồng thêm `coverage` cho chuyên đề và cho `article` của câu hỏi nhận bản 2; web đọc được cả hai bản nên đưa web và API lên cùng lúc. Tiếp theo: đợt D.

**Đợt D và giao diện mọi trang, cùng phiên, 02/01/2027:** chủ dự án yêu cầu làm năm xem, Bát Tự, quảng bá bằng câu hỏi, rồi sửa giao diện từng trang trên PC và điện thoại. Một người ghi: phiên chính.

- Năm xem và Bát Tự: `src/domain/points/year.py`, `pillars.py`, `nam.toml`, `tu_tru.toml`, trường mới trong `contracts/openapi.yaml`. Web và API phải lên cùng lúc vì trang kiểm đúng khóa của câu trả lời. Ý nào chưa có nguồn nằm ở N22–N29 và B15–B20.
- Giao diện: thanh đầu `site-nav.tsx`, dải tựa `page-head.tsx`, bảng mười hai cung `palace-board.tsx`, trang mới `/huong-dan`. Mỗi công cụ hiện kết quả mẫu trước khi hỏi ngày sinh. Mẫu nằm ở `apps/web/lib/samples/`, sinh lại bằng `PYTHONPATH=. python tests/unit/test_web_samples.py`, ca kiểm cùng tệp báo khi mẫu cũ hơn luật.
- Câu hỏi ở trang chủ và liên kết `/?cung=<mã cung>#birth` mở thẳng cung trả lời sau khi lập lá số.
- Không migration. Quay lại: `cap-nhat.sh lui`.
- Chưa làm: đo số người đọc tiếp từ mẫu, bài AI cho năm xem. Chưa có người am hiểu đọc các lời mới.

**Giao diện điện thoại M1 đến M4, phiên chính, 02/01/2027:** nhánh `work/mobile` từ `ded70f4`, đúng bản production đang chạy. Chủ dự án giao kế hoạch bốn đợt: M1 form và bàn số, M2 nạp và mua theo đúng điểm vào, M3 QR và quay về đúng bài, M4 đọc đúng cung, năm xem, Bát Tự và PDF. Một người ghi: phiên chính giữ các tệp dưới đây, không chia cho ai khác.

- M1: `birth-form.tsx`, `home.css`, `page.tsx`, `chart-reader.tsx`, `chart-sheet.tsx` mới, `chart-map.tsx`, `chart-map.css`, `chart.css`, `account-panel.tsx`, `account.css`, `lib/chart-board.tsx`, `tests/integration/{chart,preview,period,reading,tickets}-browser.cjs`.
- M2 và M3: `shop-*.tsx`, `shop.css`, `loaded.tsx`, `lib/shop.ts`, `tests/integration/shop-browser.cjs`.
- M4: `account-access.tsx`, `account-profiles.tsx`, `reading-teaser.tsx`, `profile-reading.tsx`, `chart-panes.tsx`, `chart-overview.css`, `report-page.tsx`.
- Không đổi API, không migration. Cần trường mới thì dừng lại chốt OpenAPI trước.

Kết quả, cùng ngày. Bốn đợt là bốn commit cùng tên trên `work/mobile`, thêm một commit sửa khay cung của M1. API, schema và hợp đồng giữ nguyên.

- Bàn số của điện thoại là một chế độ riêng, `fit` trong `chart-reader.tsx`, vẽ bằng `FitBoard` với `placeOf` như lưới lớn. Chạm một cung mở `ChartSheet`, một `<dialog>` thật.
- Địa chỉ giữ việc đang làm bằng ID và mã phần: `/mua?goi&ho-so&phan&tra&tiep&chon`, `/don-hang/ID?tiep&ho-so&phan`, `/ho-so?ho-so&phan`. Không có tên, ngày sinh, email hay mã chuyển khoản. Giá trị lạ bị bỏ qua, quyền do máy chủ quyết. Khi thêm trường, sửa `readChoice`, `wishOf` và `query` trong `lib/shop.ts` cùng nhau.
- `/ho-so?ho-so=ID&phan=...` mở thẳng bài của phần đó, hoặc nói bước tiếp theo: viết, chờ, mở, hay chưa đủ căn cứ. Quy tắc nằm ở `stepFor` trong `lib/readings.ts`. Tải lại trang hoặc đăng nhập lại vẫn ở phần đang đọc. Đăng xuất thì xóa địa chỉ.
- Tật Ách không bán riêng, nên mọi lối mở cung này đi sang Trọn lá số và nhớ cung để quay về.
- "Đã nhận tiền" chỉ hiện khi máy chủ báo đơn đã trả bằng chuyển khoản. "Kiểm tra lại" chỉ đọc. Ảnh mã QR vẽ từ dữ liệu máy chủ, không gọi dịch vụ ngoài.
- Chưa kiểm trên máy thật: lưu ảnh QR bằng bảng chia sẻ của iPhone, Safari, bàn phím ảo. Chưa có nút mở ứng dụng ngân hàng vì chưa có tích hợp nào được kiểm.
- Nhánh `work/doc-la-so` (`hoi-3`) chưa nằm trong nhánh này. Khi ghép, chỉ tệp này có khả năng xung đột.
