# Production

Dự án có đúng hai môi trường.

| Môi trường | `APP_ENV` | Dùng cho |
|---|---|---|
| Development | `local`, hoặc `test` khi máy chạy bài thử | Máy phát triển và project thử. Xem [local.md](local.md) |
| Production | `production` | Trang công khai sau tunnel. Lớp `compose.production.yaml` tự đặt giá trị này |

Không có staging. Bộ luật an sao chưa được chuyên gia đối chứng, và trang ghi rõ điều đó. Trang chỉ nhận tài khoản của người được mời và chưa thu tiền. Chỉ nhập dữ liệu giả hoặc dữ liệu của người đã đồng ý thử.

## Khác gì bản Development

| Phần | Development (mTLS, S00.08) | Production |
|---|---|---|
| Cổng vào | `ops/nginx.conf`, bắt buộc chứng thư client | `ops/nginx.production.conf`, TLS không cần chứng thư client |
| Ai gọi được | Máy có `client.crt` | Tunnel trong mạng `frontend` và loopback của máy chủ |
| HTTP thường | Bật được bằng `compose.dev-http.yaml` | API từ chối khởi động nếu có `DEV_HTTP_ENABLED=1` |
| `/internal/status`, `/v1/internal/status` | Basic Auth sau mTLS | Cổng vào trả 404, API trả 403. Dùng `dc ps` và `/health/ready` |
| Giới hạn tần suất | Không | 20 yêu cầu/giây mỗi địa chỉ, dồn tối đa 60. Đăng nhập, đăng ký và mã: 11 lần liền, rồi 10 lần/phút. Gửi phiếu: 5 lần liền, rồi 2 lần/phút. Tra mã phiếu: 6 lần liền, rồi 6 lần/phút |
| Tệp mã và kiểu chữ trong `/_next/static/` | Trình duyệt giữ một năm | Như Development. Mạng phân phối trước tunnel cũng giữ, nên phần lớn không tới cổng vào và không tốn lượt. Mọi đường khác vẫn `no-store` |
| Khởi động lại | Thủ công | `restart: unless-stopped` |
| Sao lưu | Khi ghép lớp `compose.backup.yaml` | Luôn ghép `compose.backup.yaml` |

Lập lá số, đối chiếu, xem năm, xuất ảnh và tổng quan miễn phí chạy như nhau ở cả hai môi trường. Cổng vào vẫn nói TLS để API nhận `X-Forwarded-Proto: https` từ `$scheme`. Tệp `ops/nginx-routes.conf` dùng chung.

## Mở cho người được mời

Từ ngày 02/01/2027 production nhận tài khoản của những địa chỉ trong `ACCOUNT_EMAILS`, và không của ai khác. API từ chối khởi động khi thiếu một trong các điều kiện sau:

- `ACCOUNT_EMAILS` chỉ gồm địa chỉ đầy đủ, không có cả tên miền.
- Có gửi thư (`MAIL_ENABLED`). Mã xác minh và mã đặt lại mật khẩu đi bằng thư, và nằm mã hóa trong hàng đợi.
- Cửa hàng chỉ chạy với `SHOP_PRETEND=1`: nút của khách được tính là đã chuyển khoản, không có tiền thật. Đường nhận tin của cổng thanh toán không tồn tại và `shop-worker` không chạy.

Cần các lớp: `compose.accounts.yaml`, `compose.google.yaml`, `compose.readings.yaml`, `compose.writer.yaml`, `compose.shop.yaml`, `compose.reports.yaml`, `compose.mail.yaml`, cuối cùng là `compose.invited.yaml`, cùng `--profile workers` và `WORKER_ENABLED=1`.

```sh
for one in s05 s07 s09 s10; do python3 ops/scripts/init-secrets.py --add-$one; done
# Ba khóa sau đọc từ đầu vào chuẩn: --add-writer, --add-mail, --add-google
```

Cất `profile_key` cùng chỗ với `backup_key`: mất khóa này là mất mọi hồ sơ, bài luận và báo cáo. Các khóa `reading_key`, `shop_key`, `report_key`, `mail_key` suy ra từ nó.

