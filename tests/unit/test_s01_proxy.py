import re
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


def test_every_page_of_the_web_passes_the_edge() -> None:
    """A page the edge does not know is a 404 on the real site, though it opens in development."""
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    lines = maps.split("map $uri $web_path {")[1].split("\n}")[0].splitlines()
    known = [line.split()[0].strip('"') for line in lines if line.strip()]
    app = ROOT / "apps/web/app"
    pages = ["/" + page.parent.relative_to(app).as_posix() for page in app.rglob("page.tsx")] + [
        "/" + icon.name for icon in app.glob("icon.*")
    ]
    assert len(pages) > 30
    samples = {"[so]": "64", "[id]": "65318b4c-9354-43ab-9b32-93c196c39a25"}
    for page in pages:
        if page == "/.":
            continue
        path = re.sub(r"\[[a-z]+\]", lambda found: samples.get(found[0], "tu-vi"), page)
        assert any(
            re.match(rule[1:], path) if rule.startswith("~") else rule == path for rule in known
        ), path


def test_smoke_and_regression_track_chart_revision() -> None:
    for name in (
        "ops/scripts/smoke-compose.sh",
        "tests/integration/platform_db.py",
        "tests/integration/test_api_docker.py",
    ):
        assert "0022_code_letters" in (ROOT / name).read_text()
