type Result = { header: string } | { field: "account" | "password"; message: string };

// FastAPI caps the Base64 token at 256 characters, including padding.
export function basicHeader(account: string, secret: string): Result {
  if (!account) return { field: "account", message: "Vui lòng nhập tài khoản." };
  if (account.includes(":")) {
    return { field: "account", message: "Tài khoản không được chứa dấu hai chấm." };
  }
  const encoder = new TextEncoder();
  const remaining = 192 - encoder.encode(account).length - 1;
  if (remaining < 1) {
    return { field: "account", message: "Tài khoản quá dài. Giới hạn là 190 byte UTF-8." };
  }
  if (!secret) return { field: "password", message: "Vui lòng nhập mật khẩu." };
  if (encoder.encode(secret).length > remaining) {
    return { field: "password", message: `Mật khẩu cho tài khoản này được dài tối đa ${remaining} byte UTF-8.` };
  }
  const bytes = encoder.encode(account + ":" + secret);
  return { header: "Basic " + btoa(String.fromCharCode(...bytes)) };
}
