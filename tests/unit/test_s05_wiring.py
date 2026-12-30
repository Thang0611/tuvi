from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_accounts_routes_preserve_boundaries() -> None:
    paths = (ROOT / "ops/nginx-routes.conf").read_text()
    maps = (ROOT / "ops/nginx-http.conf").read_text()
    assert "/v1/profiles/claim" in maps and "$account_cookies" in paths
    assert "/ho-so /ho-so;" in maps
    assert "proxy_set_header X-Tuvi-Account $http_x_tuvi_account;" in paths
    assert "proxy_pass http://$api/v1/me/history$is_args$args;" in paths


def test_accounts_overlay_separates_worker_and_encryption_secrets() -> None:
    import yaml

    overlay = yaml.safe_load((ROOT / "compose.accounts.yaml").read_text())
    services = overlay["services"]
    assert services["api"]["secrets"] == ["profile_key"]
    assert services["worker"]["secrets"] == ["worker"]
    assert "worker-monitor" not in services
    assert services["web"]["build"]["args"]["NEXT_PUBLIC_ACCOUNTS_ENABLED"] == "1"
