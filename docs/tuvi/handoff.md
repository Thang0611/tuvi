# Sổ bàn giao

Đang làm S00.01–03, nhánh feature/S00-platform-foundation từ efde9f5. Chưa có mốc được duyệt. D01 chờ chủ kỹ thuật. Xem quyết định đề xuất trong ops/local.md.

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
