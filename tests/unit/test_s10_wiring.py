"""S10 wiring: who sets the pages has no way out, and who sends mail opens no chart."""

import hmac
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from src.application.report import mail_key, report_key

ROOT = Path(__file__).resolve().parents[2]
IDENT = "00000000-0000-4000-8000-000000000003"
PASSWORD = "re_made-up.Password:for/tests"


def text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def layer(name: str) -> dict[str, Any]:
    config: dict[str, Any] = yaml.safe_load(text(name))
    return config


def rules(name: str) -> list[str]:
    block = text("ops/nginx-http.conf").split(f"{name} {{")[1].split("\n}\n")[0]
    return [line.split()[0].strip('"') for line in block.splitlines()[1:] if line.strip()]


def passes(name: str, value: str) -> bool:
    return any(
        bool(re.search(rule[1:], value)) if rule.startswith("~") else rule == value
        for rule in rules(name)
    )


def test_the_edge_lets_through_what_reports_need_and_nothing_near_it() -> None:
    (path,) = re.findall(r"location ~ (\^/v1/\(auth\S+) \{", text("ops/nginx-routes.conf"))
    report = f"/v1/reports/{IDENT}"
    for uri in ("/v1/reports", report, f"{report}/resume", f"{report}/mail", f"{report}/download",
                f"/v1/profiles/{IDENT}/reports"):  # fmt: skip
        assert re.search(path, uri), uri
    for uri in ("/v1/reports/", "/v1/reports/x", f"{report}/", f"{report}/file",
                f"{report}/download/x", "/v1/profiles/reports"):  # fmt: skip
        assert not re.search(path, uri), uri
    for uri in ("/v1/reports", f"{report}/resume", f"{report}/mail"):
        assert passes("$allowed_method", f"POST:{uri}"), uri
    for line in (f"POST:{report}", f"POST:{report}/download", "PUT:/v1/reports",
                 f"DELETE:{report}", f"POST:/v1/profiles/{IDENT}/reports"):  # fmt: skip
        assert not passes("$allowed_method", line), line


def test_the_page_of_a_report_is_reached_by_its_whole_id_only() -> None:
    assert passes("$web_path", f"/bao-cao/{IDENT}")
    assert passes("$web_path", "/mau-bao-cao")
    for uri in ("/bao-cao", "/bao-cao/", "/bao-cao/x", f"/bao-cao/{IDENT}/x", f"/bao-cao/{IDENT}x"):
        assert not passes("$web_path", uri), uri


def like_the_others(service: dict[str, Any]) -> None:
    like = layer("compose.readings.yaml")["services"]["worker-readings"]
    for name in ("profiles", "image", "pull_policy", "restart", "user", "depends_on", "cap_drop",
                 "security_opt", "read_only", "tmpfs"):  # fmt: skip
        assert service[name] == like[name], name
    assert "ports" not in service and "volumes" not in service


def test_who_sets_the_pages_has_no_way_out_and_no_key_of_a_profile() -> None:
    config = layer("compose.reports.yaml")
    assert set(config["services"]) == {"api", "worker-reports"} and "networks" not in config
    assert config["services"]["api"] == {"environment": {"REPORTS_ENABLED": "1"}}
    service = config["services"]["worker-reports"]
    like_the_others(service)
    # The program that sets pages fetches packages when it can.
    assert service["networks"] == ["backend"]
    assert "backend:\n    internal: true" in text("compose.yaml")
    assert service["secrets"] == ["worker", "reading_key", "report_key"]
    assert service["command"] == ["python", "-m", "apps.worker.reports"]
    assert [*config["secrets"]] == ["report_key"]


def test_who_sends_mail_opens_addresses_and_nothing_else() -> None:
    config = layer("compose.mail.yaml")
    assert set(config["services"]) == {"api", "worker-mail"}
    assert config["services"]["api"] == {"environment": {"MAIL_ENABLED": "1"}}
    service = config["services"]["worker-mail"]
    like_the_others(service)
    assert service["networks"] == ["backend", "mail"] and config["networks"] == {"mail": None}
    assert service["secrets"] == ["worker", "mail_key", "mail_password"]
    assert service["command"] == ["python", "-m", "apps.worker.mail"]
    assert {*config["secrets"]} == {"mail_key", "mail_password"}
    # Nobody is written to because somebody forgot a setting.
    for name in ("MAIL_HOST", "MAIL_FROM", "SITE_URL"):
        assert service["environment"][name].startswith(f"${{{name}:?")


def test_neither_layer_is_part_of_what_real_people_use() -> None:
    for name in ("compose.reports.yaml", "compose.mail.yaml"):
        assert name not in text("compose.production.yaml")


def provision(folder: Path, *args: str, given: str = "", code: int = 0) -> str:
    done = subprocess.run(
        [sys.executable, str(ROOT / "ops/scripts/init-secrets.py"), *args],
        env=os.environ | {"TUVI_SECRETS_DIR": str(folder)},
        input=given,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert done.returncode == code, done.stderr
    return done.stdout + done.stderr


def test_add_s10_derives_the_keys_the_api_works_with(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    provision(folder)
    provision(folder, "--add-s10", code=2)
    assert not {"report_key", "mail_key"} & {path.name for path in folder.iterdir()}
    provision(folder, "--add-s05")
    profile_key = (folder / "profile_key").read_text().strip()
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    said = provision(folder, "--add-s10")
    provision(folder, "--add-s10")
    after = {path.name: path.read_bytes() for path in folder.iterdir()}
    keys = {"report_key": report_key(profile_key), "mail_key": mail_key(profile_key)}
    assert after == before | {name: f"{key}\n".encode() for name, key in keys.items()}
    assert keys["report_key"] == hmac.digest(
        bytes.fromhex(profile_key), b"tuvi reports v1", "sha256"
    ).hex()  # fmt: skip
    for name, key in keys.items():
        assert key not in said and (folder / name).stat().st_mode & 0o777 == 0o444
    # One wrong key stops both, before anything is written.
    (folder / "mail_key").chmod(0o600)
    (folder / "mail_key").write_text("0" * 64 + "\n")
    (folder / "report_key").unlink()
    provision(folder, "--add-s10", code=2)
    assert not (folder / "report_key").exists()


def test_add_mail_takes_the_password_from_a_pipe(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    provision(folder)
    for wrong in ("", "short", PASSWORD + " x", PASSWORD + "\nx", PASSWORD + "é", "x" * 201):
        said = provision(folder, "--add-mail", given=wrong, code=2)
        assert PASSWORD not in said and not (folder / "mail_password").exists()
    for _ in range(2):
        assert PASSWORD not in provision(folder, "--add-mail", given=f" {PASSWORD} \n")
        assert (folder / "mail_password").read_text() == PASSWORD + "\n"
    assert (folder / "mail_password").stat().st_mode & 0o777 == 0o444
    said = provision(folder, "--add-mail", given=PASSWORD[::-1], code=2)
    assert PASSWORD not in said and PASSWORD[::-1] not in said
    assert (folder / "mail_password").read_text() == PASSWORD + "\n"


def test_the_way_back_names_the_keys_and_the_workers() -> None:
    guide = text("ops/recovery.md")
    for word in ("--add-s10", "--add-mail", "`report_key`", "`mail_key`", "worker-reports",
                 "worker-mail"):  # fmt: skip
        assert word in guide, word