Khoản giả lập mang số tham chiếu bắt đầu bằng `GIALAP-`. **Trước khi thu tiền thật phải xóa hết xu và nội dung mở bằng khoản giả lập.**

**Bật, tắt AI và cửa hàng.** Trang quản trị đóng ở production, nên làm bằng lệnh. Mới dựng thì cả hai đều tắt.

```sh
dc exec -T api python -m apps.api.desk show
dc exec -T api python -m apps.api.desk shop open          # off, paused, open
dc exec -T api python -m apps.api.desk ai MO_HINH MO_HINH_DOC_LAI --cents 500
dc exec -T api python -m apps.api.desk ai MO_HINH MO_HINH_DOC_LAI --prompt luan-1 --tokens 4000 --seconds 120
dc exec -T api python -m apps.api.desk ai off
```

**Đóng lại.** Bỏ một địa chỉ khỏi `ACCOUNT_EMAILS` rồi dựng lại `api` và `worker-mail` thì người đó ra ngay, kể cả phiên đang mở. Đóng hết: gỡ các lớp trên rồi dựng lại `api` và `web`. Dữ liệu còn nguyên.

## Phần đang tắt và lý do

| Cờ | Lớp bật cờ | Vì sao tắt ở production |
|---|---|---|
| `ADMIN_ENABLED` | `compose.admin.yaml` | Cổng vào chặn `/quan-tri` và `/v1/admin`. Chưa rà soát việc mở trang nhân viên ra ngoài |
| Tiền thật | `compose.shop.yaml` không có `compose.invited.yaml` | Chờ trang bán hàng được xác nhận thông báo và chủ dự án nói rõ. API và `shop-worker` từ chối |
| Mọi người đều mở được tài khoản | | Chưa có nút xóa cả tài khoản, và API chỉ nhận danh sách địa chỉ |
| `DEV_HTTP_ENABLED` | `compose.dev-http.yaml` | Chỉ cho máy phát triển |

## Dựng lần đầu

Giữ bí mật ngoài Git, trong một thư mục 0700 của người chạy.

```sh
export TUVI_SECRETS_DIR=/duong/dan/rieng/secrets
python3 ops/scripts/init-secrets.py
python3 ops/scripts/init-secrets.py --add-s06      # backup_key, khóa của bản sao lưu
tls="$TUVI_SECRETS_DIR/tls"; mkdir -m 700 "$tls"; tmp=$(mktemp -d)
key="-newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes"
openssl req -x509 $key -days 825 -subj "/CN=TuVi edge CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign" \
  -keyout "$tmp/ca.key" -out "$tls/ca.crt"
openssl req -new $key -subj "/CN=TuVi edge" -keyout "$tls/server.key" -out "$tmp/server.csr"
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:edge,DNS:localhost,IP:127.0.0.1\n' > "$tmp/server.ext"
openssl x509 -req -in "$tmp/server.csr" -CA "$tls/ca.crt" -CAkey "$tmp/ca.key" -CAcreateserial \
  -days 825 -extfile "$tmp/server.ext" -out "$tls/server.crt"
rm -rf "$tmp" "$tls/ca.srl"; chmod 444 "$tls"/ca.crt "$tls"/server.crt "$tls"/server.key
```

Khóa CA bị xóa ngay sau khi cấp. Chứng thư có tên `edge` cho tunnel và `localhost` cho kiểm tra trên máy chủ. `init-tls.py` không dùng ở đây vì chứng thư của nó chỉ có hạn 7 ngày và kèm khóa client. Cất `backup_key` ở một nơi khác máy chủ ngay lúc này: mất khóa là mất mọi bản sao lưu.

Chạy trang từ một thư mục mã riêng, luôn ở đúng commit đang phục vụ. Container đọc thẳng các tệp trong `ops/`. Nếu dùng chung thư mục đang phát triển, việc đổi nhánh có thể làm trang không khởi động lại được.

