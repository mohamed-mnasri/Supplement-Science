"""The structured claim: the fields a marketing claim is compiled into (Feature 1).

Version 2. Every field may be null, meaning "the claim does not say".

v0 -> v1 (after Mohamed's answer-key review, 2026-12-07): one claim can make several effects with
different directions ("more strength, no side effects"), so outcomes and direction moved into a
list of effects, each with its own specific measure ("bench press"); doses can be stated in
servings ("2 tablets").

v1 -> v2 (Mohamed's review of the other 26 answers, 2026-12-08): "your daily regiment" had nowhere
to go, so how often it is taken got its own field, `frequency`.
"""

from typing import Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "claim-v2"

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
DoseUnit = Literal["mg", "g", "mcg", "tablet", "capsule", "scoop", "serving"]


class Effect(BaseModel):
    outcome: Outcome
    measure: str | None = Field(
        description="The specific measure if the text names one, e.g. 'bench press', "
        "'vertical jump', 'bloating'. null if only the general outcome is named."
    )
    direction: Direction | None = Field(
        description="increase/decrease = claims a change; support = vague 'supports/helps'; "
        "no_difference = claims no effect, equal effect, or that something does not happen."
    )


class StructuredClaim(BaseModel):
    ingredients: list[str] | None = Field(
        description="Ingredients named in the claim text, lowercase, e.g. ['creatine']. "
        "null if the text names none."
    )
    form: str | None = Field(description="Chemical or branded form, e.g. 'creatine monohydrate'.")
    dose_amount: float | None = Field(description="Amount per serving or per day as a number.")
    dose_unit: DoseUnit | None
    frequency: str | None = Field(
        description="How often it is taken, e.g. 'daily', 'twice daily', 'per serving'."
    )
    duration_weeks: float | None = Field(description="How long it was taken, in weeks.")
    population: str | None = Field(description="Who it applies to, e.g. 'older adults'.")
    effects: list[Effect] = Field(description="Each effect claimed; empty list if none.")
    comparator: str | None = Field(description="What it is compared with, e.g. 'placebo'.")
    effect_size: str | None = Field(
        description="Size of effect as written, e.g. '30%' or '2.3 kg'."
    )
    study_cited: bool = Field(description="True if the claim refers to a study or clinical proof.")
