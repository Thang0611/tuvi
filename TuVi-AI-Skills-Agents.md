# Tử Vi AI · Bộ công cụ cho đội phát triển

Bản chọn ngày 28/12/2026. Dành cho dự án viết bằng Next.js, Python, FastAPI, PostgreSQL, Redis và Celery. Các agent này giúp xây dựng phần mềm. Khi website hoạt động, bộ tính có phiên bản và một luồng AI có kiểm chứng vẫn là kiến trúc ưu tiên.

## 1. Dùng nhanh

1. Giải nén ZIP ở một thư mục riêng. Giữ cả hai thư mục ẩn trong codex và claude. Mở terminal ở nơi có setup.py. Dùng Python 3.10 trở lên. Thay ../tuvi bằng đường dẫn tới thư mục mã nguồn **đã tồn tại** của bạn.
2. Chọn một công cụ. Lệnh đầu chỉ liệt kê thay đổi. Lệnh thứ hai chép tám cấu hình agent viết riêng và một ma trận yêu cầu. Nếu phát hiện tệp khác nội dung, công cụ dừng trước khi chép. Không sửa AGENTS.md, CLAUDE.md hay thiết lập cá nhân.
3. Mở lại phiên lập trình trong dự án. Có thể bắt đầu bằng agent riêng ngay cả khi chưa cài skill cộng đồng. Các lệnh npx chỉ được in ra. Muốn dùng skill, đọc nguồn và chạy các lệnh đã chọn **từ gốc dự án**, cần Node.js, npm và kết nối mạng.

### Codex

```bash
python3 setup.py codex ../tuvi
python3 setup.py codex ../tuvi --apply
```

### Claude Code

```bash
python3 setup.py claude ../tuvi
python3 setup.py claude ../tuvi --apply
```

Windows có thể thay python3 bằng py -3. Khi cần, thêm --skills later để chỉ in lệnh nhóm sau hoặc --skills all để in cả hai nhóm. Đường dẫn có khoảng trắng cần đặt trong dấu nháy. Có thể tự sao chép thư mục .codex/agents hoặc .claude/agents cùng docs/tuvi/requirements.md. Để gỡ, đối chiếu thay đổi trong Git và chỉ bỏ đúng cấu hình do bạn thêm.

**Nguồn gốc.** ZIP chứa tám vai trò tự biên soạn cho dự án, ở hai định dạng, một danh mục JSON, hướng dẫn, ma trận 80 FR, prompt và chương trình sao chép cục bộ. Các skill và agent cộng đồng được dẫn đến nguồn gốc. ZIP không nhúng mã của bên thứ ba và không tự tải, cài hoặc chạy các công cụ đó.

## 2. Tiêu chí chọn