```sh
export BUILD_SHA="$(git rev-parse HEAD)"
dc() {
  APP_ENV=production docker compose --env-file /dev/null -p tuvitest -f compose.yaml \
    -f compose.web.yaml -f compose.edge.yaml -f compose.production.yaml -f compose.backup.yaml "$@"
}
dc up -d --build --wait api web edge redis backup
```

Tên project `tuvitest` có từ trước. **Không đổi tên này.** Tên project là tên của volume chứa cơ sở dữ liệu; đổi tên thì trang mở ra với dữ liệu trống.

Thêm lớp khi cần: `compose.tunnel.yaml` để nối ra ngoài, `compose.offsite.yaml` để gửi bản sao lưu đi nơi khác, `compose.library.yaml` để sao lưu kho sách. Hai lớp sau ghi ở [recovery.md](recovery.md). Trang quản trị đang tắt nên không có ai báo khi sao lưu lỗi. Xem `dc ps` mỗi ngày: `backup` và `offsite` phải là `healthy`.

Phần tổng quan dưới lá số ghi "chưa có tài liệu" cho tới khi có sách. Bản này chặn `/quan-tri`, nên cả nhập lẫn phát hành đều làm bằng lệnh. Lệnh `import` in ra mã gói để dùng ở lệnh sau:

```sh
dc run --rm --no-deps -T migrate python -m db.knowledge import < GOI.json
dc run --rm --no-deps migrate python -m db.knowledge publish TEN_BAN MA_GOI
dc run --rm --no-deps migrate python -m db.knowledge off      # ngừng dùng sách
```

## Mười trang thông tin

Nội dung nằm ở `db/pages/`. Sau mỗi lần cập nhật, chạy lệnh dưới đây. Trang nào không đổi thì giữ nguyên, trang đổi thì thành phiên bản mới, bản cũ vẫn lưu.

```sh
dc run --rm --no-deps migrate python -m db.pages 'ai cho đăng, theo quyết định nào'
```

## Phiếu phản ánh

Lớp `compose.tickets.yaml` đặt `TICKETS_ENABLED=1` cho API. Lớp này không cần tài khoản, trang quản trị hay AI, nên được phép dùng ở production. Chưa ghép thì trang `/ho-tro` vẫn mở, và nói kênh đang tắt khi khách bấm gửi.

```sh
python3 ops/scripts/init-secrets.py --add-s08      # tạo ticket_key, không thay khóa đã có
```

Cất `ticket_key` cùng chỗ với `backup_key`. Thêm `-f compose.tickets.yaml` vào hàm `dc`, rồi chạy lại lệnh `up`. Từ lúc bật, cookie `tuvi_guest` có đường dẫn `/v1` thay cho `/v1/charts`. Khách đã lập lá số trước lúc bật phải lập lại mới báo sai được lá số đó.

Trang quản trị đang đóng, nên đọc và trả lời phiếu bằng lệnh. `ABCD` là bốn ký tự đầu của mã. Mỗi lần mở và mỗi lần trả lời đều vào nhật ký.

```sh
dc run --rm --no-deps migrate python -m db.tickets list --state open
dc run --rm --no-deps migrate python -m db.tickets show ABCD
dc run --rm --no-deps migrate python -m db.tickets answer ABCD
dc run --rm --no-deps migrate python -m db.tickets answer ABCD --state closed
dc run --rm --no-deps migrate python -m db.tickets erase ABCD
```

**Trả lời.** Chạy lệnh `answer` trước, rồi mới gõ câu trả lời khách sẽ đọc, xuống dòng và bấm Ctrl+D. Đừng viết câu trả lời vào dòng lệnh, kể cả bằng `echo` hay `<<`: dòng lệnh nằm lại trong lịch sử của shell, và người khác trên máy chủ dùng chung thấy được nó trong danh sách tiến trình. Câu trả lời đã viết sẵn trong một tệp thì thêm `-T` ngay trước `migrate` và `< TEP.txt` ở cuối. Với `--state closed` hoặc `--state in_progress`, bấm Ctrl+D ngay để chỉ đổi trạng thái.

