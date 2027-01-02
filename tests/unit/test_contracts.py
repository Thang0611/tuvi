import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

ROOT = Path(__file__).resolve().parents[2] / "contracts"


def schema(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((ROOT / name).read_text()))


def test_openapi() -> None:
    spec = schema("openapi.yaml")
    validate(spec)
    preview = "/v1/charts/preview"
    charts = "/v1/charts"
    expected = {
        charts: {"201", "403", "404", "409", "410", "422", "503"},
        charts + "/{id}": {"200", "403", "404", "410", "422", "503"},
        charts + "/{id}/periods": {"200", "403", "404", "410", "422", "503"},
        charts + "/{id}/overview": {"200", "403", "404", "410", "422", "503"},
        charts + "/{id}/map": {"200", "403", "404", "410", "422", "503"},
        preview: {"200", "403", "422", "503"},
        preview + "/delete": {"200", "403", "404", "410", "422", "503"},
        "/v1/examples/default": {"200", "404", "503"},
        "/v1/pages/{slug}": {"200", "404", "503"},
        "/health/live": {"200"},
        "/health/ready": {"200", "503"},
        "/v1/internal/status": {"200", "401", "403"},
    }
    account_methods = {
        "/v1/auth/register": {"post"},
        "/v1/auth/verify": {"post"},
        "/v1/auth/recovery": {"post"},
        "/v1/auth/reset": {"post"},
        "/v1/sessions": {"post", "delete"},
        "/v1/me": {"get"},
        "/v1/me/consents": {"get", "put"},
        "/v1/me/history": {"get"},
        "/v1/me/history/search": {"post"},
        "/v1/profiles/claim": {"post"},
        "/v1/profiles/{id}": {"get", "patch", "delete"},
        "/v1/profiles/{id}/impact": {"get"},
        "/v1/profiles/{id}/place": {"put"},
        "/v1/profiles/{id}/tools/{tool}": {"post"},
        "/v1/auth/google": {"get", "post"},
        "/v1/auth/google/finish": {"post"},
        "/v1/me/google": {"get", "delete"},
        "/v1/shares": {"get", "post"},
        "/v1/shares/preview": {"post"},
        "/v1/shares/{id}": {"delete"},
        "/v1/circles": {"get", "post"},
        "/v1/circles/{id}": {"get", "delete"},
        "/v1/circles/{id}/withdraw": {"post"},
        "/v1/circles/{id}/swap": {"post"},
        "/v1/invitations/look": {"post"},
        "/v1/invitations/accept": {"post"},
        "/v1/invitations/decline": {"post"},
        "/v1/profiles/{id}/overview": {"get"},
        "/v1/profiles/{id}/map": {"get"},
        "/v1/profiles/{id}/readings": {"get"},
        "/v1/readings": {"post"},
        "/v1/readings/{id}": {"get"},
        "/v1/profiles/{id}/thread": {"get"},
        "/v1/threads": {"post"},
        "/v1/threads/{id}": {"delete"},
        "/v1/threads/{id}/messages": {"post"},
        "/v1/profiles/{id}/export": {"post"},
        "/v1/profiles/{id}/deletion": {"get"},
        "/v1/admin/me": {"get"},
        "/v1/admin/mfa/enrolment": {"post"},
        "/v1/admin/mfa": {"post"},
        "/v1/admin/staff": {"get", "put"},
        "/v1/admin/releases": {"get", "post"},
        "/v1/admin/releases/tables": {"get"},
        "/v1/admin/releases/rollback": {"post"},
        "/v1/admin/releases/{id}": {"get"},
        "/v1/admin/releases/{id}/check": {"post"},
        "/v1/admin/releases/{id}/publish": {"post"},
        "/v1/admin/knowledge": {"get"},
        "/v1/admin/knowledge/packs/{id}": {"get"},
        "/v1/admin/knowledge/releases": {"post"},
        "/v1/admin/knowledge/rollback": {"post"},
        "/v1/admin/knowledge/sources/{id}": {"put"},
        "/v1/admin/ai": {"get", "put"},
        "/v1/admin/ai/trial": {"post"},
        "/v1/admin/tickets": {"get"},
        "/v1/admin/tickets/{id}": {"get", "put"},
        "/v1/quotes": {"post"},
        "/v1/orders": {"get", "post"},
        "/v1/orders/{id}": {"get"},
        "/v1/orders/{id}/cancel": {"post"},
        "/v1/orders/{id}/pretend-payment": {"post"},
        "/v1/grants/{id}/return": {"post"},
        "/v1/wallet": {"get"},
        "/v1/wallet/vouchers": {"post"},
        "/v1/profiles/{id}/reports": {"get"},
        "/v1/reports": {"post"},
        "/v1/reports/{id}": {"get"},
        "/v1/reports/{id}/resume": {"post"},
        "/v1/reports/{id}/mail": {"post"},
        "/v1/reports/{id}/download": {"get"},
        "/v1/admin/sales": {"get", "put"},
        "/v1/admin/prices": {"post"},
        "/v1/admin/orders": {"get"},
        "/v1/admin/vouchers": {"get", "post"},
        "/v1/admin/vouchers/{id}/close": {"post"},
        "/v1/admin/transfers": {"get"},
        "/v1/admin/transfers/{id}/settle": {"post"},
        "/v1/admin/transfers/{id}/refund": {"post"},
        "/v1/admin/refunds/{id}/cancel": {"post"},
        "/v1/admin/metrics": {"get"},
        "/v1/admin/audit": {"get"},
        "/v1/admin/deletions/{id}": {"get"},
    }
    tickets = {"/v1/tickets", "/v1/tickets/lookup"}
    # Neither needs an account. What the gateway sends is known by its signature.
    shop = {
        "/v1/products": ("get", []),
        "/v1/report-templates": ("get", []),
        "/v1/payments/webhook": ("post", ["gatewaySignature"]),
    }
    assert set(spec["paths"]) == (
        expected.keys()
        | account_methods.keys()
        | tickets
        | shop.keys()
        | {"/v1/tools/{tool}", "/v1/shares/open"}
    )
    for path, (method, wanted) in shop.items():
        assert set(spec["paths"][path]) == {method}
        assert [name for one in spec["paths"][path][method]["security"] for name in one][
            :1
        ] == wanted
    for path in tickets:
        assert set(spec["paths"][path]) == {"post"}
        # A guest needs no cookie at all. The header is what another site cannot send.
        security = spec["paths"][path]["post"]["security"]
        assert all("previewHeader" in choice for choice in security)
        assert [*security[0]] == ["previewHeader"]
    for path, methods in account_methods.items():
        assert set(spec["paths"][path]) == methods
        for method in methods:
            if (path, method) == ("/v1/auth/google", "get"):
                # Only says whether the button has anything behind it.
                assert spec["paths"][path][method]["security"] == []
                continue
            security = spec["paths"][path][method]["security"][0]
            assert ("accountHeader" in security) == (method != "get")
            if path == "/v1/profiles/claim":
                assert security.keys() == {"accountHeader", "accountSession", "guestSession"}
            if path in {"/v1/readings", "/v1/threads/{id}/messages"}:
                key = spec["paths"][path][method]["parameters"][-1]
                assert (key["name"], key["required"]) == ("Idempotency-Key", True)
    for path, codes in expected.items():
        post = path.startswith(preview) or path == charts
        op = spec["paths"][path]["post" if post else "get"]
        assert bool(op["security"]) == path.startswith(("/v1/internal", charts))
        if path == charts:
            assert op["security"] == [{"previewHeader": [], "guestSession": []}]
            assert op["parameters"][0]["name"] == "Idempotency-Key"
            assert op["parameters"][0]["required"]
        if path.startswith(charts + "/{id}"):
            assert op["security"] == [{"guestSession": []}]
        if path == charts + "/{id}/periods":
            assert op["parameters"][1] == {
                "name": "year",
                "in": "query",
                "required": True,
                "schema": {"type": "integer", "minimum": 1900, "maximum": 2100},
            }
        if post:
            inputs = op["requestBody"]["content"]["application/json"]
            check = Draft202012Validator(inputs["schema"], format_checker=FormatChecker())
            for item in inputs["examples"].values():
                example = json.loads((ROOT / item["externalValue"]).read_text())
                check.validate(example)
                assert not check.is_valid({**example, "owner_id": "unknown"})
        assert set(op["responses"]) == codes
        for code, response in op["responses"].items():
            headers = response["headers"]
            assert {"Cache-Control", "X-Request-ID"} <= headers.keys()
            if code == "503":
                assert headers["Retry-After"]["schema"]["const"] == 5
            body = response["content"]["application/json"]
            validator = Draft202012Validator(
                body["schema"] | {"components": spec["components"]}, format_checker=FormatChecker()
            )
            examples = body["examples"]
            for item in examples.values():
                data = json.loads((ROOT / item["externalValue"]).read_text())
                validator.validate(data)
                assert not validator.is_valid({**data, "dsn": "must not be exposed"})
                assert not validator.is_valid({})
            if code == "503" and path == "/health/ready":
                assert set(examples) == {"database", "schema"}


