"""S08 wiring: tickets reach the API alone, with the token of a guest, and hold a key of their own."""

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

from src.application.tickets import LOOKUPS, TICKETS_PER_HOUR

ROOT = Path(__file__).resolve().parents[2]
GUEST, SESSION = "tuvi_guest=" + "a" * 64, "tuvi_session=" + "b" * 64


def cookies(uri: str, session: str, guest: str) -> str:
    """What the edge passes on, worked out the way nginx reads the map: the first match counts."""
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    block = maps.split("$account_cookies {")[1].split("\n}\n")[0]
    for line in block.splitlines():
        if found := re.match(r'\s+"~(\S+)" "?([^";]+(?:; [^";]+)?)"?;', line):
            if match := re.search(found[1], f"{uri}|{session}|{guest}"):
                return re.sub(r"\$(\d)", lambda n: match[int(n[1])], found[2])
    return session


def test_the_edge_says_who_sends_a_ticket() -> None:
    for uri in ("/v1/tickets", "/v1/tickets/lookup"):
        assert cookies(uri, "", GUEST) == GUEST
        assert cookies(uri, SESSION, "") == SESSION
        assert cookies(uri, SESSION, GUEST) == f"{SESSION}; {GUEST}"
        assert cookies(uri, "", "") == ""
    # Nothing changes for the others.
    assert cookies("/v1/profiles/claim", SESSION, GUEST) == f"{SESSION}; {GUEST}"
    for uri in ("/v1/me", "/v1/readings", "/v1/tickets/x"):
        assert cookies(uri, SESSION, GUEST) == SESSION
        assert cookies(uri, "", GUEST) == ""


def test_the_edge_hands_over_what_a_ticket_needs() -> None:
    routes = (ROOT / "ops/nginx-routes.conf").read_text(encoding="utf-8")
    (body,) = re.findall(r"location ~ \^/v1/tickets\S+ \{(.*?)\n    \}", routes, re.DOTALL)
    for line in (
        "client_max_body_size 8k;",
        "proxy_set_header Cookie $account_cookies;",
        "proxy_set_header Idempotency-Key $http_idempotency_key;",
        "proxy_set_header X-Tuvi-Preview $http_x_tuvi_preview;",
        # The API decides on HTTPS, so a developer's own machine works as it does for charts.
        "proxy_set_header X-Forwarded-Proto $scheme;",
        # No query: a code must not travel in an address.
        "proxy_pass http://$api$uri;",
    ):
        assert line in body, line
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    assert "    /ho-tro /ho-tro;\n" in maps


def test_one_address_cannot_use_up_the_tickets_of_everybody() -> None:
    """The API counts by a cookie, which a sender can drop. The edge counts by address."""
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    routes = (ROOT / "ops/nginx-routes.conf").read_text(encoding="utf-8")
    (body,) = re.findall(r"location ~ \^/v1/tickets\S+ \{(.*?)\n    \}", routes, re.DOTALL)
    bursts = dict(re.findall(r"limit_req zone=(\w+) burst=(\d+) nodelay;", body))
    zones = re.findall(r"\nlimit_req_zone \$(\w+) zone=(\w+):1m rate=(\d+)r/m;", maps)
    # The return from Google has one of its own, looked at in test_google.py.
    zones = [one for one in zones if one[1] != "google"]
    assert {zone for _, zone, _ in zones} == bursts.keys()
    allowed = {}
    for key, zone, rate in zones:
        block = maps.split(f"map $uri ${key} {{")[1].split("\n}")[0]
        assert 'default "";' in block
        # What the tunnel sets, as for the limit of the whole site. Without it nobody is limited.
        (uri,) = re.findall(r"(\S+) \$http_cf_connecting_ip;", block)
        allowed[uri] = int(rate), int(bursts[zone]) + 1
    assert allowed.keys() == {"/v1/tickets", "/v1/tickets/lookup"}
    rate, at_once = allowed["/v1/tickets"]
    assert at_once == TICKETS_PER_HOUR and rate <= 3
    # A small part of what everybody has together in a quarter of an hour.
    rate, at_once = allowed["/v1/tickets/lookup"]
    assert at_once + 15 * rate <= LOOKUPS / 4
    assert "\nlimit_req_status 429;" in maps
    for name in ("nginx.conf", "nginx.dev.conf", "nginx.production.conf"):
        conf = (ROOT / "ops" / name).read_text(encoding="utf-8")
        for part in ("tuvi-http.conf", "tuvi-routes.conf"):
            assert f"include /etc/nginx/{part};" in conf, name


def test_somebody_in_danger_gets_the_same_numbers_everywhere() -> None:
    pages = {
        path.name: path.read_text(encoding="utf-8")
        for path in (ROOT / "apps/web/app").rglob("*.tsx")
    }
    assert [name for name, text in pages.items() if "tel:" in text] == ["help.tsx"]
    assert all("<Help " in pages[name] for name in ("profile-chat.tsx", "ticket-form.tsx"))


def test_the_edge_forwards_the_two_filters_of_the_desk() -> None:
    maps = (ROOT / "ops/nginx-http.conf").read_text(encoding="utf-8")
    block = maps.split("$admin_query {")[1].split("}\n")[0]
    rules = re.findall(r'"~(\S+)" "\?\$args";', block)

    def passes(line: str) -> bool:
        return any(re.search(rule, line) for rule in rules)

    path = "/v1/admin/tickets?"
    for query in ("state=in_progress", "code=ABCD", "state=open&code=2345", "code=2345&state=open"):
        assert passes(path + query), query
    for query in ("", "code=ABCD-EFGH", "code=ABCDEFGH", "state=open&email=x", "page=2"):
        assert not passes(path + query), query


def test_the_public_edge_still_hides_the_desk() -> None:
    conf = (ROOT / "ops/nginx.production.conf").read_text(encoding="utf-8")
    (hidden,) = re.findall(r'if \(\$uri ~ "(\^/\(v1/admin\S+)"\)', conf)
    assert re.search(hidden, "/v1/admin/tickets") and not re.search(hidden, "/v1/tickets")


def test_the_layer_adds_a_flag_and_a_key_and_nothing_else() -> None:
    config = yaml.safe_load((ROOT / "compose.tickets.yaml").read_text(encoding="utf-8"))
    assert config["services"] == {
        "api": {"environment": {"TICKETS_ENABLED": "1"}, "secrets": ["ticket_key"]},
        # For python -m db.tickets.
        "migrate": {"secrets": ["ticket_key"]},
    }
    assert [*config["secrets"]] == ["ticket_key"]


def test_add_s08_keeps_a_key_that_is_there(tmp_path: Path) -> None:
    folder = tmp_path / "secrets"
    script = [sys.executable, str(ROOT / "ops/scripts/init-secrets.py")]
    env = os.environ | {"TUVI_SECRETS_DIR": str(folder)}

    def run(*args: str) -> None:
        subprocess.run([*script, *args], env=env, check=True, capture_output=True, timeout=30)

    run()
    assert not (folder / "ticket_key").exists()
    run("--add-s08")
    key = (folder / "ticket_key").read_text()
    assert re.fullmatch("[a-f0-9]{64}\n", key)
    assert key not in {file.read_text() for file in folder.iterdir() if file.name != "ticket_key"}
    # Another key would close every ticket for good.
    run("--add-s08")
    assert (folder / "ticket_key").read_text() == key


def test_the_key_is_among_those_to_keep() -> None:
    for name in ("ops/recovery.md", "ops/production.md"):
        assert "`ticket_key`" in (ROOT / name).read_text(encoding="utf-8"), name