**Xóa theo yêu cầu.** Khi khách muốn xóa, hãy hỏi khách mã phiếu, chạy `show` để chắc là đúng phiếu, rồi chạy `erase`. Không lấy lại được. Lệnh xóa hẳn lời nhắn, câu trả lời và phần khách gửi kèm, in ra đã xóa những gì, và chạy lại lần nữa cũng không sao. Loại, trạng thái, thời điểm và các phiên bản đã dùng được giữ lại. Muốn báo cho khách thì chạy `answer` sau `erase`. Khách tự xóa lá số nháp thì ngày giờ sinh đã gửi kèm phiếu mất theo ngay.

Bản sao lưu tạo trước lúc xóa vẫn còn các phần đó, ở dạng mã hóa. Hãy ghi số dài của phiếu ra một nơi ngoài máy chủ. Nếu phục hồi từ một bản như vậy thì chạy lại `erase` cho số đó.

Không ai được báo khi có phiếu mới. Xem `list` mỗi ngày. Phiếu có lời nói thẳng ý muốn chết vẫn được nhận như mọi phiếu, và trang hiện ngay số điện thoại hỗ trợ cạnh mã phiếu.

Tối đa 5 phiếu một giờ cho mỗi người gửi và 300 phiếu trong 24 giờ cho cả trang. Khi đã có 250 phiếu, 50 chỗ còn lại chỉ nhận loại `privacy`. Loại `worrying` không tính vào số của cả trang và không bao giờ bị từ chối vì hết chỗ, vì chỉ người có tài khoản mới gửi được. Ba số này là `TICKETS_PER_HOUR`, `TICKETS_PER_DAY` và `PLACES_FOR_PRIVACY` trong `src/application/tickets.py`. Lời bấm "hữu ích" đếm riêng, cùng hai mức đầu, nên không làm hết phần của phiếu báo lỗi; bấm lại cho cùng một bài thì không đếm thêm. Người gửi được nhận ra bằng cookie, mà cookie thì bỏ được, nên cổng vào còn đếm theo địa chỉ: `ticket_send` và `ticket_look` trong `ops/nginx-http.conf`.

Lời nhắn, phần đính kèm và câu trả lời bị xóa 90 ngày sau lần cập nhật cuối. Dấu người gửi bị xóa sau một giờ. API vẫn làm hai việc này khi đã gỡ lớp `compose.tickets.yaml`.

## Nối tunnel

`compose.tunnel.yaml` thêm một connector Cloudflare Tunnel. Connector chỉ gọi ra ngoài, không mở cổng trên máy chủ, và chỉ thấy `edge` qua mạng `frontend`.

1. Tạo tunnel và bản ghi DNS bằng tài khoản Cloudflare của tên miền: `cloudflared tunnel create <tên>` rồi `cloudflared tunnel route dns <tên> <tên miền con>`.
2. Chép tệp chứng thực `<UUID>.json` thành `$TUVI_SECRETS_DIR/tunnel.json`, quyền 0444. Thư mục cha 0700 chặn người dùng khác.
3. Viết tệp ingress ngoài Git và đặt `TUVI_TUNNEL_CONFIG` trỏ tới nó:

```yaml
tunnel: <UUID>
credentials-file: /run/secrets/tunnel
ingress:
  - hostname: <tên miền con>
    service: https://edge:8443
    originRequest:
      caPool: /run/secrets/tls_ca
      originServerName: edge
  - service: http_status:404
```

4. Thêm `-f compose.tunnel.yaml` vào hàm `dc` rồi chạy lại lệnh `up` ở trên, thêm tên `tunnel`.

Tunnel xác minh chứng thư của `edge` bằng CA riêng của trang. Không tắt xác minh TLS.

## Cập nhật

