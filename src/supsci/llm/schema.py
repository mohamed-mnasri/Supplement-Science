"""The structured claim: the fields a marketing claim is compiled into (Feature 1).

Version 0, used by the M1 benchmark. Every field may be null, meaning "the claim does not say".
"""

from typing import Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "claim-v0"

Outcome = Literal[
    "strength",
    "power",
    "endurance",
    "speed",
    "muscle_mass",
    "recovery",
    "performance",
    "energy",
    "absorption",
    "side_effects",
    "other",
]
Direction = Literal["increase", "decrease", "support", "no_difference"]
DoseUnit = Literal["mg", "g", "mcg"]


class StructuredClaim(BaseModel):
    ingredients: list[str] | None = Field(
        description="Ingredients named in the claim text, lowercase, e.g. ['creatine']. "
        "null if the text names none."
    )
    form: str | None = Field(description="Chemical or branded form, e.g. 'creatine monohydrate'.")
    dose_amount: float | None = Field(description="Amount per serving or per day as a number.")
    dose_unit: DoseUnit | None
    duration_weeks: float | None = Field(description="How long it was taken, in weeks.")
    population: str | None = Field(description="Who it applies to, e.g. 'older adults'.")
    outcomes: list[Outcome] = Field(description="Effects claimed; empty list if none.")
    comparator: str | None = Field(description="What it is compared with, e.g. 'placebo'.")
    direction: Direction | None = Field(
        description="increase/decrease = claims a change; support = vague 'supports/helps'; "
        "no_difference = claims no effect or equal effect."
    )
    effect_size: str | None = Field(
        description="Size of effect as written, e.g. '30%' or '2.3 kg'."
    )
    study_cited: bool = Field(description="True if the claim refers to a study or clinical proof.")
