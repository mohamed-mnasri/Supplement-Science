# ruff: noqa: E501
"""Comparison rules that need no database."""

from typing import Any

import pytest

from supsci import explore
from supsci.explore import _per_day  # pyright: ignore[reportPrivateUsage]


def test_per_day_only_when_label_states_max_servings() -> None:
    assert _per_day(5000.0, 2) == 10000.0
    assert _per_day(5000.0, None) is None  # never inferred
    assert _per_day(None, 2) is None


def test_two_forms_stay_separate_and_are_not_summed(monkeypatch: pytest.MonkeyPatch) -> None:
    # fmt: off
    rows = [
        {"ingredient_name": "Creatine Monohydrate", "ingredient": "creatine", "form": "Creatine Monohydrate",
         "amount_raw": 3000.0, "unit_raw": "mg", "amount_mg": 3000.0, "operator": "=",
         "in_blend": False, "amount_disclosed": True, "nested_order": None},
        {"ingredient_name": "Creatine HCl", "ingredient": "creatine", "form": "Creatine Hydrochloride",
         "amount_raw": 2000.0, "unit_raw": "mg", "amount_mg": 2000.0, "operator": "=",
         "in_blend": False, "amount_disclosed": True, "nested_order": None},
        {"ingredient_name": "Caffeine", "ingredient": "caffeine", "form": None,
         "amount_raw": 1.0, "unit_raw": "g", "amount_mg": 1000.0, "operator": "<",
         "in_blend": False, "amount_disclosed": True, "nested_order": None},
    ]
    # fmt: on

    def fake_product(_c: object, i: int) -> dict[str, Any]:
        return {"label": {"dsld_id": i, "max_daily_servings": 2}, "ingredients": rows}

    monkeypatch.setattr(explore, "product", fake_product)
    t = explore.compare_products(None, [1])  # type: ignore[arg-type]
    table = dict(t["rows"])
    mono = table["creatine (creatine monohydrate)"][1]
    hcl = table["creatine (creatine hydrochloride)"][1]
    assert [c["declared"] for c in mono] == ["3000 mg"] and mono[0]["max_per_day_mg"] == 6000.0
    assert [c["declared"] for c in hcl] == ["2000 mg"] and hcl[0]["max_per_day_mg"] == 4000.0
    caf = table["caffeine"][1][0]
    assert caf["declared"] == "< 1 g" and caf["max_per_day_mg"] is None  # inexact: no per-day


def test_protein_filter_includes_variants() -> None:
    assert {"whey protein", "casein protein", "pea protein"} <= set(explore.SUPPLEMENTS["protein"])