Mục này dành cho trang đã chạy bằng lớp `compose.production.yaml`. Bản thử cũ hơn thì làm mục [Chuyển bản thử cũ sang production](#chuyển-bản-thử-cũ-sang-production-làm-một-lần) trước. Làm lần lượt. Dừng ngay khi một bước lỗi.

1. **Sao lưu.** Làm khi mã cũ còn nguyên. Lệnh phải in `backup_ok`.

   ```sh
   dc exec backup bash /opt/tuvi/backup.sh backup
   dc run --rm --no-deps offsite list        # nếu có kho ngoài: bản vừa tạo phải có mặt sau một phút
   ```

2. **Ghi lại bản đang chạy.** Giữ ảnh cũ bằng một nhãn riêng, vì lần dựng mới sẽ lấy mất nhãn `latest`.

   ```sh
   old=$(dc exec -T api printenv BUILD_SHA); echo "$old"
   for name in api web migrate; do docker tag "tuvitest-$name:latest" "tuvitest-$name:$old"; done
   schema() { dc exec -T postgres psql -XAtq -U postgres -d tuvi -c "SELECT version_num FROM tuvi.alembic_version"; }
   before=$(schema); echo "$before"
   ```

3. **Lấy mã mới và dựng.** Trang vẫn chạy bản cũ trong lúc dựng. Cây mã phải sạch, vì `BUILD_SHA` chỉ nói về commit.

   ```sh
   git fetch && git switch --detach COMMIT_MOI && test -z "$(git status --porcelain)" &&
     export BUILD_SHA="$(git rev-parse HEAD)" &&
     dc config -q && dc build migrate api web && echo DA_DUNG    # thêm offsite offsite-fetch nếu có ghép
   git diff "$old" HEAD -- db/bootstrap.sql
   ```

   Không thấy `DA_DUNG` thì dừng lại: có bước chưa xong và `BUILD_SHA` có thể còn là của bản cũ. Lệnh `git diff` in ra dòng nào thì chạy dòng đó bằng tay sau bước 4, vì `db/bootstrap.sql` chỉ tự chạy lúc tạo cơ sở dữ liệu.

4. **Nâng schema.** Từ lúc này bản cũ có thể báo `SCHEMA_NOT_READY` cho tới khi xong bước 5.

   ```sh
   dc run --rm --no-deps migrate
   ```

   Muốn quay lại được nhanh thì trước lệnh này ngừng trang rồi chép nguyên volume `pgdata`, như bước 3 của mục [Chuyển bản thử cũ sang production](#chuyển-bản-thử-cũ-sang-production-làm-một-lần). Bản chép không mã hóa, nên xóa khi bản mới đã chạy ổn.

5. **Đổi bản.** Ghi thêm `tunnel`, `offsite` vào lệnh đầu nếu trang dùng các lớp đó. Hai lệnh sau luôn tạo lại `edge` và `backup`: hai dịch vụ này đọc tệp từ thư mục mã, và Compose không nhận ra khi chỉ nội dung tệp đổi. Bật riêng từng dịch vụ, để `backup` lỗi không giữ trang ở trạng thái đóng.

   ```sh
   dc up -d --no-build --wait api web redis
   dc up -d --no-build --wait --no-deps --force-recreate edge
   dc up -d --no-build --wait --no-deps --force-recreate backup
   ```

6. **Kiểm sức khỏe và đi thử.** Lệnh thử lập một lá số giả, đọc tổng quan và thử các đường phải đóng. Chạy một lần trên máy chủ và một lần qua tên miền.

   ```sh
   dc ps; schema
   port=$(dc port edge 8443 | sed 's/.*://')
   CURL_CA_BUNDLE="$TUVI_SECRETS_DIR/tls/ca.crt" bash ops/scripts/smoke-site.sh "https://localhost:$port"
   bash ops/scripts/smoke-site.sh "https://TEN_MIEN"
   ```

Giữ ảnh của bản trước tới lần cập nhật sau. Sau đó xóa đúng tên: `docker rmi tuvitest-api:COMMIT_CU`, và tương tự cho `web`, `migrate`. Không dùng lệnh `prune` trên máy chủ dùng chung.

Lá số đã lưu giữ nguyên bộ luật lúc lập. Khi bảng luật đổi, `RULES_VERSION` phải đổi theo; `tests/unit/test_tuvi_engine.py::test_rules_version_changes_with_the_output` sẽ trượt nếu quên.

## Quay lại bản cũ

So `before` với kết quả `schema` lúc này.

**Schema không đổi: chỉ quay lại ảnh.** Không mất dữ liệu.

```sh
git switch --detach "$old" && export BUILD_SHA="$old"
for name in api web migrate; do docker tag "tuvitest-$name:$old" "tuvitest-$name:latest"; done
dc up -d --no-build --wait api web redis
dc up -d --no-build --wait --no-deps --force-recreate edge
dc up -d --no-build --wait --no-deps --force-recreate backup
```

Rồi làm lại bước 6.

**Schema đã đổi: quay lại ảnh là không đủ.** API cũ chỉ nhận đúng schema của nó, nên `/health/ready` trả 503 `SCHEMA_NOT_READY` và lệnh `migrate` cũ báo lỗi. Có hai cách:

1. Sửa lỗi rồi cập nhật tiếp lên bản mới hơn. Ưu tiên cách này, vì không mất dữ liệu.
2. Phục hồi cơ sở dữ liệu từ bản sao lưu ở bước 1. Mọi thứ ghi sau bản đó sẽ mất. Quay mã và ảnh về bản cũ như trên nhưng chưa chạy `up`, rồi làm theo mục Phục hồi của [recovery.md](recovery.md).

Chỉ phục hồi cơ sở dữ liệu trong hai trường hợp: phải bỏ một lần nâng schema, hoặc dữ liệu đã mất hay hỏng. Không chạy lệnh hạ migration trên cơ sở dữ liệu đang dùng.

## Chuyển bản thử cũ sang production, làm một lần

Dành cho trang được dựng trước `0008_admin`. Mã cũ không có lớp `compose.production.yaml` và `compose.backup.yaml`, và ảnh cũ từ chối `APP_ENV=production`. Vì vậy có hai thư mục mã và hai hàm lệnh: `cu` chỉ dùng cho bản cũ, `dc` chỉ dùng cho bản mới. Hai mục Cập nhật và Quay lại ở trên không dùng được cho lần này. Trang ngừng từ bước 3 tới hết bước 5. Dừng ngay khi một bước lỗi.

1. **Chuẩn bị.** Chạy trong `bash`. Thư mục mã mà trang cũ đang đọc tệp thì để yên, không đổi nhánh.

   ```sh
   export TUVI_SECRETS_DIR=/duong/dan/rieng/secrets TUVI_TUNNEL_CONFIG=/duong/dan/rieng/tunnel.yml
   old=$(docker exec tuvitest-api-1 printenv BUILD_SHA); new=COMMIT_MOI_DAY_DU; echo "$old"
   CU=/duong/dan/ma-cu; MOI=/duong/dan/ma-moi
   git worktree add --detach "$CU" "$old" && git worktree add --detach "$MOI" "$new"
   chay() { (cd "$1" && shift && docker compose --env-file /dev/null -p tuvitest -f compose.yaml -f compose.web.yaml -f compose.edge.yaml "$@"); }
   cu() { APP_ENV=test BUILD_SHA="$old" chay "$CU" -f compose.public-test.yaml -f compose.tunnel.yaml "$@"; }
   dc() { APP_ENV=production BUILD_SHA="$new" chay "$MOI" -f compose.production.yaml -f compose.backup.yaml -f compose.tunnel.yaml "$@"; }
   chep() { docker run --rm --network none -v "$1:/cu:ro" -v "$2:/moi" --entrypoint cp postgres:17-bookworm -a /cu/. /moi/; }
   python3 "$MOI/ops/scripts/init-secrets.py" --add-s06
   ```

   Lệnh cuối tạo `backup_key`. Cất một bản ở nơi khác máy chủ trước khi đi tiếp: mất khóa là mất mọi bản sao lưu.

2. **Giữ ảnh cũ và dựng ảnh mới.** Trang vẫn chạy bản cũ.

   ```sh
   for name in api web migrate; do docker tag "tuvitest-$name:latest" "tuvitest-$name:$old"; done
   cu config -q && dc config -q && dc build migrate api web
   ```

3. **Ngừng trang và chép nguyên volume.** Lệnh `du` phải cho thấy bản chép có dữ liệu.

   ```sh
   cu stop edge api postgres
   docker volume create tuvitest_pgdata_truoc && chep tuvitest_pgdata tuvitest_pgdata_truoc
   docker run --rm --network none -v tuvitest_pgdata_truoc:/giu:ro --entrypoint du postgres:17-bookworm -sh /giu
   ```

4. **Nâng schema.** `db/bootstrap.sql` chỉ chạy lúc tạo cơ sở dữ liệu, nên bốn dòng mới của tệp đó phải làm bằng tay. Nhờ chúng, khóa và lời khách viết không lọt vào nhật ký của PostgreSQL khi một câu lệnh lỗi.

   ```sh
   dc up -d --wait --no-deps postgres && dc run --rm --no-deps migrate
   dc exec -T postgres psql -v ON_ERROR_STOP=1 -U postgres -d tuvi \
     -c "ALTER ROLE tuvi_migrator SET log_parameter_max_length = 0" \
     -c "ALTER ROLE tuvi_migrator SET log_parameter_max_length_on_error = 0" \
     -c "ALTER ROLE tuvi_worker SET log_parameter_max_length = 0" \
     -c "ALTER ROLE tuvi_worker SET log_parameter_max_length_on_error = 0"
   ```

5. **Bật bản mới.** `edge` và `backup` bật riêng, để một dịch vụ lỗi không che lỗi của dịch vụ kia.

   ```sh
   dc up -d --no-build --wait api web redis
   dc up -d --no-build --wait --no-deps --force-recreate edge
   dc up -d --no-build --wait --no-deps --force-recreate backup
   dc up -d --no-build --wait --no-deps --force-recreate tunnel
   dc exec backup bash /opt/tuvi/backup.sh backup        # phải in backup_ok
   ```

6. **Đi thử** như bước 6 của mục Cập nhật. Từ đây dùng mục Cập nhật với hàm `dc` này, và thư mục mã của trang là `$MOI`.

**Quay lại bản cũ.** Mọi thứ khách ghi từ bước 3 sẽ mất. Chỉ chạy `volume rm` khi lệnh `du` ở bước 3 cho thấy bản chép có dữ liệu.

```sh
dc stop tunnel edge api backup && dc rm -sf postgres backup
docker volume rm tuvitest_pgdata && docker volume create tuvitest_pgdata
chep tuvitest_pgdata_truoc tuvitest_pgdata
for name in api web migrate; do docker tag "tuvitest-$name:$old" "tuvitest-$name:latest"; done
cu up -d --no-build --wait postgres redis api web
cu up -d --no-build --wait --no-deps --force-recreate edge
cu up -d --no-build --wait --no-deps --force-recreate tunnel
```

Bản chép không mã hóa. Xóa nó bằng `docker volume rm tuvitest_pgdata_truoc` khi bản mới đã chạy ổn và đã có bản sao lưu đầu tiên.

## Dừng và gỡ

- Tạm dừng nhận khách: `dc stop tunnel`.
- Gỡ hẳn: `dc down -v --rmi local`. **Lệnh này xóa cơ sở dữ liệu và các bản sao lưu trên máy.** Sau đó xóa tunnel bằng `cloudflared tunnel delete <tên>` và xóa bản ghi DNS trong bảng điều khiển Cloudflare.

## Giới hạn đã biết

- Trang không có lớp đăng nhập. Ai có đường dẫn đều mở được và tạo được bản nháp. Web gửi `X-Robots-Tag: noindex, nofollow`.
- Chưa có kênh gửi tin khi một dịch vụ hỏng. Người trực phải tự xem `dc ps`.
- Trang ngừng vài giây mỗi lần đổi bản.
