# Bản thử công khai sau tunnel

Bản này cho người trong nhóm mở trang bằng trình duyệt thường, không cần chứng thư client. Nó là bản phát triển: bộ luật an sao chưa được chuyên gia đối chứng, tài khoản và thanh toán đều tắt. Chỉ nhập dữ liệu giả hoặc dữ liệu của người đã đồng ý thử.

## Khác gì bản local mTLS

| Phần | Local mTLS (S00.08) | Bản thử công khai |
|---|---|---|
| Cổng vào | `ops/nginx.conf`, bắt buộc chứng thư client | `ops/nginx.public-test.conf`, TLS không cần chứng thư client |
| Ai gọi được | Máy có `client.crt` | Tunnel trong mạng `frontend` và loopback của máy chủ |
| `/internal/status`, `/v1/internal/status` | Basic Auth sau mTLS | Trả 404, tài khoản nội bộ không đi qua mạng công cộng |
| Giới hạn tần suất | Không | 20 yêu cầu/giây mỗi địa chỉ, dồn tối đa 60 |
| Khởi động lại | Thủ công | `restart: unless-stopped` cho postgres, redis, api, web, edge |
| `APP_ENV` | `local` hoặc `test` | Luôn là `test` |

Cổng vào vẫn nói TLS để API nhận `X-Forwarded-Proto: https` từ `$scheme` như bản local. Tệp `ops/nginx-routes.conf` dùng chung, không sửa.

## Dựng

Giữ bí mật ngoài Git, trong một thư mục 0700 của người chạy.

```sh
export TUVI_SECRETS_DIR=/duong/dan/rieng/secrets
python3 ops/scripts/init-secrets.py
tls="$TUVI_SECRETS_DIR/tls"; mkdir -m 700 "$tls"; tmp=$(mktemp -d)
key="-newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes"
openssl req -x509 $key -days 825 -subj "/CN=TuVi public test CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign" \
  -keyout "$tmp/ca.key" -out "$tls/ca.crt"
openssl req -new $key -subj "/CN=TuVi public test edge" -keyout "$tls/server.key" -out "$tmp/server.csr"
printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:edge,DNS:localhost,IP:127.0.0.1\n' > "$tmp/server.ext"
openssl x509 -req -in "$tmp/server.csr" -CA "$tls/ca.crt" -CAkey "$tmp/ca.key" -CAcreateserial \
  -days 825 -extfile "$tmp/server.ext" -out "$tls/server.crt"
rm -rf "$tmp" "$tls/ca.srl"; chmod 444 "$tls"/ca.crt "$tls"/server.crt "$tls"/server.key
```

Khóa CA bị xóa ngay sau khi cấp. Chứng thư có tên `edge` cho tunnel và `localhost` cho kiểm tra trên máy chủ. `init-tls.py` không dùng ở đây vì chứng thư của nó chỉ có hạn 7 ngày và kèm khóa client.

```sh
export APP_ENV=test BUILD_SHA="$(git rev-parse HEAD)"
tuvi_public() {
  docker compose --env-file /dev/null -p tuvitest -f compose.yaml -f compose.web.yaml \
    -f compose.edge.yaml -f compose.public-test.yaml "$@"
}
tuvi_public up -d --build --wait api web edge redis
port=$(tuvi_public port edge 8443 | sed 's/.*://')
curl --noproxy '*' --cacert "$tls/ca.crt" -i "https://localhost:$port/health/ready"
```

`/health/ready` phải trả 200 và migration phải ở `0010_readings`. `https://localhost:$port/internal/status` phải trả 404.

Phần tổng quan dưới lá số ghi "chưa có tài liệu" cho tới khi có sách. Bản này chặn `/quan-tri`, nên cả nhập lẫn phát hành đều làm bằng lệnh. Lệnh `import` in ra mã gói để dùng ở lệnh sau:

```sh
tuvi_public run --rm --no-deps -T migrate python -m db.knowledge import < GOI.json
tuvi_public run --rm --no-deps migrate python -m db.knowledge publish TEN_BAN MA_GOI
tuvi_public run --rm --no-deps migrate python -m db.knowledge off      # ngừng dùng sách
```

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

4. Chạy lại `up -d --wait` với thêm `-f compose.tunnel.yaml`.

Tunnel xác minh chứng thư của `edge` bằng CA riêng của bản thử. Không tắt xác minh TLS.

## Cập nhật và gỡ

- Cập nhật mã: chạy lại `up -d --build --wait`. Job `migrate` chạy trước API. Dữ liệu nằm trong volume `tuvitest_pgdata`.
- Lá số đã lưu giữ nguyên bộ luật lúc lập. Khi bảng luật đổi, `RULES_VERSION` phải đổi theo; `tests/unit/test_tuvi_engine.py::test_rules_version_changes_with_the_output` sẽ trượt nếu quên.
- Tạm dừng nhận khách: `tuvi_public stop tunnel`. Gỡ hẳn: `tuvi_public down -v --rmi local`, xóa tunnel bằng `cloudflared tunnel delete <tên>` và xóa bản ghi DNS trong bảng điều khiển Cloudflare.

## Giới hạn đã biết

- Trang không có lớp đăng nhập. Ai có đường dẫn đều mở được và tạo được bản nháp. Web gửi `X-Robots-Tag: noindex, nofollow`.
- Lớp tài khoản S05 (`compose.accounts.yaml`) không ghép vào bản này: email thử chỉ là `@example.test` và mã xác minh hiện trên trang.
- `BUILD_SHA` là commit gốc của cây làm việc. Nếu cây còn thay đổi chưa commit thì ảnh chứa cả phần đó.
