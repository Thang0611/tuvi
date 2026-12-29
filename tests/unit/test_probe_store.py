import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import ANY, Mock

import pytest

from src.adapters.probe_store import ProbeStore
from src.application.probe import make_probe, parse_probe

EXAMPLE = json.loads(Path("contracts/events/worker-probe.v1.json").read_text())["examples"][0]


def test_contract_round_trip() -> None:
    parsed = parse_probe(EXAMPLE)
    assert parsed is not None
    assert parsed[0] == EXAMPLE["id"]
    assert (
        datetime.fromtimestamp(parsed[1] / 1_000_000, UTC).isoformat()
        == "2026-12-29T08:00:00+00:00"
    )
    assert parse_probe(make_probe(parsed[1] + 1)) == (ANY, parsed[1] + 1)


@pytest.mark.parametrize(
    "change",
    [
        {"id": "not-a-uuid"},
        {"id": EXAMPLE["id"].replace("-", "")},
        {"ttl_seconds": "10"},
        {"ttl_seconds": True},
        {"ttl_seconds": 9},
        {"sent_at": "2025-02-31T03:01:02Z"},
        {"sent_at": "2025-02-23T10:10:00+07:00"},
        {"sent_at": "2025-01-01"},
        {"sent_at": "2025-01-01 00:00:00Z"},
        {"type": "worker.probe.v2"},
        {"profile": "private"},
    ],
)
def test_invalid_never_writes(change: dict[str, object]) -> None:
    client = Mock()
    assert ProbeStore(client, "test").record({**EXAMPLE, **change}, "session") == "invalid"
    assert client.mock_calls == []


def test_missing_fields() -> None:
    for key in EXAMPLE:
        assert parse_probe({k: v for k, v in EXAMPLE.items() if k != key}) is None
    assert parse_probe(None) is None


def test_publish_requires_valid_claim() -> None:
    client = Mock()
    store = ProbeStore(client, "test")
    with pytest.raises(ValueError):
        store.published({})
    assert client.mock_calls == []
    store.published(EXAMPLE)
    client.eval.assert_called_once()


def test_integral_json_number_ttl() -> None:
    assert parse_probe({**EXAMPLE, "ttl_seconds": 10.0}) == parse_probe(EXAMPLE)
    assert parse_probe({**EXAMPLE, "ttl_seconds": 10.1}) is None
