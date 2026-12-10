"""Outcome ontology: which outcome family does a text name, and does a finding match a claim?

The families and their words live in `outcomes.toml`, so new supplements need no code change.
"""

import re
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

ONTOLOGY_VERSION = "outcomes-v1"


@dataclass(frozen=True)
class Family:
    name: str
    terms: tuple[str, ...]
    parent: str | None
    claim_outcomes: tuple[str, ...]
    query: str
    generic: bool = False
    adverse: bool = False


@cache
def families() -> dict[str, Family]:
    data = tomllib.loads((Path(__file__).parent / "outcomes.toml").read_text(encoding="utf-8"))
    return {
        name: Family(
            name,
            tuple(f["terms"]),
            f.get("parent"),
            tuple(f.get("claim_outcomes", ())),
            f.get("query", ""),
            bool(f.get("generic", False)),
            bool(f.get("adverse", False)),
        )
        for name, f in data["families"].items()
    }


@cache
def _pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()))


def families_in(text: str | None) -> set[str]:
    """Families a text names, keeping only the most specific: "bench press performance" is
    strength, not also the broad exercise_performance."""
    if not text:
        return set()
    low = text.lower()
    found = {f.name for f in families().values() if any(_pattern(t).search(low) for t in f.terms)}
    parents = {families()[f].parent for f in found} - {None}
    found -= parents
    specific = {f for f in found if not families()[f].generic}
    return specific or found


def claim_families(effects: list[dict[str, Any]]) -> set[str]:
    """Families a compiled claim is about: from each effect's measure when it names one,
    otherwise from its schema outcome value."""
    out: set[str] = set()
    for e in effects:
        named = families_in(e.get("measure"))
        if named:
            out |= named
            continue
        outcome = e.get("outcome")
        out |= {f.name for f in families().values() if outcome in f.claim_outcomes}
    return out


def matches(evidence: set[str], claimed: set[str]) -> bool:
    """A finding counts for a claim if it measured a claimed family, or a narrower kind of one."""
    return any(e in claimed or families()[e].parent in claimed for e in evidence)


def is_adverse(family: str) -> bool:
    f = families()[family]
    return f.adverse or (f.parent is not None and families()[f.parent].adverse)


def claims_harm(effects: list[dict[str, Any]]) -> bool:
    """Does the claim say the supplement causes a harm ("damages the kidneys")?"""
    for e in effects:
        fams = claim_families([e])
        if fams and all(is_adverse(f) for f in fams) and e.get("direction") == "increase":
            return True
    return False


def outcome_query(claimed: set[str]) -> str:
    return " ".join(families()[f].query for f in sorted(claimed) if families()[f].query)
