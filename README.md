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