Ưu tiên phù hợp với các bài kiểm thử của HLD, tác giả hoặc nhóm dự án có nguồn rõ, khả năng xem mã, phạm vi quyền và điều kiện sử dụng. Dùng số sao GitHub để đánh giá mức độ quan tâm ở cấp kho và lượt cài skills.sh ở cấp skill. Đây là số làm tròn, có thể thay đổi và không đại diện cho người dùng duy nhất hay chất lượng thuật toán. [Cách skills.sh xếp hạng](https://skills.sh/docs).

Tại lúc kiểm tra, 12 trang skill dưới đây đều hiển thị Pass ở ba cột Gen Agent Trust Hub, Socket và Snyk. Kết quả quét tự động không bảo đảm an toàn cho phiên bản về sau. Một số bài hướng dẫn mẫu có thể khác phiên bản framework bạn dùng. Đọc SKILL.md, tài liệu tham chiếu, script, quyền và giấy phép trước khi chọn phiên bản.

| Bộ nguồn | Sao GitHub xấp xỉ | Cách dùng và giấy phép quan sát được |
|---|---:|---|
| [obra/superpowers](https://github.com/obra/superpowers) | 344,6 nghìn | MIT. Chọn bốn kỹ thuật khi cần, tránh lặp nếu đã có plugin Superpowers. |
| [anthropics/skills](https://github.com/anthropics/skills) | 212,9 nghìn | Chỉ chọn [frontend-design, Apache 2.0](https://github.com/anthropics/skills/blob/main/skills/frontend-design/LICENSE.txt). Không suy rộng giấy phép cho toàn bộ kho. |
| [wshobson/agents](https://github.com/wshobson/agents) | 44,2 nghìn | MIT. Chọn sáu skill cho API, test, dữ liệu và AI. |
| [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | 36,4 nghìn | [Skill React](https://github.com/vercel-labs/agent-skills/blob/main/skills/react-best-practices/SKILL.md) ghi MIT trong metadata. |
| [VoltAgent cho Claude Code](https://github.com/VoltAgent/awesome-claude-code-subagents) | 27,6 nghìn | MIT. Chọn agent riêng lẻ khi cần xem thêm cách phân vai. |
| [VoltAgent cho Codex](https://github.com/VoltAgent/awesome-codex-subagents) | 6,7 nghìn | MIT. Kiểm tra mô hình, đường dẫn và yêu cầu công cụ của bản mẫu. |

## 3. Danh sách 12 skill và lệnh cài

Mỗi liên kết mở trang chứa hướng dẫn cài và kết quả quét. Bảy skill đầu bao phủ một lát cắt từ bộ tính tới giao diện. Có thể chỉ chọn những dòng liên quan công việc hiện tại.

### Bắt đầu

| Skill | Lượt cài | Nhiệm vụ cụ thể |
|---|---:|---|
| [test-driven-development](https://skills.sh/obra/superpowers/test-driven-development) | 325.7K | Viết phép thử thất bại có ý nghĩa trước khi sửa hoặc triển khai một quy tắc. |
| [verification-before-completion](https://skills.sh/obra/superpowers/verification-before-completion) | 330.0K | Chạy lại kiểm thử liên quan và lưu bằng chứng trước khi công bố hoàn thành. |
| [python-testing-patterns](https://skills.sh/wshobson/agents/python-testing-patterns) | 44.9K | Dùng pytest cho mốc giờ Tý, đổi lịch hai chiều, cờ nhuận và dữ liệu đối chứng. |
| [fastapi-templates](https://skills.sh/wshobson/agents/fastapi-templates) | 28.1K | Khởi tạo router, schema và lỗi xác thực cho /v1/charts/preview. Điều chỉnh theo phiên bản đã khóa. |
| [postgresql-table-design](https://skills.sh/wshobson/agents/postgresql-table-design) | 30.9K | Tạo lược đồ PostgreSQL có ràng buộc duy nhất cho quyền, đơn và mã chuyển tiền. |
| [frontend-design](https://skills.sh/anthropics/skills/frontend-design) | 1.3M | Tạo giao diện có bản sắc, dễ đọc tiếng Việt ở 360 px. Không sao chép website tham khảo. |
| [vercel-react-best-practices](https://skills.sh/vercel-labs/agent-skills/vercel-react-best-practices) | 1.0M | Giảm tải JS, giới hạn Client Components và vòng render của lưới 12 cung. |

Lệnh ở cấp dự án cho Codex. Đổi `-a codex` thành `-a claude-code` nếu dùng Claude Code.

```bash
npx skills add obra/superpowers -a codex --skill test-driven-development --skill verification-before-completion
npx skills add wshobson/agents -a codex --skill python-testing-patterns --skill fastapi-templates --skill postgresql-table-design
npx skills add anthropics/skills -a codex --skill frontend-design
npx skills add vercel-labs/agent-skills -a codex --skill vercel-react-best-practices

```

### Bổ sung theo công việc

| Skill | Lượt cài | Nhiệm vụ cụ thể |
|---|---:|---|
| [writing-plans](https://skills.sh/obra/superpowers/writing-plans) | 349.3K | Chia FR thành thay đổi có kích thước nhỏ, có phụ thuộc và điều kiện hoàn tất. |
| [systematic-debugging](https://skills.sh/obra/superpowers/systematic-debugging) | 392.0K | Tái hiện và cô lập lỗi khác nhau giữa dữ liệu, giao diện và PDF. |
| [e2e-testing-patterns](https://skills.sh/wshobson/agents/e2e-testing-patterns) | 26.6K | Thử hành trình di động từ nhập liệu đến xem lại bài, hai tab và tải PDF. |
| [prompt-engineering-patterns](https://skills.sh/wshobson/agents/prompt-engineering-patterns) | 26.4K | Tách dữ liệu, nguồn, hướng dẫn và cấu trúc JSON đầu ra. Thử khi thiếu căn cứ. |
| [llm-evaluation](https://skills.sh/wshobson/agents/llm-evaluation) | 14.8K | Kiểm tra căn cứ, gán nhầm sao, mâu thuẫn và chi phí của 160 câu thử. |

Lệnh ở cấp dự án cho Codex. Đổi `-a codex` thành `-a claude-code` nếu dùng Claude Code.

```bash
npx skills add obra/superpowers -a codex --skill writing-plans --skill systematic-debugging
npx skills add wshobson/agents -a codex --skill e2e-testing-patterns --skill prompt-engineering-patterns --skill llm-evaluation

```

Đây là lệnh chọn nguồn hiện hành, chưa ghim phiên bản. Dùng `npx skills add wshobson/agents --list` để xem danh sách trước. Đội dùng chung nên ghim bản CLI và thêm @ theo sau bởi SHA đầy đủ vào tên kho sau khi duyệt. Lưu tệp khóa khi công cụ tạo ra, xem lại thay đổi trước khi cập nhật. Không dùng --all, -g hoặc -y cho lần thử đầu. [Tài liệu lệnh](https://github.com/vercel-labs/skills/blob/main/docs/commands.md) · [Đường dẫn theo công cụ](https://github.com/vercel-labs/skills/blob/main/docs/agents.md).

## 4. Tám agent viết riêng trong ZIP

| Tên | Phạm vi | Skill ưu tiên |
|---|---|---|
| tuvi-planner | Phân tích phạm vi, phụ thuộc và rủi ro theo mã FR. Chỉ đọc. | writing-plans, verification-before-completion |
| tuvi-engine | Lập lịch Việt Nam, an sao và kiểm thử các quy tắc xác định. | test-driven-development, python-testing-patterns, systematic-debugging |
| tuvi-web | Giao diện Next.js tiếng Việt, SVG lá số, lịch và tương hợp. | frontend-design, vercel-react-best-practices, e2e-testing-patterns |
| tuvi-api | FastAPI, PostgreSQL, xác thực và quyền đọc của từng hồ sơ. | fastapi-templates, postgresql-table-design, python-testing-patterns |
| tuvi-rag | Kho tri thức có nguồn, luận giải có căn cứ và đánh giá LLM. | prompt-engineering-patterns, llm-evaluation, python-testing-patterns |
| tuvi-billing | Đơn VND, webhook, quyền sử dụng và đối soát ở môi trường thử. | postgresql-table-design, python-testing-patterns, test-driven-development |
| tuvi-reports | Worker Celery, Redis, xuất PDF tiếng Việt, thông báo và khôi phục. | python-testing-patterns, systematic-debugging, e2e-testing-patterns |
| tuvi-review | Rà soát độc lập theo FR và QA, chỉ đọc, ưu tiên lỗi sai lá số, sai quyền và sai tiền. | verification-before-completion, e2e-testing-patterns, llm-evaluation |

Mỗi việc chỉ cần một agent thực hiện và một lượt rà soát khi cần. Tránh giao cùng tệp cho hai agent. Agent phụ không cần gọi thêm agent. Với Codex, yêu cầu rõ tên agent trong phiên chính. Với Claude Code, chỉ định tên agent trong yêu cầu. Nếu công cụ chưa hỗ trợ agent phụ, dùng phần chỉ dẫn của vai trò làm prompt riêng.

Các vai trò phân tích và rà soát được yêu cầu chỉ đọc. Claude Code có danh sách công cụ giới hạn trong tệp. Với Codex, chỉ dẫn bằng văn bản không thay thế kiểm soát quyền từ phiên cha. Không cấp dữ liệu sản xuất, thông tin đăng nhập, khóa thanh toán hoặc quyền triển khai thật cho phiên thử. [Cấu hình Codex](https://developers.openai.com/codex/subagents/) · [Cấu hình Claude Code](https://code.claude.com/docs/en/sub-agents).

## 5. Mười hai agent cộng đồng để tham khảo hoặc thay thế

Hai cột liên kết đến đúng định dạng tương ứng. Mức sao ở phần 2 áp dụng cho kho chứa agent. Chưa đánh giá riêng chất lượng từng agent bằng benchmark.

| Agent | Dùng khi | Bản Codex | Bản Claude Code |
|---|---|---|---|
| architect-reviewer | Rà soát phụ thuộc giữa API, worker và DB | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/04-quality-security/architect-reviewer.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/architect-reviewer.md) |
| python-pro | Tối ưu bộ tính Python | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/02-language-specialists/python-pro.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/02-language-specialists/python-pro.md) |
| nextjs-developer | Kiểm tra trang lá số và ranh giới server/client | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/02-language-specialists/nextjs-developer.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/02-language-specialists/nextjs-developer.md) |
| fastapi-developer | Rà soát dependency, schema, lỗi HTTP | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/02-language-specialists/fastapi-developer.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/02-language-specialists/fastapi-developer.md) |
| postgres-pro | Chỉ mục, truy vấn và giao dịch đồng thời | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/05-data-ai/postgres-pro.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/05-data-ai/postgres-pro.md) |
| llm-architect | Kiểm tra kiến trúc truy xuất và đánh giá mô hình | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/05-data-ai/llm-architect.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/05-data-ai/llm-architect.md) |
| payment-integration | Rà soát đơn, webhook và đối soát, cần điều chỉnh với cổng Việt Nam | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/07-specialized-domains/payment-integration.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/07-specialized-domains/payment-integration.md) |
| devops-engineer | Docker Compose, backup, giám sát và diễn tập phục hồi | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/03-infrastructure/devops-engineer.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/03-infrastructure/devops-engineer.md) |
| accessibility-tester | Kiểm tra lưới 12 cung bằng bàn phím, màu và nhãn | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/04-quality-security/accessibility-tester.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/accessibility-tester.md) |
| test-automator | Tự động hóa luồng đọc thử, mua và mở lại | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/04-quality-security/test-automator.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/test-automator.md) |
| code-reviewer | Rà soát thay đổi trước gộp mã | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/04-quality-security/code-reviewer.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/code-reviewer.md) |
| qa-expert | Kiểm tra độ bao phủ QA-01 đến QA-08 | [TOML](https://github.com/VoltAgent/awesome-codex-subagents/blob/main/categories/04-quality-security/qa-expert.toml) | [Markdown](https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/qa-expert.md) |

## 6. Nguồn chuyên môn và các lựa chọn cần xem xét riêng

- [duandigi/tu-vi-dau-so-research](https://github.com/duandigi/tu-vi-dau-so-research) có 3 sao, MIT. Hữu ích khi thiết kế mẫu kiểm tra nguồn, phản chứng, nhầm dữ kiện và diễn giải. Chính kho ghi một số phần chuẩn hóa trường phái và tri thức còn trong lộ trình. Chỉ dùng nghiên cứu và rà soát.
- [hung-ngm/tu-vi-dau-so](https://github.com/hung-ngm/tu-vi-dau-so) có 0 sao ở thời điểm khảo sát, README giới hạn mục đích cá nhân và giáo dục. Loại khỏi danh mục dùng thương mại.
- [iztro](https://github.com/SylarLong/iztro) khoảng 4,6 nghìn sao, MIT, JavaScript và [lasotuvi](https://github.com/doanguyen/lasotuvi) 51 sao, MIT, Python là thư viện đối chiếu. Lập bảng khác biệt theo giờ Tý, tháng nhuận, quy tắc an sao và năm xem. Khi khác nhau phải chỉ ra quy tắc và nhờ chuyên gia duyệt. Không lấy số đông thư viện làm đáp án.
- [Supabase Postgres Best Practices](https://skills.sh/supabase/agent-skills/supabase-postgres-best-practices/security/snyk) có cảnh báo về lệnh thay đổi cấu hình máy chủ. Có thể đọc làm tham khảo ở môi trường thử. Nhóm đầu dùng postgresql-table-design.
- [RAG Implementation](https://skills.sh/wshobson/agents/rag-implementation/security/snyk) có cảnh báo về nhập nội dung web vào kho tri thức và tạo chỉ mục bên ngoài. Dự án này chỉ nhập tài liệu có quyền, được duyệt, có trường phái và phiên bản. Giữ pgvector nếu cần truy xuất vector.
- [Web Design Guidelines](https://skills.sh/vercel-labs/agent-skills/web-design-guidelines) phù hợp rà soát UI. Chưa xác nhận điều khoản riêng cho bản skill này nên để ở nhóm đọc thêm.
- [Playwright CLI](https://skills.sh/microsoft/playwright-cli/playwright-cli) là một lựa chọn tự động hóa trình duyệt. Trang skill ghi Snyk Fail tại lúc xem, vì vậy bộ khởi đầu chọn e2e-testing-patterns. Phân biệt kết quả quét một skill với thư viện Playwright.

## 7. Cách giao việc đầu tiên

> Dùng tuvi-planner đọc docs/tuvi/requirements.md. Chỉ lập kế hoạch cho FR-03 đến FR-06 và FR-09 đến FR-14, ghi rõ quy tắc nào chưa được chuyên gia duyệt. Đề xuất một API preview, một bộ test biên và một màn hình 360 px chạy được khi tắt LLM. Không sửa mã.

Sau đó dùng tuvi-engine để thống nhất hợp đồng, tuvi-api để nối API và tuvi-web để vẽ. Chỉ đưa một yêu cầu đã có dữ kiện mẫu vào AI. Khi đã có kết quả test, nhờ tuvi-review kiểm tra độc lập. Xem thêm PROMPTS.md và docs/tuvi/requirements.md trong ZIP.
