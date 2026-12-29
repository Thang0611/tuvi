"""Exercise the Compose startup command without a daemon or any published port."""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
import redis
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_redis_restart(tmp_path: Path) -> None:
    secrets = tmp_path / "secrets"
    env = dict(os.environ, TUVI_SECRETS_DIR=str(secrets))
    init = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py")]
    subprocess.run(init, env=env, check=True)
    password = (secrets / "redis").read_text().strip()
    credentials = {p.name: p.read_text() for p in secrets.iterdir()}
    assert set(credentials) == {
        "postgres",
        "migrator",
        "api",
        "worker",
        "backup",
        "redis",
        "status_admin",
        "status_viewer",
    }
    assert len(set(credentials.values())) == 8
    assert all(re.fullmatch(r"[0-9a-f]{64}\n", value) for value in credentials.values())
    assert secrets.stat().st_mode & 0o077 == 0
    assert subprocess.run(init, env=env, capture_output=True).returncode != 0
    assert (secrets / "redis").read_text().strip() == password

    # Map the container paths to private fixtures. No network listener.
    config = tmp_path / "redis.conf"
    source = (ROOT / "ops/redis.conf").read_text().replace("dir /data", "dir .")
    config.write_text(source + "\nport 0\nunixsocket redis.sock\n")
    command = yaml.safe_load((ROOT / "compose.yaml").read_text())["services"]["redis"]["command"]
    script = command[2].replace("$$", "$").replace("docker-entrypoint.sh ", "")
    script = script.replace("/run/secrets/redis", "secrets/redis")
    script = script.replace("/usr/local/etc/redis/redis.conf", "redis.conf")
    socket = str(tmp_path / "redis.sock")
    log = tmp_path / "server.log"
    for cycle in range(2):
        with log.open("ab") as output:
            proc = subprocess.Popen(
                ["sh", "-ec", script], cwd=tmp_path, stdout=output, stderr=subprocess.STDOUT
            )
            try:
                with redis.Redis(
                    unix_socket_path=socket, password=password, socket_timeout=2
                ) as db:
                    for _ in range(100):
                        assert proc.poll() is None, "Redis exited during startup"
                        if Path(socket).exists():
                            break
                        time.sleep(0.03)
                    assert db.ping()
                    assert db.config_get("appendonly") == {"appendonly": "yes"}
                    with redis.Redis(unix_socket_path=socket) as anonymous:
                        with pytest.raises(redis.AuthenticationError):
                            anonymous.ping()
                    if not cycle:
                        assert db.set("qa:accounts", "qa_a,qa_b")
                    else:
                        assert db.get("qa:accounts") == b"qa_a,qa_b"
            finally:
                proc.terminate()
                proc.wait(timeout=10)
        assert proc.returncode == 0
    assert password not in log.read_text()