def test_every_example_fits_the_place_that_names_it() -> None:
    """The web tests read these files, so an example that drifts would hide a broken page."""
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text())
    shared = {"components": spec["components"], "paths": spec["paths"]}
    used = {"internal.json"}
    for item in spec["paths"].values():
        for op in item.values():
            bodies = [op["requestBody"]] if "requestBody" in op else []
            for body in [*bodies, *op["responses"].values()]:
                media = body.get("content", {}).get("application/json", {})
                for example in media.get("examples", {}).values():
                    name = example["externalValue"].removeprefix("examples/")
                    used.add(name)
                    data = json.loads((ROOT / "examples" / name).read_text())
                    Draft202012Validator(
                        media["schema"] | shared, format_checker=FormatChecker()
                    ).validate(data)
    assert {file.name for file in (ROOT / "examples").iterdir()} == used


def test_probe() -> None:
    doc = schema("events/worker-probe.v1.json")
    Draft202012Validator.check_schema(doc)
    validator = Draft202012Validator(doc, format_checker=FormatChecker())
    event = doc["examples"][0]
    validator.validate(event)
    for invalid in (
        {"id": "bad"},
        {"sent_at": "today"},
        {"ttl_seconds": 0},
        {"type": "worker.probe.v2"},
        {"dob": "private"},
    ):
        assert not validator.is_valid({**event, **invalid})


