# Điều phối Tử Vi AI

Nguồn làm việc là docs/tuvi, tools, .agents/skills và cấu hình trong thư mục gốc. Hai thư mục TuVi-AI-*-Kit là bản tham khảo gốc. Đọc README.md và docs/tuvi/decisions.md trước khi nhận việc. Việc nào thuộc lộ trình trong docs/tuvi/roadmap.md thì chủ động làm tiếp, không chờ giao từng mốc.

## Luôn sẵn sàng lên production

Chủ dự án quyết ngày 02/01/2027: bản nào chạy được thì đưa lên production, kể cả khi tính năng chưa đầy đủ. Chưa đủ không phải lý do để chờ.

- Đưa lên khi ca kiểm của phần vừa sửa đạt, GitHub xanh ở đúng commit đó, đã quét bí mật, và có đường quay lại. Đổi schema thì tập nâng trên bản chép trước.
- Phần làm dở vẫn lên cùng, miễn là không làm hỏng phần đang chạy. Trang nói rõ chỗ nào chưa xong, và phần đó có công tắc tắt riêng.
- Mở cho người được mời trước bằng `ACCOUNT_EMAILS`, rồi mới mở chung. Mở hẹp không cần đợi đủ mọi tiêu chí nghiệm thu.
- Chỉ dừng lại khi: có lỗ hổng bảo mật hoặc nguy cơ mất, lộ dữ liệu; gửi dữ liệu khách cho AI mà khách chưa đồng ý; thu tiền thật. Riêng thu tiền thật cần chủ dự án nói rõ, sau khi trang bán hàng đã được xác nhận thông báo.

## Cách làm

1. Phiên chính xem git status, tools/tuvi_gate.py status, sổ bàn giao và phiếu flows/Sxx.md. So sánh plan.json, requirements.md, architecture.md và HLD trang 24, 26. Báo sai lệch. tuvi-planner chỉ đọc, trả phạm vi, hợp đồng, rủi ro, tiêu chí và danh sách tệp.
2. Phiên chính ghi chủ từng tệp vào docs/tuvi/handoff.md trước khi giao việc. Một tệp chỉ có một người ghi. Chốt OpenAPI, lỗi, sự kiện và migration trước khi chạy song song. Khi có xung đột, dừng tệp liên quan và bàn giao diff cho phiên chính. Không ghi đè sửa đổi người khác.
3. Chọn vai trò theo owners. API giữ apps/api, src/application, db và contracts. Web giữ apps/web. Engine giữ src/domain. Reports giữ apps/worker. Chia src/adapters theo billing, rag, reports hoặc api. DevOps giữ ops và .github. Design giữ docs/design. QA giữ tests/stages, tests/golden và tests/ai. Chỉ phiên chính tích hợp thay đổi dùng chung. Chỉ phân công thêm nếu phạm vi cần.
4. Viết ca lỗi tái hiện được trước, chạy và ghi nguyên nhân, sửa tối thiểu, chạy lại cùng ca và hồi quy. API kiểm cấu trúc, quyền từng đối tượng và giao dịch. Web kiểm bàn phím và bốn viewport. E2E đi từ UI qua API đến DB, thử mất phụ thuộc, gửi trùng, phục hồi. Báo số ca, mã thoát, lỗi và phần chưa chạy.
5. Engine dùng lunar-calendar-validation, tuvi-domain-rules và tuvi-golden-tests. RAG dùng tuvi-rag-validation. Web và Design dùng tuvi-ui-system. Dùng tuvi-privacy khi xử lý hồ sơ. Nếu công cụ không tự nạp, đọc SKILL.md trong .agents/skills tương ứng. Không tự cài nguồn ngoài.
6. tuvi-review chỉ đọc, đối chiếu commit, diff và bằng chứng độc lập. Không tự phê duyệt. Ghi điểm chặn, phần chưa kiểm chứng và bước tiếp theo vào sổ qua phiên chính. Kiểm thử lại sau sửa. Không cần biên nhận hay chữ ký mốc. Chỉ ghi một mốc là "xong" khi CI và `tools/ci.py all` đạt đủ, không bỏ qua ca nào, và chủ dự án chấp thuận. Việc lên production không chờ bước này. Giữ bằng chứng ngoài Git.
7. Kiến thức tử vi và lịch chưa có nguồn chuẩn phải ghi vào docs/tuvi/knowledge-register.md trước khi dùng. Không đánh dấu một mục là đã kiểm chứng khi chưa có nguồn do chủ dự án chỉ định. Không lấy đầu ra của engine làm đáp án.

Chín skill nhóm `start` trong `ops/skills.lock.json` bổ trợ cho các skill nội bộ. Ưu tiên quy tắc dự án và hợp đồng hiện hành khi ví dụ khác với kho. Ví dụ trong skill không cấp phép xóa mã, ghi dữ liệu riêng tư vào log, ký, cài gói hoặc chạy script ngoài. Dùng lệnh kiểm thử trong README.md. Không dùng `find-polluter.sh` làm bằng chứng vì script bỏ qua mã lỗi của npm.
