"""S06 wiring: the staff area stays private and the backup key stays with the backup."""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((ROOT / "contracts/openapi.yaml").read_text(encoding="utf-8"))
IDENT = "65318b4c-9354-43ab-9b32-93c196c39a25"


def overlay(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((ROOT / name).read_text(encoding="utf-8")))


def test_edge_covers_every_staff_operation_and_nothing_more() -> None:
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    routes = (ROOT / "ops/nginx-routes.conf").read_text(encoding="utf-8")
    block = maps.split("$allowed_method {")[1].split("}\nmap")[0]
    rules = [line.split()[0] for line in block.splitlines() if line.strip().endswith(" 1;")]
    location = re.search(r"location ~ (\^/v1/admin/\S+) \{", routes)
    assert location

    def allowed(method: str, path: str) -> bool:
        line = f"{method}:{path}"
        return any(re.search(r[1:], line) if r[0] == "~" else r == line for r in rules)

    paths = {path: item for path, item in SPEC["paths"].items() if path.startswith("/v1/admin/")}
    assert len(paths) == 22
    for path, operations in paths.items():
        concrete = path.replace("{id}", "tan-bien" if "/sources/" in path else IDENT)
        assert re.search(location[1], concrete), path
        for method in ("get", "post", "put", "patch", "delete"):
            expected = method in operations or method == "get"
            assert allowed(method.upper(), concrete) == expected, (method, path)
    for path in ("/v1/admin", "/v1/admin/x", "/v1/admin/releases/../staff", "/v1/admin/me/x"):
        assert not re.search(location[1], path)


def test_edge_forwards_only_the_filters_of_a_pack() -> None:
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    block = maps.split("$admin_query {")[1].split("}\n")[0]
    rules = re.findall(r'"~(\S+)" "\?\$args";', block)
    path = f"/v1/admin/knowledge/packs/{IDENT}?"

    def forwarded(query: str) -> bool:
        return any(re.search(rule, path + query) for rule in rules)

    for query in ("after=49", "scope=quan_loc", "scope=menh&kind=cach_ly&after=149"):
        assert forwarded(query), query
    for query in ("", "x=1", "after=1;x", "scope=menh&x=1", "kind=%2e", "after=1234567"):
        assert not forwarded(query), query


def test_production_hides_the_staff_area() -> None:
    public = (ROOT / "ops/nginx.production.conf").read_text(encoding="utf-8")
    pattern = re.search(r'if \(\$uri ~ "(\S*quan-tri\S*)"\)', public)
    assert pattern
    for path in ("/quan-tri", "/v1/admin", "/v1/admin/me", "/v1/admin/releases/tables"):
        assert re.search(pattern[1], path)
    assert not re.search(pattern[1], "/v1/me")
    layer = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")
    assert "compose.admin.yaml" not in layer


def test_only_backup_services_hold_the_backup_key() -> None:
    services = overlay("compose.backup.yaml")["services"]
    holders = set()
    for path in ROOT.glob("compose*.yaml"):
        layer = yaml.safe_load(re.sub(r"!(reset|override)", "", path.read_text(encoding="utf-8")))
        for name, item in layer["services"].items():
            if "backup_key" in item.get("secrets", []):
                holders.add(name)
    assert holders == set(services) == {"backup", "restore"}
    # The administrator password goes to the one-off restore only.
    assert "postgres" not in services["backup"]["secrets"]
    assert "postgres" in services["restore"]["secrets"]
    assert services["restore"]["profiles"] == ["recovery"]
    web = overlay("compose.admin.yaml")["services"]["web"]
    assert web["build"]["args"] == {"NEXT_PUBLIC_ADMIN_ENABLED": "1"}
    for name in holders:
        assert "ports" not in services[name] and services[name]["read_only"] is True


def test_the_service_with_a_way_out_can_open_nothing() -> None:
    text = (ROOT / "compose.offsite.yaml").read_text(encoding="utf-8")
    config = yaml.safe_load(re.sub(r"!(reset|override)", "", text))
    for name in ("offsite", "offsite-fetch"):
        service = config["services"][name]
        assert service["networks"] == ["egress"] and service["secrets"] == ["offsite_key"]
        assert service["read_only"] is True and "ports" not in service
    assert "backups:/backup:ro" in config["services"]["offsite"]["volumes"]
    assert config["services"]["offsite-fetch"]["profiles"] == ["recovery"]
    assert "networks" not in config["services"]["backup"]


def test_add_s06_creates_one_key_and_keeps_the_rest(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    script = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py")]
    env = os.environ | {"TUVI_SECRETS_DIR": str(folder)}
    subprocess.run(script, env=env, check=True, capture_output=True, timeout=30)
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    for _ in range(2):
        subprocess.run([*script, "--add-s06"], env=env, check=True, capture_output=True, timeout=30)
        after = {path.name: path.read_bytes() for path in folder.iterdir()}
        key = after.pop("backup_key")
        assert after == before and re.fullmatch(rb"[a-f0-9]{64}\n", key)
        before = after
    assert (folder / "backup_key").read_bytes() == key