@pytest.mark.parametrize("missing", ["api", "database", "redis", "worker"])
def test_internal_status_requires_all_services(missing: str) -> None:
    status = schema("openapi.yaml")["paths"]["/v1/internal/status"]
    body = status["get"]["responses"]["200"]["content"]["application/json"]
    data = json.loads((ROOT / "examples/internal.json").read_text())
    del data["services"][missing]
    assert not Draft202012Validator(body["schema"]).is_valid(data)


def test_engine_output_fits_the_contract() -> None:
    # The examples cover one chart. This runs the schema over charts of every decade,
    # both sexes and all twelve hours, and over period layers up to the last year of life.
    from src.domain.chart import build_chart
    from src.domain.periods import read_year

    spec = schema("openapi.yaml")

    def body(path: str) -> Draft202012Validator:
        content = spec["paths"][path]["get"]["responses"]["200"]["content"]
        return Draft202012Validator(
            content["application/json"]["schema"], format_checker=FormatChecker()
        )

    chart_schema, period_schema = body("/v1/charts/{id}"), body("/v1/charts/{id}/periods")
    ident = {"chart_version_id": "00000000-0000-4000-8000-000000000003"}
    birth = json.loads((ROOT / "examples/preview-solar.json").read_text())
    checked = 0
    for i in range(72):
        year = 1901 + i * 2 % 199
        hour = i % 12 * 2
        entered = birth | {
            "date": f"{year}-{i % 12 + 1:02d}-{i * 5 % 28 + 1:02d}",
            "time": {"kind": "exact", "local": f"{hour:02d}:30"},
            "sex": ("male", "female")[i // 12 % 2],
            "target_year": min(year + i, 2100),
        }
        facts = build_chart(entered)
        chart_schema.validate(ident | facts)
        born = facts["basis"]["lunar_year"]
        for age in (1, 6, 60, 116, 120):
            if born + age - 1 <= 2100:
                period_schema.validate(ident | read_year(facts, born + age - 1))
                checked += 1
    assert checked > 150


@pytest.mark.parametrize(
    ("name", "wanted"),
    [
        ("reading", "Reading"),
        ("readings", "ReadingBoard"),
        ("ai", "AiBoard"),
        ("ticket-create", "TicketReport"),
        ("ticket-created", "TicketCreated"),
        ("ticket-created-help", "TicketCreated"),
        ("ticket-status", "TicketStatus"),
        ("tickets", "TicketList"),
        ("ticket", "Ticket"),
    ],
)
def test_the_answers_web_tests_use_fit_the_contract(name: str, wanted: str) -> None:
    spec = schema("openapi.yaml")
    whole = {"$ref": f"#/components/schemas/{wanted}", "components": spec["components"]}
    answer = json.loads((ROOT / f"examples/{name}.json").read_text())
    Draft202012Validator(whole, format_checker=FormatChecker()).validate(answer)
