"""Issue single-project loopback certificates. Never change the host trust store."""

import os
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    directory = Path(os.environ.get("TUVI_SECRETS_DIR", ".secrets"))
    if os.environ.get("APP_ENV", "local") not in {"local", "test"}:
        raise SystemExit("init-tls: chỉ hỗ trợ local hoặc test.")
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or directory.stat().st_mode & 0o077
        or directory.stat().st_uid != os.getuid()
    ):
        raise SystemExit("init-tls: cần thư mục riêng (0700) của người dùng hiện tại.")
    tls = directory / "tls"
    try:
        tls.mkdir(mode=0o700)
    except FileExistsError:
        raise SystemExit("init-tls: đã có thư mục tls, không ghi đè.") from None

    # Keep CA key and CSRs ephemeral. Never mount the client credential into a service.
    with tempfile.TemporaryDirectory(dir=tls) as tmp:

        def openssl(*args: str) -> None:
            subprocess.run(["openssl", *args], check=True, cwd=tls, timeout=15)

        key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
        ca_key = str(Path(tmp).resolve() / "ca.key")
        openssl(
            "req",
            "-x509",
            *key,
            "-days",
            "7",
            "-subj",
            "/CN=TuVi local test CA",
            "-addext",
            "basicConstraints=critical,CA:TRUE,pathlen:0",
            "-addext",
            "keyUsage=critical,keyCertSign",
            "-keyout",
            ca_key,
            "-out",
            "ca.crt",
        )
        for role in ("server", "client"):
            csr = str(Path(tmp).resolve() / f"{role}.csr")
            extensions = Path(tmp).resolve() / f"{role}.ext"
            extensions.write_text(
                "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                f"extendedKeyUsage={role}Auth\n"
                + ("subjectAltName=IP:127.0.0.1,DNS:localhost\n" if role == "server" else "")
            )
            openssl(
                "req",
                "-new",
                *key,
                "-subj",
                f"/CN=TuVi test {role}",
                "-keyout",
                f"{role}.key",
                "-out",
                csr,
            )
            openssl(
                "x509",
                "-req",
                "-in",
                csr,
                "-CA",
                "ca.crt",
                "-CAkey",
                ca_key,
                "-days",
                "7",
                "-extfile",
                str(extensions),
                "-out",
                f"{role}.crt",
            )
    # Compose file secrets are bind mounts read by a different UID. Both parents are 0700.
    for name in ("ca.crt", "server.crt", "server.key"):
        (tls / name).chmod(0o444)


if __name__ == "__main__":
    main()
