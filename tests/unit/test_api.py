"""Web routes with the database queries replaced by stubs."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from supsci import explore, rag
from supsci.api import app as app_mod

client = TestClient(app_mod.app)


@contextmanager
def _no_db() -> Iterator[None]:
    yield None


@pytest.fixture(autouse=True)
def stub_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_mod, "db", _no_db)


def test_health() -> None:
    assert client.get("/healthz").json() == {"status": "ok"}


def test_home_lists_coverage_and_has_no_verdict_ui(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(explore, "coverage", lambda _c: [{"ingredient": "creatine", "papers": 360}])
    r = client.get("/")
    assert r.status_code == 200
    assert "creatine" in r.text and "360" in r.text
    assert "verdict" not in r.text.lower() and "/assess" not in r.text


def test_product_comparison_marks_missing_values(monkeypatch: pytest.MonkeyPatch) -> None:
    def label(i: int, maxd: float | None) -> dict[str, Any]:
        return {
            "dsld_id": i, "full_name": f"P{i}", "brand_name": "B", "serving_quantity": 1,
            "serving_unit_raw": "scoop", "servings_per_container": None,
            "max_daily_servings": maxd,
        }  # fmt: skip

    cell = [
        {
            "declared": "5 g",
            "name": "Creatine",
            "form": None,
            "max_per_day_mg": 10000.0,
            "in_blend": False,
        }
    ]
    table = {
        "products": [
            {"label": label(1, 2), "ingredients": []},
            {"label": label(2, None), "ingredients": []},
        ],
        "rows": [("creatine", {1: cell})],
        "shared": set(),
    }
    monkeypatch.setattr(explore, "compare_products", lambda _c, _ids: table)
    r = client.get("/products/compare", params={"ids": "1,2"})
    assert r.status_code == 200
    assert "max 10000 mg a day" in r.text
    assert "not stated" in r.text


def test_ask_posts_question_and_shows_verified_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_ask(_c: object, q: str, ids: list[str]) -> rag.Answer:
        seen.update(q=q, ids=ids)
        return rag.Answer(
            "answered",
            "Thirty-eight participants completed it.",
            citations=[{"quote": "Thirty-eight participants completed", "pmcid": "PMC1",
                        "section": "Results", "source": "S2"}],
        )  # fmt: skip

    monkeypatch.setattr(rag, "ask", fake_ask)
    r = client.post("/ask", data={"question": "How many?", "ids": "PMC1,PMC2"})
    assert r.status_code == 200
    assert seen == {"q": "How many?", "ids": ["PMC1", "PMC2"]}
    assert "Thirty-eight participants completed" in r.text and "Results" in r.text
