from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_home_and_content_have_separate_upstreams() -> None:
    config = "\n".join(
        (ROOT / "ops" / name).read_text()
        for name in ("nginx.conf", "nginx-http.conf", "nginx-routes.conf")
    )
    assert "location = / { proxy_pass http://$web/; }" in config
    assert (
        "location = /v1/examples/default { proxy_pass http://$api/v1/examples/default; }" in config
    )
    assert "^/v1/pages/[a-z-]+$" in config
    assert "proxy_pass http://$api$uri;" in config
    assert "location = /internal/status" in config or "/internal/status /internal/status;" in config
    assert "ssl_verify_client on;" in config


def test_smoke_and_regression_track_chart_revision() -> None:
    for name in (
        "ops/scripts/smoke-compose.sh",
        "tests/integration/platform_db.py",
        "tests/integration/test_api_docker.py",
    ):
        assert "0021_real_addresses" in (ROOT / name).read_text()
