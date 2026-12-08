"""Deterministic clean-up of the model's structured claim (project rule: fixed rules belong in code, not prompts).

The model often writes the specific form into `ingredients` ("creatine hcl") and leaves `form`
empty. Code can fix that reliably with a list of base substances, so the model does not have to.
"""

from typing import Any

# Base substances for the ingredient shortlist (ADR-005). Longest names first so that
# "whey protein" wins over "protein".
BASE_INGREDIENTS = sorted(
    [
        "creatine",
        "caffeine",
        "beta-alanine",
        "citrulline",
        "whey protein",
        "pea protein",
        "plant protein",
        "protein",
        "bcaa",
        "eaa",
        "leucine",
        "amino acids",
    ],
    key=len,
    reverse=True,
)


def split_form(name: str) -> tuple[str, str | None]:
    """'creatine hcl' -> ('creatine', 'creatine hcl'); 'creatine' -> ('creatine', None).

    Names with no known base substance are returned unchanged with no form.
    """
    clean = name.strip().lower()
    for base in BASE_INGREDIENTS:
        if f" {base} " in f" {clean} ":
            return base, (None if clean == base else name.strip())
    return clean, None


DAILY = {"per day", "a day", "every day", "each day", "once daily", "once a day", "day"}


def normalise_frequency(value: str | None) -> str | None:
    """'per day', 'every day' -> 'daily'; other phrases are kept, lowercased."""
    if value is None:
        return None
    clean = value.strip().lower()
    return "daily" if clean in DAILY else clean


def clean_claim(claim: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with ingredients reduced to base names and form filled from them."""
    out = dict(claim)
    ingredients = out.get("ingredients") or []
    bases: list[str] = []
    for name in ingredients:
        base, form = split_form(name)
        if base not in bases:
            bases.append(base)
        if form and not out.get("form"):
            out["form"] = form
    out["ingredients"] = bases or None
    if "frequency" in out:
        out["frequency"] = normalise_frequency(out["frequency"])
    return out
