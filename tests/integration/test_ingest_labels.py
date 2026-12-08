"""Idempotency and work-queue tests against the Compose database (no network: fake DSLD)."""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import create_engine, text

from supsci.config import get_settings
from supsci.jobs import queue
from supsci.jobs.ingest_labels import run_ingest_labels
from supsci.sources.http import PoliteClient

pytestmark = pytest.mark.integration

TEST_IDS = [990001, 990002, 990003]


class FakeDsld:
    def __init__(self, labels: dict[int, dict[str, Any]], broken: set[int] | None = None) -> None:
        self.labels = labels
        self.broken = broken or set()
        self.http = PoliteClient("https://example.test")

    def search_ids(self, query: str, limit: int) -> Iterator[int]:
        yield from list(self.labels)[:limit]

    def get_label(self, dsld_id: int) -> dict[str, Any] | None:
        if dsld_id in self.broken:
            raise ValueError("malformed")
        return self.labels[dsld_id]


@pytest.fixture
def engine():
    eng = create_engine(get_settings().database_url)
    cleanup = "DELETE FROM raw.dsld_label WHERE dsld_id = ANY(:ids)"
    with eng.begin() as conn:
        conn.execute(text(cleanup), {"ids": TEST_IDS})
    yield eng
    with eng.begin() as conn:
        conn.execute(text(cleanup), {"ids": TEST_IDS})
        conn.execute(text("DELETE FROM app.job_run WHERE params->>'query' = 'test-fake'"))


def labels(amount: int = 5) -> dict[int, dict[str, Any]]:
    return {i: {"id": i, "fullName": f"Test {i}", "amount": amount} for i in TEST_IDS}


def test_second_run_adds_no_rows_and_changes_add_versions(engine) -> None:
    first = run_ingest_labels(engine, "test-fake", 10, client=FakeDsld(labels()))  # type: ignore[arg-type]
    assert first["inserted"] == 3
    second = run_ingest_labels(engine, "test-fake", 10, client=FakeDsld(labels()))  # type: ignore[arg-type]
    assert second["unchanged"] == 3 and "inserted" not in second
    changed = labels()
    changed[990002]["amount"] = 6
    third = run_ingest_labels(engine, "test-fake", 10, client=FakeDsld(changed))  # type: ignore[arg-type]
    assert third["new_version"] == 1 and third["unchanged"] == 2
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT count(*) FROM raw.dsld_label WHERE dsld_id = ANY(:ids)"),
            {"ids": TEST_IDS},
        ).scalar_one()
    assert rows == 4  # three originals plus one new version


def test_malformed_record_is_recorded_and_run_continues(engine) -> None:
    fake = FakeDsld(labels(), broken={990003})
    stats = run_ingest_labels(engine, "test-fake", 10, client=fake)  # type: ignore[arg-type]
    assert stats["inserted"] == 2 and stats["failed"] == 1
    with engine.connect() as conn:
        errors = conn.execute(
            text("SELECT count(*) FROM app.failed_record WHERE job_run_id = :r"),
            {"r": stats["job_run_id"]},
        ).scalar_one()
    assert errors == 1


def test_skip_locked_never_hands_out_the_same_item_twice(engine) -> None:
    with engine.begin() as conn:
        run_id = queue.start_run(conn, "test-queue", {"query": "test-fake"})
        queue.add_items(conn, run_id, ["a", "b"])
    c1, c2 = engine.connect(), engine.connect()
    t1, t2 = c1.begin(), c2.begin()
    first = queue.claim_next(c1, run_id)  # c1 holds its row lock, transaction still open
    second = queue.claim_next(c2, run_id)
    assert {first, second} == {"a", "b"}
    t1.rollback()
    t2.rollback()
    c1.close()
    c2.close()
