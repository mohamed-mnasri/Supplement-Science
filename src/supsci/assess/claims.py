"""Claim compiler (Feature 1): marketing text -> StructuredClaim fields.

`compile_claim` uses the local LLM with the claim-v2 JSON schema and prompt v4, then the code
clean-up from M1. `rule_claim` is the rule-based baseline: keyword and pattern matching only,
so we can measure what the LLM adds (M3 baseline).
"""

import re
from typing import Any

from pydantic import ValidationError

from supsci.llm.bench import DEFAULT_PROMPT, PROMPTS
from supsci.llm.ollama import chat
from supsci.llm.postprocess import BASE_INGREDIENTS, clean_claim, split_form
from supsci.llm.schema import StructuredClaim

MODEL = "qwen3.5:4b"

OUTCOME_WORDS = {
    "strength": ("strength", "stronger", "bench press", "1rm", "lift"),
    "power": ("power", "explosive", "jump"),
    "endurance": ("endurance", "stamina", "fatigue"),
    "speed": ("speed", "sprint", "faster"),
    "muscle_mass": ("muscle mass", "lean mass", "muscle growth", "size", "build muscle"),
    "recovery": ("recovery", "recover", "soreness"),
    "performance": ("performance", "workout", "training", "athletic"),
    "energy": ("energy", "atp"),
    "absorption": ("absorption", "absorbed", "bioavailab", "uptake"),
    "side_effects": ("bloating", "side effect", "cramp", "water retention"),
}
NEGATIONS = ("no ", "without ", "free of", "less ")
_DOSE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|grams?)\b", re.I)


def compile_claim(text: str, *, model: str = MODEL, num_gpu: int | None = None) -> dict[str, Any]:
    res = chat(
        model,
        PROMPTS[DEFAULT_PROMPT],
        f"Claim: {text}",
        schema=StructuredClaim.model_json_schema(),
        num_gpu=num_gpu,
    )
    try:
        return clean_claim(StructuredClaim.model_validate_json(res.content).model_dump())
    except ValidationError:
        return {"ingredients": None, "effects": []}


def rule_claim(text: str) -> dict[str, Any]:
    low = text.lower()
    ingredients = sorted({b for b in BASE_INGREDIENTS if b in low}) or None
    form = None
    if ingredients:
        match = re.search(rf"{re.escape(ingredients[0])}[\w\- ]{{0,25}}", low)
        if match:
            form = split_form(match.group(0).strip())[1]
    effects: list[dict[str, Any]] = []
    for outcome, words in OUTCOME_WORDS.items():
        hit = next((w for w in words if w in low), None)
        if hit:
            negated = any(f"{n}{hit}" in low or f"{n}" + hit.split()[0] in low for n in NEGATIONS)
            direction = "no_difference" if negated or outcome == "side_effects" else "increase"
            effects.append({"outcome": outcome, "measure": None, "direction": direction})
    dose = _DOSE.search(text)
    unit = None
    if dose:
        unit = dose.group(2).lower()
        unit = "g" if unit.startswith("gram") else unit
    return {
        "ingredients": ingredients,
        "form": form,
        "dose_amount": float(dose.group(1)) if dose else None,
        "dose_unit": unit,
        "frequency": "daily" if "daily" in low or "per day" in low else None,
        "duration_weeks": None,
        "population": None,
        "effects": effects,
        "comparator": "placebo" if "placebo" in low else None,
        "effect_size": None,
        "study_cited": any(w in low for w in ("study", "clinically", "research", "proven")),
    }
