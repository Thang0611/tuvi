"""S01 synthetic documents on an isolated HTTPS project."""

import json
import re
from collections.abc import Callable

from tests.integration.platform_edge import Edge


def fixture_sql(compose: Callable[..., str]) -> Callable[[str], str]:
    config = json.loads(compose("config", "--format", "json"))
    if (
        not re.fullmatch(r"tuviqa[0-9a-f]{32}", config["name"])
        or compose("exec", "-T", "api", "printenv", "APP_ENV") != "test"
    ):
        raise RuntimeError("Fixtures require a new QA project")

    def sql(statement: str) -> str:
        return compose(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XAtq",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "tuvi_migrator",
            "-d",
            "tuvi",
            "-c",
            statement,
        )

    return sql


def exercise_content(
    compose: Callable[..., str],
    edge: Edge,
    phase: Callable[[str], None],
    healthy: Callable[[], None],
) -> None:
    sql = fixture_sql(compose)
    path = "/v1/examples/default"
    counts = (
        "SELECT count(*), (SELECT count(*) FROM tuvi.content_reviews) FROM tuvi.content_versions"
    )
    assert sql(counts) == "0|0"
    sql("""
        INSERT INTO tuvi.content_versions(slug,version,payload)
        SELECT slug,1,jsonb_build_object('title','QA '||slug,'body','Tài liệu thử '||slug)
        FROM unnest(ARRAY['gioi-thieu','huong-dan','cau-hoi','lien-he','don-vi','dieu-khoan',
                          'rieng-tu','bang-gia','giao-nhan','hoan-tien']) AS slug;
        INSERT INTO tuvi.content_versions(slug,version,payload)
        SELECT 'default',1,jsonb_build_object('palaces',jsonb_agg(jsonb_build_object(
            'name','Cung '||i,'stars',ARRAY['Sao thử']) ORDER BY i)) FROM generate_series(1,12) i;
        INSERT INTO tuvi.content_versions(slug,version,payload)
        VALUES ('huong-dan',2,'{"title":"QA v2","body":"Bản thứ hai"}');
    """)
    for url in (path, "/v1/pages/huong-dan", "/v1/pages/unknown"):
        assert json.loads(edge.check(url, 404, role=""))["code"] == "NOT_FOUND"
    publish = "INSERT INTO tuvi.content_reviews(slug,version,decision,reviewer) "
    sql(
        publish
        + "SELECT slug,version,'publish','qa' FROM tuvi.content_versions WHERE slug <> 'default' AND version=1"
    )
    phase("content-draft")
    sql(publish + "VALUES ('default',1,'publish','qa')")
    assert json.loads(edge.check(path, 200, role=""))["is_example"] is True
    phase("content-chart")
    assert sql(counts) == "12|11"
    sql(publish + "VALUES ('huong-dan',2,'publish','qa')")
    phase("content-updated")
    sql(publish + "VALUES ('huong-dan',1,'publish','qa')")
    phase("content-rollback")
    compose("stop", "postgres")
    assert json.loads(edge.check(path, 503, role=""))["code"] == "CONTENT_UNAVAILABLE"
    phase("content-down")
    compose("up", "-d", "--wait", "--no-deps", "postgres")
    healthy()
    phase("content-retry")
    sql(publish + "VALUES ('default',1,'withdraw','qa')")
    edge.check(path, 404, role="")
    phase("content-withdrawn")
    assert sql(counts) == "12|14"
